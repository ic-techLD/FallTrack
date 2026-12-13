# Trajectory Analyzer

Aplicativo de análise de trajetória de objetos em queda ou em movimento.
Carregue um vídeo ou uma foto, marque o objeto, informe suas características
e o app calcula velocidade, aceleração, altura, tempo de queda e a trajetória
prevista, com gráficos e uma nota de confiabilidade.

Finalidade **educacional e experimental**. Todo resultado é uma estimativa
obtida a partir da mídia, e a interface sinaliza isso em cada valor.

---

## 1. Requisitos

| Item | Versão | Observação |
|---|---|---|
| Python | 3.10 ou superior | testado em 3.12 |
| WebView2 | já vem no Windows 10 e 11 | motor da janela de celular |
| Navegador | opcional | só para o modo `run.py` |
| VS Code | opcional | com a extensão Python |
| Espaço em disco | ~600 MB | a maior parte é OpenCV |

Nenhum banco de dados, nenhum servidor externo, nenhuma chave de API.

---

## 2. Instalação

```powershell
# Windows / PowerShell
git clone <url-do-repositorio> trajectory-analyzer
cd trajectory-analyzer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
cd trajectory-analyzer
python3 -m venv .venv
source .venv/bin/activate
```

Se o PowerShell recusar o script de ativação, libere apenas a sessão atual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

---

## 3. Instalação das dependências

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

O que cada uma faz:

| Biblioteca | Papel |
|---|---|
| FastAPI + Uvicorn | API interna entre a interface e o Python |
| OpenCV | leitura de vídeo, extração de quadros, rastreamento |
| NumPy | ajuste por mínimos quadrados e derivadas numéricas |
| SciPy | reservada para os modelos físicos avançados |
| Matplotlib | exportação dos gráficos em PNG |
| pywebview | janela nativa em formato de celular |
| pytest | testes automatizados |

---

## 4. Como executar

### No VS Code, como um celular (jeito principal)

Abra a pasta do projeto no VS Code e pressione **F5**. Uma janela nativa de
393 x 852 pixels abre na frente do editor, sem barra de endereço e sem abas,
com a interface ocupando a tela inteira igual a um aplicativo instalado.

Pelo terminal, o mesmo:

```bash
python run_app.py
```

Escolha outro aparelho no menu suspenso da aba **Executar e Depurar**, ou pela
linha de comando:

```bash
python run_app.py --list              # lista os aparelhos
python run_app.py --device pixel8     # Pixel 8, 412 x 915
python run_app.py --device se         # iPhone SE, tela pequena
python run_app.py --device galaxy     # Galaxy S, 360 x 800
python run_app.py --device tablet     # tablet 4:3
python run_app.py --debug             # abre o inspetor de elementos
```

Como isso funciona: `run_app.py` sobe o Uvicorn em uma thread e abre a janela
com **pywebview**, que usa o motor de janela já presente no sistema (WebView2
no Windows 10 e 11, WebKit no macOS e no Linux). O servidor morre junto com a
janela, então não sobra processo pendurado.

A largura estreita não é só estética: a folha de estilo troca de layout abaixo
de 620 pixels. Em 393 pixels a moldura decorativa some e você vê exatamente o
layout que vai rodar no Android.

### Depurando a interface

`python run_app.py --debug` habilita o inspetor de elementos no clique do
botão direito, com console e aba de rede, como no navegador. Os `print` do
Python continuam aparecendo no terminal integrado do VS Code, e os breakpoints
funcionam normalmente porque o servidor roda no mesmo processo.

### Se a janela nativa não abrir

O `run_app.py` detecta e explica o que fazer. A alternativa dentro do VS Code:

1. **Ctrl+Shift+P** → `Tasks: Run Task` → **Servidor para a aba interna do VS Code**
2. **Ctrl+Shift+P** → `Simple Browser: Show` → `http://127.0.0.1:8000`
3. Arraste a aba para a lateral e estreite até uns 400 pixels

O Simple Browser é um navegador embutido do próprio VS Code, então a interface
continua dentro do editor.

### No navegador comum

```bash
python run.py
```

Aqui a moldura de celular desenhada em CSS aparece, útil para mostrar o app em
uma tela grande ou em apresentação.

## 5. Como testar

### Testes automatizados

```bash
python -m pytest tests/ -v
```

São 23 testes divididos em três arquivos:

- `test_physics.py` — queda livre, Torricelli, lançamento oblíquo, integração
  RK4, velocidade terminal. Não dependem de interface nem de OpenCV.
- `test_trajectory.py` — conversão pixel ↔ metro e inversão do eixo Y.
- `test_analysis.py` — cadeia completa: uma queda simulada com g = 9,81 é
  convertida em pixels, analisada, e o valor de g precisa voltar com menos de
  2% de erro.

### Testar câmera e mídia

```bash
python scripts/check_media.py                 # procura câmeras disponíveis
python scripts/check_media.py video.mp4       # FPS, quadros, duração
python scripts/check_media.py foto.jpg        # resolução
```

