# 0006. Upload como corpo bruto da requisição

**Contexto.** Com `multipart/form-data`, o servidor só vê o arquivo depois que o parser grava a parte inteira, o que dificulta abortar uploads grandes cedo. A versão anterior ainda chamava `await file.read()`, carregando tudo na memória.

**Decisão.** `POST /api/v1/videos` recebe o arquivo como corpo `application/octet-stream`, com o nome original no cabeçalho `X-Filename` (codificado em URL, só para exibição). O servidor grava em blocos e aborta ao passar do limite.

**Consequências.** A memória fica constante e o limite é aplicado durante a transferência. A interface usa `XMLHttpRequest` para mostrar o progresso do envio.
