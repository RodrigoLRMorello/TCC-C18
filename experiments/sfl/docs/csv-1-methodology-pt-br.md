# Validação do procedimento de localização de falhas baseada em espectro com um defeito do Defects4J

> Texto em registro de monografia, redigido a partir da sessão de 2026-10-04. Os números citados vêm das execuções descritas no guia técnico (`csv-1-runbook-pt-br.md`). É o par Java do texto `thefuck-1-methodology-pt-br.md`. Trechos marcados como **[pendente]** dependem de decisão do grupo e do orientador.

## 1. Objetivo da etapa

Após a validação em Python, o mesmo procedimento foi aplicado a um defeito real da linguagem Java. Os objetivos foram os mesmos da etapa anterior:
1. reproduzir o defeito de forma controlada;
2. estabelecer o conjunto de linhas defeituosas (*ground truth*);
3. verificar se uma ferramenta de SFL disponível para Java, o Jaguar, produz rankings adequados ao estudo, antes de considerar qualquer implementação própria.

## 2. Seleção do defeito

Foi escolhido o defeito 1 do projeto commons-csv (Csv-1) no benchmark Defects4J, versão 3.0.1. O projeto é pequeno, a suíte de testes executa em poucos segundos e a correção altera uma única linha de um único arquivo de produção, o que torna inequívoco o *ground truth*.

O defeito está no método de leitura de caracteres da classe `ExtendedBufferedReader`, responsável pela contagem de linhas. A versão defeituosa só incrementa o contador ao encontrar o caractere de nova linha `\n`. Em entradas que usam apenas o retorno de carro `\r` como separador de linhas, o contador permanece em zero. O teste revelador constrói um leitor com separador `\r` e verifica o número da linha após a leitura do primeiro registro.

## 3. Ambiente de execução

O Defects4J consiste em um conjunto de scripts que exige Linux, Java 11, os sistemas de controle de versão git e Subversion, o interpretador Perl e o fuso horário `America/Los_Angeles`. O ambiente foi construído como imagem Docker a partir do Dockerfile distribuído com o próprio benchmark, com uma única alteração: o arquivo original obtém o código do ramo principal do repositório, que já continha alterações posteriores à versão 3.0.1. A instrução foi modificada para obter exatamente essa versão. Sem a alteração, a versão do benchmark dependeria da data de construção da imagem.

A receita fixa a versão do benchmark, mas não a dos pacotes do sistema e dos módulos Perl, instalados na versão disponível no dia da construção. O ambiente efetivamente utilizado é identificado pela imagem construída, que deve ser registrada juntamente com a receita e a data de construção.

A mesma estratégia de contêineres adotada para Python foi mantida, com uma diferença. As versões do programa foram armazenadas em um volume gerenciado pelo Docker, e não em diretório compartilhado com o sistema hospedeiro. Na etapa anterior, o compartilhamento de arquivos com o hospedeiro havia multiplicado o tempo de execução da suíte.

## 4. Reprodução do defeito

As versões defeituosa e corrigida foram obtidas pelo comando de checkout do próprio benchmark. A inspeção do código desse comando mostrou como a versão defeituosa é produzida. O benchmark parte do commit da correção, remove os testes conhecidos como quebrados ou instáveis e aplica um patch que reverte apenas a correção. As duas versões diferem, portanto, somente nas linhas corrigidas, sem as demais alterações eventualmente presentes no commit original. O Defects4J chama isso de defeito isolado. A comparação integral das duas versões confirmou que a única diferença de código é a linha 58 do arquivo `ExtendedBufferedReader.java`.

O critério de reprodução foi o mesmo da etapa em Python: o teste indicado pelo benchmark deve falhar na versão defeituosa e a suíte completa deve passar na versão corrigida. Os resultados estão na Tabela 1.

**Tabela 1 — Execução da suíte completa do Csv-1 pelo Defects4J.**

| Versão | Casos de teste | Falharam | Tempo |
|---|---|---|---|
| Defeituosa | 54 | 1 | 1,7 s |
| Corrigida | 54 | 0 | 2,5 s |

Diferentemente do thefuck-1, nenhum teste falhou por causa do ambiente. Isso decorre da exclusão prévia, pelo próprio benchmark, dos testes quebrados e instáveis. A regra de exclusão proposta para o BugsInPy não precisou ser aplicada.

## 5. Determinação do *ground truth*

Com o mesmo critério da etapa anterior (linhas de produção removidas ou alteradas pelo patch, do lado da versão defeituosa), o *ground truth* do Csv-1 é a linha 58 do arquivo `ExtendedBufferedReader.java`. Por ser uma linha alterada, e não uma linha apenas acrescentada pela correção, ela existe na versão defeituosa e pode aparecer no ranking.

