# Celery: preparação do worker

Em 27/11/2026, por escolha do usuário, `celery/worker` foi selecionado como escopo central; as janelas de 9 e 12 meses são iguais. A fila `python-worker-web-queue-20261127-a` iniciou `celery-worker-diagnostic-20261127-a` na VM i-00543dd997d647adc com `t/unit/worker`, cópia isolada e imagem anterior. Se o diagnóstico passar, `celery-worker-qualification-20261127-a` inicia validação, escopos, baseline e qualificação com um worker e timeout por mutante previamente usado de 300 s. A enumeração anterior apontou 433 mutantes na integral; os resultados atuais estão pendentes. Não há coleta automática.

Consulta: diagnóstico terminou com 804 testes aprovados, 2 ignorados e 40 subtestes em 28,16 s. Baseline e qualificação terminaram com exit_code=0 e collection_decision=ready-for-collection. Foram enumerados 433 mutantes; amostra de 20 teve 14 mortos, 6 sobreviventes e nenhum timeout. Janelas 3/6/9/12: 397/415/424/424 mutantes; 9 e 12 meses são iguais conforme escolha registrada. Coleta oficial e aceite científico pendentes.

Em 29/11/2026, a coleta `celery-worker-no-loops-no-pidbox-test-20261128-a` foi concluída e aceita. A configuração final exclui `celery/worker/loops.py` da mutação e `test_Pidbox_green::test_loop` da suíte. A condição integral teve 410 mutantes, 271 mortos, 138 sobreviventes e um timeout. As janelas de 9 e 12 meses compartilham a medição.

O [pacote oficial importado](../../mutation/celery/celery-worker-no-loops-no-pidbox-test-20261128-a/attempt-1/README.md) preserva a configuração executada em `workspace/config.json`, a imagem e o controlador em `reproduction.tar.gz`. As evidências da qualificação e da coleta estão em `evidence.tar.gz`.