A câmera do app é acessada pelo navegador, então ela pode funcionar mesmo se
o teste acima não encontrar nenhum dispositivo pelo OpenCV.

### Testar a API isoladamente

Com o servidor rodando, abra `http://127.0.0.1:8000/api/docs`. A documentação
interativa permite chamar cada rota manualmente.

---

## 6. Estrutura do projeto

```
trajectory-analyzer/
├── run_app.py                  janela de celular (F5 no VS Code)
├── run.py                      servidor para navegador ou aba do VS Code
├── .vscode/                    launch.json, tasks.json, settings.json
├── requirements.txt
├── backend/
│   ├── api/                    FastAPI: rotas e validação
│   ├── core/                   configuração e segurança
│   ├── media/                  recebimento e catálogo das mídias
│   ├── video_processing/       OpenCV: metadados e quadros
│   ├── image_processing/       OpenCV: imagens e sugestão de regiões
│   ├── object_tracking/        rastreadores (base + CSRT/KCF/MIL)
│   ├── trajectory/             pontos, escala, pixel ↔ metro
│   ├── physics/                constantes, modelos, estimador
│   ├── calculations/           orquestração da análise
│   ├── graphs/                 séries e PNG dos gráficos
│   └── storage/                persistência em JSON
├── frontend/
│   ├── index.html              moldura de celular e telas
│   ├── css/app.css
│   └── js/
│       ├── app.js              roteador
│       ├── api.js              chamadas à API local
│       ├── store.js            estado da análise
│       ├── marker.js           editor de marcação em canvas
│       ├── charts.js           gráficos em canvas
│       └── screens/            uma tela por arquivo
├── tests/
├── scripts/
└── data/                       mídias e análises (fica no seu computador)
```

Regra de dependência: `frontend → api → calculations → physics/trajectory`.
As setas nunca apontam para trás. O módulo de física não sabe que existe uma
interface, e o módulo de visão computacional também não.

---

## 7. Como funciona o módulo de física

O ponto de partida é uma observação simples: em queda livre, a altura em
função do tempo é uma **parábola**, e a posição horizontal é uma **reta**.

```
y(t) = y0 + v0y·t + a·t²/2
x(t) = x0 + vx·t
```

O caminho completo do cálculo:

**Passo 1. Pixels viram metros.**
`trajectory/trajectory.py` converte cada ponto marcado usando a escala
(metros por pixel) e inverte o eixo Y, porque na imagem o Y cresce para baixo
e na física cresce para cima.

**Passo 2. Ajuste por mínimos quadrados.**
`physics/estimator.py` ajusta um polinômio de grau 2 aos pares (t, y) com
`numpy.polyfit`. O coeficiente principal vale a/2, então **a gravidade sai
medida diretamente do vídeo**. O R² do ajuste vira indicador de qualidade.

**Passo 3. Grandezas derivadas.**
Velocidade e aceleração instantâneas por diferenças centrais
(`numpy.gradient`), com média móvel opcional para reduzir o tremor da
marcação manual.

**Passo 4. Previsão.**
`physics/models.py` estende o movimento a partir do último ponto observado.
Sem arrasto usa a solução analítica; com arrasto integra por Runge-Kutta de
4ª ordem. Se você informou a altura inicial, a previsão para exatamente no
solo e devolve o tempo total e a velocidade de impacto.

**Passo 5. Confiabilidade.**
`calculations/analysis.py` pontua a análise de 0 a 100 considerando número de
pontos, presença de escala real, informação de tempo, R² do ajuste e desvio
entre a gravidade medida e a esperada.

### Calibração pela gravidade

Se você não marcar uma referência de escala, o app supõe queda livre e
calcula a escala ao contrário: `metros por pixel = g / |a_pixels|`. É útil
quando não há nada de tamanho conhecido no vídeo, mas o resultado inteiro
passa a depender dessa suposição, então tudo é marcado como **DADO ESTIMADO**
e um aviso aparece na tela de resultados.

### Alterar a gravidade

Em Ajustes, ou por código em `physics/constants.py`. Nenhum outro arquivo
escreve o número 9,81 diretamente.

---

## 8. Como funciona a análise de vídeo

```
vídeo enviado
   ↓ OpenCV lê FPS, resolução e número de quadros
navegação quadro a quadro   (video.currentTime = frame / fps)
   ↓
marcação                     manual (toque) ou automática (CSRT)
   ↓ cada ponto guarda x, y em pixels da mídia original, o quadro e o tempo
trajetória
   ↓ escala + inversão do eixo Y
análise física
   ↓
resultados, previsão e gráficos
```

**Rastreamento automático.** Você seleciona o objeto com um retângulo e o
OpenCV segue esse recorte quadro a quadro (CSRT, com queda para KCF e MIL se
a build não tiver CSRT). Quando o rastreador perde o objeto, os pontos já
obtidos são mantidos, o app informa em qual quadro a perda ocorreu e você
completa o resto tocando na tela. A marcação manual nunca é bloqueada.

