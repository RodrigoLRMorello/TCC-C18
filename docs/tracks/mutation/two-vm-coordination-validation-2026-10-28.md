# Validação técnica do coordenador — 28/10/2026

Implementação concluída com provas controladas. Não foram criadas instâncias,
funções IAM ou regras de rede, nem executado um novo candidato científico.
O piloto com duas EC2 reais permanece pendente.

## Resultado da versão entregue

| Verificação | Executados | Aprovados | Ignorados | Falhas/erros |
|---|---:|---:|---:|---:|
| Suíte padrão completa em Linux | 349 | 330 | 19 | 0 |
| Coordenador/insumos do operador Windows | 33 | 21 | 12 | 0 |
| Cliente S3 no Windows | 6 | 6 | 0 | 0 |

As linhas se sobrepõem: testes focados também integram a suíte completa.
Não somar como casos distintos. Os 19 ignorados no Linux exigem evidência
nativa, ferramentas ou Git LFS não fornecidos ao contêiner de validação.
No Windows, 10 casos do worker e dois casos de shell/tar são exclusivos de
Linux e foram ignorados; isso não declara suporte a workers Windows.

SHA-256 do controlador entregue e verificado sem mudanças durante a suíte:

```text
7895228eeb162900c696d57d6a39d7ae60c84dff5c488410f615f4cc1ce917f3
```

O [recibo estruturado](../../../data/experiments/mutation-validation/coordinator-2026-10-28/validation.json)
preserva contagens, limites e hashes dos registros brutos. A suíte Linux levou
193,43 segundos. Esse tempo é da validação do software, não de uma campanha
de mutação em repositórios reais.

## O que foi comprovado

- Duas chamadas de disparo executam concorrentemente, com barreira de teste
  exigindo a presença das duas threads. Uma falha não cancela o outro disparo.
- Plano e insumos são congelados sem checkout local dos alvos ou inclusão da
  chave SSH. Mudanças exigem outra identidade de lote. Código e receitas do
  host são instaláveis fora do checkout e conservam o hash do controlador.
- Um sinal antigo não autoriza novo disparo. A trava exclusiva rejeita
  concorrência; a segunda invocação do worker testada não repete tarefas nem
  solicita outra parada do host.
- O worker percorre o núcleo real de baseline, qualificação, execução,
  relatório e decisão automática com fixtures Java e Python. Somente as
  fronteiras Docker/ferramentas nativas e AWS são substituídas.
- Pacotes reais dessas fixtures passam pelo transporte S3 em memória e pelo
  importador canônico. Importação repetida preserva pacote e catálogo.
- Falha persistente de upload reutiliza o pacote e não chama mutação outra
  vez; conserva workspace e imagem. Falta conhecida de permissão S3 no início
  impede iniciar a medição, sem inventar uma decisão científica.
- Diagnóstico arquivado não reprova automaticamente a fila. Se faltar imagem
  capturada, a tentativa permanece no EBS; a próxima tarefa pode avançar se
  houver espaço. Falha de arquivamento pausa antes de iniciar outro projeto.
- Limpeza recusa diretórios fora da identidade exata. Imagens preexistentes
  ou com tags são conservadas; remoção de imagem nova não usa força.
- Heartbeat fica fora da captura e limita a cauda a 64 KiB. Aceite e
  arquivamento têm contagens separadas; sinal desatualizado é observacional.
- Criação EC2 usa parâmetros explícitos, token determinístico, IMDSv2,
  EBS criptografado e comportamento `stop`. Conferência de fingerprint por
  console autenticado rejeita uma chave de rede divergente, em teste simulado.
- As filas finalizadas/pausadas solicitam o comando exato de shutdown. Esse
  teste substitui a chamada do sistema; não desligou uma VM real.

Os testes de instalação constroem e instalam um wheel em diretório temporário,
sem índice de rede, e congelam um lote fora do checkout. Há também conferência
da extração por `tar` e da sintaxe dos scripts de disparo. As receitas Bash
passaram por `bash -n`; nenhum bootstrap foi executado no computador operador.

Também foram materializadas as quatro receitas em um repositório Git isolado,
com `core.autocrlf=true`, sem commits. Staging e checkout preservaram os bytes
LF exatos, graças à regra específica em `.gitattributes`. A prova não usou o
índice do projeto; os controles estão em `lf-proof/validation.json`.

## Evidência e reprodução da validação

Registro local final:

```text
qualification-artifacts/two-vm-coordination-2026-10-28/
  validate.py
  attempt-6/
    source/                     # snapshot dos fontes testados
    setup.json                  # imagem e isolamento do contêiner
    validation/validation.json
    validation/tests.log
  windows-batch.log
  windows-s3.log
  shell-syntax.json
```

Essa pasta é ignorada pelo Git; o recibo estruturado e este relatório são
versionáveis. Os checkpoints anteriores ficam separados e não substituem o
resultado final. A imagem local foi
`tcc-mutation-validation-controller:20261024-buildx`; o contêiner não recebeu
credenciais AWS nem o socket Docker do host. Metadados Git originais foram
montados somente para leitura. Fontes e temporários ficaram em volume Linux
executável, conforme o padrão das validações anteriores.

Com dependências de teste já disponíveis, executar na pasta da ferramenta:

```sh
python -B -m unittest discover -s tests -p 'test_batch*.py' -v
python -B -m unittest discover -s tests -p test_aws_s3.py -v
python -B -m unittest discover -s tests -v
```

No Windows, temporários e permissões de hard link precisam ser compatíveis
com os testes de evidência imutável. A versão final foi validada em Linux
para o worker e separadamente em Windows para o operador.

## Limites e próximo passo

Não houve prova real de IAM, criação/início simultâneo de EC2, bootstrap em
Ubuntu novo, autenticação SSH ou parada efetiva pelo sistema operacional.
A [prova real S3 anterior](s3-live-validation-2026-10-25.md) validou outro
controlador e o perfil do operador; ela não valida as funções dos novos hosts.
Também não houve nova coleta nativa PIT/Cosmic Ray nesta etapa.

Preencher os parâmetros reais do lote e dos acessos, preparar os harnesses
construíveis e executar um piloto com um Java e um Python. Medir espaço,
memória, duração, sobrecarga de acompanhamento e custo antes do lote completo.
Recuperar e restaurar os pacotes do piloto e verificar as duas instâncias em
`stopped`, sem volumes apagados. A AWS documenta o
[comportamento de shutdown](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Using_ChangingInstanceInitiatedShutdownBehavior.html);
o parâmetro `stop` é condição da implantação, não resultado já observado nesta prova.

Ver o [guia operacional](two-vm-coordination-pt-br.md) e a
[especificação](two-vm-coordination-spec-pt-br.md).
