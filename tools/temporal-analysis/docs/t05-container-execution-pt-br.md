# T05: Execução Isolada em Contêiner — Guia de Revisão

> **Task:** T05 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seção 5).
>
> **Situação:** implementada em 15/09/2026.
>
> **Registro metodológico:** Seção 6 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

As 30 condições do piloto medem **tempo de execução e saída de ferramentas
científicas**. Se uma condição rodar com uma versão diferente de biblioteca, com
o relógio em outro fuso, ou baixando algo da internet no meio da medição, o
número que ela produz não mede a janela temporal: mede o ambiente. A T05 é a
peça que remove essa variação — todo comando do piloto roda dentro de um
contêiner igual ao das outras condições, sem rede e sem privilégios.

A analogia é a sala limpa de um laboratório: o experimento não é confiável
porque o pesquisador prometeu não contaminar a amostra, e sim porque a sala
impede a contaminação. Aqui, o adaptador não *promete* não usar a rede; ele
roda em um contêiner que não tem interface de rede nenhuma.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Processo sem privilégios | `--user` recebe o usuário do manifesto (`1000:1000`); o teste de integração lê `id -u` dentro do contêiner |
| `UTC` e locale fixo | `--env TZ`, `LANG` e `LC_ALL` vêm do ambiente declarado, antes das variáveis da ferramenta |
| Rede desabilitada na execução | `--network none`; o contêiner enxerga apenas `lo` e uma tentativa de sair falha com `Network is unreachable` |
| Somente workspace e saída graváveis | `--read-only` na raiz da imagem; só três montagens existem, e a do filtro é `readonly`. Desde a T10 há também `/tmp` privado em memória (veja §12) |
| Comando usa argv sem shell implícito | O comando é uma lista de argumentos passada direto ao `docker create`; nenhum `sh -c` é montado |
| Duração exclui preparação e coleta | Os instantes vêm de `StartedAt`/`FinishedAt` do próprio runtime, não do relógio do piloto |
| Timeout encerra a tentativa como falha técnica | Estourado o orçamento, o contêiner é morto e `timed_out` chega ao selo da T04 |
| Contêiner removido ao terminar | O `rm --force` está em `finally`, então vale inclusive quando a execução falha |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/oci_executor.py` | O executor: construção de imagem, execução isolada, recibo e remoção |
| `tests/test_oci_executor.py` | Testes de unidade, com um Docker substituto |
| `tests/test_oci_integration.py` | Testes de integração, contra o Docker real |
| `tests/fixtures/oci/fixture.Dockerfile` | Receita mínima usada só pelos testes |
| `docs/t05-container-execution-pt-br.md` | Este guia |

---

## 3. O contêiner que a Seção 5 exige

`_create_arguments` traduz cada exigência do plano em um argumento. Ler essa
função é ler a Seção 5:

```python
arguments = [
    "create",
    "--name", request.container_name,
    "--user", environment["user"],          # sem privilégios
    "--network", environment["network"],    # "none" nas 30 condições
    "--read-only",                          # a imagem não pode ser alterada
    "--tmpfs", TEMPORARY_MOUNT,             # /tmp privado, em memória (T10)
    "--workdir", workdir,
    "--env", f"TZ={environment['timezone']}",
    "--env", f"LANG={environment['locale']}",
    "--env", f"LC_ALL={environment['locale']}",
]
```

Três detalhes que não são óbvios:

- **Os valores vêm do manifesto, não do código.** `user`, `network`, `timezone`
  e `locale` são lidos do ambiente declarado. O executor não tem o direito de
  escolher: ele obedece o documento que a T02 validou. Por isso a qualificação
  pode declarar `network: "bridge"` (o plano permite rede durante a construção
  registrada) sem que exista um caminho especial no código.
- **As variáveis da ferramenta vêm depois.** `TZ`, `LANG` e `LC_ALL` são
  escritas primeiro; as do comando, em seguida, em ordem alfabética. A ordem
  fixa deixa o `attempt.json` comparável entre tentativas.
- **O comando é `argv`.** Os argumentos vão diretamente para o `docker create`,
  sem `sh -c`. Um nome de arquivo com espaço, aspas ou `;` é só um argumento —
  não vira comando novo.

---

## 4. Os três caminhos e os tokens

Dentro do contêiner existem exatamente três caminhos, e eles são fixos:

| Caminho | Origem no hospedeiro | Escrita |
|---|---|---|
| `/workspace/repo` | Cópia descartável do repositório | sim |
| `/workspace/output` | Pasta `raw/` da tentativa | sim |
| `/workspace/filter` | Arquivo de filtro da etapa | **não** (`readonly`) |

O comando declarado no manifesto não escreve caminhos absolutos; ele escreve os
tokens `{repo}`, `{output}` e `{filter}`, que `_replace_tokens` troca pelos
caminhos acima. Isso mantém o manifesto legível e impede que um adaptador
aponte para um lugar fora do contêiner.

**A cópia descartável.** O repositório real do hospedeiro nunca é montado. O
executor copia o repositório para uma pasta temporária, monta a cópia e apaga
tudo ao final:

```python
with tempfile.TemporaryDirectory(prefix="temporal-analysis-") as workspace:
    repository = Path(workspace) / "repo"
    shutil.copytree(request.repository, repository)
