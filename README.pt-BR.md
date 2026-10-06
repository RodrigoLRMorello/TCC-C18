# Avaliação Temporal de Repositórios de Software para Tarefas Automatizadas de Teste e Depuração

[![Language: English](https://img.shields.io/badge/Language-English-blue.svg)](README.md)
[![Language: Português](https://img.shields.io/badge/Idioma-Portugu%C3%AAs-green.svg)](#)

> Esta é a documentação em Português. For the primary English version of this file, check out [README.md](README.md).

As documentações HTML voltadas para desenvolvimento estão em:
* [`website/index.html`](website/index.html)
* [`dashboard/index.html`](dashboard/index.html)
* [`website/methodology-and-progress.html`](website/methodology-and-progress.html)
* [`website/temporal-analysis-pilot.html`](website/temporal-analysis-pilot.html)
* [`website/data-collection-pipeline.html`](website/data-collection-pipeline.html)

Sirva a raiz do repositório por HTTP para o dashboard consultar os CSVs atuais. Os dois scripts de validação atualizam
o snapshot automaticamente após salvar os resultados. Execute `python tools/repository-screening/commands/generate-dashboard-data.py` para uma
regeneração manual quando necessário.

Este repositório armazena o desenvolvimento, scripts de automação e modelos preditivos desenvolvidos para o nosso Trabalho de Conclusão de Curso (TCC) em Engenharia de Computação na Escola Politécnica da Universidade de São Paulo (USP).

A implementação Python atual em [`tools/repository-screening/`](tools/repository-screening/) é uma ferramenta auxiliar de pesquisa usada para construir o conjunto de dados. Ela não é a implementação dos experimentos principais de análise temporal. O piloto integrado em `tools/temporal-analysis/` é histórico para mutação. A frente ativa de mutação é independente em `tools/mutation-analysis/`; seu [estado atual](docs/tracks/mutation/status-pt-br.md) separa evidência de implementação da qualificação real ainda incompleta. Dados da pesquisa, documentação mantida manualmente, site estático e dashboard ficam separados em `data/`, `docs/`, `website/` e `dashboard/`, respectivamente.

---

## 1. Visão Geral e Objetivo
Na Engenharia de Software moderna, repositórios de larga escala e longa data acumulam volumes massivos de histórico (commits, ramificações, refatorações). A execução de ferramentas de validação sobre todo esse histórico de evolução eleva drasticamente o custo computacional e pode aumentar a taxa de falsos positivos devido à inclusão de códigos legados irrelevantes para o contexto atual.

O objetivo central deste projeto é **determinar janelas temporais de commits** (mensuradas em meses) capazes de restringir e otimizar o escopo do código-fonte analisado por ferramentas automatizadas de teste, depuração e localização de defeitos.

* **Hipótese Central:** Restringir a análise a janelas temporais mensais mais recentes reduz significativamente o volume de código processado e o custo computacional das ferramentas, sem comprometer de forma expressiva a qualidade, a assertividade e a eficácia dos resultados de validação.

---

## 2. Frentes de Atuação e Stack Tecnológico
O estudo avalia a hipótese inicial em três frentes de testes e depuração automatizada, executadas de forma paralela nos ecossistemas **Java** e **Python**, apoiadas por mineração de dados e aprendizado de máquina:

```
                  ┌───────────────────────────────┐
                  │ Mineração de Repositórios MSR │
                  │         (PyDriller)           │
                  └───────────────┬───────────────┘
                                  │ (Aplica Janelas Temporais)
         ┌────────────────────────┼────────────────────────┐
         ▼                        ▼                        ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│  Loc. Falhas SFL │    │    Cobertura     │    │Teste de Mutação  │
│  Java: Jaguar    │    │   Java: JaCoCo   │    │   Java: pitest   │
│  Python: CharmFL │    │ Python: coverage │    │ Python: Cosmic Ray│
└──────────────────┘    └──────────────────┘    └──────────────────┘
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  ▼
                ┌───────────────────────────────────┐
                │ Mod. Preditiva / Séries Temporais │
                │     (ARIMA, SARIMA, Prophet)      │
                └───────────────────────────────────┘
```

### A. Spectrum-based Fault Localization (SFL)
Automatiza a depuração de código cruzando os dados de cobertura com os resultados de testes aprovados e reprovados. A técnica calcula escores de suspeição estatística para gerar rankings de entidades propensas a conter defeitos.
* **Ferramenta Java:** `Jaguar` (Java Coverage Fault Localization Ranking – desenvolvida por pesquisadores da USP).
* **Ferramenta Python:** `CharmFL`.
* **Heurísticas Estatísticas:** Ochiai, Tarantula e Jaccard.

### B. Cobertura de Testes
Mapeia quais partes do código-fonte são exercitadas por uma suíte de testes, concentrando os relatórios nas modificações recentes para garantir que novos módulos estejam validados antes de irem para produção.
* **Ferramenta Java:** `JaCoCo` (Java Code Coverage Library).
* **Ferramenta Python:** `coverage.py`.

### C. Testes de Mutação
Avalia a qualidade das suítes de testes introduzindo falhas sintáticas artificiais voluntárias (mutantes) no código para checar se os testes conseguem detectá-las e eliminá-las ("matar os mutantes").
* **Ferramenta Java:** `pitest`.
* **Ferramenta Python:** Cosmic Ray 8.7.0. MutPy pertence ao piloto histórico.

A implementação independente está em [`tools/mutation-analysis/`](tools/mutation-analysis/), com PIT 1.24.0 para Java e extração temporal por Git direto. Consulte o [estado atual da trilha](docs/tracks/mutation/status-pt-br.md): M16 permanece bloqueada; implementação e evidência em fixtures não constituem qualificação científica.

### D. Mineração de Repositórios de Software (MSR)
* **Biblioteca Principal:** `PyDriller` (Python). Utilizada para clonar repositórios e extrair de forma estruturada o histórico de commits, autores, datas, arquivos modificados e linhas adicionadas/removidas, permitindo realizar os recortes temporais do código.

### E. Modelagem Preditiva e Séries Temporais
Para evitar um limiar fixo e arbitrário para todos os softwares, o projeto aplica modelos estatísticos de séries temporais para calcular dinamicamente o *threshold* (janela ideal) customizado para as características e frequência de evolução de cada projeto.
* **Algoritmos Avaliados:** ARIMA, SARIMA e Prophet.

---

## 3. Dataset e Critérios de Seleção de Repositórios
As análises e automações em lote são aplicadas sobre um conjunto de **30 a 50 repositórios Git** que cumprem os seguintes requisitos:
* Serem projetos de código aberto (open source).
* Terem tempo de vida superior a 2 anos.
* Apresentarem commits ativos em uma janela recente de 6 meses.
* Terem código-fonte majoritariamente desenvolvido em Java ou Python.
* Apresentarem centenas ou milhares de testes automatizados estruturados.

⚠️ **Restrição para a Frente SFL:** A localização de falhas exige o conhecimento prévio dos defeitos reais para computar falsos/verdadeiros positivos e montar a matriz de confusão. Logo, para esta frente, são adotados exclusivamente os benchmarks estáveis de defeitos históricos:
* **Defects4J** (para Java).
* **BugsInPy** (para Python).

---

## 4. Métricas de Avaliação

### Métricas de SFL
Baseadas na classificação clássica da Matriz de Confusão (Verdadeiro Positivo - TP, Verdadeiro Negativo - TN, Falso Positivo - FP, Falso Negativo - FN):
* Precisão = TP / (TP + FP)
* Recall = TP / (TP + FN)
* F1-score = 2 × Precisão × Recall / (Precisão + Recall)
* **Análise de Ranking:** Posição absoluta do defeito, presença no *top-n* (top-5, 10, 20, 30) e o percentual de código inspecionado (*exam score*).

### Métricas de Cobertura
* Variabilidade percentual da cobertura original comparada ao escopo delimitado pelas janelas temporais de teste.

### Métricas de Mutação
* Contagem total de mutantes gerados, mortos e sobreviventes.
* **Escore de Mutação (ms):**
  * ms(P, T) = DM(P, T) / (M(P) - EM(P))
  *(Sendo DM o número de mutantes mortos, M o total gerado e EM o número de mutantes equivalentes).*

### Métricas de Custo Computacional
* Tempo total de processamento e execução das ferramentas (segundos/horas).
* Volume agregado de entidades sintáticas e linhas de código efetivamente processadas.

---

## 5. Cronograma de Atividades
O roadmap técnico e científico do projeto segue as seguintes fases de entrega:
* **Abril:** Estudo inicial e revisão bibliográfica e conceitual.
* **Maio:** Definição de critérios MSR e seleção/triagem dos 30 a 50 repositórios alvo.
* **Junho:** Estudo prático, configuração dos ambientes CLI das ferramentas e automação base.
* **Julho:** Coleta massiva de dados, mineração de histórico via scripts e consolidação do banco de dados.
* **Setembro:** Execução dos experimentos experimentais segmentados (janelas de 3, 6, 9 e 12 meses) e determinação manual do ponto ótimo preliminar.
* **Novembro:** Implementação do pipeline de Cálculo Dinâmico com Machine Learning (ARIMA/SARIMA/Prophet).
* **Novembro:** Cruzamento final de métricas de qualidade vs. custo computacional e escrita final da monografia.

---

## Etapa adicional de validação de testes
O repositório também inclui o comando auxiliar [`validate-repository-tests.py`](tools/repository-screening/commands/validate-repository-tests.py), responsável por pós-processar a CSV gerada na etapa de validação de metadados e verificar se cada repositório satisfaz o critério de suíte de testes automatizados.

Essa etapa:
* lê a planilha CSV já gerada;
* inspeciona o conteúdo atual do repositório no GitHub na branch padrão;
* detecta evidências de framework de testes em Python (`pytest`, `unittest`) e Java (`JUnit`, `TestNG`);
* conta casos de teste detectados e arquivos de teste auxiliares;
* acrescenta as colunas `test_framework_detected`, `test_framework_evidence`, `test_case_count`, `test_files_count`, `test_validation_reasons`, `tests_approved` e `test_collection_error`.

O repositório só é aprovado nessa etapa quando:
* há evidência de framework compatível com a linguagem; e
* existem pelo menos 500 casos de teste detectados por padrão.

Exemplo:

```powershell
python tools/repository-screening/commands/validate-repository-tests.py data/intermediate/repository-validation-results.csv `
  -o data/processed/repository-test-validation-results.csv `
  --min-test-cases 500
```

Se a CSV de saída já existir, o script reaproveita linhas coletadas anteriormente sem `test_collection_error` e tenta novamente apenas as linhas que falharam. Use `--no-resume` para forçar uma nova coleta completa.

Para coletar os repositórios em lotes de 5, execute um número de lote por vez:

```powershell
python tools/repository-screening/commands/validate-repository-tests.py data/intermediate/repository-validation-results.csv `
  -o data/processed/repository-test-validation-results.csv `
  --min-test-cases 500 `
  --batch-size 5 `
  --batch-number 1
```

Depois repita com `--batch-number 2`, `--batch-number 3` e assim por diante. As linhas fora do lote selecionado são mantidas no arquivo de saída, preservando resultados anteriores de coleta bem-sucedida ou com erro.

---

## 6. Contexto Acadêmico e Autores
* **Autores:** * Nicholas Sasaki Ogata
  * Rodrigo Leal Reis Morello
  * Vitor Thompson Borges
* **Orientador:** Prof. Dr. Higor Amario de Souza
* **Instituição:** Universidade de São Paulo (USP) — Escola Politécnica — Departamento de Engenharia de Computação e Sistemas Digitais (PCS)
* **Ano de Conclusão:** 2026
