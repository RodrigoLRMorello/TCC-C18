# Operadores de mutação

A seleção fixa contém 20 operadores do Cosmic Ray 8.7.0 e 11 mutadores do PIT
1.24.0. As listas completas, famílias e identidades nativas estão em
[`cosmic-ray.json`](../../../tools/mutation-analysis/mutation_analysis/profiles/cosmic-ray.json)
e [`pit.json`](../../../tools/mutation-analysis/mutation_analysis/profiles/pit.json).
Configuração, filtros e leitores consomem esses mesmos arquivos.

| Tipo | Cobertura mantida |
|---|---|
| Comparações | Fronteiras, igualdade e inversão de condições. |
| Lógica | Troca de conectivos e remoção de negação em Python; condições no bytecode Java. |
| Aritmética | Adição/subtração e multiplicação/divisão Python; operações nativas de MATH no Java. |
| Unários | Sinal, negação e incrementos conforme o suporte nativo. |
| Constantes booleanas | Troca de True e False no Python. |
| Retornos e chamadas | Alterações de retornos e remoção de chamadas void no Java. |

Substituições gerais de constantes numéricas não integram a seleção: a escolha
reduz o volume de mutantes preservando os tipos acima. Essa perda de cobertura é
assumida, e os operadores restantes não representam todos os defeitos possíveis.
As linguagens não têm famílias perfeitamente equivalentes.

O perfil é igual em todos os projetos da mesma linguagem e em todas as janelas.
Não há seleção de operadores por sobrevivência, timeout ou conveniência de um
projeto. Ausência de oportunidade é registrada. A qualificação técnica exercita
as transformações nativas e não equivale ao aceite de um repositório real.

Referências: [PIT](https://pitest.org/quickstart/mutators/) e
[Cosmic Ray](https://cosmic-ray.readthedocs.io/en/latest/how-tos/operators.html).