```

Uma ferramenta que reescreve arquivos, cria `target/` ou suja o índice do Git
não contamina a próxima condição — a próxima recebe outra cópia limpa.

**A pasta de saída é criada pelo piloto, não pelo runtime.** Se a montagem
apontar para uma pasta inexistente, o Docker a cria como `root`, e a ferramenta
— que roda como `1000` — não consegue escrever nada nela. Por isso
`request.output_folder.mkdir(...)` acontece antes do `create`, e existe um teste
que observa a pasta já existindo no momento da criação do contêiner.

---

## 5. A vida da tentativa

```text
create → start → wait (com orçamento) → [kill, se estourar] → inspect → logs → rm
```

O ponto importante é o `finally`:

```python
try:
    start = docker(["start", request.container_name])
    ...
finally:
    docker(["rm", "--force", request.container_name])
```

Um contêiner que sobra é pior do que um erro: ele segura disco, mantém o nome
ocupado e faz a retomada da T04 acreditar que a tentativa ainda está viva. Com o
`rm` em `finally`, nenhum caminho de saída deixa contêiner para trás — nem o
sucesso, nem a falha ao iniciar, nem o timeout.

**Timeout.** O orçamento do manifesto é aplicado ao `docker wait`. Se ele
estourar, o executor mata o contêiner e espera de novo, com um limite curto, só
para conseguir ler o estado final. O resultado sai com `timed_out=True` e o
código de saída que o runtime registrou (`137`, o sinal de morte). Quem
transforma isso em `technical_failure` é o selo da T04 — o executor apenas
relata o que aconteceu.

**Execução que nem começa.** Se o `docker start` falha, não existe processo
nativo, logo não existe recibo. `ExecutionOutcome.has_receipt` é falso e o
`preserve_execution` grava apenas os logs. Isso separa duas coisas que o plano
trata de modo diferente: a ferramenta rodou e foi mal (tem recibo, tem código de
saída) ou a ferramenta nunca rodou (não tem recibo).

---

## 6. O relógio: de onde vem a duração

A Seção 5 diz que a duração começa quando o comando nativo é invocado e termina
quando ele encerra — excluindo construção da imagem, criação do contêiner,
coleta e validação. O jeito mais simples de medir seria cercar a chamada com
dois `datetime.now()`, mas isso mediria também a criação do contêiner, a cópia
do repositório e a latência do próprio Docker Desktop.

Por isso os instantes vêm do runtime:

```python
STATE_FORMAT = "{{.State.StartedAt}}|{{.State.FinishedAt}}|{{.State.ExitCode}}"
```

São os instantes que o runtime registra ao iniciar e ao encerrar o processo. O
executor só os converte para o formato canônico da T03: o Docker escreve
nanossegundos (`2026-09-16T00:18:24.925339123Z`) e o piloto guarda microssegundos
(`2026-09-16T00:18:24.925339Z`).

Um detalhe que valeu um teste: quando o contêiner não chega a rodar, o Docker
não deixa o campo vazio — ele escreve `0001-01-01T00:00:00Z`. Tratar esse valor
como instante real produziria uma duração de dois mil anos. `_timestamp`
devolve `None` nesse caso, e a ausência do instante é o que faz `has_receipt`
ser falso.

---

## 7. A imagem é identificada pelo digest

O plano manda usar a imagem **pelo digest, nunca só pela tag**. `build_image`
constrói a receita e devolve o digest da imagem construída; `execute` passa esse
digest ao `docker create`.

Um teste de integração mostrou por que a exigência importa — e uma limitação que
vale registrar na monografia. Construir **a mesma receita duas vezes** produz
**identidades diferentes**:

```text
build 1: sha256:12d06ae6...   build 2: sha256:96dbccfa...
```

Investigando as duas imagens, o sistema de arquivos é idêntico (mesma camada,
mesmo `Created`); o que muda é o registro do build que o BuildKit grava na
configuração — e é a configuração que é resumida no identificador. Ou seja:

- o digest **não** é uma função da receita: ele identifica *aquela* imagem
  construída, naquele momento;
- por isso o digest precisa ser **registrado uma vez**, na qualificação, e
  reusado por todas as tentativas — que é exatamente o que o manifesto travado
  da T02 faz;
- reconstruir a tag depois não muda o ambiente de nenhuma tentativa, porque as
  tentativas apontam para o digest antigo, que continua existindo. O teste
  `test_an_execution_pinned_to_a_digest_survives_a_rebuild` prova isso.

A consequência para reprodução em outra máquina: quem quiser repetir o piloto
não vai obter o mesmo digest reconstruindo a receita. A reprodução se apoia na
receita versionada e nas camadas do sistema de arquivos, que são estáveis.

---

## 8. Do recibo ao resultado

`preserve_execution` é a ponte com a T04:

```python
root.write_text(root.relative(folder / STDOUT_LOG), outcome.stdout)
root.write_text(root.relative(folder / STDERR_LOG), outcome.stderr)
if not outcome.has_receipt:
    return None
