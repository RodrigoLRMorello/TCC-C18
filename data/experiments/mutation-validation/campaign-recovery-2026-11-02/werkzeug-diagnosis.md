# Diagnóstico das falhas de memória do Werkzeug

Este diagnóstico usa as tentativas preservadas nos lotes
`mutation-campaign-ready-2026-11-01-a` e `mutation-python-60s-2026-11-02`,
ambas na âncora `2adaad1ab68312fa46efb07ff072b15b720e2444`. Não houve nova
execução de mutantes ou alteração do repositório analisado.

## Tentativa de 60 segundos

A condição `full` ficou incompleta na sessão 0023, referente a
`src/werkzeug/http.py`. O recibo registra estado `blocked`,
`container_inspection.State.OOMKilled=true`, `native_exit_code=0` e
`timed_out=false`. O processo principal terminar com zero não invalida o
registro de falta de memória: o controlador bloqueou a sessão.

O observador registrou 104 trabalhos finalizados nessa sessão. Dois processos
de teste saíram com `return_code=-9` e `timed_out=false`; ambos terminaram sua
saída durante `tests/sansio/test_request.py::test_cookies`. O Cosmic Ray os
registrou como mortos, mas o encerramento por sinal, associado ao registro OOM,
não demonstra falha de asserção; a coleta não foi aceita.

| Operador | Posição | Job |
|---|---|---|
| `core/ReplaceBinaryOperator_Add_Sub` | `parse_cookie`, linha 1363, coluna 45 | `1f631669e36243428327f1dac6de31c7` |
| `core/ReplaceComparisonOperator_Eq_NotEq` | `parse_cookie`, linha 1363, coluna 50 | `b28ee96fb650458b9da6e41031119a93` |

Os diffs substituem, respectivamente, `+ 1` por `- 1` e `== 0` por `!= 0`
na busca pelo próximo separador. O código original acrescenta pares à lista
`out`. O teste combina os dois cookies na entrada `a=b;a=c`.

Uma simulação **limitada a 20 passos** reproduz o laço com a expressão regular
da fonte congelada: a versão original terminou em três passos, com dois pares;
as duas versões alteradas não terminaram no limite e chegaram a 14 pares.
O roteiro e seu resultado estão em
`qualification-artifacts/campaign-recovery-2026-11-02/werkzeug-bounded-model.py`
e `werkzeug-bounded-model.json`. A simulação sustenta o mecanismo de repetição
e crescimento da lista; não é um replay nativo do pytest, não mede memória e
não identifica qual das duas interrupções corresponde ao evento OOM do Docker.

## Tentativa anterior de 600 segundos

O manifesto do diagnóstico anterior corresponde ao SHA-256 do resultado do
worker; o SHA-256 e tamanho de `evidence.tar.gz` conferem com o manifesto. A
cópia da evidência está em `qualification-artifacts/campaign-recovery-2026-11-02/`.

As condições `full` e `3` ficaram incompletas nas sessões de
`src/werkzeug/datastructures/etag.py`, também com `OOMKilled=true`, código
nativo zero e `timed_out=false`. Em cada sessão houve dois processos `-9`, sem
timeout, em mutações `Add_Sub` e `Eq_NotEq` na linha 314 de `from_header`.
A linha usa o mesmo padrão de busca por separador e a função acumula tags.
Na tentativa de 60 segundos, os dois mutantes correspondentes em `etag.py`
foram registrados como timeout; os dois mutantes de `parse_cookie` acima foram
encerrados antes de o observador registrar timeout.

Esses registros mostram recorrência do esgotamento de memória em mais de uma
tentativa e indicam mutantes que induzem crescimento repetitivo como explicação
plausível. Não há telemetria do pico de RAM nem log do kernel que permita
atribuir com certeza cada encerramento ao OOM killer. A evidência preservada
não autoriza reclassificar esses mutantes como mortos nem retomar a tentativa.
