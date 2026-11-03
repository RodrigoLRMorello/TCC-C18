# Compatibilidade de Commons Codec e histórico Git

Foram implementadas duas correções após a primeira preparação dos seis projetos:

- O auditor PIT reconhece o formato Surefire **/*Suffix.java, usado pelo Commons
  Codec como **/*PerformanceTest.java. Continua exigindo a mesma exclusão no POM
  da âncora, na baseline efetiva e nas opções do PIT. Os testes recusam exclusões
  adicionais, removidas ou divergentes. A suíte e o POM do projeto permanecem iguais.
- As consultas Git têm limite fixo de 300 segundos por comando, em lugar de 30.
  O objetivo é comportar a mineração completa de históricos maiores. Permanecem
  o limite de tempo, a propagação da falha e todas as regras de seleção temporal.

Os dois testes novos falham com o controlador anterior. Com a correção, a suíte
Linux terminou com **291 aprovados, 17 opcionais omitidos e nenhuma falha/erro**.
As omissões incluem 16 fixtures nativas opcionais e a prova Git LFS, indisponível
na imagem de testes. Esta suíte não substitui a nova verificação real dos projetos.

O [registro](validation.json) identifica o hash do controlador e a tentativa
nativa nova, attempt-4, de Commons Codec e FastAPI. Os insumos e resultados da
tentativa anterior foram preservados; seus recibos continuam vinculados ao
controlador usado naquele momento. As coletas oficiais farão preparação e
qualificação com o controlador final.

[checks.tar.gz](checks.tar.gz) contém o código testado, o log da suíte completa
e a reprodução dos defeitos no controlador anterior. Os hashes dos membros estão
em validation.json. O código está em mutation_analysis/ e tests/; para reproduzir
a suíte, sobrepor esse conteúdo no componente de um clone separado do projeto
no commit bbf244e e executar em Linux:

```sh
PYTHONPATH=.:tests python -B -m unittest discover -s tests -v
```

Para acompanhar a nova tentativa local:

```powershell
docker logs --tail 30 tcc-first-env-native-4
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' tcc-first-env-native-4
```

Enquanto o estado for running, o código de saída é provisório. Os resultados
ficam em attempt-4 no volume tcc-first-environments-20261031; a fonte testada está
em controller-fixes/repo/tools/mutation-analysis no mesmo volume. A tentativa
utiliza o helper preservado no registro da preparação inicial. Não houve nova
coleta oficial, alteração dos operadores ou início de EC2 nesta etapa.

## Encerramento da tentativa

A tentativa attempt-4 encerrou: Commons Codec concluiu a qualificação; FastAPI
passou pelos escopos e teve 4.731 testes aprovados e uma falha na baseline por
ausência de Git na imagem. [completed-attempt-4.json](completed-attempt-4.json)
registra os dois arquivos de evidência recuperados e seus checksums. O
[registro seguinte](../campaign-launch-2026-11-01/README.md) documenta a inclusão
de Git, a nova tentativa do FastAPI e o lote de quatro projetos preparado.