...
root.write_json(root.relative(folder / RECEIPT_RECORD), receipt, "native-exit")
```

Três garantias vêm de graça por passar pela raiz de artefatos da T04:

1. **Escrita atômica:** um recibo nunca fica pela metade, mesmo se a máquina
   desligar durante a gravação.
2. **Validação antes do disco:** o recibo é validado contra o schema
   `native-exit` da T02; um recibo inválido levanta erro e **não** é gravado.
3. **Caminhos relativos:** `output_paths` guarda caminhos relativos à raiz de
   artefatos, então mover a pasta de artefatos não invalida o recibo.

O `result.json` em si continua sendo responsabilidade da T04 (`build_result`),
que lê o recibo e calcula a duração. A T05 não escreve resultado.

---

## 9. Testes

São duas suítes, com papéis diferentes.

**Unidade (`test_oci_executor.py`, 20 testes).** Um `FakeDocker` substitui a
linha de comando: ele registra as chamadas recebidas e devolve respostas
combinadas. É assim que se testa aquilo que é difícil de observar de fora —
que o `rm` acontece mesmo quando o `start` falha, que o timeout dispara `kill`,
que a cópia do repositório existia no momento do `create` e sumiu depois, que um
recibo inválido não chega ao disco. Rodam em 0,2 s, sem Docker.

**Integração (`test_oci_integration.py`, 15 testes).** Rodam contra o Docker
real e são **puladas** quando nenhum runtime responde, para a suíte continuar
verde em uma máquina sem Docker. Elas provam o que o substituto não pode provar:
que o isolamento existe de fato.

| Prova | Comando dentro do contêiner | O que se observa |
|---|---|---|
| Sem privilégios | `id -u` | imprime `1000` |
| Raiz somente leitura | `touch /forbidden` | falha com `Read-only file system` |
| Pasta temporária | `echo scratch > /tmp/file` | funciona: é o único ponto gravável fora das montagens |
| Sem rede | `ls /sys/class/net` | só existe `lo` |
| Sem rede (tentativa real) | `wget http://1.1.1.1/` | falha com `Network is unreachable` |
| Ambiente declarado | `env` | `TZ=UTC`, `LANG`/`LC_ALL=C.UTF-8` |
| Repositório protegido | `cp file.txt copy-made-inside.txt` | o repositório do hospedeiro continua com um arquivo só |
| Filtro imutável | `cp file.txt /workspace/filter` | falha, e o filtro continua igual |
| Falha preservada | `ls /does-not-exist` | código 1 e mensagem no `stderr` |
| Timeout | `sleep 60` com orçamento de 2 s | `timed_out`, código 137, contêiner ausente do `docker ps --all` |

Nenhum contêiner desses testes tem rede, então nada que eles fazem sai da
máquina — inclusive o `wget`, que não tem por onde sair.

