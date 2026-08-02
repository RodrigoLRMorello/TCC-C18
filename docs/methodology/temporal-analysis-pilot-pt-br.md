# Metodologia do Piloto de Análise Temporal

## 1. Objetivo e escopo

Este documento define o piloto usado para validar o fluxo de trabalho de análise temporal antes do experimento principal.

O piloto deve responder a uma pergunta prática: os repositórios, ferramentas, escopos temporais, métricas e normalizadores de saída selecionados podem ser integrados em um fluxo reproduzível de ponta a ponta?

O piloto não se destina a:

- confirmar ou rejeitar a hipótese de pesquisa;
- estimar tamanhos de efeito estatisticamente estáveis;
- selecionar uma janela temporal ideal;
- estimar margens de não inferioridade estatisticamente estáveis a partir dos dois
  repositórios do piloto;
- comparar o desempenho das ferramentas entre linguagens;
- medir a variabilidade do tempo de execução;
- produzir resultados representativos do corpus completo de repositórios.

Esses limites são importantes porque o piloto contém duas famílias de repositórios,
uma por linguagem, cada uma representada por um snapshot geral e uma revisão de
defeito de benchmark.

---

## 2. Decisões do piloto

| Tópico | Decisão do piloto | Consequência operacional |
|---|---|---|
| Famílias de repositórios | Dois repositórios | Usar um repositório Java representado no Defects4J e um repositório Python representado no BugsInPy. |
| Unidades experimentais | Quatro unidades de dois repositórios | Para cada repositório, usar um snapshot geral para cobertura e mutação e uma revisão de defeito de benchmark para SFL. |
| Janelas temporais | `full`, 3, 6, 9 e 12 meses | Construir cada escopo a partir do mesmo snapshot congelado e de `committer_date` em UTC. |
| Execução das janelas | Executar todas as cinco condições | Executar separadamente cada ferramenta aplicável para `full`, 3, 6, 9 e 12 meses, usando o escopo correspondente como entrada real da ferramenta ou filtro de instrumentação. |
| Repetições | Uma execução aceita por condição | Não programar repetições estatísticas. São exigidas saídas determinísticas; o tempo de execução permanece descritivo. |
| Ciclo de vida da tentativa | Aceitação explícita por estágios | Preservar cada tentativa e fazê-la avançar pela conclusão da ferramenta, normalização, validação e aceitação atômica. Somente uma tentativa validada por condição pode entrar nos resultados do piloto. |
| Resultado do piloto | Separar a conclusão da execução da prontidão do estudo | O protocolo pode terminar com uma trilha bloqueada documentada, mas o experimento principal original recebe `go` somente quando a execução estiver concluída e todas as seis combinações exigidas de linguagem/trilha estiverem validadas ou validamente alteradas. |
| Verificação cruzada derivada | Derivar visualizações restritas do artefato `full` quando possível | Comparar a visualização derivada com a execução restrita real correspondente. O resultado derivado é evidência de validação e nunca substitui a execução real. |
| Formato tabular final | CSV | Publicar os conjuntos de dados normalizados do piloto como arquivos CSV UTF-8 com cabeçalhos e ordem estável de colunas. |
| Artefatos brutos | Preservar o formato nativo da ferramenta | XML, JSON, YAML, SQLite, logs, patches e outros arquivos nativos permanecem como evidências imutáveis, mas não são o formato final de análise. |
| Ambiente de execução | Orquestração por CLI baseada em arquivos com isolamento OCI obrigatório | Manter manifestos e artefatos como estado do piloto, mas executar cada comando controlado pelo repositório em um contêiner novo, sem acesso root e fixado pelo digest da imagem. |
| Estratégia de mutação | Operadores primeiro | Selecionar famílias de operadores de mutação e um alvo de produção coberto antes da execução e, então, executar todos os mutantes elegíveis gerados por esses operadores dentro desse alvo. Não definir uma quantidade-alvo de mutantes nem uma amostra percentual. |
| Ferramenta de mutação Python | Critério binário com fallback determinístico | Avaliar `MutPy -> Cosmic Ray -> mutmut` usando o mesmo alvo congelado e o contrato obrigatório do adaptador. Aceitar a primeira aprovação completa; não selecionar com base no tempo de execução nem no resultado de qualidade. |
| Mutantes equivalentes | Revisão estratificada exploratória | Manter o escore de mutação bruto como resultado determinístico primário e critério de qualidade. Revisar de forma independente uma amostra determinística de mutantes sobreviventes para validar o futuro procedimento de classificação, sem produzir um escore do piloto ajustado. |
| Evidência de custo | Apenas descritiva | Registrar duração, uso de recursos e proxies de carga de trabalho para cada execução real de janela, mas não inferir estabilidade estatística do tempo de execução a partir de uma execução aceita. |
| Margens provisórias de qualidade | Limiares práticos pré-especificados | Aplicar as margens provisórias declaradas para verificar se as métricas e regras de decisão são operacionais. Revisores humanos podem alterá-las e devem congelar as margens finais após o piloto e antes do experimento principal. |
| Benefício mínimo de carga de trabalho | Redução determinística de 20% | Uma janela restrita é provisoriamente útil somente quando seu proxy primário de carga de trabalho for pelo menos 20% menor que `full`. O tempo de execução é descritivo e não é usado nesse critério. |
| Unidade primária de análise | Arquivo-fonte de produção | Mapear arquivos para classes, módulos, métodos e linhas específicos da ferramenta somente quando exigido por uma ferramenta ou métrica. |
| Mapeamento entre ferramenta e escopo | Mapeamento controlado do adaptador | Manter os arquivos de produção como escopo canônico e traduzi-los de forma determinística para entidades nativas da ferramenta. Permitir mapeamentos um-para-muitos somente quando cada entidade nativa puder ser rastreada até um arquivo-fonte selecionado. |

---

## 3. Famílias de repositórios e unidades experimentais

O piloto usa duas identidades de repositório, mas quatro unidades experimentais:

| Papel da unidade | Família de repositório Java | Família de repositório Python | Trilhas do piloto |
|---|---|---|---|
| Snapshot geral | Snapshot congelado, que não seja de benchmark, do repositório Java selecionado | Snapshot congelado, que não seja de benchmark, do repositório Python selecionado | Cobertura e mutação |
| Defeito de benchmark | Defeito do Defects4J pertencente ao mesmo repositório Java | Defeito do BugsInPy pertencente ao mesmo repositório Python | SFL |

Nenhuma família de repositório é selecionada antes da qualificação. O piloto usa as
filas ordenadas de candidatos abaixo:

| Posição | Família Java | Evidência armazenada de testes | Bugs ativos no Defects4J | Evidência de build |
|---|---|---:|---:|---|
| 1 | `Csv` (`apache/commons-csv`) | 500 testes detectados | 16 | Maven |
| 2 | `Jsoup` (`jhy/jsoup`) | 528 testes detectados | 93 | Maven |
| 3 | `Codec` (`apache/commons-codec`) | 911 testes detectados | 18 | Maven |

| Posição | Família Python | Evidência armazenada de testes | Bugs no BugsInPy | Evidência de build |
|---|---|---:|---:|---|
| 1 | `tornado` (`tornadoweb/tornado`) | 1.027 testes detectados | 16 | `pyproject.toml`, `setup.py` e `tox.ini` |
| 2 | `luigi` (`spotify/luigi`) | 1.564 testes detectados | 33 | `pyproject.toml` e `tox.ini` |
| 3 | `scrapy` (`scrapy/scrapy`) | 2.029 testes detectados | 40 | `pyproject.toml` e `tox.ini` |

