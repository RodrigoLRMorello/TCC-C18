# Mutação em uma instância AWS EC2

Integração em `feat/mutation-aws`.
A execução usa uma instância EC2 Linux com Docker local e o controlador existente em
`tools/mutation-analysis/`. O computador pessoal transfere os insumos, acessa
a VM por SSH e baixa as evidências. Não precisa executar Docker nesse fluxo.

O lançador tem duas fases explícitas:

| Fase | Comandos existentes | Resultado |
| --- | --- | --- |
| `prepare` | `validate`, `scopes`, `baseline`, `qualify` | Ambiente e evidências técnicas novos na VM |
| `collect` | `run --mode official`, `report --mode official` | Três repetições por conjunto distinto e relatório |

Não há execução de `development`. Baseline e qualificação técnica são
pré-requisitos da coleta oficial. A revisão e autorização do responsável
ficam entre as duas fases; a aceitação final exige `corpus` separadamente.
O contrato [mutation-flow-v2](optimized-flow-pt-br.md), as janelas, os operadores,
os timeouts e a auditoria nativa continuam sendo definidos pelo núcleo existente.
O mesmo lançador aceita configurações Python/Cosmic Ray e Java/PIT Maven/Gradle.
Para lotes, fornecer uma configuração por alvo e um diretório de controle novo
por lançamento. A raiz de saída pode conter vários projetos, separados por
`project_id`; cada um exige sua própria preparação e aprovação. Executar os
projetos sequencialmente na VM para evitar disputa de recursos nas medições.

Esta integração foi verificada com testes locais simulados. Instalação,
metadados AWS, execução nativa e coleta oficial ainda precisam ser verificados
na VM. Nenhum recurso é provisionado automaticamente.

## 1. Conta e infraestrutura

