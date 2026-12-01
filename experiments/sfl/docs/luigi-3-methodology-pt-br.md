# Replicação do procedimento de SFL num segundo projeto Python: o defeito luigi-3

> Texto em registro de monografia, redigido a partir da sessão de 2026-10-18. Complementa `thefuck-1-methodology-pt-br.md`. Os números vêm das execuções descritas em `luigi-3-runbook-pt-br.md`. Trechos marcados como **[pendente]** dependem de decisão do grupo e do orientador.

## 1. Objetivo da etapa

A validação inicial com o defeito thefuck-1 deixou três questões abertas, que motivaram a replicação num segundo projeto Python, conforme orientação recebida:
1. verificar se o procedimento de reprodução e de tratamento do ambiente se generaliza para um projeto maior;
2. avaliar a ferramenta CharmFL num defeito cujo teste revelador não é parametrizado;
3. obter evidências sobre a possibilidade de tratar blocos sequenciais de código como unidade de localização.

## 2. Seleção do projeto e do defeito

Os critérios foram os mesmos da seleção de repositórios do trabalho:
- projeto com mais de dois anos na data do defeito;
- correção que altere ou remova ao menos uma linha executável de produção, para que exista *ground truth*;
- teste revelador sem dependência de serviços externos;
- bibliotecas registradas pelo benchmark compatíveis com a coleta de cobertura por caso de teste.

O primeiro projeto considerado, o httpie, não forneceu defeito adequado:
- dois defeitos têm correções que apenas adicionam código;
- um depende de acesso à internet durante o teste;
- um fixa uma versão do pytest anterior à exigida pela coleta de cobertura por caso;
- o último data de quando o projeto tinha sete semanas de existência. Nesse caso, toda a história do projeto cabe na menor janela temporal, que coincidiria com a execução completa e nada revelaria sobre a hipótese.

Escolheu-se então o defeito de número 3 do projeto luigi, no BugsInPy. O commit com defeito é de janeiro de 2019, com mais de sete anos de histórico desde o primeiro commit. A função `TupleParameter.parse` tenta interpretar o texto como JSON e, em caso de `ValueError`, recorre a uma leitura alternativa. Para a entrada `"[1, 2, 3]"`, porém, a conversão de cada item em tupla lança `TypeError`, que o tratamento não captura. O teste revelador não é parametrizado. O *ground truth* são as linhas 1117 (a cláusula `except ValueError:`) e 1118 (o retorno da leitura alternativa) do arquivo `luigi/parameter.py`.

## 3. Reprodução e ambiente

As versões do programa foram montadas como no thefuck-1:
- a **versão defeituosa** combina o código do commit com defeito com o arquivo de teste da correção, no qual a classe de teste reveladora foi introduzida;
- a **versão corrigida** é o commit da correção, descendente direto do commit com defeito;
- as duas diferem apenas no arquivo corrigido.

A execução usou contêineres com o Python 3.8, a versão registrada pelo benchmark (3.8.3; foi utilizada a 3.8.20). Três ajustes na lista de dependências do benchmark foram necessários, todos sem relação com o código analisado:
- a conversão da codificação do arquivo, gravado em UTF-16;
- a remoção da instrução que instala uma segunda cópia do projeto, já identificada no thefuck-1;
- a remoção de um pacote exclusivo do sistema Windows e de uma biblioteca que não compila na versão do interpretador.

As versões que interessam ao estudo permaneceram as do benchmark, entre elas o pytest 5.4.3, o pytest-cov 2.9.0 e o coverage.py 5.1. Para reduzir o tempo de execução, os arquivos foram copiados para um volume interno do Docker, evitando o compartilhamento com o sistema hospedeiro.

O teste revelador falhou na versão defeituosa, com a exceção prevista, e passou na versão corrigida.

## 4. Tratamento de testes quebrados por ambiente e de testes instáveis

A execução da suíte completa evidenciou três situações alheias ao defeito, idênticas nas duas versões:
1. dez arquivos de teste não puderam ser carregados por dependerem de bibliotecas de integração ausentes da lista do benchmark;
2. quarenta testes falharam por exigirem serviços externos, como bancos de dados, servidores e plataformas de monitoramento;
3. uma classe de testes manteve ativo um servidor que impedia o encerramento do processo de teste.