As quantidades de testes são heurísticas de triagem provenientes de
[`../../data/processed/repository-test-validation-results.csv`](../../data/processed/repository-test-validation-results.csv),
e não resultados do preflight. As quantidades do benchmark vêm do Defects4J 3.0.1 e do
[catálogo de projetos do BugsInPy](https://github.com/soarsmu/BugsInPy/tree/master/projects).
As quantidades do Defects4J vêm de sua
[tabela oficial de projetos](https://github.com/rjust/defects4j#the-projects).
A atividade dos repositórios e os arquivos de build listados foram verificados novamente em 2026-07-26.
O preflight deve verificar novamente todas as evidências dependentes do tempo e não deve tratar esta tabela
como prova de compatibilidade.

A ordem minimiza o custo do piloto entre os candidatos que passaram pelo limiar armazenado
de triagem de 500 testes, preservando uma família de benchmark ativa e uma
configuração de build convencional. Uma quantidade menor de testes é uma regra de priorização,
e não uma permissão para executar parcialmente a suíte de testes original.

O resultado da triagem de repositórios em
[`../../data/processed/repository-test-validation-results.csv`](../../data/processed/repository-test-validation-results.csv)
fornece evidências para as suítes de testes dos projetos gerais. As evidências de benchmark devem vir
das versões fixadas do Defects4J e do BugsInPy.

Uma família de repositório é elegível somente quando:

- seu snapshot geral passa nos testes originais por meio do adaptador de cobertura;
- seu snapshot geral suporta o alvo e os operadores de mutação declarados;
- seu defeito de benchmark reproduz os testes esperados que falham e que passam;
- o coletor de SFL produz um espectro legível por máquina;
- todos os cinco escopos podem ser aplicados como filtros reais da ferramenta;
- os escopos restritos não são vazios e exercitam materialmente a lógica de
  filtragem temporal;
- as dependências e ferramentas podem ser fixadas no ambiente controlado.

As identidades exatas dos repositórios, SHAs, revisões de benchmark, versões de runtime e
versões das ferramentas são congeladas somente após essa qualificação e antes de qualquer execução
de janela aceita.

### 3.1. Regra de seleção de candidato e defeito

Processar a fila de cada linguagem de maneira independente e sequencial:

1. revalidar idade, atividade, linguagem, evidência de testes, participação no
   benchmark e evidência de arquivos de build do repositório;
2. resolver e registrar o SHA completo do topo da branch padrão no início do
   preflight;
3. qualificar a unidade geral em relação aos requisitos de cobertura e mutação;
4. enumerar os defeitos ativos e não descontinuados do mesmo repositório na
   versão fixada do benchmark;
5. ordenar primeiro os defeitos com um arquivo de produção modificado e, em seguida, por menos
   linhas de produção modificadas, menos testes acionadores e ID numérico do bug;
6. qualificar os defeitos nessa ordem até que um deles passe pelo contrato de SFL;
7. selecionar a família de repositório somente quando sua unidade geral e uma unidade de
   defeito de benchmark forem aprovadas.

Não iniciar a posição 2 enquanto a posição 1 permanecer pendente ou corrigível. A ordenação estática dos defeitos
controla apenas a ordem de avaliação; o primeiro defeito que reproduzir seu
comportamento declarado, produzir o espectro exigido e mapear seu patch será
selecionado. Se todos os defeitos avaliados de uma família que, de outro modo, seria válida forem
incompatíveis com SFL, rejeitar a família inteira.

### 3.2. Regra de substituição no preflight

Evidências de seleção baseadas no conteúdo do repositório não garantem que um snapshot histórico ainda seja compilado no ambiente controlado.

Se qualquer uma das unidades derivadas de um repositório candidato não puder passar pelo preflight:

1. classificar a falha como incompatibilidade de ambiente, dependência, build, teste, benchmark ou ferramenta;
2. preservar os comandos, logs e informações de versão;
3. permitir no máximo uma tentativa documentada de correção de ambiente para o estágio que falhou,
   sem modificar o comportamento do código-fonte nem a suíte de testes original;
4. interromper essa família de repositório se a correção exigir mudanças no código-fonte
   ou uma suíte de testes diferente;
5. continuar com o próximo repositório classificado da mesma linguagem somente depois que
   a família atual tiver uma falha final classificada;
6. aprovar a primeira família de repositório cujas unidades geral e de benchmark satisfaçam
   o contrato de qualificação.

Uma substituição altera a família completa de repositório, e não apenas uma de suas duas
unidades. Qualquer exceção exige uma alteração do protocolo aprovada por uma pessoa, pois
romperia o desenho de dois repositórios. Se todos os três candidatos de uma linguagem
falharem, marcar a seleção como bloqueada e exigir uma alteração aprovada por uma pessoa antes
de adicionar ou reordenar candidatos.

---
## 4. Manifesto congelado do piloto

Antes de minerar ou executar uma ferramenta, registrar:

- ID da unidade;
- ID da família de repositório;
- papel da unidade (`general` ou `benchmark-defect`);
- ID da unidade irmã da mesma família de repositório;
- URL do repositório;
- estrato do repositório;
- linguagem;
- SHA selecionado ou ID do bug de benchmark;
- revisões defeituosa e corrigida do benchmark, quando aplicável;
- `committer_date` âncora em UTC;
- caminhos de código-fonte e testes;
- sistema de build;
- versões de runtime e dependências;
- comando de instalação de dependências;
- comando de build;
- comando de teste;
- versões das ferramentas de cobertura, mutação e SFL;
- operadores de mutação selecionados e nomes dos operadores nativos;
- limites de tempo e recursos;
- runtime OCI e sua versão, digest imutável da imagem, usuário do contêiner, política de montagem,
  modo de rede, hash do pacote de dependências, localidade, fuso horário e política de cache;
- impressão digital da máquina contendo sistema operacional, kernel, modelo da
  CPU, quantidade de processadores lógicos e memória total;
- concorrência de tentativas aceitas, paralelismo da ferramenta e a seed aleatória
  configurada ou o valor explícito `not-applicable`;
- versão e valores das margens provisórias de qualidade;
- resultado esperado do teste de baseline;
- diretório de artefatos brutos;
- diretório dos CSVs finais;
- versão global do contrato CSV;
- status de inclusão e classificação da falha.

A qualificação pode resolver campos em um manifesto preliminar. Antes de qualquer execução
de janela aceita, publicar uma versão bloqueada do manifesto sem campos de execução
não resolvidos. Uma correção necessária cria uma nova versão bloqueada do manifesto
e invalida os resultados produzidos com a versão substituída.

Calcular `manifest_sha256` a partir do manifesto validado completo após remover
somente seu próprio campo `manifest_sha256`. Converter o valor YAML restante,
compatível com JSON, em JSON canônico UTF-8, com chaves dos objetos ordenadas
lexicograficamente, ordem dos arrays preservada, tipos escalares nativos do JSON
e sem whitespace insignificante; então aplicar SHA-256. Rejeitar chaves
duplicadas, tags YAML personalizadas e valores incompatíveis com JSON.
Comentários, indentação e estilo de aspas do YAML não alteram o hash.

Os esquemas minerados e normalizados não devem armazenar nem usar `author_date`.

---

## 5. Qualificação do ambiente

A CLI do host pode validar manifestos, minerar o histórico Git sem executar
código do repositório, construir escopos e mapeamentos, normalizar relatórios preservados, executar
validadores e gerar resumos. Todo comando que instalar dependências ou
executar código controlado pelo repositório deve ser executado em um contêiner OCI. Isso inclui
builds, testes, comandos de benchmark, coleta de cobertura, testes de mutação e
coleta do espectro de SFL durante o preflight e as execuções aceitas.

### 5.1. Contrato de execução OCI

Para cada família de ambiente, congelar a versão do runtime OCI e o digest da imagem.
Todo contêiner que executar código controlado pelo repositório deve:

- iniciar a partir do digest imutável declarado da imagem;
- executar como usuário sem acesso root, sem modo privilegiado, credenciais do host, agentes SSH
  do host ou socket do Docker/Podman/runtime;
- receber uma cópia descartável do snapshot congelado do repositório, em vez de uma
  montagem gravável do repositório do estudo;
- montar como graváveis somente seu espaço de trabalho descartável e o diretório de preparação
  da tentativa atual;
- aplicar os limites congelados de CPU, memória, processos e tempo de relógio;
- usar `UTC` e a localidade congelada;
- executar no máximo uma tentativa aceita por vez em uma máquina e usar
  paralelismo `1` para ferramenta, build e testes;
- usar seed aleatória `0` quando a ferramenta ou o executor de testes invocado
  oferecer uma seed suportada; caso contrário, registrar a seed como
  `not-applicable`;
- registrar o comando completo, lista permitida de ambiente, montagens, limites, runtime,
  digest da imagem, ID do contêiner, impressão digital da máquina, paralelismo,
  seed e status de saída;
- encerrar após uma tentativa e nunca ser reutilizado em outra condição
  aceita.

O acesso à rede é permitido somente em um estágio registrado de preparação de dependências no
preflight. Esse estágio produz um pacote de dependências endereçado por conteúdo e registra todos os
comandos e versões de dependências resolvidas. As execuções aceitas de janelas verificam uma
cópia desse pacote, usam um cache descartável e isolado inicializado a partir dele e são executadas
com a rede desabilitada. Caches graváveis nunca devem ser compartilhados entre tentativas
aceitas. Um comando que exija acesso não declarado à rede ou uma montagem fora
da política congelada reprova a qualificação do ambiente.

A CLI, os manifestos imutáveis, os metadados das tentativas e os hashes dos artefatos são o
estado de orquestração do piloto. Um serviço de banco de dados, um agendador central e
workers distribuídos não são necessários. Essa simplificação não permite a
execução direta no host de comandos controlados pelo repositório.

A única duração descritiva começa imediatamente antes de o adaptador invocar o
comando declarado do repositório dentro do contêiner preparado e termina quando
seu processo nativo encerra. Ela inclui qualquer build ou teste iniciado por
esse comando e exclui preparação de dependências, criação do contêiner, coleta
de artefatos, normalização, validação e geração de resumo. O timeout de relógio
cobre esse mesmo intervalo. Um comando que o exceda é `failed-tool`; a
incapacidade do controlador de aplicar ou registrar o timeout é
`failed-infrastructure`.

### 5.2. Repositórios gerais

Cada unidade geral deve passar por um preflight:

1. fazer checkout do SHA congelado;
2. instalar as dependências fixadas;
3. compilar ou preparar o projeto;
4. executar uma vez a suíte de testes original completa por meio do adaptador de cobertura;
5. confirmar o resultado esperado do baseline e preservar o relatório de cobertura
   legível por máquina como evidência de qualificação;
6. confirmar que a ferramenta de mutação pode enumerar o alvo congelado e os operadores selecionados sem executar um segundo baseline completo;
7. para Python, confirmar que a ferramenta de mutação selecionada satisfaz o contrato
   completo do adaptador.

Os artefatos do preflight qualificam o ambiente, mas não são resultados experimentais
aceitos das janelas. Após a publicação do manifesto bloqueado, cobertura e mutação
são executadas separadamente para cada janela.

### 5.3. Defeitos de benchmark

Cada unidade de defeito de benchmark deve passar por um preflight:

1. fazer checkout da revisão defeituosa declarada por meio do framework de benchmark;
2. compilar ou preparar a revisão;
3. executar uma vez os testes acionadores declarados e os testes que devem passar por meio do coletor de espectro;
4. confirmar o comportamento esperado do acionamento e preservar o espectro como
   evidência de qualificação;
5. identificar a revisão corrigida ou o patch;
6. mapear o patch de produção para a granularidade pretendida da entidade de SFL.

O espectro qualificado comprova compatibilidade, mas não é um resultado aceito da janela.
A SFL coleta novamente um espectro para cada execução real de janela depois que o
manifesto é bloqueado. Uma falha ambiental não é um resultado experimental.

---

## 6. Mineração histórica

O PyDriller deve minerar o histórico first-parent alcançável a partir de cada
âncora congelada.

Para cada commit e arquivo modificado relevante, coletar:

- IDs da unidade e do repositório;
- SHA do commit, SHA do primeiro pai, lista ordenada completa dos SHAs dos pais
  e quantidade de pais;
- `committer_date` normalizado para UTC;
- evidência de alcançabilidade pela branch;
- indicador de merge;
- tipo de alteração;
- caminhos anterior e atual;
- classificação como produção, teste ou configuração;
- quantidades de linhas adicionadas e removidas;
- intervalos de linhas modificadas, quando disponíveis;
- métodos modificados, quando disponíveis.

A política de percurso do Git é congelada da seguinte forma:

1. começar no commit âncora e seguir repetidamente apenas o primeiro pai até o
   commit raiz;
2. comparar um commit comum com seu primeiro e único pai;
3. comparar um merge commit apenas com seu primeiro pai, de forma que seu
   conjunto de modificações represente a alteração líquida introduzida na linha
   principal;
4. comparar um commit raiz com a árvore Git vazia;
5. percorrer toda a cadeia first-parent necessária para a unidade antes de
   aplicar filtros de data; nunca interromper o percurso somente porque uma
   `committer_date` está antes do cutoff de uma janela;
6. preservar todos os SHAs dos pais para auditoria, embora apenas o primeiro pai
   defina o percurso e os diffs de merge;
7. exigir a cadeia first-parent completa até a raiz; um histórico shallow ou um
   objeto pai ausente constitui evidência de qualificação inválida.

A detecção de renomeações compatível com Git usa um limiar de similaridade
congelado em 50%. Renomeações detectadas preservam a linhagem desde o caminho
atual no snapshot âncora até seus caminhos anteriores. Um arquivo copiado inicia
uma nova linhagem no commit da cópia e não herda o histórico temporal anterior
do arquivo de origem. Um arquivo excluído pode permanecer nas evidências
históricas, mas não pode entrar em um escopo temporal quando estiver ausente do
snapshot âncora.

Essa política representa intencionalmente a evolução líquida da linha principal
congelada, e não toda a atividade de desenvolvimento em branches incorporadas.
O Git não registra o momento em que um ponteiro de branch avança por
fast-forward; nesse caso, a cadeia first-parent contém os commits individuais
com seus próprios valores de `committer_date`, em vez de uma data de integração
separada. Essa é uma limitação explícita do piloto.

Recursos mais amplos de mineração e análises de sensibilidade com todos os
ancestrais são adiados até que o fluxo básico seja válido.

---

## 7. Escopos temporais

Para o commit âncora `A` e uma janela de `w` meses do calendário, calcular o
cutoff em UTC subtraindo `w` meses do calendário da `committer_date` da âncora.
Se o dia original não existir no mês de destino, ajustá-lo para o último dia
válido desse mês, preservando o horário UTC. Por exemplo,
`2026-08-31 - 6 meses = 2026-02-28`, enquanto a mesma subtração no ano bissexto
de 2024 resulta em `2024-02-29`.

Um arquivo de produção é elegível quando:

1. existe no snapshot `A`; e
2. pelo menos uma modificação na linhagem first-parent congelada tem uma
   `committer_date` em UTC no intervalo inclusivo
   `cutoff_utc <= committer_date_utc <= anchor_committer_date_utc`.

Não assumir que `committer_date` seja monotônica ao longo da cadeia
first-parent. Avaliar de forma independente o timestamp de cada modificação
minerada.

Quando vários commits tornam um arquivo-fonte elegível, selecionar seu
`evidence_commit` deterministicamente por:

1. maior `committer_date_utc`;
2. depois, menor distância first-parent até a âncora;
3. depois, menor SHA completo do commit em ordem lexicográfica.

Essa seleção identifica a linha de evidência armazenada no escopo; ela não
descarta as demais modificações mineradas.

O escopo `full` não possui cutoff e contém todos os arquivos de produção
elegíveis no snapshot âncora. Seu `evidence_commit` usa a mesma ordenação sobre
toda a linhagem first-parent minerada.

Gerar:

- `full`;
- `3-month`;
- `6-month`;
- `9-month`;
- `12-month`.

Validar:

```text
scope-3-month ⊆ scope-6-month ⊆ scope-9-month ⊆ scope-12-month ⊆ scope-full
```

Cada escopo deve registrar:

- caminho do código-fonte;
- commit e data da evidência;
- linhas de código-fonte na âncora;

Os escopos são manifestos. Eles não devem ser implementados excluindo arquivos-fonte de produção.

### 7.1. Mapeamento controlado do adaptador

`temporal-scopes.csv` é o escopo canônico de arquivos, independente da ferramenta. Antes
de cada execução de ferramenta, fazer a interseção desse escopo com o domínio congelado da trilha:

- todos os arquivos executáveis de produção elegíveis para cobertura;
- o alvo limitado de mutação para testes de mutação;
- todos os arquivos de produção instrumentáveis e classificáveis para SFL.

O adaptador então traduz cada arquivo-fonte aplicável para as entidades nativas
exigidas pela ferramenta fixada. Um mapeamento pode ser um-para-muitos, como de um arquivo-fonte
Java para suas classes compiladas de nível superior, internas, anônimas ou sintéticas,
ou de um caminho de arquivo Python para o nome de um módulo importável.

Um mapeamento é válido somente quando:

1. cada arquivo-fonte selecionado e aplicável é mapeado para pelo menos uma entidade nativa;
2. cada entidade nativa mapeada é rastreável até exatamente um arquivo-fonte selecionado no
   snapshot âncora;
3. entidades derivadas são incluídas somente quando metadados do compilador, interpretador ou
   ferramenta comprovam que elas se originam do arquivo-fonte selecionado;
4. nenhum arquivo-fonte de produção não relacionado entra por uma expansão de pacote, diretório ou
   namespace;
5. o filtro nativo materializado ou a configuração de alvo é criado e
   recebe hash antes da execução;
6. as entidades observadas no relatório nativo são reconciliadas com o mapeamento
   esperado após a execução.

Se uma ferramenta puder selecionar somente um pacote ou diretório mais amplo que introduza um
arquivo de produção não selecionado, o adaptador é incompatível com essa condição.
Não excluir arquivos-fonte, reescrever imports, alterar o comportamento do build nem usar
filtragem do relatório após a execução para fazer o mapeamento parecer válido. Uma
visualização filtrada derivada de full permanece apenas como evidência de verificação cruzada.

---

## 8. Matriz de execução e política de aceitação única

O piloto contém 30 condições específicas de janela:

```text
2 unidades gerais × 2 trilhas × 5 janelas = 20 condições de cobertura/mutação
2 unidades de defeito de benchmark × 1 trilha × 5 janelas = 10 condições de SFL
```

O resultado aceito para uma unidade, trilha, versão da ferramenta, snapshot, janela e
configuração da ferramenta vem de uma execução.

Um `condition_id` identifica uma unidade, trilha e janela planejadas e a configuração
congelada completa. Um `attempt_id` identifica uma execução concreta dessa
condição. Uma condição pode reter tentativas com falha, de repetição técnica ou de diagnóstico, mas
somente uma tentativa pode se tornar seu resultado oficial aceito. As linhas dos resultados finais devem
referenciar ambos os identificadores; o termo ambíguo `run_id` não é usado.

Uma tentativa avança somente por estados explícitos validados:

```text
started -> tool-completed -> normalized -> validated -> accepted
```

Na criação, o `attempt.json` imutável congela um array `artifacts` contendo todo
artefato de execução que possa ser usado como evidência ou entrada da
normalização. Cada entrada registra `role`, `path` relativo à raiz de artefatos,
`producer_stage`, `media_type` e `required`. Os papéis aplicáveis incluem
evidência do contêiner, stdout, stderr, relatórios ou sessões nativas da
ferramenta, resultados dos testes, relatórios de cobertura, relatórios de
mutação, espectros, patches de benchmark e configuração executada da ferramenta.
Um adaptador pode omitir um papel não aplicável, mas não pode usar posteriormente
um artefato não declarado.

Em `tool-completed`, criar `checksums.sha256` imutável para cada artefato
declarado que estiver presente. Cada entrada obrigatória deve existir e possuir
exatamente um checksum; uma entrada opcional ausente não possui checksum. O
manifesto de checksums usa os mesmos caminhos relativos à raiz de artefatos
declarados em `attempt.json`. Um artefato obrigatório ausente, entrada extra de
checksum, caminho duplicado, divergência de caminho ou de hash bloqueia a
transição.

Cada revisão de normalização registra os papéis, caminhos e hashes exatos dos
artefatos declarados que consumiu e `source_artifact_set_sha256`, calculado a
partir do array JSON canônico dessas entradas ordenado por caminho, com chaves
dos objetos ordenadas e sem whitespace insignificante. A normalização não pode
consumir arquivo não declarado ou sem
checksum. As saídas das revisões de processamento mantêm seus próprios hashes;
elas não são adicionadas retroativamente ao `attempt.json` imutável nem ao seu
manifesto de checksums dos artefatos de execução.

`run` pode alcançar `tool-completed`, mas não pode aceitar um resultado. A normalização
deve nomear a tentativa exata; a validação deve verificar seu inventário
declarado de artefatos, manifesto de checksums, conjunto de artefatos-fonte da
normalização, saídas de normalização, evidências do contêiner, mapeamentos e
hashes; e a aceitação exige o estado `validated`. Somente uma tentativa aceita
pode entrar nas comparações e nos resumos do piloto.

As mudanças de estado usam registros imutáveis de transição e atualizações atômicas do estado atual.
Um bloqueio exclusivo por `condition_id` impede a criação ou
aceitação simultânea de tentativas. Repetir um comando concluído com entradas e hashes idênticos é uma
operação idempotente sem efeito; uma invocação conflitante falha sem sobrescrever evidências.
A primeira tentativa primária validada ou de repetição técnica pode ser aceita pelo
fluxo normal da CLI. Substituir um resultado já aceito ou resolver uma
discordância com uma tentativa de diagnóstico exige uma decisão humana por escrito.

Os agentes seguem esta matriz consolidada de parada. Ela define quando o
trabalho pausa; não exige metadados separados de aprovação nem histórico de
decisões passadas.

| Evento | Ação automática | Parar para decisão humana? |
|---|---|---|
| Um estágio de candidato falha após sua única correção de ambiente permitida | Preservar a evidência e continuar com o próximo candidato ou defeito declarado | Não |
| A fila de candidatos se esgota ou uma trilha obrigatória se torna `blocked` ou `invalid` | Interromper o trabalho aceito no escopo afetado e emitir `no-go` | Sim, somente para alterar ou encerrar o protocolo |
| Um bloqueio obsoleto no mesmo host possui proprietário comprovadamente encerrado | Recuperar o bloqueio segundo a regra declarada | Não |
| O proprietário do bloqueio está em outro host ou não pode ser verificado | Preservar o bloqueio e retornar o código de bloqueio | Sim |
| Uma tentativa primária ou repetição técnica é validada e não existe ponteiro aceito | Aceitar pelo fluxo atômico normal | Não |
| Um resultado aceito seria substituído ou uma tentativa diagnóstica diverge | Preservar todas as tentativas e bloquear a condição | Sim |
| A ordem de candidatos ou ferramentas, o escopo, a suíte de testes, uma margem ou uma regra obrigatória mudaria | Não alterar o manifesto ativo | Sim, por meio de novo manifesto ou alteração |
| O status final da execução e das seis trilhas está disponível | Produzir a proposta determinística de prontidão | Sim, para a decisão final de `go` ou `no-go` |

Nenhuma dimensão de `repetition` é usada na matriz de execução do piloto.

Uma repetição técnica é permitida no máximo uma vez por condição e somente
depois que uma tentativa falhar antes de produzir um resultado válido devido a
infraestrutura, ambiente, interrupção da ferramenta ou timeout do comando. Ela
usa o mesmo manifesto bloqueado, configuração, comando, limites, seed e
paralelismo, recebe um novo ID de tentativa e preserva a tentativa com falha. Uma
segunda falha técnica bloqueia a condição.

Se um resultado válido parecer anômalo, uma pessoa pode autorizar uma nova execução de diagnóstico.
A tentativa de diagnóstico:

- recebe um novo ID de tentativa e preserva o resultado original;
- registra a anomalia e o motivo da nova execução;
- não pode substituir automaticamente um resultado aceito;
- deve produzir as mesmas contagens determinísticas e os mesmos valores normalizados;
- bloqueia a condição quando duas tentativas aparentemente válidas discordam, até que a
  causa seja compreendida e uma decisão de aceitação por escrito seja tomada.

Não se espera que o tempo de relógio e as medições de recursos sejam idênticos byte a byte.
Somente as saídas das ferramentas, associações, contagens, mapeamentos e valores normalizados estão
sujeitos ao requisito de igualdade determinística.

Como o ambiente pode afetar o tempo de execução e a classificação de timeout, o piloto:

- relata tempo de execução e uso de recursos como evidências descritivas de viabilidade;
- não calcula dispersão, coeficiente de variação nem comparações estatísticas do tempo de execução;
- não afirma que uma diferença de tempo observada representa uma aceleração decorrente da janela temporal;
- usa contagens de arquivos, entidades, instruções, entidades classificadas e mutantes como proxies determinísticos de carga de trabalho.

---

## 9. Protocolo de cobertura

Para cada unidade geral e cada uma das cinco janelas:

1. começar a partir do mesmo snapshot congelado e ambiente bloqueado;
2. materializar e calcular o hash de um inventário de cobertura contendo cada
   arquivo-fonte elegível e suas contagens de instruções e branches elegíveis
   específicas da ferramenta;
3. aplicar o escopo temporal por meio do adaptador do JaCoCo ou coverage.py;
4. executar a suíte de testes congelada completa;
5. preservar o relatório legível por máquina específico da janela e as
   evidências da tentativa;
6. normalizar os caminhos do relatório em relação ao snapshot congelado;
7. realizar um outer join do relatório normalizado com o inventário de cobertura
   congelado;
8. produzir o resultado de cobertura específico da janela.

O inventário de cobertura é autoritativo para a presença das linhas. Ele é
construído a partir do escopo temporal canônico, do domínio de cobertura
congelado e do mapeamento validado do código-fonte para entidades nativas antes
da execução aceita. Ele contém uma linha para cada arquivo-fonte elegível,
incluindo arquivos sem instruções executáveis.

O outer join usa estas regras:

- uma linha do inventário associada a uma entidade do relatório nativo é
  `reported`;
- uma linha do inventário sem instruções executáveis e ausente do relatório
  nativo é `not-applicable` e mantém contagens zero e percentuais vazios;
- qualquer outra linha do inventário ausente do relatório nativo é
  `validated-zero` somente
  quando a tentativa terminou com sucesso, o hash do filtro executado
  corresponde, o mapeamento é válido, o relatório está estruturalmente completo
  e a semântica da ferramenta permite omitir uma entidade nunca executada;
- uma linha `validated-zero` possui contadores cobertos iguais a zero e
  contadores não cobertos iguais aos contadores elegíveis congelados;
- uma entidade do relatório sem uma única linha não ambígua no inventário é
  inesperada e invalida o resultado;
- uma linha associada cuja soma dos contadores cobertos e não cobertos difere dos
  contadores elegíveis congelados invalida o resultado;
- qualquer linha ausente do inventário sem explicação é inválida e nunca deve
  ser silenciosamente convertida em zero.

Coletar por arquivo e janela:

- instruções e branches elegíveis;
- instruções cobertas e não cobertas;
- branches cobertos e não cobertos;
- percentuais de cobertura de instruções e branches;
- fração dos arquivos de produção e linhas de código-fonte de full preservada;
- fração das instruções cobertas no baseline preservada;
- status de inventário, relatório, mapeamento e validação.

Os percentuais devem sempre manter seu numerador e denominador. Para cada
arquivo, a cobertura de instruções ou branches é `covered / eligible` quando seu
contador elegível é maior que zero. Quando um arquivo possui zero instruções ou
branches elegíveis, manter a linha e as contagens zero, deixar vazio o percentual
correspondente e definir o status da métrica como `not-applicable`. Um
denominador agregado zero de instruções para uma condição inteira é `invalid`;
um denominador agregado zero de branches é `not-applicable`.

Depois que todas as execuções reais forem validadas, derivar cada visualização restrita de cobertura do
relatório `full` e compará-la com o resultado real correspondente. Qualquer
diferença deve ser explicada por uma semântica documentada da ferramenta ou deve invalidar
a verificação cruzada.

Este protocolo valida a filtragem temporal, a instrumentação restrita real,
a normalização da cobertura e a coleta descritiva de custos.

---

## 10. Protocolo de testes de mutação

### 10.1. Desenho orientado a operadores

O piloto usa famílias de operadores de mutação, em vez de uma quantidade ou percentual solicitado de mutantes.

As famílias iniciais entre linguagens são:

| Família de operadores | Mapeamento do PIT | Mapeamento do MutPy | Mapeamento do Cosmic Ray |
|---|---|---|---|
| Substituição aritmética | `MATH` | `AOR` | operadores de substituição aritmética binária |
| Substituição relacional ou condicional | `CONDITIONALS_BOUNDARY`, `NEGATE_CONDITIONALS` | `ROR` | operadores de substituição de comparação |
| Substituição lógica | mutações lógicas aplicáveis expostas pelo PIT | `LCR`, `LOR` | operadores de substituição booleana e lógica |

As ferramentas nativas não implementam transformações idênticas. Portanto, os resultados devem permanecer estratificados por linguagem, operador nativo e família de operadores. A agregação entre linguagens dos escores de mutação não é permitida no piloto.

Antes da execução, enumerar os operadores nativos realmente disponíveis na versão fixada da ferramenta. Se uma família não puder ser representada pelas ferramentas de ambas as linguagens, mantê-la como específica da linguagem ou excluí-la do conjunto compartilhado e registrar o motivo.

Não usar `--percentage` do MutPy, amostragem aleatória de mutantes nem uma cota fixa de mutantes. Congelar um pacote ou conjunto de módulos de produção coberto durante o preflight e, então, aplicar cada operador selecionado a todos os locais elegíveis dentro desse alvo. O alvo deve incluir pelo menos uma janela temporal restrita não vazia e fornecer oportunidades para cada família de operadores selecionada e suportada pela linguagem.

### 10.2. Execução específica por janela e verificação cruzada

Para cada unidade geral:

1. congelar o conjunto de operadores selecionado e o alvo limitado de mutação;
2. fazer a interseção do alvo com cada um dos cinco escopos temporais;
3. executar separadamente o PIT ou a ferramenta Python aceita para cada janela;
4. preservar todos os relatórios e logs nativos específicos das janelas;
5. normalizar cada mutante com sua janela, arquivo-fonte, linha, operador e
   status;
6. agregar os resultados por repositório, janela, família de operadores e operador
   nativo.

Coletar:

- gerados;
- mortos;
- sobreviventes;
- não cobertos;
- expirados por timeout;
- inválidos ou incompetentes;
- com erro;
- excluídos;
- escore de mutação bruto com denominador explícito;
- arquivos, linhas e operadores representados.

Usar o formato longo: `mutation-results.csv` contém uma linha por mutante e
condição real de janela. Não adicionar uma coluna booleana ou de status para
cada janela.

Normalizar os resultados nativos por esta tabela congelada:

| Ferramenta | Resultado nativo | Status canônico |
|---|---|---|
| PIT | `KILLED` | `killed` |
| PIT | `SURVIVED` | `survived` |
| PIT | `NO_COVERAGE` | `uncovered` |
| PIT | `TIMED_OUT` | `timeout` |
| PIT | `NON_VIABLE` | `invalid` |
| PIT | `MEMORY_ERROR`, `RUN_ERROR` | `error` |
| MutPy | `killed`, `survived`, `timeout`, `incompetent` | `killed`, `survived`, `timeout`, `invalid`, respectivamente |
| Cosmic Ray | `normal/killed`, `normal/survived` | `killed`, `survived` |
| Cosmic Ray | `normal/incompetent` com marcador explícito de timeout | `timeout` |
| Cosmic Ray | demais `normal/incompetent`, `no-test` | `invalid` |
| Cosmic Ray | `abnormal`, `exception` | `error` |
| Cosmic Ray | `skipped` | `excluded` |
| mutmut | `killed`, `survived`, `timeout`, `skipped` | `killed`, `survived`, `timeout`, `excluded`, respectivamente |
| mutmut | `suspicious` | `invalid` |
| Todas as ferramentas | candidato enumerado explicitamente, mas removido pelo alvo ou filtro de operadores congelado | `excluded` |

Para MutPy, Cosmic Ray ou mutmut, mapear um sobrevivente nativo para
`uncovered` somente quando a evidência congelada de cobertura comprovar que
nenhum teste selecionado cobre a localização do mutante. Caso contrário, manter
`survived`. Falhas de execução ou de relatório detectadas pelo adaptador são
mapeadas para `error`. Revalidar o vocabulário nativo exato contra a versão
fixada da ferramenta durante a compatibilidade; qualquer valor não mapeado
invalida a condição. Não sintetizar linhas `excluded` para localizações nunca
enumeradas pela ferramenta ou pelo adaptador.

Cada adaptador deve emitir um `native_mutant_key` estável a partir dos campos
estruturais da mutação ou de um diff canônico da mutação, excluindo janela,
status, ID da tentativa e números sequenciais instáveis de exibição. Gerar os
identificadores como:

```text
mutant_fingerprint = SHA256(JSON canônico de
  [language, anchor_sha, source_path, line_number,
   operator_native, native_mutant_key])
mutant_id = "mut-" + mutant_fingerprint
```

A mesma mutação deve, portanto, possuir o mesmo identificador em todas as
janelas. Uma identidade duplicada dentro de uma condição ou identidades
conflitantes entre janelas são inválidas.

O escore bruto normalizado primário é:

```text
score_denominator = killed + survived + uncovered
mutation_score = killed / score_denominator
```

`timeout`, `invalid`, `error` e `excluded` não entram no denominador, mas suas
contagens são obrigatórias. `generated` é igual à soma de `killed`, `survived`,
`uncovered`, `timeout`, `invalid` e `error`; `excluded` é relatado
separadamente. Um denominador zero deixa `mutation_score` vazio e marca a
métrica como `invalid`. O piloto não publica test strength nem um escore
ajustado por equivalência.

Depois que `mutation-results.csv` for validado, publicar
`mutation-metrics.csv` com uma linha agregada para cada janela geral, família de
operadores e operador nativo. Cada agregado deve preservar todas as contagens
dos status canônicos, o numerador e denominador exatos, o status da métrica e um
hash das linhas de resultado que o originaram.

A quantidade de mutantes elegíveis é um resultado do conjunto de operadores e do escopo, não um alvo de entrada.

Depois que as execuções reais forem validadas, filtrar o conjunto de dados de mutantes de `full` por cada
escopo restrito e comparar o conjunto derivado de mutantes e seus resultados com a execução
restrita real. Sempre que possível, devem ser usadas impressões digitais canônicas dos mutantes, em vez de
números sequenciais nativos instáveis.

Este protocolo valida a geração de mutantes, a normalização de status, o mapeamento de
operadores, a restrição real do alvo e a coleta descritiva de custos.

### 10.3. Compatibilidade da ferramenta Python

O critério para a ferramenta de mutação Python é binário. O MutPy é aprovado somente se satisfizer todas as
condições obrigatórias abaixo no alvo congelado de compatibilidade:

- ser instalado no ambiente Python fixado;
- analisar sintaticamente os alvos de produção selecionados;
- executar o executor de testes do repositório;
- aceitar os operadores selecionados;
- concluir o alvo limitado de compatibilidade;
- emitir um relatório YAML analisável;
- fornecer campos estáveis de localização no código-fonte, operador e status.

Não existe um limiar percentual de compatibilidade. Uma aprovação parcial é uma
falha mesmo quando a maioria dos módulos ou mutantes é executada com sucesso. O alvo
limitado é o alvo real pretendido para o piloto, portanto a compatibilidade deve ser
completa para esse alvo, e não estimada a partir de uma pequena amostra percentual.

Se alguma condição obrigatória falhar, preservar as evidências e avaliar nesta
ordem congelada:

1. **Cosmic Ray**, preferido quando a filtragem explícita de operadores e os dados estruturados da sessão satisfazem o contrato do adaptador;
2. **mutmut**, considerado quando sua compatibilidade com o projeto e seu modelo de execução são mais fortes, desde que o mapeamento exigido de operadores e a extração dos resultados possam ser implementados sem inferir dados ausentes.

A ferramenta Python aceita deve satisfazer o mesmo contrato de CSV normalizado. Resultados de diferentes ferramentas Python de mutação não devem ser combinados na mesma unidade do piloto.

Essa sequência de fallback é pré-aprovada para o piloto. Nenhuma aprovação humana é
necessária entre os três candidatos declarados. Aceitar o primeiro candidato que
passar por todas as condições obrigatórias, independentemente do tempo de execução, escore de mutação,
quantidade de mutantes sobreviventes ou aparente favorecimento dos resultados. Alterar a ordem,
pular um candidato que permaneça avaliável, adicionar outra ferramenta ou mudar uma
condição obrigatória exige uma alteração do protocolo aprovada por uma pessoa antes de qualquer
execução aceita afetada.

Se nenhum dos candidatos atender ao contrato, marcar a mutação Python como bloqueada
e concluir as demais trilhas do piloto. Isso pode permitir
`execution_status=complete`, mas exige `main_study_readiness=no-go` para o
protocolo original do estudo.

### 10.4. Mutantes equivalentes

O piloto relata o escore bruto reproduzível como seu resultado primário de mutação.
Os julgamentos de equivalência dos mutantes não alteram a classificação provisória de qualidade
de uma janela nem qualquer denominador do escore de mutação do piloto.

Depois que ambas as trilhas de mutação, os resultados normalizados e as impressões digitais canônicas forem
validados, construir um quadro de revisão por linguagem a partir dos mutantes únicos que
sobreviveram na execução aceita de `full`. Um mutante canônico aparece uma vez, mesmo
quando também pertence a janelas restritas. Registrar o primeiro escopo que o contém
no conjunto ordenado `3-month`, `6-month`, `9-month`, `12-month`, `full`.

Revisar todos os sobreviventes únicos quando uma linguagem tiver no máximo 30. Caso contrário, selecionar 30
por linguagem, estratificados por família de operadores e primeiro escopo que os contém:

1. criar cada estrato não vazio `(operator_family, earliest_scope)`;
2. ordenar os mutantes dentro de cada estrato pelo SHA-256 do hash do manifesto bloqueado,
   pela linguagem e pela impressão digital canônica do mutante;
3. selecionar o primeiro mutante de cada estrato não vazio;
4. alocar as vagas restantes proporcionalmente aos tamanhos restantes dos estratos usando
   o método dos maiores restos e, então, continuar na ordem dos hashes;
5. se houver mais de 30 estratos não vazios, aumentar a amostra apenas o suficiente para
   manter um mutante por estrato.

O algoritmo e as entradas da seleção da amostra são congelados antes que os resultados de mutação sejam
inspecionados. Ele não deve usar escore de mutação, familiaridade com o código-fonte, dificuldade aparente
de revisão ou equivalência esperada.

Dois revisores classificam independentemente cada mutante amostrado como:

- `equivalent`;
- `non-equivalent`;
- `uncertain`.

Cada julgamento registra um ID pseudonimizado do revisor, justificativa, evidências e timestamp em UTC.
Os revisores recebem o contexto original e alterado do código-fonte, o operador e
os comandos necessários para reproduzir o mutante, mas não as classificações de qualidade
por janela. Após a revisão independente, as discordâncias podem ser discutidas. O
resultado adjudicado é `equivalent`, `non-equivalent` ou `unresolved`; nenhum
revisor é obrigado a forçar uma classificação. Relatar descritivamente a concordância bruta e
o kappa de Cohen quando puderem ser calculados.

A revisão valida a suficiência dos artefatos, o esforço de revisão, a clareza das categorias e a
concordância. Ela não produz um escore ajustado por equivalência para o piloto nem uma estimativa
representativa do corpus principal. Antes do experimento principal, revisores humanos
devem usar essas evidências para manter, alterar e congelar o protocolo de equivalência.
Se uma linguagem não tiver mutantes sobreviventes ou sua trilha de mutação estiver bloqueada, registrar
a revisão como não aplicável e informar o motivo.

---

## 11. Protocolo de SFL

Para cada defeito aceito do Defects4J e do BugsInPy e cada uma das cinco janelas:

1. usar a revisão defeituosa congelada;
2. aplicar o escopo temporal por meio do coletor de espectro;
3. executar os mesmos testes acionadores congelados e os testes exigidos que devem passar;
4. verificar e preservar o espectro específico da janela;
5. calcular a suspeição de Ochiai, Tarantula e Jaccard;
6. derivar o ground truth do patch do benchmark;
7. construir a classificação específica da janela usando a política congelada de empates;
8. registrar se cada entidade do ground truth permanece no escopo.

A entidade canônica de SFL é uma linha executável do código-fonte identificada
por `source_path` normalizado e `line_number`. Cada linha executável distinta
alterada pelo patch do benchmark é uma entidade de ground truth. Deduplicar
linhas repetidas do patch por essa identidade. Se o preflight não conseguir
mapear o patch para pelo menos uma linha executável, o defeito falha na
qualificação de SFL e a seleção avança para o próximo defeito ordenado.

Jaguar e CharmFL atuam como coletores de espectro ou produtores de referência
nativa. A calculadora canônica compartilhada produz os escores de suspeição,
rankings e métricas oficiais. Preservar rankings nativos quando disponíveis e
compará-los apenas como evidência de verificação cruzada.

Para cada entidade no escopo, registrar:

```text
failed_covered       = ef
passed_covered       = ep
failed_not_covered   = nf
passed_not_covered   = np
```

Exigir que `ef + nf` seja igual à quantidade congelada de testes que falham e
que `ep + np` seja igual à quantidade congelada de testes que passam para cada
entidade. As duas quantidades de testes devem ser positivas. Calcular:

```text
Ochiai    = ef / sqrt((ef + nf) * (ef + ep))
Tarantula = (ef / (ef + nf)) /
            ((ef / (ef + nf)) + (ep / (ep + np)))
Jaccard   = ef / (ef + ep + nf)
```

Quando uma entidade não for coberta por nenhum teste (`ef + ep = 0`), atribuir
suspeição zero para as três fórmulas. Qualquer outro denominador zero ou
divergência nos totais do espectro é inválido.

A condição `full` define o universo fixo de linhas executáveis classificáveis.
Para cada fórmula e janela, `sfl-results.csv` mantém todas as entidades desse
universo. Uma entidade fora de um escopo restrito possui `in_scope=false`,
`instrumented=false`, `ranked=false` e campos de espectro, suspeição, posição,
Top-n e EXAM vazios. Uma entidade no escopo que não seja instrumentada ou
classificada é inválida.

Usar competition rank. Para escores `0.9, 0.9, 0.8`, as posições são
`1, 1, 3`. Empates usam igualdade exata do escore canônico antes da formatação
do CSV; nenhum epsilon é aplicado. Ordenar as linhas deterministicamente por
suspeição decrescente, caminho do código-fonte crescente e número da linha
crescente, mas a ordem de serialização não rompe um empate nem altera sua
posição.

Uma entidade pertence ao Top-n exatamente quando `in_scope=true` e
`window_rank <= n`. Se um empate cruzar a fronteira, incluir todo o grupo
empatado e registrar `top_n_effective_size`, que pode ser maior que `n`.

Usar `full_rankable_entity_count` fixo como denominador de EXAM para todas as
janelas:

```text
exam = window_rank / full_rankable_entity_count
```

Quando uma entidade de ground truth estiver fora do escopo, sua posição e EXAM
ficam vazios e a regra obrigatória de preservação do ground truth falha.

Para cada fórmula, janela e cutoff em `5, 10, 20, 30`, calcular a matriz de
confusão sobre o universo `full` fixo. Uma entidade de ground truth é um positivo
real. Uma entidade no escopo com `window_rank <= cutoff` é um positivo previsto.
Assim, uma entidade de ground truth fora do escopo é um falso negativo e todas
as demais entidades do universo full são classificadas deterministicamente como
TP, FP, TN ou FN.

Gravar valores agregados de TP, FP, TN, FN, precisão, recall, F1, Top-n, melhor
posição do ground truth e EXAM em `sfl-metrics.csv`. Deixar uma razão vazia e
marcá-la como `not-applicable` quando seu denominador for zero; nunca substituir
por um zero arbitrário.

Depois que todas as execuções reais forem validadas, filtrar as entidades pontuadas de `full` por
cada escopo restrito e comparar a classificação derivada com a classificação restrita
real correspondente. As classificações derivadas são apenas evidências de validação.

Coletar:

- fórmula de suspeição;
- entidade canônica de linha executável e localização no código-fonte;
- `in_scope`, `instrumented` e `ranked`;
- contagens de espectro `ef`, `ep`, `nf` e `np`;
- escore de suspeição;
- posição no escopo completo;
- posição na janela restrita;
- presença no Top-5, Top-10, Top-20 e Top-30;
- escore EXAM com denominador explícito;
- indicadores de ground truth e preservação no escopo;
- grupo e tamanho do empate em competition rank;
- quantidade de entidades classificadas.

Top-10 é o ponto de corte primário para validar os cálculos de TP, FP, TN, FN, precisão, recall e F1. O piloto verifica a implementação desses cálculos; ele não interpreta um defeito por linguagem como evidência da efetividade da SFL.

---

## 12. Conjuntos de dados CSV finais

O normalizador deve publicar:

| Arquivo | Granularidade |
|---|---|
| `repository-qualification.csv` | Uma linha por candidato, estágio de preflight e tentativa de qualificação |
| `execution-plan.csv` | Uma linha por unidade, trilha e condição real de janela esperadas |
| `pilot-runs.csv` | Uma linha por tentativa de execução da ferramenta |
| `temporal-scopes.csv` | Uma linha por unidade, janela e arquivo-fonte de produção selecionado |
| `tool-scope-mappings.csv` | Uma linha por caminho canônico do código-fonte e mapeamento de entidade nativa da ferramenta |
| `mutation-targets.csv` | Uma linha por caminho congelado do alvo de mutação e oportunidade de operador |
| `coverage-inventory.csv` | Uma linha por condição de cobertura e arquivo-fonte elegível antes da normalização do relatório |
| `coverage-results.csv` | Uma linha por unidade geral, execução real de janela e arquivo-fonte elegível |
| `mutation-results.csv` | Uma linha por unidade geral, execução real de janela e mutante |
| `mutation-metrics.csv` | Uma linha por janela de mutação e nível de agregação: geral, família de operadores ou operador nativo |
| `equivalent-mutant-review-sample.csv` | Uma linha por mutante sobrevivente canônico selecionado para revisão exploratória |
| `equivalent-mutant-review-results.csv` | Uma linha por julgamento independente ou adjudicado de equivalência de mutante |
| `sfl-results.csv` | Uma linha por fórmula, janela e entidade do universo SFL full fixo |
| `sfl-metrics.csv` | Uma linha por fórmula SFL, janela e cutoff Top-n |
| `validation-results.csv` | Uma linha por regra de validação e artefato verificado |
| `pilot-status.csv` | Exatamente oito linhas: um status de execução, seis status exigidos de trilha e uma decisão de prontidão para o experimento principal |

`mutation-targets.csv` possui este schema ordenado exato:

```text
manifest_hash
unit_id
language
source_path
operator_family
operator_native
eligible_location_count
selection_rationale
```

Sua chave é `(manifest_hash, unit_id, source_path, operator_native)`. Todos os
campos são obrigatórios, `source_path` é relativo à raiz do repositório,
`eligible_location_count` é um inteiro positivo e as linhas são ordenadas por
unidade, caminho do código-fonte, família de operadores e operador nativo.

Cada CSV final deve:

- usar `csv_contract_version=1`, que versiona o conjunto completo de schemas de
  colunas e as regras comuns de serialização;
- usar UTF-8 sem byte-order mark;
- usar vírgula como delimitador e LF como separador de registros, incluindo um
  LF final;
- conter exatamente um cabeçalho na ordem documentada das colunas;
- aplicar quoting segundo RFC 4180: colocar entre aspas campos que contenham
  vírgula, aspas duplas, CR ou LF e escapar aspas duplas duplicando-as;
- manter identificadores como strings;
- serializar booleanos somente como `true` ou `false` em letras minúsculas;
- usar timestamps UTC ISO 8601;
- serializar valores nulos ou não aplicáveis como um campo vazio sem aspas; os
  schemas não usam uma string vazia literal como valor distinto;
- serializar inteiros exatamente em base 10 e métricas decimais finitas com
  ponto, sem agrupamento nem notação exponencial e com no máximo 12 casas
  decimais usando arredondamento half-even; remover zeros decimais finais;
- calcular e validar decisões a partir dos contadores exatos ou valores não
  arredondados, e não do texto decimal serializado;
- conter o caminho do artefato bruto e o hash SHA-256, quando aplicável;
- ser produzido em uma ordem determinística de linhas;
- excluir `author_date`.

O manifesto bloqueado armazena `csv_contract_version: 1`. Uma mudança em nome,
ordem, tipo ou significado de coluna, regra de valor nulo, regra numérica ou
regra de serialização incrementa essa única versão para todos os CSVs finais.
Versões de schema por dataset não são usadas no piloto.

Cada campo de CSV cujo tipo no schema seja caminho usa uma de duas raízes:

- caminhos de código-fonte, testes e configurações pertencentes ao repositório
  são relativos à raiz do repositório congelado;
- caminhos de artefatos brutos, normalizados, de validação, logs, relatórios e
  outros artefatos gerados são relativos à raiz de artefatos declarada.

Serializar caminhos relativos com `/` em qualquer sistema operacional. Rejeitar
caminho absoluto, prefixo de drive, esquema URI, barra invertida, segmento
vazio, segmento `.` ou segmento `..`. Antes de ler ou gravar um arquivo
referenciado, resolver o caminho contra sua raiz declarada e rejeitá-lo se o
destino resolvido, incluindo a resolução de links simbólicos quando o destino
existir, escapar dessa raiz. URLs de repositório e strings de comando não são
campos de caminho. As localizações das raízes em runtime podem ser fornecidas à
CLI, mas os CSVs finais nunca devem armazenar caminhos absolutos específicos do
desenvolvedor.

Os relatórios brutos permanecem imutáveis e mantêm seu formato nativo. A normalização dos CSVs pode ser executada novamente sem executar novamente as ferramentas de análise.

---

## 13. Regras de validação

Antes da análise, validar:

- integridade, versão e reprodução canônica de `manifest_sha256`;
- integridade da impressão digital da máquina, execução serial, paralelismo,
  seed, classificação de timeout e a fronteira declarada da duração;
- identidade do snapshot congelado;
- versões da ferramenta e do runtime;
- aninhamento dos escopos;
- integridade e proveniência do mapeamento canônico do código-fonte para a ferramenta;
- ausência de arquivos de produção não relacionados nas entidades esperadas e observadas da ferramenta;
- igualdade entre o filtro anterior à execução que recebeu hash e o filtro executado;
- ausência de `author_date`;
- completude e hash do inventário de cobertura;
- uma linha de resultado de cobertura para cada linha do inventário e nenhuma
  entidade inesperada no relatório;
- validação explícita de cada linha sintetizada com cobertura zero;
- consistência entre numerador e denominador da cobertura;
- mapeamentos canônicos dos status dos mutantes, identidades determinísticas,
  unicidade das linhas em formato longo, totais dos status, mapeamentos dos
  operadores, fórmula do escore e reconciliação dos agregados;
- completude do universo full e do ground truth da SFL;
- reconciliação das contagens do espectro e saídas das fórmulas canônicas;
- tratamento de competition rank, empate completo na fronteira, Top-n, EXAM e
  matriz de confusão;
- cabeçalhos, tipos e ordem estável dos CSVs finais;
- exatamente uma linha de execução, as seis linhas exigidas de linguagem/trilha e exatamente
  uma linha de prontidão em `pilot-status.csv`;
- rejeição de `go`, a menos que a execução seja `complete` e todas as seis trilhas exigidas
  satisfaçam a regra de prontidão;
- existência do artefato bruto e hash SHA-256;
- unicidade do resultado aceito para cada unidade, trilha, janela e configuração
  completa da ferramenta;
- igualdade ou diferenças explicitamente classificadas entre os resultados restritos
  reais e suas verificações cruzadas derivadas de full.

Manter exatamente dois pequenos repositórios fixture locais de ponta a ponta:
um Java e um Python. Cada um possui um histórico Git determinístico curto que
atravessa as janelas temporais, arquivos de produção e testes e uma revisão com
falha conhecida. Eles exercitam o fluxo completo do manifesto até a aceitação
por meio de adaptadores leves de fixture; execuções com ferramentas reais
fixadas e benchmarks permanecem testes rápidos de integração.

Depois que cada versão real de ferramenta for fixada, capturar uma saída golden
nativa mínima dessa versão exata. Armazená-la com nome e versão da ferramenta,
hash da configuração do adaptador, identificador do fixture ou benchmark de
origem e SHA-256 do artefato. Os testes dos normalizadores leem esses arquivos
offline. Atualizar um golden somente quando mudar a versão correspondente da
ferramenta ou seu contrato de saída nativa.

Um resultado normalizado inválido não pode entrar no resumo do piloto.

---

## 14. Margens provisórias de qualidade e benefício de carga de trabalho

O piloto pré-especifica margens práticas porque não existe um limiar universal de
não inferioridade para cobertura, escore de mutação ou SFL. Esses valores
são decisões conservadoras de engenharia usadas para validar o processo de decisão.
Eles não são estimativas calibradas estatisticamente a partir dos dois repositórios
do piloto.

Para uma métrica de qualidade `Q` em que valores maiores são melhores, definir:

```text
absolute_loss_pp = Q_full - Q_window
relative_retention = Q_window / Q_full
```

Os percentuais são representados internamente na escala `[0, 1]` e relatados em
pontos percentuais. Uma perda negativa significa que o resultado restrito é maior
que `full`. Quando `Q_full = 0`, a preservação relativa é indefinida: relatá-la como
não aplicável, emitir um aviso de validação e avaliar somente a regra absoluta.
Nunca substituir o valor indefinido por zero, um ou infinito. Um denominador zero
em uma métrica primária torna essa métrica inválida, em vez de aprová-la
automaticamente.

### 14.1. Margens de cobertura

Uma janela restrita é provisoriamente não inferior para cobertura quando:

- a perda de cobertura de instruções é de no máximo 5 pontos percentuais; e
- a preservação relativa da cobertura de instruções é de pelo menos 90% de `full`; e
- quando a cobertura de branches tem denominador diferente de zero em ambas as condições,
  a perda de cobertura de branches é de no máximo 5 pontos percentuais e a preservação relativa é
  de pelo menos 90%.

A cobertura de instruções é primária. A cobertura de branches é uma proteção secundária
obrigatória quando aplicável. As contagens absolutas cobertas e elegíveis, o tamanho do escopo
e a fração de instruções cobertas em full que foi preservada permanecem descritivos e
não devem ser ocultados pela comparação percentual.

O limite de 5 pontos representa uma mudança pequena e diretamente interpretável em uma
escala de 0–100%. A regra de 90% de preservação relativa impede que o mesmo limite absoluto
se torne permissivo demais quando o baseline completo é baixo.

### 14.2. Margens dos testes de mutação

Uma janela restrita é provisoriamente não inferior para testes de mutação quando:

- a perda do escore bruto normalizado de mutação é de no máximo 5 pontos percentuais; e
- o escore preserva pelo menos 90% do escore de `full`; e
- nenhuma família de operadores suportada, com pelo menos 20 mutantes elegíveis em ambas as
  condições, perde mais de 10 pontos percentuais nem preserva menos de 80% de
  seu escore em `full`.

As regras gerais de 5 pontos e 90% correspondem à tolerância da cobertura. A proteção
mais ampla por família de operadores considera denominadores menores e, ao mesmo tempo, impede que um
bom escore agregado esconda uma grande regressão em uma família de operadores.
O mínimo de 20 mutantes elegíveis garante que um único mutante altere o
escore da família em no máximo 5 pontos percentuais. Estratos menores permanecem
descritivos.

A margem se aplica somente depois que os status nativos e o denominador comum forem
validados. As contagens de gerados, mortos, sobreviventes, não cobertos, expirados por timeout,
inválidos, com erro e excluídos devem sempre ser relatadas separadamente.

### 14.3. Margens de SFL

A SFL usa requisitos rígidos de preservação e proteções de classificação:

- toda entidade do ground truth representada pelo patch do benchmark deve permanecer no
  escopo temporal;
- quando uma entidade do ground truth estiver no Top-10 em `full`, ela deve permanecer no
  Top-10 da classificação restrita;
- a melhor posição do ground truth pode piorar em no máximo 5 posições absolutas;
- o EXAM pode aumentar em no máximo 5 pontos percentuais, usando a política congelada
  de denominador.

Top-5, Top-20, Top-30, precisão, recall e F1 permanecem como saídas de sensibilidade
ou de validação dos cálculos no piloto. Um defeito por linguagem não é
suficiente para calibrar margens estatísticas de SFL.

A preservação do ground truth tem tolerância zero porque uma otimização temporal que
remove o defeito conhecido não pode preservar a efetividade da localização de falhas. As
tolerâncias de posição e EXAM permitem pequenos efeitos de empate e granularidade, mas ainda
exigem esforço de inspeção praticamente semelhante.

### 14.4. Benefício mínimo de carga de trabalho

Para o proxy primário determinístico de carga de trabalho `W`, definir:

```text
workload_reduction = 1 - (W_window / W_full)
```

Usar:

- instruções executáveis elegíveis ou instrumentadas para cobertura;
- mutantes elegíveis gerados para testes de mutação;
- entidades instrumentadas e classificadas para SFL.

Uma janela restrita deve reduzir a carga de trabalho específica de sua trilha em pelo menos 20% para
ser considerada provisoriamente útil. Esse piso impede que reduções insignificantes de
escopo sejam apresentadas como uma otimização relevante. Ele não afirma
que o tempo de execução caiu 20%; o tempo de execução permanece descritivo porque o piloto tem uma
execução aceita por condição.

### 14.5. Classificação das janelas e congelamento final

Uma janela restrita é `provisionally-promising` somente quando:

1. todas as margens obrigatórias de qualidade para sua trilha forem aprovadas;
2. o piso de 20% de redução da carga de trabalho for aprovado;
3. a execução restrita real e a verificação cruzada derivada de full forem reconciliadas;
4. nenhuma validação exigida estiver inválida ou bloqueada.

Se todas as avaliações exigidas forem válidas, mas qualquer regra de qualidade, carga de trabalho ou
verificação cruzada falhar, classificar a condição como `not-provisionally-promising`. Se uma
avaliação exigida estiver inválida ou bloqueada, classificá-la como `not-evaluable`.
As proteções aplicáveis de branches e famílias de mutação são obrigatórias; uma proteção declarada
como `not-applicable` não reprova a classificação. Quando
`Q_full = 0`, a exceção de preservação relativa desta seção é permitida somente
quando a regra absoluta correspondente for válida e aprovada.

O piloto relata essa classificação para validar a lógica de decisão. Ele não
seleciona uma janela ideal nem confirma a hipótese de pesquisa.

Após o piloto, revisores humanos podem alterar uma margem provisória somente quando o
piloto demonstrar que uma métrica, denominador, status da ferramenta, regra de empate ou
proxy de carga de trabalho é operacionalmente inválido ou enganoso. A reprovação de todas as janelas
não é, por si só, motivo para relaxar uma margem. Toda alteração exige
justificativa por escrito e aprovação antes do experimento principal. As margens finais
são então versionadas, recebem hash e são congeladas; elas não podem mudar em resposta aos
resultados do experimento principal.

---

## 15. Critérios de conclusão do piloto

O piloto relata três níveis independentes de status.

### 15.1. Status da execução

`execution_status` é `incomplete` ou `complete`. Ele se torna `complete` quando
cada estágio planejado de qualificação, condição, revisão, normalização e
validação tiver sido concluído com sucesso ou alcançado um estado terminal documentado. Um
resultado terminal `blocked` ou `invalid` não deixa trabalho não divulgado pendente,
portanto não impede a conclusão administrativa.

Conclusão não significa que o fluxo de trabalho é adequado para o estudo principal.

O piloto está concluído quando:

- duas famílias de repositórios e todas as quatro unidades derivadas têm um resultado
  documentado de qualificação;
- cada candidato tentado e estágio de preflight tem uma linha rastreável de qualificação,
  incluindo as falhas e a família selecionada;
- as unidades aceitas têm manifestos e ambientes congelados;
- a mineração produz escopos temporais aninhados e rastreáveis;
- cada condição aceita tem um mapeamento controlado do adaptador válido e com hash;
- cada uma das seis trilhas exigidas produz os cinco resultados reais válidos de janela
  ou alcança um estado terminal `blocked` ou `invalid` documentado, depois de esgotados
  seus caminhos declarados de qualificação, correção e fallback;
- cada condição restrita tem uma verificação cruzada derivada de full quando a semântica da ferramenta
  a permite;
- cada condição restrita tem uma avaliação das margens provisórias de qualidade e da carga de trabalho
  ou um motivo explícito de não aplicabilidade;
- cada CSV final exigido passa pelas validações de esquema e integridade;
- cada linha normalizada é rastreável até um artefato bruto;
- cada linha derivada de execução identifica sua condição e a única tentativa aceita
  por meio de registros validados de transição de estado e aceitação;
- a amostra exploratória de mutantes equivalentes e os dois julgamentos independentes por
  mutante selecionado estão concluídos ou têm um motivo explícito de não aplicabilidade;
- as limitações e os itens bloqueados estão explícitos;
- cada comando controlado pelo repositório é rastreável até um registro de execução
  de contêiner em conformidade e um digest verificado de imagem;
- todos os seis status de trilha e a prontidão geral para o experimento principal são registrados com
  evidências e uma decisão humana.

### 15.2. Status das trilhas

Relatar um status para cada combinação exigida:

```text
Java   + cobertura
Python + cobertura
Java   + mutação
Python + mutação
Java   + SFL
Python + SFL
```

Os valores permitidos de `track_status` são:

- `validated`: todas as condições, mapeamentos, artefatos, normalizações,
  verificações cruzadas e regras de integridade obrigatórios da trilha são aprovados;
- `validated-with-amendment`: uma alteração aprovada por uma pessoa preserva o
  objetivo de pesquisa da trilha, é congelada antes das novas execuções afetadas e todos os
  requisitos alterados são aprovados;
- `blocked`: os caminhos declarados de execução ou fallback foram esgotados sem uma
  trilha completa válida;
- `invalid`: a execução terminou, mas uma evidência ou validação obrigatória é
  irremediavelmente inválida para o manifesto atual.

### 15.3. Prontidão para o experimento principal

`main_study_readiness` é `go` ou `no-go`. O protocolo original do experimento principal pode
receber `go` somente quando `execution_status=complete`, todas as seis trilhas exigidas forem
`validated` ou `validated-with-amendment`, cada alteração preservar o objetivo de
pesquisa correspondente e a decisão final for aprovada por uma pessoa. Qualquer trilha
exigida com status `blocked` ou `invalid` impõe `no-go`.

Remover uma linguagem ou trilha não é `go` para o protocolo original. Isso exige
uma alteração formal da especificação da pesquisa e validação do estudo alterado.
Concluir as trilhas não afetadas continua sendo uma evidência útil, mas não pode anular
a regra de `no-go`.

O piloto deve ser repetido somente para um estágio que falhou ou foi alterado materialmente, e não como uma repetição estatística de um resultado determinístico válido.

---

## 16. Melhorias e simplificações adotadas

O piloto usa os seguintes controles de escopo:

- uma execução aceita por unidade, trilha, janela e configuração congelada da
  ferramenta;
- execuções reais para `full`, 3, 6, 9 e 12 meses;
- resultados derivados de full usados somente como verificações cruzadas;
- normalizadores CSV determinísticos, em vez de uma tabela genérica de métrica e valor;
- famílias de operadores, em vez de alvos por quantidade de mutantes;
- um contrato binário de compatibilidade para o repositório Python selecionado;
- escore bruto de mutação para as decisões do piloto, acrescido de uma revisão exploratória limitada de
  mutantes equivalentes, sem escore ajustado do piloto;
- duração, uso de recursos e contagens de carga de trabalho específicas das janelas, sem
  afirmações estatísticas sobre tempo de execução;
- pequenos defeitos selecionados dos benchmarks com patches localizados;
- manifestos e artefatos baseados em arquivos, sem exigir uma plataforma de orquestração apoiada por banco de dados;
- isolamento OCI descartável obrigatório para comandos controlados pelo repositório;
- implementação por fatias verticais de ponta a ponta, para que falhas de integração apareçam cedo.

Esses controles mantêm o piloto concentrado em comprovar que cada método e transformação de dados funciona. Recursos necessários somente para agendamento na escala do corpus, inferência estatística, análise longitudinal ou seleção automática da janela ideal são adiados até que o fluxo de trabalho tenha passado pelo piloto.

---

## 17. Itens a congelar durante o preflight

Os seguintes detalhes de execução dependem dos snapshots selecionados e das versões instaladas das ferramentas e devem ser registrados antes da execução afetada:

1. famílias exatas dos repositórios Java e Python;
2. SHAs âncora exatos dos projetos gerais;
3. revisões defeituosas e corrigidas exatas do benchmark informadas pelos frameworks instalados;
4. versão do runtime OCI, digests imutáveis das imagens, hashes dos pacotes de dependências e
   limites numéricos de recursos;
5. versões de runtime, dependências e ferramentas;
6. caminhos de código-fonte e testes;
7. nomes dos operadores nativos de mutação e o mapeamento final compartilhado de famílias;
8. mapeamentos específicos por janela do código-fonte para entidades nativas e os hashes dos filtros
   materializados de alvo, instrumentação e inclusão;
9. a ferramenta Python de mutação aceita pelo contrato de compatibilidade;
10. dialeto CSV e caminhos dos diretórios de artefatos.

As margens provisórias da Seção 14 já estão congeladas para o piloto. Sua
versão e hash do conteúdo devem estar presentes no manifesto bloqueado.

Os princípios de isolamento OCI, a proibição de rede nas execuções aceitas, a lista permitida
de montagens graváveis, o fuso horário, a localidade e a regra de contêiner novo da Seção 5.1 também
estão congelados. O preflight resolve somente os valores específicos do runtime declarados acima.

A regra de execução serial, o paralelismo `1`, a seed `0` ou `not-applicable`, a
fronteira da duração, o algoritmo canônico do manifesto, a quantidade de
repositórios fixture, a política de saídas golden e a matriz de parada dos
agentes são regras do protocolo, não escolhas do preflight.

Nenhuma escolha metodológica dependente dos resultados pode ser introduzida depois que o artefato bruto correspondente for produzido.
