# Arquitetura

## Camadas

O backend segue uma arquitetura em camadas. As dependências sempre apontam para o domínio.

```mermaid
flowchart TB
    subgraph Apresentacao["Apresentação"]
        UI["Frontend React + TypeScript<br/>(Vite, Plotly, canvas)"]
        API["API FastAPI /api/v1<br/>rotas, contratos Pydantic, erros, middlewares"]
    end
    subgraph Aplicacao["Aplicação"]
        UC["Casos de uso<br/>VideoService, AnalysisService"]
        PORTS["Portas (Protocols)<br/>BlobStorage, VideoProber, FrameReader,<br/>Detector, Repositórios, JobQueue, ReportRenderer"]
        PIPE["Pipeline de rastreamento"]
    end
    subgraph Dominio["Domínio (puro, sem I/O)"]
        PHYS["Calibração, trajetória, suavização,<br/>modelos de ajuste, outliers, eventos da queda"]
    end
    subgraph Infra["Infraestrutura"]
        FF["ffprobe / ffmpeg<br/>(subprocesso seguro)"]
        CV["OpenCV<br/>leitura e detectores"]
        ST["Disco local + SQLite"]
        JQ["ProcessPoolExecutor"]
        PDF["Matplotlib (PDF)"]
    end
    UI -->|HTTP JSON, SSE| API
    API --> UC
    UC --> PORTS
    UC --> PHYS
    PIPE --> PORTS
    FF -.implementa.-> PORTS
    CV -.implementa.-> PORTS
    ST -.implementa.-> PORTS
    JQ -.implementa.-> PORTS
    PDF -.implementa.-> PORTS
```

| Camada | Pasta | Responsabilidade |
|---|---|---|
| Domínio | `backend/src/falltrack/domain` | Física e geometria puras: calibração, edições, suavização, ajustes, outliers, resumo da queda. Não conhece OpenCV, disco nem HTTP. |
| Aplicação | `backend/src/falltrack/application` | Casos de uso, validação contra o vídeo real, portas (interfaces), pipeline de rastreamento, conversão para DTOs, CSV/JSON. |
| Infraestrutura | `backend/src/falltrack/infrastructure` | Implementações das portas: ffprobe/ffmpeg, OpenCV, detectores, disco, SQLite, fila de processos, PDF. |
| Apresentação | `backend/src/falltrack/api`, `frontend/` | Rotas, contratos, erros padronizados, segurança HTTP e a interface. |
| Composição | `backend/src/falltrack/bootstrap.py` | Único lugar que conecta implementações concretas às portas (injeção de dependências). |

## Fluxo de um job de rastreamento

```mermaid
sequenceDiagram
    autonumber
    participant U as Navegador
    participant A as API (FastAPI)
    participant S as AnalysisService
    participant Q as JobQueue (processos)
    participant W as Processo de trabalho
    participant D as Disco / SQLite

    U->>A: POST /api/v1/analyses (vídeo, intervalo, ROI, detector)
    A->>S: create(...)
    S->>S: valida contra os metadados do vídeo
    S->>D: grava análise (status: tracking)
    S->>Q: submit(tracking, payload)
    Q-->>W: executa em outro processo
    A-->>U: 202 + job_id
    U->>A: GET /api/v1/jobs/{id}/events (SSE)
    loop cada quadro
        W->>W: lê quadro (streaming), recorta ROI, reduz, detecta
        W-->>Q: progresso / checa cancelamento
        A-->>U: event: progress
    end
    W->>D: grava rastreamento bruto (track.json)
    Q->>S: on_tracking_finished (status: ready)
    A-->>U: event: progress (succeeded)
    U->>A: GET /analyses/{id}/result
    A->>S: view(): domínio recalcula a partir do track.json
    U->>A: PUT /analyses/{id}/settings (calibração, janela, modelo, edições)
    A->>S: recalcula sem reprocessar o vídeo
```

## Decisões que permitem hospedar depois

- **Configuração por ambiente** (`FALLTRACK_*`, `.env.example`), sem caminhos fixos.
- **Armazenamento atrás de `BlobStorage`**: trocar disco por S3 ou equivalente é uma nova classe em `infrastructure/storage` e uma linha em `bootstrap.py`.
- **Fila atrás de `JobQueue`**: os handlers recebem um payload serializável e reconstroem as dependências a partir dele, o mesmo contrato que Celery ou RQ usam.
- **Multiusuário**: todos os registros têm `owner_id`, e todo acesso passa por `current_owner()` em `api/deps.py`. Hoje ele devolve sempre `"local"`; com autenticação, passa a ler o usuário do token.
- **Sem estado em memória que importe**: os registros vivem no SQLite. O estado dos jobs em memória é recuperado na inicialização (análises interrompidas viram "falhou" e preparações de vídeo são reenfileiradas).

## Frontend

```
frontend/src
├── api/          cliente HTTP, tipos dos contratos, valores padrão
├── components/   VideoStage (vídeo + canvas), PlayerBar, Plot (Plotly), campos, avisos
├── features/
│   ├── upload/      etapa 1: envio e pré-visualização
│   ├── history/     histórico de análises
│   ├── setup/       etapa 2: intervalo, ROI, detector, calibração, amostragem
│   ├── processing/  etapa 3: progresso por SSE e cancelamento
│   └── results/     etapa 4: player sincronizado, gráficos, tabela, ajustes, exportação
├── hooks/        useJob (SSE com consulta de reserva), useCalibrationTool
├── lib/          formatação pt-BR, geometria, tema e paleta
└── styles/       tokens de design e estilos
```

Todo o estado das configurações de cálculo vive no servidor. A interface envia as mudanças com um atraso de 350 ms e cancela requisições antigas, para que o recálculo acompanhe a edição sem acumular chamadas.
