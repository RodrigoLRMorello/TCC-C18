# Mutação em AWS EC2

O fluxo atual usa duas filas fixas, AWS CLI, SSH e S3. O
[guia do coordenador](two-vm-coordination-pt-br.md) descreve disparo,
acompanhamento e recuperação. O
[piloto real](two-vm-pilot-validation-2026-10-29.md) registra os resultados.

Os clones completos, Docker e ferramentas executam nas VMs. O computador
pessoal guarda configurações e recebe pacotes compactados.

## Fases

| Fase | Operações | Resultado |
|---|---|---|
| `prepare` | `validate`, `scopes`, `baseline`, `qualify` | Ambiente novo e prontidão automática |
| `collect` | `run --mode official`, `report --mode official` | Três repetições por conjunto distinto, relatório e aceite automático |

Cada projeto tem JSON e controles próprios. O contrato
[mutation-flow-v2](optimized-flow-pt-br.md) dispensa coleta intermediária de
desenvolvimento. Com `automatic-decisions-v1`, não há aprovação manual ou
pessoa responsável atribuída. Prontidão e aceite são separados, conforme o
[contrato](automatic-decisions-pt-br.md).

## Host e infraestrutura

- Ubuntu 24.04, x86-64, instância On-Demand e Docker com socket Unix local.
- EBS criptografado, dimensionado para imagens, clones, evidências e pacotes.
- IMDSv2 obrigatório. A identidade é lida no host; os contêineres de mutação
  não precisam receber credenciais IAM.
- SSH limitado à origem do operador, com verificação da chave do servidor.
- Instance profile limitado aos prefixos S3 do lote, sem copiar o perfil AWS
  pessoal ou chaves de acesso.
- Usuário de contêiner compatível com o UID/GID do host, conferido com `id`.
  No piloto ambos eram `1000:1000`, permitindo limpar caches sem root.

Conferir plano, créditos, elegibilidade, cota e preços antes de provisionar.
Não há mudança automática para Paid plan. A capacidade do piloto não garante
memória ou prazo para todos os repositórios.

O coordenador configura shutdown como `stop` e preserva EBS. Não termina
instâncias nem exclui volumes. Os discos continuam armazenados após a parada.
Falhas que impeçam a finalização exigem conferir o estado EC2.

## Insumos portáveis

As configurações e receitas estão em
[`aws/pilot-2026-10-28/`](../../../tools/mutation-analysis/aws/pilot-2026-10-28/README.md).
Os Dockerfiles usam bases públicas fixadas por digest e fontes compactadas
com Git LFS. Executar `git lfs pull` ao preparar outro checkout.

O exemplo individual
[`httpx-config.example.json`](../../../tools/mutation-analysis/aws/httpx-config.example.json)
usa esse contexto portável. Ajustar checkout e UID/GID antes de executar.
Clonar o alvo com histórico completo, sem `--depth`, e fixar o SHA configurado.
As fontes do build não substituem o histórico das janelas temporais.

`qualification-harnesses/` contém tentativas locais históricas, fora da
publicação. As adaptações relevantes estão nas receitas atuais. Os pacotes
preservam controlador, Git bundle, imagem e insumos efetivamente usados.

## Disparo e diagnóstico

Para lotes, usar `batch start`, `batch status`, `batch logs` e `batch fetch`.
O coordenador congela e transfere insumos, prepara o host, executa as fases
e arquiva as tentativas. Os comandos estão no README da configuração.

O lançador individual permanece disponível para diagnóstico:

```sh
python -B -m mutation_analysis.aws_vm --phase prepare --config PROJECT.json --output OUTPUT --control NEW-PREPARE-CONTROL
python -B -m mutation_analysis.aws_vm --phase collect --config PROJECT.json --output OUTPUT --control NEW-COLLECT-CONTROL
```

Esses comandos exigem ambiente preparado, configuração automática e controles
novos. O lançador individual não provisiona nem para a VM; encerramento e
transporte pertencem ao coordenador.

O [bootstrap](../../../tools/mutation-analysis/aws/bootstrap-vm.sh) instala
pré-requisitos numa VM nova, sem atualizar silenciosamente Docker existente.
O bootstrap do lote também instala AWS CLI e permissão local limitada de
shutdown. O coordenador reconecta para efetivar o grupo Docker.

## Preservação e recuperação

O lançador registra identidade EC2, ambiente e controlador em `aws-vm.json`.
Não alterar host, imagem, comandos ou controlador entre preparação e coleta.
Tentativas oficiais parciais não são retomadas: preservar e usar outra
identidade para uma nova execução.

O worker sela o pacote, envia ao S3, relê os bytes e registra o recibo antes
de limpar o workspace. `batch fetch` importa os pacotes; arquivos grandes
usam Git LFS. Consulte o [transporte](s3-transport-pt-br.md) e a
[reprodução](reproducibility-pt-br.md).

`restore` exige Linux compatível e o caminho absoluto original livre.
Recria checkout e imagem, depois audita com o controlador arquivado.
Não chama `prepare`, `collect` nem executa mutação novamente. Seus recibos
ficam fora da saída científica e dos pacotes selados.