Criar uma conta AWS pelo [Free Tier](https://aws.amazon.com/free/). O benefício
para novos clientes não exige vínculo entre a universidade e a Microsoft.
A [FAQ oficial](https://aws.amazon.com/free/free-tier-faqs/) informa US$100
iniciais e até US$100 adicionais mediante atividades elegíveis; o Free plan
termina em seis meses ou quando os créditos acabarem. Confirmar saldo,
prazo e plano efetivos na conta. O programa não garante que todo o corpus
caiba nos créditos. Expirar o Free plan suspende o acesso aos recursos;
recuperação posterior pode exigir mudar para um plano pago.

[AWS Educate](https://aws.amazon.com/education/awseducate/) oferece laboratórios
de aprendizagem. Não presumir que esse cadastro conceda uma instância própria
para executar uma coleta longa. Acesso por AWS Academy depende da instituição
e das regras do laboratório; nenhum crédito institucional foi confirmado.

Há duas alternativas de infraestrutura a decidir antes da coleta real:

| Alternativa | Aplicação | Limitação |
| --- | --- | --- |
| EC2 elegível no Free plan | Testar instalação, preparação e viabilidade com crédito limitado | CPU pode variar e o saldo pode interromper a execução |
| EC2 On-Demand com CPU sustentada em plano pago | Coleta pesada com orçamento aprovado | Pode cobrar além dos créditos; requer escolha explícita do responsável |

A [lista atual de EC2 elegíveis](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html)
inclui `t3.micro`, `t3.small`, `t4g.micro`, `t4g.small`, `c7i-flex.large` e
`m7i-flex.large`. Esta implementação exige x86-64, portanto não aceita T4g/ARM.
T3 utiliza créditos de CPU e o modo Unlimited pode gerar custos adicionais;
Standard pode limitar a CPU quando esses créditos acabam. Créditos de CPU
são diferentes dos créditos monetários da conta.
[Famílias Flex](https://docs.aws.amazon.com/ec2/latest/instancetypes/instance-types.html)
têm CPU de base e capacidade adicional variável: a elegibilidade gratuita
não comprova recursos constantes para comparar tempos entre janelas.
Não assumir que T3 ou Flex reproduzam uma instância de CPU sustentada.

Seguir o [tutorial oficial de criação/conexão EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/tutorial-launch-a-test-ec2-instance.html):

1. Selecionar uma AMI Ubuntu Server **24.04 LTS, x86-64**, de fornecedor
   verificado, sem taxa adicional de software. AMIs Ubuntu usam `ubuntu` no SSH.
2. Escolher região e tipo permitido pela conta, com preço e recursos revisados.
   Usar **On-Demand**; o lançador rejeita Spot. Manter o tipo escolhido durante
   todas as condições e repetições, sem outros projetos simultâneos.
3. Criar/selecionar chave SSH e guardar a chave privada no computador local.
   Configurar security group com TCP 22 somente do IP do operador. Usar uma
   subnet com rota para internet e IPv4 público para os exemplos SSH/SCP.
4. Selecionar EBS persistente, dimensionado para imagens, cópias isoladas e
   evidências. Revisar a política de exclusão do volume ao terminar a instância.
5. Em metadados, habilitar o endpoint HTTP e exigir **IMDSv2**. O controlador
   acessa os metadados no host, sem precisar elevar o hop limit para contêineres.
6. Conferir estimativa de EC2, EBS, IPv4 público e transferência antes de lançar.
   Consultar [preços EC2](https://aws.amazon.com/ec2/pricing/on-demand/).

A primeira integração usa EC2, EBS, rede e SSH. O controlador não requer AWS
CLI, boto3, access keys, perfil IAM, S3, ECR ou AWS Batch. O operador inicia
o processo pela sessão SSH; os resultados ficam no EBS e são baixados por SCP.

Verificar saldo e previsão antes de cada lote; alertas de orçamento não são
um mecanismo de retomada. Não programar parada automática durante uma coleta.
O código não lê saldo, não impõe teto financeiro e não desliga a instância.
Não mudar automaticamente para Paid plan para superar uma restrição.

## 2. Transferir os insumos atuais

Não é necessário publicar `qualification-harnesses/` no Git. Depois do commit
e da publicação de `feat/mutation-aws`, o controlador pode ser obtido na VM:

```bash
git clone --branch feat/mutation-aws --single-branch \
  https://github.com/RodrigoLRMorello/TCC-C18.git ~/tcc-c18
```

O clone não inclui o harness local. Ainda é necessário transferir seu Dockerfile
e `source.tar`, preservando os caminhos usados pela configuração. Como alternativa,
o pacote abaixo transfere o controlador e os insumos juntos, inclusive quando
houver mudanças locais ainda não publicadas.
O exemplo abaixo usa o harness já existente de Werkzeug; outros alvos precisam
dos seus próprios Dockerfiles, contextos e configurações.

No PowerShell, na raiz do TCC:

```powershell
New-Item -ItemType Directory -Force qualification-artifacts/aws-transfer | Out-Null
tar --exclude=__pycache__ --exclude=*.pyc -czf qualification-artifacts/aws-transfer/inputs.tar.gz `
  tools/mutation-analysis/mutation_analysis `
  tools/mutation-analysis/aws `
  tools/mutation-analysis/pyproject.toml `
  data/processed/repository-test-validation-results.csv `
  qualification-harnesses/mutation-werkzeug-2026-10-03/Dockerfile-package-installation `
  qualification-harnesses/mutation-werkzeug-2026-10-03/source.tar
scp -i CAMINHO_DA_CHAVE qualification-artifacts/aws-transfer/inputs.tar.gz ubuntu@IP_DA_VM:inputs.tar.gz
ssh -i CAMINHO_DA_CHAVE ubuntu@IP_DA_VM
```

Substituir chave e IP pelos valores da VM. O pacote contém código, triagem e
insumos de construção da imagem; não contém evidências antigas, `.git`, `.venv`
ou credenciais. O lançador registra o SHA-256 do código e perfis efetivamente
executados, inclusive quando ainda não estão commitados.

## 3. Instalar o ambiente na VM e baixar o alvo

Na sessão SSH:

```bash
mkdir -p ~/tcc-c18
tar -xzf ~/inputs.tar.gz -C ~/tcc-c18
bash ~/tcc-c18/tools/mutation-analysis/aws/bootstrap-vm.sh
exit
```

O bootstrap exige uma VM nova Ubuntu 24.04 x86-64 e usuário com `sudo`.
Instala Git, Python/venv, tmux e Docker Engine pelo repositório oficial.
Se Docker já existir, interrompe para não atualizar um ambiente de experimento.
Não executa nenhum alvo. Reconectar por SSH para efetivar o grupo `docker`.
O procedimento segue a [instalação oficial do Docker no Ubuntu](https://docs.docker.com/engine/install/ubuntu/).

Na nova sessão SSH:

```bash
docker info
mkdir -p ~/mutation-targets
git -c core.autocrlf=false clone https://github.com/pallets/werkzeug.git ~/mutation-targets/werkzeug
git -C ~/mutation-targets/werkzeug checkout --detach 594452f6a4fe4de38a544962fbf04bfc9d37fbc2
python3 -m venv ~/.venvs/tcc-mutation
source ~/.venvs/tcc-mutation/bin/activate
cd ~/tcc-c18/tools/mutation-analysis
cp aws/werkzeug-config.example.json aws/project-aws.json
```

O clone deve ter histórico completo, sem `--depth`. O SHA acima reproduz o
alvo das tentativas anteriores, não seleciona um novo candidato. O arquivo
`source.tar` transferido é insumo do Dockerfile; não substitui o checkout Git
com histórico usado pelo extrator temporal. O executor cria as cópias isoladas
de cada execução a partir desse checkout, como no fluxo local atual.

Revisar `aws/project-aws.json` antes de executar. Mantê-lo nessa pasta
para preservar os caminhos relativos do exemplo; ajustar `/home/ubuntu`
se o usuário da VM for outro. `workers=1` e os timeouts reproduzem a configuração
anterior. Aumentar paralelismo exige outra configuração e nova saída.
O caminho da aprovação é fixado agora, mas o documento só é fornecido depois
da revisão técnica. Nenhuma aprovação é gerada pelo lançador.

O controlador usa apenas a biblioteca padrão e é executado diretamente desse
diretório. Não depende de uma instalação antiga do pacote. A imagem é construída
na VM e seu digest é congelado pelo baseline. O Dockerfile existente usa uma
imagem-base e uma ferramenta de instalação sem digest/versão fixos; uma nova
construção pode produzir outro ambiente. Por isso os recibos e a aprovação
anteriores não são reaproveitados, nem se presume equivalência com o Windows.

## 4. Preparar em uma sessão persistente

Com o venv ativo e no diretório `tools/mutation-analysis`:

```bash
tmux new-session -s mutation-aws
python -B -m mutation_analysis.aws_vm --phase prepare \
  --config aws/project-aws.json \
  --output ../../qualification-artifacts/aws-werkzeug/output \
  --control ../../qualification-artifacts/aws-werkzeug/launch-prepare
```

Desconectar do tmux com `Ctrl+B`, depois `D`, mantém a execução enquanto o
SSH está desconectado. Reconectar com `tmux attach -t mutation-aws`.
Uma queda de SSH não para o trabalho; reinicialização, parada da instância ou falta
de crédito da VM podem interrompê-lo. tmux não retoma uma coleta interrompida.

O processo Python na VM executa os comandos e aguarda cada etapa. Dentro dos
contêineres, Cosmic Ray ou PIT executam os testes. O operador inicia e acompanha
o processo; não é necessário manter o computador pessoal ligado.

Consultar em outra sessão SSH:

```bash
cat ~/tcc-c18/qualification-artifacts/aws-werkzeug/launch-prepare/status.json
tail -n 40 ~/tcc-c18/qualification-artifacts/aws-werkzeug/launch-prepare/qualify.log
```

Cada etapa tem log separado. `status.json` é uma projeção atualizável;
`result.json` é o recibo final imutável do lançamento. As evidências nativas
ficam em `output/werkzeug/`. Revisar `project.lock.json`, `scopes.json`,
`baseline/` e `qualification/decision.json`. `completed` na preparação
significa conclusão técnica; não significa aceitação científica.

O lançador exige Linux x86-64 e usa o
[IMDSv2 do EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html).
Obtém um token de sessão de 60 segundos via PUT e o usa para ler o documento
de identidade e a modalidade On-Demand. Bypassa proxies, bloqueia redirecionamentos
e não faz fallback para IMDSv1. O token fica somente em memória.
Guarda região, zona, tipo, ID da instância, AMI, arquitetura e modalidade,
mais kernel, Python, CPU e daemon Docker em `aws-vm.json`. Não solicita
credenciais IAM nem grava account ID, IP privado ou o documento integral.
Docker precisa usar um socket Unix local na própria instância.

## 5. Autorizar e executar a coleta oficial

Fornecer a aprovação externa depois de revisar as evidências novas da VM,
seguindo o formato do [README operacional](../../../tools/mutation-analysis/README.md)
e do [fluxo otimizado](optimized-flow-pt-br.md): `schema_version=2`,
`purpose="collection"`, vínculo individual à triagem, SHA, digest da imagem,
configuração, `mutation_argv`, `workers` e digest da decisão técnica.
Copiar o documento para
`~/tcc-c18/qualification-artifacts/aws-werkzeug/research-approval.json`.
Não editar os recibos para acomodar uma aprovação antiga.

Na sessão tmux, com o mesmo venv e diretório:

```bash
python -B -m mutation_analysis.aws_vm --phase collect \
  --config aws/project-aws.json \
  --output ../../qualification-artifacts/aws-werkzeug/output \
  --control ../../qualification-artifacts/aws-werkzeug/launch-collect
```

A coleta reutiliza a verificação oficial do núcleo e bloqueia se instância, AMI, tipo,
daemon, kernel, Python ou controlador diferirem da preparação. Não atualizar
o host, reconstruir a imagem, redimensionar a VM ou alterar comandos durante
as condições. Configuração, código e aprovação são conferidos entre etapas;
os inputs e recibos nativos continuam sendo auditados pelo núcleo.

Qualquer falha interrompe a sequência e conserva logs e saídas. O diretório
de controle não pode ser reutilizado. Se já existir uma tentativa oficial,
mesmo parcial, o lançador não a retoma: preservar essa saída e iniciar outra
preparação com uma raiz nova, seguida de nova revisão/aprovação.

## 6. Recuperar resultados e encerrar recursos

Ao concluir, o relatório é `output/werkzeug/report.json` e `report.md`, com
evidências por condição e repetição. `launch-collect/result.json` descreve
o término do lançador. Para aceitação científica, executar `corpus` na VM
com a lista de configurações efetivamente fornecida pelo responsável, antes
de desmontar o ambiente. O lançador não inventa essa lista nem aceita candidatos.

No PowerShell local, baixar toda a tentativa para um destino novo:

```powershell
scp -i CAMINHO_DA_CHAVE -r ubuntu@IP_DA_VM:tcc-c18/qualification-artifacts/aws-werkzeug qualification-artifacts/aws-werkzeug-download-01
```

Preservar também o pacote de insumos e a configuração usada. Os recibos
contêm caminhos absolutos da VM: não convertê-los para Windows. O relatório
pode ser lido localmente; auditorias que dependem desses caminhos devem ser
executadas na VM com o ambiente original. Não commitar SQLite, dumps, logs,
tentativas, arquivos de aprovação ou harnesses.

Depois de verificar a recuperação, usar **Stop instance** no console EC2.
Parar uma instância com raiz EBS interrompe a cobrança de computação, mas EBS,
snapshots e Elastic IPs podem continuar gerando custos. Consultar os
[estados e cobranças EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html).
O IPv4 público automático pode mudar ao iniciar novamente a instância.
Se não for reutilizar, usar **Terminate instance** depois de preservar os
insumos e evidências; o volume raiz normalmente é apagado por essa ação.
Revisar e remover separadamente recursos remanescentes. Parada e exclusão
são ações manuais nesta versão. Uma execução interrompida não é retomada.

## Verificação local em 10 de outubro de 2026

- `python -B -m unittest discover -s tests -p test_aws_vm.py -v`: 23 testes
  aprovados, com AWS e Docker simulados.
- `bash -n aws/bootstrap-vm.sh`: sintaxe aprovada; a instalação não foi executada.
- Pacote de transferência verificado: 33 entradas, sem caches Python,
  evidências antigas ou diretório `.git`.
- `python -B -m unittest discover -s tests -v`: 230 testes; 215 aprovados,
  13 ignorados por exigirem infraestrutura/evidência nativa explícita e dois
  problemas antigos no guia operacional (`test_report.py`). São as mesmas
  falhas reproduzidas anteriormente usando o README original de `818f6c8`:
  os testes esperam `development`, enquanto o guia anterior já orienta a coleta
  oficial. Essa seção operacional permanece idêntica ao commit de origem.
  A suíte geral ainda não está totalmente verde.

Essas verificações não comprovam funcionamento no EC2 nem qualificam Werkzeug.
A primeira preparação e coleta reais continuam pendentes da conta, VM e revisão
das evidências pelo responsável.
