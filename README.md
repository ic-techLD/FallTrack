# FallTrack

> **Projeto em construção.** A versão atual roda localmente e está pronta para testes; hospedagem, autenticação e empacotamento para celular ainda não foram feitos.

O FallTrack analisa vídeos de objetos em queda. Você envia um vídeo, escolhe o trecho, marca o objeto e uma referência de escala, e a aplicação rastreia o objeto quadro a quadro. Depois ela ajusta modelos físicos e mostra posição, velocidade e aceleração ao longo do tempo, com a trajetória desenhada sobre o vídeo.

Principais recursos:

- Upload de vídeos de até 5 minutos (MP4, MOV, WebM, AVI), validados no servidor.
- Configuração do intervalo, da região de interesse, do objeto (por cor, subtração de fundo ou modelo a partir de um clique), da calibração de escala, da origem, do eixo vertical e da amostragem.
- Processamento em segundo plano, em streaming, com progresso em tempo real e cancelamento.
- Ajuste de queda livre `y = y₀ + v₀t + ½at²` com incerteza dos parâmetros, comparação com g = 9,80665 m/s² e modelos opcionais com arrasto linear e quadrático.
- Métricas (R², RMSE, AIC/BIC, resíduos), detecção de outliers, altura e tempo de queda, velocidade de impacto e trajetória 2D.
- Recálculo imediato, sem reprocessar o vídeo, ao trocar a janela de tempo, o modelo, a suavização, a calibração ou ao excluir e corrigir pontos.
- Player sincronizado com os gráficos e a tabela.
- Exportação em CSV, JSON e PDF, e histórico de análises.

## Requisitos

| Item | Versão | Observação |
|---|---|---|
| Python | 3.12 ou superior | testado com 3.15 |
| Node.js | 20.19 ou superior | testado com 26 |
| FFmpeg | 5.1 ou superior | precisa de `ffmpeg` e `ffprobe` no PATH |
| uv | qualquer recente | o `setup` instala via pip se faltar |

### Instalando o FFmpeg

- **Windows**: `winget install Gyan.FFmpeg` e abra um novo terminal.
- **Linux (Debian/Ubuntu)**: `sudo apt install ffmpeg`. Em outras distribuições, use o gerenciador de pacotes equivalente.

> **Windows com Controle Inteligente de Aplicativos (Smart App Control):** essa política pode bloquear DLLs do Python que o uv baixa sozinho (erro "Uma política de Controle de Aplicativo bloqueou este arquivo"). Use o Python oficial do python.org, que é assinado. O `setup` já prefere o Python instalado no sistema.

## Instalação e execução

Os mesmos comandos funcionam no Windows (PowerShell) e no Linux:

```bash
python scripts/dev.py setup   # instala backend e frontend, cria o .env
python scripts/dev.py dev     # sobe tudo e abre http://127.0.0.1:5173
```

O `dev` sobe o backend (FastAPI em `127.0.0.1:8000`, com recarga automática) e o frontend (Vite em `127.0.0.1:5173`, que repassa `/api` ao backend). Ctrl+C encerra os dois.

Para usar sem o servidor de desenvolvimento do frontend:

```bash
python scripts/dev.py start   # compila a interface e serve tudo em http://127.0.0.1:8000
```

No Linux, use `python3` se `python` não apontar para o Python 3.

### Com Docker

```bash
docker compose up --build     # abre em http://127.0.0.1:8080
```

O contêiner do backend já inclui o FFmpeg. Os dados ficam no volume `falltrack-data`.

### No VS Code

Abra a pasta e use **Terminal > Executar Tarefa > FallTrack: rodar (dev)**. A configuração **Backend (FastAPI com depurador)** permite depurar a API com F5.

## Como usar

1. **Vídeo**: arraste o arquivo. O servidor confere o tipo real, a duração, a resolução e o FPS. Se o codec não tocar no navegador (HEVC ou AVI, por exemplo), uma cópia H.264 é gerada antes de seguir.
2. **Calibração e objeto**: defina o início e o fim da queda, desenhe a região de interesse e clique no objeto. Confira a máscara, marque dois pontos de uma referência de comprimento conhecido e informe a distância real.
3. **Processamento**: acompanhe o progresso ou cancele.
4. **Resultados**: arraste em um gráfico de tempo para escolher a janela do ajuste. Passe o cursor para levar o vídeo ao instante correspondente. Exclua ou corrija pontos, troque o modelo e exporte.

Leia também [como gravar um bom vídeo](docs/como-gravar.md).

### Vídeo sintético para conferência

```bash
backend/.venv/Scripts/python scripts/make_synthetic_video.py           # Windows
backend/.venv/bin/python scripts/make_synthetic_video.py               # Linux
```

O script gera `falltrack-sintetico.mp4` (esfera laranja caindo com g = 9,80665 m/s², régua de 1,000 m) e imprime as coordenadas da régua e a janela da queda. Com a calibração na régua e a janela de 1,000 s a 1,537 s, a aceleração estimada deve ficar a menos de 1 % de g (veja a tolerância abaixo).

## Testes e verificações

```bash
python scripts/dev.py test    # pytest com cobertura (backend/tests)
python scripts/dev.py check   # ruff, mypy --strict, eslint, prettier, tsc
python scripts/dev.py audit   # pip-audit e npm audit
```

