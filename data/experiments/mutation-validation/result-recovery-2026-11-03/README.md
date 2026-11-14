# Recuperação dos resultados de Jinja e Werkzeug

Os pacotes oficiais aceitos foram verificados e auditados em um volume Linux
dedicado, sem executar novamente mutantes. Jinja já estava no catálogo local;
Werkzeug foi importado para a coleção e o recibo S3 foi preservado em
`data/experiments/mutation-transfers/mutation-werkzeug-30s-2026-11-02/`.

Os recibos [Jinja](jinja-restoration.json) e [Werkzeug](werkzeug-restoration.json)
registram `state=verified`, `evidence_unchanged=true` e aceite `accepted`.
O Jinja foi restaurado usando o controlador histórico incluído em seu pacote;
os arquivos de ambos foram copiados para volume Linux com os modos do manifesto.
As restaurações estão no volume Docker `tcc-results-restore-20261103`.

O primeiro fetch do Werkzeug baixou os arquivos, mas a limpeza temporária no
Windows encontrou `WinError 32`. O arquivo ausente foi recuperado do mesmo
prefixo S3; o manifesto foi comparado ao recibo e o pacote inteiro verificado
antes da importação. A pasta temporária residual foi removida após a comparação
dos sete arquivos com o pacote importado por SHA-256.

Os pacotes de HTTPX, Commons CSV e Commons Codec também registram coleta oficial
aceita e as âncoras correspondem à seleção da campanha. Seus controladores e
contratos de timeout permanecem aqueles das execuções originais.
