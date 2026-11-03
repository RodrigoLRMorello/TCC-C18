# Preparação de Spring Framework e pandas

Estado: requisitos inspecionados nas âncoras da campanha. Build, suíte original
e qualificação ainda estão pendentes. Esta etapa amplia a inspeção inicial;
os dois projetos continuam entre os 44 selecionados.

| Projeto | Requisitos confirmados | Trabalho necessário |
|---|---|---|
| Spring Framework | 27 módulos Gradle; wrapper 9.8.2; JDK 25 no ambiente padrão da CI. | Definir os diretórios de produção/classes de todos os módulos e integrar os relatórios PIT sem sobrescrita. |
| pandas | Python 3.11 é um dos ambientes oficiais; Pixi 0.82.1; NumPy 2.2/PyArrow 22 nesse ambiente; compilação Meson/Cython. | Preparar as dependências e extensões compiladas e preservar a suíte original com seus serviços. |

## Spring Framework

A ação de CI executa ./gradlew check antora; a matriz também exercita outras
versões de Java usando JDK 25 para a construção. Assim, a imagem Maven/JDK 21
dos primeiros projetos não representa esse ambiente.

O adaptador Gradle atual configura /output/raw como diretório de relatórios
para cada projeto que aplica PIT. Esse caminho precisa ser integrado ao cenário
multimódulo antes da execução: tarefas de módulos diferentes não podem disputar
o mesmo relatório. O inventário dos 27 módulos está em requirements.json. A
preparação deve confirmar a produção e a suíte de cada módulo, incluindo as
dependências entre eles, antes de produzir uma configuração executável.

## pandas

O ambiente py311 declarado em pixi.toml reúne compilador, dependências opcionais,
testes de rede/clipboard e versões de NumPy/PyArrow. A CI de testes declara
MySQL, PostgreSQL e Moto e executa tanto os testes single_cpu quanto os demais.
O comando simplificado de teste de wheels no pyproject.toml exclui grupos como
slow, network e db; adotá-lo mudaria a seleção em relação à CI de testes.

A imagem precisa disponibilizar as extensões compiladas e garantir que os
arquivos Python importados sejam os do checkout submetido à mutação. Somente
instalar um wheel e apontar o interpretador para outra árvore Python não comprova
essa integração. A verificação dos imports e da suíte será necessária antes de
qualificar Cosmic Ray nesse projeto. O adaptador Python analisa os arquivos .py;
as extensões nativas são dependências do ambiente, conforme o escopo da trilha.

## Evidência preservada

- [requirements.json](requirements.json): âncoras, módulos e requisitos confirmados.
- [inspection-manifest.json](inspection-manifest.json): caminhos, URLs e hashes.
- [inspection.tar.gz](inspection.tar.gz): 11 arquivos de construção/CI compactados.

Seis arquivos foram consultados no GitHub nas versões fixadas; cinco vieram da
inspeção inicial já verificada. Os hashes dos 11 membros foram conferidos após
a compactação. As URLs identificam a origem dos conteúdos adicionais; o hash
local permite conferir os bytes preservados. Não foram instaladas dependências
no Windows nem iniciadas VMs para esta inspeção.