A comparação teste a teste mostrou que a única diferença entre as versões é o teste revelador. A configuração de testes do próprio projeto foi adotada, e os itens quebrados foram excluídos das duas versões. Com isso, na versão defeituosa falha apenas o teste revelador, e na versão corrigida nenhum teste falha.

**Tabela 1 — Testes excluídos por defeito.**

| Defeito | Testes excluídos | Arquivos não carregáveis | Fração da suíte |
|---|---|---|---|
| thefuck-1 | 1 | 0 | 0,06% |
| luigi-3 | 46 | 10 | cerca de 3% |

O luigi-3 expôs dois limites da regra de exclusão proposta na validação anterior. **[pendente]** Propõem-se três alterações:

- **Condição sobre o código defeituoso.** A exigência de que o teste excluído não execute o arquivo defeituoso é inaplicável a arquivos centrais do projeto. O arquivo `parameter.py` é executado por quase todos os testes do luigi. Propõe-se exigir que o teste excluído não execute as **linhas** defeituosas, o que é verificável com a cobertura por caso. No luigi-3, apenas sete testes executam as linhas de 1114 a 1118, e nenhum deles foi excluído.
- **Limite de exclusão.** Em vez de um limite fixo, propõe-se registrar a fração excluída em cada defeito e definir, com o orientador, o valor a partir do qual o defeito deve ser descartado.
- **Testes instáveis.** Com a coleta de cobertura, que torna a suíte cerca de 60% mais lenta, um teste dependente de tempo falhou em duas de três execuções da versão defeituosa e em nenhuma da versão corrigida. A regra baseada na versão corrigida não o identifica. Propõe-se que qualquer falha na versão defeituosa além do teste indicado pelo benchmark seja investigada por repetição, e que testes de resultado intermitente sejam excluídos das duas versões.

## 5. Avaliação da ferramenta CharmFL

No thefuck-1, o CharmFL 1.9.3 atribuiu suspeição nula a todas as linhas, porque descartou o único teste que falhava, que era parametrizado. No luigi-3, cujo teste revelador não é parametrizado, a ferramenta contabilizou o teste que falha. Para isso, foram necessários dois ajustes de ambiente:
- uma versão compatível de uma de suas dependências;
- a restrição da medição de cobertura ao pacote de produção, sem a qual a ferramenta falhava ao processar arquivos temporários criados e removidos pelos testes.

A linha 1117 obteve o maior escore de Ochiai entre as 4.760 linhas analisadas, ocupando isoladamente a primeira posição; apenas 17 linhas tiveram escore positivo. A linha 1118 obteve escore nulo. O teste que falha não a alcança, pois a exceção interrompe a execução antes, o que confirma a previsão feita a partir do patch.

Dois limites da ferramenta se manifestaram neste defeito:

- **Descarte de testes herdados.** A ferramenta descartou 23 testes definidos em classes-base e executados por subclasses. A anotação de cobertura que ela exige identifica o teste pela classe em que o método foi escrito, enquanto o relatório de resultados o identifica pela subclasse executada, e a associação textual entre os nomes falha. Neste defeito, os testes descartados não executam as linhas defeituosas, mas o espectro das demais linhas fica distorcido.
- **Arredondamento dos escores.** Com os valores exatos, o coeficiente de Tarantula da linha 1117 (0,99652) supera o da linha 1116 (0,99583). Arredondados a duas casas decimais, ambos valem 1,0, o que cria um empate artificial e põe o defeito entre a primeira e a terceira posição, em vez da primeira.

Os dois defeitos, em conjunto, delimitam o comportamento da ferramenta. Ela não localiza o defeito quando o teste revelador é parametrizado. Quando não é, localiza o defeito, mas descarta testes herdados e perde resolução pelo arredondamento.

## 6. Coleta do espectro por caso de teste

A coleta proposta como alternativa foi executada com as versões do benchmark. Cada linha foi associada ao identificador completo de cada caso de teste que a executou. Uma interferência foi identificada: o arquivo de configuração exigido pelo CharmFL impõe a anotação por função de teste e se sobrepõe à anotação por caso. Por isso, as duas coletas não podem compartilhar a mesma configuração.

