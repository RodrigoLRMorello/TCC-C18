# Evidência da preparação inicial dos 44 projetos

Foram selecionados os SHAs dos 44 aprovados no corte
2026-10-31T19:41:33+00:00 e inspecionados 167 arquivos de construção/CI, totalizando
1.146.989 bytes de conteúdo. Cada conteúdo corresponde ao SHA de blob obtido na
listagem do repositório nesse commit. Não houve checkout completo no PC, build,
baseline, qualificação, execução de mutantes ou início de EC2.

O [inventário da campanha](../../../../tools/mutation-analysis/projects/campaign-2026-10-31/README.md)
é a entrada principal. Seus estados distinguem inspeção de prontidão para execução.
Os 44 projetos foram mantidos, incluindo o caso Bazel e as quatro observações
de âncoras antigas. A origem da triagem não foi alterada.

| Arquivo | Conteúdo |
|---|---|
| [validation.json](validation.json) | Escopo, contagens, grupos e limites da inspeção. |
| [inspection-manifest.json](inspection-manifest.json) | Inventário SHA-256 dos membros do arquivo compactado. |
| [inspection.tar.gz](inspection.tar.gz) | Manifests originais, CI, listagens, URLs, hashes Git e script de análise. |

O arquivo compactado guarda os documentos em PROJECT/PATH. files.json registra
suas URLs e hashes Git; root-inspection.json e workflow-inspection.json mantêm
as listagens. recipe-inputs.json congela a presença e as âncoras das duas receitas
existentes na inspeção, identificadas pelo commit bbf244e. O replay usa esses
insumos históricos, sem consultar as receitas criadas posteriormente. Os arquivos
não são instruções do controlador e nenhum comando
de workflow de terceiros foi executado nesta etapa.

Para reproduzir a classificação sem rede, extrair o arquivo em um diretório
temporário ignorado e, na raiz do projeto, executar:

```powershell
python CAMINHO-EXTRAIDO/analyze-preparation.py --inspection CAMINHO-EXTRAIDO --check
```

O comando compara o resultado com preparation.json desta revisão, sem gravar
novos dados. A reprodução offline foi executada: 44 projetos, 167 blobs
verificados e 172 membros do arquivo conferidos. Não houve alterações no código
de produção; a suíte de mutação não foi repetida para esta preparação de dados.

O próximo passo é construir os primeiros seis ambientes e executar as
verificações nativas nas âncoras escolhidas. As configurações ainda ausentes dos
modelos de lote não devem ser interpretadas como ambientes prontos.
