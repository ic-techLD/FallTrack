# Segurança

## Modelo de ameaças resumido

**Contexto atual**: aplicação local, um único usuário, servidor ouvindo só em `127.0.0.1`. O principal risco é um **arquivo de vídeo malicioso ou malformado** (vindo da internet, de um colega). Um segundo risco são **sites abertos no mesmo navegador** tentando falar com a API local (CSRF, DNS rebinding).

| Ativo | Ameaça | Mitigação |
|---|---|---|
| Máquina do usuário | arquivo malformado explorando o decodificador | assinatura verificada antes do ffprobe; ffprobe e ffmpeg em subprocesso com tempo limite e, em POSIX, limite de memória; processamento em processo separado |
| Disco | path traversal pelo nome do arquivo | o nome enviado nunca vira caminho: arquivos usam UUID; chaves de armazenamento validadas por expressão regular e conferidas contra a pasta raiz |
| Disponibilidade | upload gigante, muitos jobs, vídeos longos | limite de tamanho aplicado durante o streaming, limite de duração, resolução e FPS, fila com capacidade máxima, tempo limite por job, rate limiting, limpeza periódica |
| Interface | XSS por nomes de análise ou de arquivo | React escapa todo texto; regra de lint proíbe `dangerouslySetInnerHTML` e `innerHTML`; CSP sem scripts inline |
| API local | requisições de outros sites (CSRF) e DNS rebinding | CORS restrito à origem do frontend; rotas de escrita exigem `application/json` ou `application/octet-stream`, tipos que forçam preflight CORS; o cabeçalho `Host` precisa estar em `FALLTRACK_ALLOWED_HOSTS` |
| Informação interna | vazamento de detalhes em erros | mensagens genéricas ao cliente; detalhes e saída das ferramentas só nos logs, com identificador de requisição |

## Controles implementados

### Upload (`api/uploads.py`, `application/videos.py`, `application/file_signature.py`)

- O corpo é gravado em blocos na área temporária. O envio é abortado ao passar de `FALLTRACK_MAX_UPLOAD_MB`, e um `Content-Length` declarado acima do limite é recusado antes da leitura.
- **Tipo real pela assinatura** (magic bytes): ISO-BMFF (MP4/MOV), EBML (WebM/Matroska) ou RIFF/AVI. Extensão e `Content-Type` são ignorados.
- **ffprobe** confirma o contêiner (que precisa bater com a assinatura) e lê duração, resolução, FPS e codec. São recusados: duração acima do limite (300 s), resolução acima de 4096 x 4096 e FPS fora de 5 a 1000.
- O nome original só aparece na interface, higienizado: sem diretórios, sem caracteres de controle e com no máximo 120 caracteres.
- Os arquivos ficam em `data/blobs/videos/<uuid>/`, com permissões `0700`/`0600` em Linux e macOS.

### Subprocessos (`infrastructure/security/subprocess_runner.py`)

- Argumentos em lista, `shell=False`, `stdin` fechado e tempo limite obrigatório.
- Limite de memória (`RLIMIT_AS`) em Linux e macOS. No Windows não há equivalente simples e o limite não é aplicado (veja as pendências).
- O ffmpeg é morto por uma thread de vigilância em caso de cancelamento ou tempo excedido.

### Recursos

- `FALLTRACK_MAX_CONCURRENT_JOBS` processos de trabalho e `FALLTRACK_MAX_PENDING_JOBS` na fila. Acima disso a resposta é `429`.
- Tempo limite por job (`FALLTRACK_JOB_TIMEOUT_S`) e limite de memória por processo de trabalho (POSIX).
- Limpeza periódica de temporários, jobs terminados e vídeos enviados que nunca viraram análise.

### HTTP (`api/middleware.py`, `api/errors.py`, `api/rate_limit.py`)

- Rate limiting por cliente: uploads 10/min, criação de jobs 20/min, pré-visualizações 120/min (configuráveis).
- Cabeçalhos: `Content-Security-Policy` (com `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`.
- CORS só para as origens de `FALLTRACK_CORS_ORIGINS`, sem credenciais.
- `TrustedHostMiddleware` com `FALLTRACK_ALLOWED_HOSTS` (padrão `127.0.0.1` e `localhost`) contra DNS rebinding.
- O upload exige `Content-Type: application/octet-stream`; outro site não consegue enviá-lo sem passar pelo preflight CORS.
- Formato de erro único: `{"error": {"code", "message", "request_id", "details"}}`. Erros inesperados viram `500` com mensagem genérica.
- A documentação interativa (`/api/docs`) só existe com `FALLTRACK_ENVIRONMENT=development`.

### Validação de parâmetros (`application/schemas.py`, `application/validation.py`)

- Todos os modelos de entrada rejeitam campos desconhecidos (`extra="forbid"`), valores infinitos e valores fora de faixa.
- Coordenadas, região de interesse, ponto do objeto, pontos de calibração, intervalo de tempo e correções são conferidos contra as dimensões e a duração **reais** do vídeo no servidor.
- IDs nas rotas precisam ter o formato UUID hexadecimal de 32 caracteres.
- Listas de edições têm tamanho máximo.

### Logs

- JSON estruturado com `request_id` e `job_id`. São registrados método, caminho (sem query string), status e duração. Corpo de requisição e conteúdo de arquivos nunca entram nos logs.

## Auditoria de dependências

Executada em 13/12/2026 com `python scripts/dev.py audit`:

| Ferramenta | Resultado |
|---|---|
| `pip-audit` (backend) | nenhuma vulnerabilidade conhecida |
| `npm audit --omit=dev` (frontend, produção) | 0 vulnerabilidades |
| `npm audit` (incluindo dependências de desenvolvimento) | 0 vulnerabilidades |

## Pendências para a fase de hospedagem

1. **HTTPS obrigatório** com proxy reverso (TLS, HSTS) e `FALLTRACK_HOST` atrás do proxy.
2. **Autenticação e autorização**: implementar `current_owner()` com sessão ou token; os registros já têm `owner_id`.
3. **Proteção CSRF** explícita se a autenticação usar cookies.
4. **Armazenamento isolado** por usuário (bucket com prefixo e URLs assinadas) e cota por usuário.
5. **Rate limiting compartilhado** entre instâncias (Redis ou o proxy), em vez do limitador em memória.
6. **Fila externa** (Celery ou RQ) com trabalhadores isolados em contêineres sem rede, com limites de CPU e memória definidos pelo orquestrador (o que também resolve a falta de limite de memória no Windows).
7. **Varredura de malware** opcional nos uploads e retenção de dados definida em política.
8. Revisar a CSP para remover `'unsafe-inline'` de `style-src` (exigido hoje pelo Plotly).