**Verificação por mutação.** 17 mutantes foram introduzidos no executor (tirar
`--read-only`, abrir a rede, montar o repositório real em vez da cópia, não
matar no timeout, aceitar build com falha, tratar `0001-01-01` como instante
real, entre outros). Os 17 foram mortos. Dois deles sobreviveram na primeira
rodada e expuseram falhas dos **testes**, não do código:

- tirar a criação da pasta de saída não quebrava nada, porque nenhum teste
  observava a pasta antes do `create` — daí o teste novo descrito na Seção 4;
- aceitar um build com falha passava despercebido porque o teste falhava pelo
  motivo errado (o digest vazio do substituto disparava o *erro seguinte*) — o
  teste foi separado em dois e passou a exigir a mensagem certa.

---

## 10. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| `docker create` + `start` + `wait` | `docker run` | Separar criação de execução dá o nome do contêiner antes de ele rodar, que é o que a retomada da T04 consulta |
| Instantes do runtime | `datetime.now()` em volta da chamada | A Seção 5 exclui preparação e coleta da duração |
| `ID` local da imagem como digest | `RepoDigests` do registro | O piloto constrói as imagens localmente; imagem local não tem digest de registro enquanto não for publicada |
| `busybox:1.37` na fixture de teste | Imagem própria das trilhas | Teste de executor não deve depender de JDK ou de PyPI; as imagens reais chegam com as tasks de integração |
| Substituto do Docker nos testes de unidade | Só testes de integração | Casos como "o `start` falhou" são difíceis de provocar no Docker real e triviais no substituto |
| Runtime ausente vira "indisponível" | Deixar `FileNotFoundError` subir | Uma máquina sem Docker deve pular os testes, não quebrar a suíte |
| `/tmp` privado em memória (acrescentado na T10) | Deixar a raiz sem ponto gravável | Sem ele uma suíte Python não executa, e uma pasta montada não serve: o arquivo temporário desvinculado que as bibliotecas padrão criam falha nela |

---

## 11. Como verificar

### 11.1. Testes automáticos

```bash
cd tools/temporal-analysis && python -m unittest discover tests -v
```

Com Docker no ar são 158 testes; sem Docker, 15 aparecem como `skipped`.

### 11.2. Ver o isolamento com os próprios olhos

```bash
docker run --rm --user 1000:1000 --network none --read-only busybox:1.37 ls /sys/class/net
```

Deve imprimir apenas `lo`. Trocando `--network none` por `--network bridge`
aparece também `eth0` — é a diferença que o teste de integração observa.

### 11.3. Executar um comando pelo executor

```bash
cd tools/temporal-analysis && python -m unittest tests.test_oci_integration -v
```

A saída mostra, um a um, os nove cenários da tabela da Seção 9.

---

## 12. Limitações e próximos passos

- **O digest não é reproduzível a partir da receita** (Seção 7). Está registrado
  aqui e na Seção 6 do documento de metodologia como ameaça à reprodução
  externa; a mitigação é versionar a receita e registrar o digest no manifesto
  travado.
- **A divergência ainda não é verificada.** O plano diz que "uma divergência de
  digest, usuário, rede, montagem, fuso ou locale invalida a tentativa". O
  executor *aplica* esses valores; conferir o contêiner de fato criado contra o
  manifesto é trabalho do comando `run` (T11).
- **Sem limite de memória ou CPU.** O plano não pede, e fixar um limite mudaria
  a medida de tempo que o piloto quer observar. Fica registrado como fator não
  controlado.
- **A fixture usa `busybox`.** As imagens reais das trilhas Java e Python chegam
  com as tasks de integração (T07 em diante), que vão usar este mesmo executor.
- **`/tmp` privado, acrescentado na T10.** O contêiner recebe
  `--tmpfs /tmp:rw,nosuid,size=1g`: uma pasta em memória, descartada com o
  contêiner, não compartilhada e limitada. Foi necessária porque, com a raiz
  somente leitura e sem ela, uma suíte Python não roda — o executor de testes
  cria arquivos temporários — e porque apontar `TMPDIR` para uma montagem do
  hospedeiro não resolve: o padrão de criar e desvincular o arquivo falha nessas
  montagens. O limite de tamanho não é pedido pelo plano; é um teto para que um
  teste descontrolado não consuma a memória da máquina.