Para as janelas temporais, a data de referência é a do commit defeituoso original registrado nos metadados do benchmark, e não a da versão isolada. A versão isolada não corresponde a nenhum commit do histórico do projeto. **[pendente]** A data desse commit e as janelas correspondentes ainda serão extraídas.

## 6. Avaliação da ferramenta Jaguar

### 6.1 Versão utilizada

Duas versões da ferramenta foram consideradas. O Jaguar original, distribuído como interface de linha de comando em 2018, não recebe atualizações desde 2021. O Jaguar2 é a versão em desenvolvimento ativo. **[pendente]** A adoção do Jaguar2 será confirmada com o orientador.

A análise do código-fonte mostrou que a última versão publicada do Jaguar2 (0.0.2, de 2023) só se integra à execução de testes de projetos Maven. As integrações com execução por linha de comando e com o Ant, sistema de construção usado pelo Defects4J, foram incorporadas ao código em 2025, mas não foram publicadas como versão. Por isso, a ferramenta foi compilada a partir de um commit fixo do repositório (versão de desenvolvimento 0.0.3), com o mesmo Java 11 do benchmark. A compilação incluiu a execução dos testes e exemplos da própria ferramenta. A saída do exemplo de linha de comando foi conferida por cálculo manual.

Foi utilizada a execução por linha de comando, que processa todas as classes de teste em uma única sessão. Pela leitura do código, a integração com o Ant parece produzir o arquivo de resultados a cada classe de teste, sobrescrevendo o anterior. Essa hipótese não foi testada.

### 6.2 Funcionamento

O Jaguar2 utiliza o agente da biblioteca JaCoCo para registrar as linhas executadas. Antes de cada caso de teste, a ferramenta descarta a cobertura acumulada. Ao final de cada caso, armazena a cobertura daquele caso junto com o resultado (sucesso ou falha). Ao final da execução, calcula para cada linha as quatro contagens do espectro: casos que falham e a executam (cef), casos que falham e não a executam (cnf), casos que passam e a executam (cep) e casos que passam e não a executam (cnp). A cobertura é, portanto, atribuída exatamente a cada caso de teste.

A ferramenta calcula apenas o coeficiente de Ochiai, mas exporta as quatro contagens de cada linha. Os coeficientes de Tarantula e Jaccard podem ser calculados diretamente a partir delas, sem nova coleta de cobertura. Só são exportadas as linhas com escore positivo, isto é, executadas por ao menos um caso que falha.

Duas precauções de configuração foram necessárias:
- **Versão do JUnit.** O classpath de testes do benchmark contém várias versões do JUnit, e a primeira da lista, a 4.10, é a efetivamente utilizada. As bibliotecas do Jaguar2 foram acrescentadas depois do classpath do benchmark, sem a versão do JUnit que acompanha a ferramenta. Assim, os testes foram executados nas mesmas condições da Tabela 1.
- **Modo de saída do agente.** No modo em que o agente não grava arquivo, a versão 0.8.11 do JaCoCo ignora a solicitação de descarte da cobertura entre testes, e a cobertura se acumularia de um caso para o seguinte sem qualquer aviso. Foi mantido o modo padrão, com gravação em arquivo.

### 6.3 Resultado

A execução com o Jaguar2 reproduziu o resultado do benchmark: 54 casos executados, um caso com falha (o mesmo teste revelador) e um caso ignorado por anotação dos desenvolvedores, que não integra o espectro. O tempo total foi de 1,6 s, comparável ao da execução sem a ferramenta.

Cento e vinte e cinco linhas receberam escore positivo. A linha defeituosa recebeu Ochiai de 0,174, valor conferido por cálculo manual. Cento e duas linhas receberam escore maior e outras quatro empataram com ela. A posição do defeito, conforme a regra de desempate, é apresentada na Tabela 2.

**Tabela 2 — Posição do defeito do Csv-1 no ranking do Jaguar2, por regra de desempate.**

| Regra de desempate | Posição do defeito (de 125 linhas suspeitas) |
|---|---|
| Competição (melhor caso) | 103 |
| Média | 105 |
| Pior caso | 107 |

O defeito não está entre os 30 primeiros por nenhuma regra. **[pendente]** O EXAM não pôde ser calculado, porque a ferramenta não exporta o total de linhas executáveis, necessário para o denominador.

### 6.4 Interpretação

