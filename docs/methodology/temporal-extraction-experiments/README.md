# Scripts dos Experimentos da Extração Temporal

Scripts exploratórios que produziram os resultados do documento
[Experimentos Exploratórios da Extração Temporal](../temporal-extraction-experiments-pt-br.md).
Eles não fazem parte do pipeline do piloto (`tools/temporal-analysis/`) e não
devem ser usados como implementação da task T06. Os comentários e as mensagens
estão em português porque os scripts acompanham um documento em português.

## Requisitos

| Item | Versão usada | Experimentos |
|---|---|---|
| Python | 3.12.10 | Todos |
| Git | 2.43.0 | Todos |
| PyDriller | 2.9 | 1, 2 e 3 |
| coverage.py | 7.16.1 | 6 |

Instalação sugerida, em um ambiente virtual criado fora deste repositório:

```text
python -m venv .venv
.venv/Scripts/python -m pip install pydriller==2.9 coverage==7.16.1
```

No Linux ou no macOS, use `.venv/bin/python`.

## Preparação

Clone o tornado fora deste repositório e posicione-o no commit âncora usado no
documento:

```text
git clone https://github.com/tornadoweb/tornado.git
git -C tornado checkout 7ed81566532c75a4fb346ed83a94180b4c9d8d23
```

## Execução

Nos comandos abaixo, `<tornado>` é o caminho do clone e `<saida>` é uma pasta
fora deste repositório.

| # | Comando | O que mostra | Duração aproximada |
|---|---|---|---|
| 1 | `python exp01_read_commits.py <tornado>` | Commits com data do autor diferente da data do committer | Alguns segundos |
| 2 | `python exp02_modified_files.py <tornado>` | Arquivos modificados e as últimas criação, remoção e renomeação | 30 s |
| 3 | `python exp03_merge_gotcha.py <tornado>` | Arquivos de merges no PyDriller e no Git, e o impacto na janela de 12 meses | 3 s |
| 4 | `python exp04_first_parent.py <tornado>` | Linha principal × todos os commits, e o impacto nas janelas | 30 s |
| 5 | `python exp05_temporal_windows.py <tornado> --output <saida>/exp05_temporal_scopes.csv` | Tamanho de cada janela e CSV no formato `temporal-scopes.csv` | 1 s |
| 6 | `python exp06_coverage.py <tornado> --scopes <saida>/exp05_temporal_scopes.csv --output-dir <saida>/exp06_output` | Tempos, derivado × restrito e cobertura do código recente | 2,5 min |

O experimento 6 depende do CSV gerado pelo experimento 5 e executa a suíte de
testes do tornado três vezes.

## Observações

- As durações variam entre máquinas e execuções. Com o clone no commit âncora,
  os demais resultados devem coincidir com os do documento; na cobertura, uma
  linha dependente de temporização pode variar entre execuções.
- No Windows, o executor de testes do tornado termina com código de saída 1
  mesmo com todos os testes aprovados. O experimento 6 lê o resumo dos testes.
- O experimento 2 mostra os caminhos como o PyDriller os devolve (com `\` no
  Windows) e as datas no fuso de cada commit. O documento usa UTC.
