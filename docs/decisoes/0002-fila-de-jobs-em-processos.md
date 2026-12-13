# 0002. Jobs em ProcessPoolExecutor com Manager para progresso e cancelamento

**Contexto.** O rastreamento de um vídeo de 5 minutos leva dezenas de segundos de CPU. Rodá-lo na thread da requisição travaria o servidor e impediria cancelamento e progresso.

**Decisão.** Usar `ProcessPoolExecutor` (contexto `spawn`, igual no Windows e no Linux) atrás da porta `JobQueue`. Progresso e cancelamento usam dicionários de um `multiprocessing.Manager`. Os handlers recebem um payload serializável e reconstroem suas dependências a partir dele. O progresso chega ao navegador por Server-Sent Events, com consulta periódica como reserva.

**Consequências.** A API nunca bloqueia e o cancelamento funciona tanto na fila quanto durante a execução. O estado dos jobs fica em memória: após reiniciar, análises interrompidas são marcadas como falhas e preparações de vídeo são reenfileiradas. Para várias instâncias, a troca é por Celery ou RQ com o mesmo contrato de handler.
