# Validação remota Git LFS — 25/10/2026

## Resultado e alcance

Aprovados envio e recuperação de quatro objetos no Git LFS de
`https://github.com/RodrigoLRMorello/TCC-C18.git`, totalizando 68.245.217 bytes.
O consumidor começou com cache LFS vazio e armazenamento separado do produtor.
Todos os tamanhos e SHA-256 coincidiram. O verificador canônico aprovou os dois
pacotes recuperados, incluindo os inventários internos dos arquivos compactados.

Foram reutilizadas as mesmas fixtures da [prova S3](s3-live-validation-2026-10-25.md):

| Pacote | Arquivo | Bytes |
|---|---|---:|
| `s3-validation-2026-10-25/s3-diagnostic-fixture/small-diagnostic-1` | `evidence.tar.gz` | 149 |
| Mesmo pacote diagnóstico | `reproduction.tar.gz` | 122.260 |
| `native-fixtures/native-python-package-fixture/python-attempt-1` | `evidence.tar.gz` | 215.669 |
| Mesma fixture Python nativa | `reproduction.tar.gz` | 67.907.139 |

O [recibo legível por máquina](../../../data/experiments/mutation-validation/transport-2026-10-25/lfs-validation.json)
preserva OIDs completos, hashes dos manifestos, versão da ferramenta, resultado
e hashes dos controles locais. Os pacotes originais permaneceram intactos.
Não houve nova execução Java/Python nem ingresso dessas fixtures no corpus.

## Procedimento

Foi usado Git LFS 3.4.1 no Windows, sem instalar dependências. A execução está em
`qualification-artifacts/lfs-live-2026-10-25/attempt-1/`; seu controlador é
`qualification-artifacts/lfs-live-2026-10-25/validate.py`. Essa pasta é ignorada
pelo Git. O recibo acima e este documento ficam fora dos pacotes selados.

1. Verificar cada pacote de origem com `verify_package` da implementação atual.
2. Criar dois repositórios Git locais vazios, `producer` e `consumer`, com o
   remoto acima e `lfs.storage` apontando para a própria `.git/lfs` de cada um.
3. Copiar `.gitattributes`, ativar `core.autocrlf=true` e instalar os filtros
   apenas nesses repositórios. Confirmar com `git check-attr filter -- PATH`
   que cada arquivo compactado recebe `filter: lfs`.
4. No produtor, executar `git lfs clean PATH`, fornecendo os bytes do arquivo
   pela entrada padrão e salvando a saída como ponteiro. Conferir versão,
   `oid sha256` e `size` contra o arquivo original.
5. Executar `git lfs push --object-id origin OID1 OID2 OID3 OID4` no produtor.
   OIDs exatos estão no recibo. O envio retornou código zero e `4/4` objetos.
6. Confirmar que o cache consumidor está vazio. Para cada ponteiro, executar
   `git lfs smudge PATH` no consumidor, com o ponteiro na entrada padrão e a
   saída binária gravada no arquivo de destino. Os quatro downloads retornaram
   código zero. Usar subprocessos com arquivos binários evita conversões pelo
   pipeline textual do PowerShell.
7. Comparar SHA-256 e tamanho dos arquivos recuperados. Copiar os documentos
   pequenos do pacote original preservando bytes e executar `verify_package`
   sobre cada pacote recuperado. Comparar também todos os seus arquivos.
8. Comparar HEAD, referências e SHA-256 do índice do projeto antes e depois.
   Todos permaneceram iguais. Não foi criado ou publicado commit nem branch.

O recibo identifica o harness e os registros brutos por SHA-256. Os logs e os
dois caches ficaram preservados localmente; não é necessário versionar cópias
dos mesmos objetos para registrar esta prova.

## Limites e próximo passo

Esta prova demonstra autenticação e transferência real dos objetos LFS. Os
documentos pequenos foram copiados localmente; ponteiros, manifestos e demais
metadados ainda precisam integrar um commit publicado para permitir recuperar
a coleção por um clone comum. O comando de envio por OID não substitui esse
commit nem constitui a publicação acadêmica definitiva. A regra do projeto
exige pedido explícito para fazer commits.

Não foram medidas cotas disponíveis, custos efetivos ou capacidade para todos
os futuros repositórios. A prova local anterior cobre filtros e recuperação
via índice; esta prova cobre o servidor remoto. Nenhuma delas demonstra a
recuperação da futura coleção completa por um clone limpo.

A próxima etapa do planejamento operacional é preparar a coordenação de duas
VMs, validar suas credenciais e ambientes e executar um lote piloto Java/Python.
A publicação versionada da coleção deve incluir seus metadados e uma prova
por clone limpo antes de ser considerada concluída.
