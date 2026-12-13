# 0003. SQLite para metadados e disco para arquivos

**Contexto.** O histórico precisa reabrir, renomear e apagar análises. Os resultados brutos do rastreamento precisam ser guardados para recalcular sem reprocessar o vídeo.

**Decisão.** Metadados (vídeos e análises, com configurações em JSON validado por Pydantic) ficam em SQLite. Vídeos e rastreamentos ficam em disco sob chaves geradas pela aplicação (`videos/<uuid>/...`, `analyses/<uuid>/track.json`), atrás da porta `BlobStorage`. O rastreamento bruto é guardado em JSON colunar.

**Consequências.** Não há servidor de banco para instalar. O rastreamento de 9000 quadros ocupa cerca de 300 KB. Para hospedar, troca-se por PostgreSQL e armazenamento de objetos sem mudar os casos de uso.