A posição desfavorável não decorre de falha da ferramenta, e sim do comportamento da técnica neste defeito. A linha defeituosa pertence ao método invocado para cada caractere lido e é executada por 32 dos 53 casos que passam. A linha mais suspeita é o retorno do método `getLineNumber`, por meio do qual o teste revelador lê o contador e que apenas dois outros casos executam. O espectro aponta o local onde o erro se manifesta, e não o local onde é causado. A linha que deveria incrementar o contador nem aparece no ranking, porque a entrada do teste revelador contém apenas `\r` e nunca a alcança.

Esse caso ilustra a relevância da hipótese do trabalho. A restrição por janelas temporais remove do ranking as linhas fora da janela. Se as linhas que precedem o defeito forem mais antigas que ele, a restrição melhoraria sua posição.

### 6.5 Equivalência das fórmulas com um único teste com falha

Com um único caso com falha, toda linha suspeita tem cef = 1 e cnf = 0. Nessas condições, as três fórmulas dependem apenas de cep e decrescem com ele: Ochiai = 1/√(1 + cep), Tarantula = 1/(1 + cep/P) e Jaccard = 1/(1 + cep), em que P é o número de casos que passam. Os três rankings são idênticos, o que foi confirmado sobre os dados do Csv-1 (posições 103, 105 e 107 nas três fórmulas). **[pendente]** A comparação entre fórmulas só é informativa em defeitos com dois ou mais casos com falha, o que deve ser considerado na seleção dos defeitos.

**Tabela 3 — Comparação entre as ferramentas avaliadas.**

| Critério | CharmFL 1.9.3 (thefuck-1) | Jaguar2, commit fixo (Csv-1) |
|---|---|---|
| Casos de teste considerados | casos parametrizados descartados | todos (54 de 54) |
| Caso que falha considerado | não | sim |
| Atribuição da cobertura | por função de teste | por caso de teste |
| Saída | escores arredondados em duas casas | contagens do espectro e escore de Ochiai com seis casas |
| Fórmulas | Ochiai e Tarantula | Ochiai; demais calculáveis a partir das contagens |
| Necessidade de implementação própria do espectro | sim | não |

## 7. Decisões e justificativas

**Tabela 4 — Decisões tomadas nesta etapa.**

| Decisão | Justificativa | Situação |
|---|---|---|
| Construir o ambiente do Defects4J a partir do Dockerfile do benchmark, fixado na versão 3.0.1 | Mesmo modelo de ambiente da etapa em Python e receita reproduzível pelo grupo; o arquivo original acompanharia o ramo principal | adotada |
| Manter as versões do programa em volume do Docker | Evitar a degradação de desempenho do compartilhamento com o hospedeiro | adotada |
| Usar o checkout do benchmark (defeito isolado) para execução e *ground truth*, e o commit original para as janelas | A versão isolada é a validada pelo benchmark, mas não existe no histórico do projeto | adotada |
| Usar o Jaguar2 em vez do Jaguar original | Desenvolvimento ativo; integração com execução por linha de comando | adotada provisoriamente; a confirmar com o orientador |
| Compilar o Jaguar2 a partir de commit fixo | Nenhuma versão publicada integra-se ao Ant ou à linha de comando | adotada; a registrar como limitação |
| Executar os testes com o classpath do benchmark, acrescido apenas das bibliotecas do Jaguar2 | Preservar a versão do JUnit e as condições de execução do benchmark | adotada |
| Obter o espectro Java pelas contagens exportadas pelo Jaguar2 e calcular Tarantula e Jaccard a partir delas | A ferramenta atribui a cobertura exatamente por caso; não há necessidade de coleta própria | proposta |
| Calcular as posições pelas regras de competição, média e pior caso | Mesma justificativa da etapa em Python | proposta; medida principal em aberto |

## 8. Limitações

- A validação usou um único defeito, com um único caso de teste com falha. Nessas condições as três fórmulas produzem o mesmo ranking, e a comparação entre elas não pôde ser exercitada.
- A versão do Jaguar2 utilizada não foi publicada pelos autores. Os resultados dependem do commit registrado.
- O denominador do EXAM ainda não foi definido para Java, porque a ferramenta só exporta linhas com escore positivo.
- A hipótese de sobrescrita de resultados na integração com o Ant foi obtida por leitura do código e não foi testada.

## 9. Próximos passos

1. Confirmar com o orientador o uso do Jaguar2 e o tratamento da versão não publicada.
2. Definir a fonte do total de linhas executáveis para o EXAM em Java, de forma coerente com a decisão correspondente em Python.
3. Extrair as janelas temporais do Csv-1 a partir do commit defeituoso original e avaliar a posição do defeito em cada janela.
4. Implementar a conversão da saída do Jaguar2 para o formato comum de espectro, compartilhado com o pipeline Python.
5. Aplicar o procedimento a defeitos com mais de um caso de teste com falha.
