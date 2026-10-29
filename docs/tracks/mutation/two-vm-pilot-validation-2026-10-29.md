# Validação do piloto e limpeza da branch — 29/10/2026

**HTTPX/Python e Commons CSV/Java foram coletados, aceitos e restaurados.**
O resultado cobre os SHAs, comandos e adaptações configurados para esse par.
Não qualifica automaticamente os demais repositórios.

## Resultado

| Projeto | Ferramenta | Condições independentes | Repetições oficiais | Aceite |
|---|---|---:|---:|---|
| HTTPX | Cosmic Ray 8.7.0 | 5 | 15 | `accepted`, sem avisos |
| Commons CSV | PIT 1.24.0 | 4 | 12 | `accepted`, com avisos de consenso |

A janela 12 do Commons CSV referencia 9, sem outra medição. `full` e `3` não
têm estabilidade estrita, mas não há conflitos de classificação conclusiva.
Cada condição canônica conserva oito inconclusivos. Divergências e estados
originais `unstable` permanecem visíveis. A aceitação segue as políticas fixas
`automatic-decisions-v1` e `conclusive-consensus-v1`, sem intervenção manual.

Os workers publicaram `finished`, execução `completed`, pacote `official`,
arquivo `verified`, limpeza `completed` e remoção da imagem final criada.
As duas EC2 pararam automaticamente ao terminar suas filas, preservando EBS.
O resultado foi confirmado nos registros S3 e na API EC2.

Os pacotes completos estão na [coleção científica](../../../data/experiments/mutation/README.md):

| Projeto | Pacote com manifesto | Manifesto SHA-256 |
|---|---:|---|
| HTTPX | 174.398.329 bytes | `c8c78712a040d559da3638525f33fa2ed76e1b11562254ef7bad097464ee434d` |
| Commons CSV | 526.130.289 bytes | `44ce091df441d58fc67ed8e868c5a4e7515d1925cdc2c0bacd2de16915402d3e` |

Ler primeiro README, resumo, decisão e métricas. O manifesto extenso é um
inventário para verificação automática. `evidence.tar.gz` contém dados nativos;
`reproduction.tar.gz` conserva Git bundle, imagem, controlador e entradas.
Os arquivos compactados usam Git LFS; metadados e recibos preservam seus bytes.

## Importação e restauração reais

`batch fetch` importou os dois pacotes, sem pendências, verificando arquivos e
catálogo. A reimportação local retornou os mesmos destinos e conservou o
catálogo. Nenhum arquivo selado foi alterado.

A restauração usou as próprias VMs Ubuntu e os caminhos absolutos originais,
que estavam livres após a limpeza. Recuperou S3 por instance profile, carregou
a imagem, reconstruiu Git e auditou com o controlador arquivado. Não chamou
`prepare`, `collect` nem executou mutação novamente. Ambos os recibos retornaram:

```json
{"state":"verified","scientific_acceptance":"accepted","evidence_unchanged":true}
```

Relatório, resumo, métricas, decisões e inventário nativo coincidiram com os
originais. O controlador executado e restaurado foi
`7895228eeb162900c696d57d6a39d7ae60c84dff5c488410f615f4cc1ce917f3`.
Os [recibos e vínculos SHA-256](../../../data/experiments/mutation-validation/mutation-pilot-2026-10-28/README.md)
ficam fora dos pacotes. As VMs foram novamente paradas após auditoria e testes.

## Verificação técnica

A suíte padrão em uma cópia isolada Linux executou **349 testes: 330 aprovados,
19 nativos opcionais ignorados, zero falhas e erros**. O recibo JSON confere
contagem descoberta/executada; o log remoto completo foi recuperado por SCP.
Os 19 casos ignorados não são apresentados como execução nativa. Nesta rodada,
a prova nativa é a coleta real e a restauração do par. O gate técnico de 14
casos registrado em 24/10 não foi reexecutado.

A primeira cópia de testes estava sem marcador Git, uma especificação externa
ao componente e `wheel` no Python base. Os pré-requisitos foram corrigidos sem
mudar a implementação. Uma saída SSH intermediária ficou sem o resumo final;
por isso a rodada final usa contagem JSON explícita. Logs ficam no controle
local `qualification-artifacts/two-vm-pilot-restoration-2026-10-29/`.

## Planejamento de fechamento da branch

1. Importar e verificar os dois pacotes completos e recibos S3.
2. Restaurar em Linux e conferir aceite, auditoria e evidência inalterados.
3. Separar coleção científica, fixtures e controles técnicos.
4. Reconciliar exemplos/guias e verificar o componente.
5. Commitar implementação/documentação e depois pacotes/recibos do piloto.
6. Conferir `git status` sem alterações fora da monografia LaTeX.

| Material | Tratamento |
|---|---|
| Controlador, testes, perfis, receitas e exemplos | Versionados como implementação do fluxo |
| Dois pacotes científicos e recibos reais | Versionados; arquivos compactados em Git LFS |
| Pequenos registros técnicos | Organizados em `data/experiments/mutation-validation/` |
| Fixtures antes misturadas à coleção | Retiradas da coleção; evidências locais conservadas fora da publicação |
| Harnesses históricos locais | Mantidos nos caminhos antigos e ignorados; exemplos publicados usam receitas portáveis |
| Duas prévias substituídas e três imagens de fixtures antigas | Cópias redundantes removidas; metadados e evidências nativas mantidos |
| Temporários LFS antigos e sem handles abertos | Removidos somente de `.git/lfs/tmp`; objetos LFS preservados |
| `docs/monograph/` | Conteúdo preservado por hash, fora do índice e dos commits |

As cópias redundantes ocupavam aproximadamente 1,3 GB; os temporários LFS,
mais de 6 GB ao longo das operações interrompidas. Nenhum pacote científico, evidência nativa histórica ou arquivo
da monografia foi apagado. O catálogo conserva somente os dois pacotes reais.
Os registros detalhados da limpeza ficam em `qualification-artifacts/branch-cleanup-2026-10-29/`.

Os bytes do controlador usam `-text` no Git para que Windows/Linux não alterem
sua identidade apenas por CRLF/LF. O conteúdo staged deve reproduzir o digest
do piloto. Isso não muda código, métricas ou decisões dos pacotes arquivados.
Não se usa `git add .`; a monografia permanece visível, sem ser ignorada.
Publicação remota dos commits é posterior e separada deste fechamento.

## Próxima etapa da pesquisa

Preparar configurações dos repositórios restantes: SHA, produção elegível,
contexto da imagem, suíte e referência individual da triagem. Distribuir entre
as duas filas com os mesmos critérios automáticos e três repetições. Usar saldo
atualizado e tempos/memória observados para dimensionar os lotes; o piloto não
garante a viabilidade de todos os candidatos. Não é preciso repetir este par
para validar novamente importação ou restauração.
