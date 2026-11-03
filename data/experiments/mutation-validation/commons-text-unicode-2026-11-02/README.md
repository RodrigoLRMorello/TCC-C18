# Commons Text: leitor Java e qualificação nova

A correção autorizada é restrita ao leitor de pacotes Java. Caracteres de
controle ASCII, exceto CR e LF, podem aparecer como escapes Unicode dentro de
comentários, strings, caracteres e blocos de texto. DEL também é tratado como
controle. Escapes ASCII imprimíveis e CR/LF continuam bloqueados antes de
remover comentários/literais; qualquer escape que permanecer em tokens de
código continua bloqueado. A comparação exata com `SourceFile` e o pacote do
bytecode permanece obrigatória.

A [especificação Java, seções 3.2–3.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.2)
estabelece que escapes Unicode são processados antes da análise de comentários
e literais, e que CR/LF definem as quebras de linha. Por isso não basta remover
strings antes de procurar escapes perigosos. Não foi implementado um tradutor
Unicode geral nem permitido o uso de escapes em declarações de pacote.

Nenhum código de produção do Commons Text foi modificado. Permanecem somente
as três adaptações de teste anteriormente autorizadas, a resolução do hostname
local e o isolamento `--network none`. Os 16 testes de hostname continuam
habilitados. A âncora é `5486450b1c004dd4ac8a390e4a59614f58657906`.

## Validação

- O novo teste reproduziu o bloqueio no leitor anterior; o log foi preservado.
- Os 17 testes de mapeamento Java passaram, incluindo controles seguros,
  escapes estruturais, tokens de código, pacotes divergentes e metadados.
- Os pacotes dos 113 arquivos Java da fonte original foram reconhecidos sem
  erro pelo leitor corrigido.
- A suíte geral Linux passou: 318 casos, 301 aprovados, 17 opcionais omitidos,
  nenhuma falha. As verificações nativas reais desta tentativa são separadas.

O controlador congelado é
`76e64d28241e85db93628b5d3aeb19abff8788e1312dbde03b942cb37e072d85`.
A nova tentativa local usa o volume `tcc-commons-text-unicode-20261102` e a
raiz `preparation-2`, com baseline e qualificação novas. O agente PIT mantém
60 segundos totais por mutante. A decisão nativa, comandos, contagens, imagem
e estado final ficam em [validation.json](validation.json).

A tentativa concluiu com `state: complete` e decisão automática
`ready-for-collection`. A baseline registrou 1.989 testes, zero falhas/erros e
seis omissões. O mapeamento nativo cobre os 113 arquivos de produção. As cinco
enumerações (`full`, `3`, `6`, `9`, `12`) e a amostra PIT passaram com o contrato
de 60 segundos. O checkout original permaneceu limpo. A preparação na VM ainda
deve estabelecer sua própria prontidão antes de coletar.

A amostra executou 221 mutantes: 199 `KILLED`, 19 `SURVIVED`, um `NO_COVERAGE`,
um `TIMED_OUT` e um `MEMORY_ERROR`. Os dois últimos estados permanecem como
alertas nativos, sem conversão para mutantes mortos. O erro de memória foi
reportado no mutante `IncrementsMutator` de `AlphabetConverter.decode`, linha
381; o timeout, em `AlphabetConverter.createConverter`, linha 200. O contêiner
externo terminou com código zero e `OOMKilled=false`; o estado nativo
`MEMORY_ERROR` não comprova OOM do host. Ambos devem ser observados na VM.

## Ocorrência de lançamento preservada

O primeiro lançamento, em `preparation`, construiu a imagem, mas bloqueou na
verificação do contêiner antes de executar testes: seu `TMPDIR` estava no
filesystem privado do controlador e não era visível ao daemon Docker que
materializa os bind mounts. A tentativa seguinte usa um diretório temporário
no volume compartilhado. Não houve reaproveitamento da saída bloqueada,
alteração do executor ou redução da suíte para contornar esse erro operacional.

## Evidência

[commons-text-qualification.tar.gz](commons-text-qualification.tar.gz) preserva
as duas tentativas locais, controles, build contexts, fonte congelada do
controlador, testes, logs, baseline, compilação, mapeamento e verificações PIT.
O inventário interno registra os hashes SHA-256 de cada membro, conferidos após
a recuperação. O arquivo segue a regra Git LFS já existente.

Este registro comprova preparação técnica local. Não representa coleta oficial,
aceitação científica ou preparação na VM. O lote em execução nas EC2 e as
evidências anteriores do Commons Text permanecem preservados. Não houve commits.
