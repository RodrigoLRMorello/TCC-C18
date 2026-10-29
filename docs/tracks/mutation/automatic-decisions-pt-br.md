# Decisões automáticas da trilha de mutação

Decisão de projeto de 25/10/2026: adotar a opção A com critérios fixos,
priorizando legibilidade e execução sem aprovações por repositório. Não há
campo de responsável, emissor humano ou revisão humana fictícia nas decisões.

## Uso

Na configuração de uma tentativa nova, acrescentar:

```json
{
  "decision_policy": "automatic-decisions-v1",
  "screening_reference": "screening.csv",
  "screening_record": "https://github.com/encode/httpx"
}
```

Esse trecho ilustra somente os campos de decisão: os demais campos de
`PROJECT.json` continuam obrigatórios. Caminhos relativos são resolvidos a
partir da configuração. `screening_record` deve corresponder exatamente ao
campo `url` do CSV informado; não há busca aproximada por nome. São aceitos os
formatos do projeto com vírgula ou ponto e vírgula, inclusive UTF-8 com BOM.
Registros da mesma URL em fontes diferentes não são motivo de reprovação:
todos os correspondentes ficam vinculados pelo hash, junto ao CSV completo.

Não fornecer `research_approval` na modalidade automática. Esse campo continua
disponível para leitura do contrato histórico, sem fallback entre modalidades.
A nova modalidade não fabrica nem reescreve aprovações antigas.

O fluxo continua usando os comandos existentes:

```sh
mutation-analysis validate --config PROJECT.json
mutation-analysis scopes --config PROJECT.json --output OUTPUT
mutation-analysis baseline --config PROJECT.json --output OUTPUT
mutation-analysis qualify --config PROJECT.json --output OUTPUT
mutation-analysis run --config PROJECT.json --output OUTPUT --mode official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode official
```

`qualify` registra a prontidão automaticamente depois da auditoria técnica.
`run` usa essa autorização e mantém as três repetições oficiais. `report`
audita a evidência nativa completa, registra o aceite e publica o resumo com
o estado correspondente. Não é necessário executar um comando de aprovação.
O lançador EC2 usa o mesmo fluxo em `prepare` e `collect`.

## Critérios fixos e significado das decisões

| Etapa | Avança quando | Bloqueia quando |
| --- | --- | --- |
| Prontidão | Triagem individual vinculada, configuração congelada, baseline bem-sucedido e qualificação técnica auditada. | Vínculo essencial ausente, baseline/qualificação incompletos, corrupção ou mudança do contexto congelado. |
| Aceite | Auditoria das execuções canônicas completas e consenso válido conforme o protocolo existente. | Repetição obrigatória ausente, populações incompatíveis, evidência nativa inválida ou resultado inconsistente com essa evidência. |
| Arquivamento | Pacote íntegro e armazenamento confirmado pelo futuro transporte. | Falha de transporte impede limpeza e exige novo envio; não muda o resultado científico. |

A política é uma definição curta no código, identificada por versão. Não há
limiar mínimo de escore, taxa máxima de conflitos/inconclusivos, perfis de
rigor por projeto ou linguagem de regras configuráveis. A seleção dos
candidatos e os comandos/harnesses são inputs explícitos da pesquisa; a
automação não inventa seleção de testes nem reavalia critérios novos de triagem.

Mantém-se `conclusive-consensus-v1`:

- Um único estado conclusivo observado, morto ou sobrevivente, pode prevalecer
  sobre timeout/erro nas outras repetições.
- Conflito morto/sobrevivente afeta a classificação daquele mutante, que fica
  fora do escore; não reprova automaticamente a coleta inteira.
- Casos apenas timeout/erro ficam inconclusivos e fora do escore.
- Escore zero ou indefinido, recuperações e instabilidade tolerada permanecem
  visíveis. Não se exige resultado favorável à hipótese para aceitar a coleta.

As observações brutas, a estabilidade estrita, as três durações e os motivos
de cada classificação continuam preservados. As populações precisam conter
as mesmas identidades, mas os status não precisam ser idênticos. A política
não transforma uma execução interrompida em repetição completa.

## Artefatos e leitura

```text
OUTPUT/<project-id>/
  decisions/
    policy.json
    collection.json
    acceptance.json
  report.json
  report.md
  summary.json
```

`policy.json` preserva a regra fixa. `collection.json` registra
`ready-for-collection` ou `blocked`; `acceptance.json`, `accepted` ou `blocked`.
Os recibos têm identidade, hashes, motivos e, no aceite, ressalvas por condição.
São imutáveis e determinísticos: reavaliação idêntica é idempotente; alterações
exigem uma tentativa nova. Os horários das execuções permanecem nos recibos
nativos e controles, sem acrescentar um relógio artificial às decisões.

Ler primeiro `summary.json`: seu campo `acceptance` mostra estado, política,
caminho da decisão e ressalvas. Logs, XML, SQLite e dumps continuam necessários
para auditoria e ficam nos arquivos compactados do pacote.

`corpus` consolida decisões por candidato. Na modalidade automática, a ausência
de outra linguagem não impede executar projetos válidos. A saída registra
`language_coverage_complete` e as listas por linguagem separadamente: prontidão
operacional não afirma completude científica de todo o corpus.

## Reprodução e limites

Pacotes automáticos usam o schema 2. Preservam política, decisões, CSV,
configuração, Git, controlador, imagem e evidências nativas. A verificação de
transporte confere bytes; a restauração reaudita a evidência e confere a decisão
com o controlador arquivado. O aceite no pacote é uma cópia verificável da
decisão anterior, não uma nova aprovação criada pelo empacotador.

Pacotes históricos do schema 1 continuam legíveis e mantêm
`scientific_acceptance=not-evaluated`. Diagnósticos continuam sem aceite oficial,
mesmo quando preservam informações úteis. Não modificar os hashes históricos
para fazê-los coincidir com o controlador novo.

Falhas anteriores à configuração/baseline ainda conservam os controles e logs
disponíveis. Uma decisão não substitui evidência ausente. S3, provisão de duas
VMs, publicação de arquivos grandes e limpeza após confirmação do arquivamento
continuam como integrações posteriores.

Referências: [validação](automatic-decisions-validation-2026-10-25.md),
[plano](automatic-decisions-plan-pt-br.md),
[protocolo](protocol-proposal-pt-br.md) e
[pacotes reproduzíveis](reproducibility-pt-br.md).