As contagens obtidas para as linhas de 1114 a 1118 coincidem com as inferidas a partir dos escores do CharmFL (Tabela 2). A coleta identifica também o teste que reduz a suspeição da linha 1116: ele executa o bloco `try` com sucesso e retorna antes da cláusula de exceção.

**Tabela 2 — Espectro das linhas em torno do defeito (luigi-3).**

| Linha | Testes que a executam | Executada pelo teste que falha? |
|---|---|---|
| 1114 (`try`) | 7 | sim |
| 1116 (conversão JSON) | 7 | sim |
| 1117 (`except ValueError`) | 6 | sim |
| 1118 (retorno alternativo) | 5 | não |

O projeto tem 13.081 comandos nos arquivos medidos, dos quais 4.352 foram executados por ao menos um caso de teste. Esse é o conjunto proposto como denominador do EXAM na validação anterior.

## 7. Evidências sobre a localização por blocos

A orientação sugeriu considerar que, se um bloco sequencial de código contém o defeito, o bloco inteiro pode ser tratado como localizado. Os dois defeitos analisados fornecem evidência nos dois sentidos:
- linhas consecutivas executadas pelos mesmos testes, como as linhas 1114 e 1116 do luigi-3, têm espectros idênticos e são indistinguíveis por SFL. Tratá-las como unidade elimina empates que nenhuma fórmula resolve;
- exceções lançadas durante a execução interrompem blocos aparentemente sequenciais. No luigi-3, as linhas 1117 e 1118 são vizinhas, mas têm espectros distintos, porque o teste que falha não alcança a segunda. O mesmo ocorreu no thefuck-1.

**[pendente]** Propõe-se definir blocos pelo espectro, isto é, como linhas consecutivas da mesma função executadas exatamente pelos mesmos casos de teste, e comparar as métricas obtidas nas granularidades de linha e de bloco.

## 8. Decisões e justificativas

**Tabela 3 — Decisões desta etapa.**

| Decisão | Justificativa | Situação |
|---|---|---|
| Escolher o luigi-3 após descartar o httpie | Atende aos critérios de idade do projeto, de *ground truth* executável e de compatibilidade de versões | adotada |
| Executar em volume interno do Docker | O compartilhamento de arquivos com o hospedeiro torna a execução muito mais lenta (no thefuck-1, sete minutos contra quinze segundos); no volume, cada execução da suíte do luigi-3 levou de dois a quatro minutos | adotada |
| Usar a configuração de testes do projeto e excluir itens quebrados por ambiente | A comparação teste a teste mostra que esses itens falham independentemente do defeito | adotada |
| Exigir que testes excluídos não executem as linhas defeituosas | A condição por arquivo é inaplicável a arquivos centrais | proposta |
| Registrar a fração excluída por defeito | A fração varia entre projetos (0,06% e 3%) | proposta; limite em aberto |
| Excluir testes instáveis identificados por repetição | A regra baseada na versão corrigida não os identifica | proposta |
| Separar as configurações do CharmFL e da coleta por caso | A configuração da ferramenta anula a anotação por caso | adotada |
| Definir blocos pelo espectro | Exceções interrompem blocos sequenciais | proposta |

## 9. Limitações

- O ensaio de classificação do teste instável usou três execuções da versão defeituosa e duas da corrigida com cobertura. Mais repetições aumentariam a confiança na classificação.
- A posição do defeito na coleta por caso depende da implementação das contagens e do ranking, ainda não concluída. Os valores citados para o CharmFL vêm da própria ferramenta.
- O luigi-3 possui um único teste que falha. Nessa situação, as três fórmulas produzem a mesma ordenação das linhas: todas decrescem com o número de testes aprovados que executam a linha. Isso foi observado também no Csv-1, e defeitos com mais de um teste que falha seriam necessários para comparar as fórmulas.

## 10. Próximos passos

1. Determinar as janelas temporais do luigi-3 a partir do commit com defeito, por linha, com base na data da última modificação de cada linha (ignorando alterações apenas de espaçamento), e verificar se as linhas defeituosas estão contidas em cada janela.
2. Implementar as contagens, as fórmulas, o ranking e as métricas sobre a coleta por caso.
3. Comparar as granularidades de linha e de bloco.
