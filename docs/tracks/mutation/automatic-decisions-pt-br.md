# Decisões automáticas

O fluxo possui um único caminho de decisão. Não exige aprovação manual,
responsável atribuído, escore mínimo ou configuração de políticas por projeto.

A prontidão verifica triagem individual (`screening_reference` e a URL exata em
`screening_record`), baseline completa, configuração congelada e qualificação
nativa. A decisão é registrada em `decisions/collection.json`.

O aceite verifica uma execução completa por condição distinta e reconcilia
configuração, escopos, duração, contagens e identidades com os artefatos nativos.
`decisions/acceptance.json` registra aceito/bloqueado, motivos, avisos e os hashes
das evidências. Os recibos são reproduzíveis e não substituem os resultados.

Timeouts e erros individuais permanecem registrados e geram avisos; não são
convertidos em mortos. Falhas estruturais, tentativas incompletas e evidências
inconsistentes bloqueiam a coleta. O arquivamento tem estado próprio: falha no
transporte não altera uma decisão científica já emitida.

O protocolo, a configuração e o controlador arquivados documentam os critérios
aplicados. Não existe um arquivo adicional de política para selecionar variantes.