Para testar a API com o `TestClient` do FastAPI, inclua `testserver` em `FALLTRACK_ALLOWED_HOSTS` (por exemplo, `Settings(allowed_hosts=["testserver"])`).

### Resultados medidos (13/12/2026)

Medições feitas durante o desenvolvimento, em um Windows 11 com o Python 3.15. Não foram rodadas como suíte automatizada:

| Verificação | Resultado |
|---|---|
| Queda sintética no domínio (49 pontos, ruído de 0,5 px, 60 FPS) | g = 9,8057 ± 0,0054 m/s² (valor real 9,80665) |
| Vídeo sintético com OpenCV (60 FPS, ruído de 0,3 px, detecção por cor) | 43/43 quadros detectados; g = 9,822 ± 0,012 m/s² (erro de 0,15 %) |
| Fila de jobs em processos | conclusão, cancelamento na fila e limite de capacidade funcionando |
| `ruff`, `mypy --strict`, `eslint`, `tsc`, build | sem pendências |
| `pip-audit`, `npm audit` | nenhuma vulnerabilidade conhecida |

**Tolerância documentada**: com o vídeo sintético calibrado, |g_est − g| / g < 1 %. Em vídeos reais, espere de 1 % a 5 %, dependendo da perspectiva, da lente e do FPS (veja [docs/fisica.md](docs/fisica.md)).

### Desempenho com vídeo de 5 minutos

Vídeo sintético de 300 s, 1280 x 720, 30 FPS (9000 quadros), em um processador AMD Ryzen da família 19h (24 threads lógicas), Windows 11, um processo de trabalho:

| Etapa | Tempo medido |
|---|---|
| Rastreamento, quadro inteiro, resolução total | 26,0 s (346 quadros/s) |
| Rastreamento com região de interesse de 300 x 720 px | 11,8 s (761 quadros/s) |
| Rastreamento com resolução de análise em 50 % | 11,3 s (798 quadros/s) |
| Recálculo completo (9000 quadros, 3 modelos, derivadas, outliers) | cerca de 0,25 s |
| Recálculo com a janela restrita à queda | 0,07 s |

**Não medido**: o tempo de envio (depende do disco e do navegador), o `ffprobe` e a conversão para H.264, porque o FFmpeg não estava instalado na máquina de teste. A conversão só acontece para codecs que o navegador não reproduz.

Para medir na sua máquina: gere um vídeo longo com `make_synthetic_video.py --duration 300 --fps 30` e acompanhe o tempo na etapa de processamento.

## Estrutura de pastas

```
.
├── backend/
│   ├── pyproject.toml, uv.lock, Dockerfile
│   └── src/falltrack/
│       ├── domain/          física e geometria puras (sem I/O)
│       ├── application/     casos de uso, portas, validação, pipeline
│       ├── infrastructure/  ffprobe/ffmpeg, OpenCV, detectores, SQLite, disco, jobs, PDF
│       ├── api/             FastAPI /api/v1, erros, middlewares, rate limiting
│       ├── bootstrap.py     composição das dependências
│       └── config.py        configuração por variáveis de ambiente
├── frontend/                React + Vite + TypeScript, Plotly
├── docs/                    arquitetura, física, segurança, gravação, decisões (ADR)
├── scripts/                 dev.py (setup/dev/start/check/test/audit) e vídeo sintético
├── docker-compose.yml
└── .env.example
```

Documentação técnica:

- [docs/arquitetura.md](docs/arquitetura.md): camadas e fluxo de um job (diagramas Mermaid).
- [docs/fisica.md](docs/fisica.md): modelos, equações, hipóteses e fontes de erro.
- [docs/seguranca.md](docs/seguranca.md): modelo de ameaças, controles e pendências para hospedagem.
- [docs/decisoes/](docs/decisoes/): registros de decisões de arquitetura.

## Configuração

Todas as opções usam variáveis `FALLTRACK_*`, lidas do ambiente ou do arquivo `.env` (veja [.env.example](.env.example)). Os dados ficam em `data/`, fora do controle de versão, ou na pasta definida em `FALLTRACK_DATA_DIR`. O servidor escuta só em `127.0.0.1` por padrão.

## Limitações conhecidas

- A análise é bidimensional: movimento em direção à câmera aparece como erro de perspectiva.
- Não há correção de distorção da lente.
- A detecção usa o centroide de uma mancha. Objetos que giram, mudam de forma ou têm cor parecida com o fundo exigem região de interesse, ajuste da faixa de cor ou correção manual.
- A subtração de fundo precisa de alguns quadros iniciais para aprender o fundo, então os primeiros quadros podem ficar sem detecção.
- O tempo dos quadros vem do OpenCV, e o vídeo do navegador pode ter um deslocamento inicial de poucos milissegundos em alguns contêineres. Isso afeta só a sincronia visual, não os cálculos.
- O limite de memória dos processos de trabalho só vale em Linux e macOS.
- O estado dos jobs fica em memória: ao reiniciar o servidor, processamentos em andamento são marcados como interrompidos.
- Testes automatizados ainda não foram escritos (a estrutura de `pytest` com cobertura está configurada).