**Por que os pontos ficam em pixels da mídia.** A tela do celular tem um
tamanho, o vídeo tem outro. Guardando tudo no sistema de coordenadas do vídeo,
a marcação continua correta quando a tela gira, quando a janela muda de
tamanho e quando os pontos são salvos e reabertos depois.

**Análise de foto.** Uma foto não tem tempo. Você informa o intervalo entre
as posições marcadas (por exemplo o período de um flash estroboscópico) e uma
referência de escala. Sem isso o app recusa a previsão em vez de inventar
números.

---

## 9. Como transformar em APK Android

A interface já é mobile-first e não usa nenhuma biblioteca de front-end, o
que deixa dois caminhos abertos.

### Caminho A: Capacitor (recomendado, aproveita a interface atual)

```bash
npm install @capacitor/core @capacitor/cli
npx cap init "Trajectory Analyzer" com.seudominio.trajectory
npx cap add android
```

Aponte `webDir` para `frontend/` no `capacitor.config.json` e rode
`npx cap sync android`. Depois abra no Android Studio e gere o APK.

Para o Python no aparelho existem duas opções:

1. **Cálculo local em JavaScript.** Portar `physics/` e `trajectory/` para JS
   e usar o OpenCV.js para o rastreamento. O app fica totalmente offline.
2. **Servidor local em Chaquopy.** O Python roda embarcado no próprio
   aparelho e o WebView conversa com `127.0.0.1`. Menos trabalho de porte,
   APK maior.

Plugins que substituem a câmera do navegador: `@capacitor/camera` e
`@capacitor/filesystem`.

### Caminho B: BeeWare ou Kivy

Reescreve a interface, mas mantém `backend/` inteiro em Python. Vale a pena
se a prioridade for não duplicar a lógica científica.

### Permissões (princípio do menor privilégio)

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature android:name="android.hardware.camera" android:required="false" />
<!-- Android 13+: apenas as mídias, nunca o armazenamento inteiro -->
<uses-permission android:name="android.permission.READ_MEDIA_IMAGES" />
<uses-permission android:name="android.permission.READ_MEDIA_VIDEO" />
```

Não peça `WRITE_EXTERNAL_STORAGE`: os arquivos do app ficam no diretório
privado dele.

### Na versão final

- ofuscação com R8/ProGuard no build de release;
- credenciais, se algum dia existirem, no Android Keystore, nunca no código;
- assinatura do APK com uma chave fora do repositório;
- a API interna continua ouvindo apenas em `127.0.0.1`.

---

## Segurança nesta versão

Esta versão roda pelo VS Code, em ambiente de desenvolvimento. Quem tem
acesso ao computador tem acesso ao código-fonte, e nenhuma técnica muda isso.
Em vez de fingir proteção, o projeto faz o que é real e verificável:

- o servidor escuta em `127.0.0.1`, inacessível de fora da máquina;
- CORS restrito à própria origem;
- nomes de arquivo enviados pelo usuário nunca viram caminho de arquivo:
  cada mídia recebe um identificador aleatório (`core/security.py`);
- validação de extensão, de tamanho e de duração antes de qualquer
  processamento;
- nenhuma rota lê caminho arbitrário do disco, e não existe rota
  administrativa;
- erros internos viram mensagens em português; o stack trace fica no
  terminal, não na tela;
- as mídias não saem do seu computador.

---

## Limitações conhecidas

- A análise é bidimensional. Movimento em direção à câmera aparece como erro
  de perspectiva.
- Vídeos com poucos quadros por segundo borram o objeto e prejudicam a
  marcação. 60 FPS dá resultados visivelmente melhores que 30.
- O rastreador CSRT perde objetos pequenos, rápidos ou de cor parecida com o
  fundo. É esperado: complete manualmente.
- O modelo com resistência do ar é experimental e exige massa e dimensões.
- O limite atual é 200 MB e 120 s por arquivo (`backend/core/config.py`).
- Alguns codecs que o OpenCV lê (MPEG-4 parte 2, por exemplo) não são
  reproduzíveis pelo motor de janela. Nesse caso o app detecta sozinho e passa
  a exibir os quadros renderizados pelo Python: a marcação continua exata, mas
  a reprodução contínua fica indisponível e você navega quadro a quadro.
- Na janela nativa a câmera depende da permissão do motor do sistema. Se a
  câmera não abrir ali, use a galeria ou rode com `python run.py` no
  navegador, onde a permissão é pedida normalmente.

## Próximos passos previstos na arquitetura

Detecção automática por modelo treinado (`object_tracking/` já tem a interface
pronta), calibração automática de escala, análise tridimensional com duas
câmeras, vento e efeito Magnus (`physics/models.py`, herdando de `DragModel`),
e migração do armazenamento para SQLite (`storage/repository.py`, mesmos
quatro métodos).
