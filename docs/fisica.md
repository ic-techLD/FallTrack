# Física e métodos numéricos

Este documento descreve como o FallTrack transforma posições em pixels em grandezas físicas, quais modelos ajusta, que hipóteses faz e quais são as principais fontes de erro.

## 1. Do pixel ao metro

Cada quadro analisado gera uma posição `(x_px, y_px)` no sistema da imagem (y cresce para baixo). A calibração define:

- **Origem** `O`: um ponto escolhido pelo usuário ou, por padrão, o primeiro ponto rastreado.
- **Direção da gravidade** `d̂`: por padrão, a vertical da imagem `(0, 1)`. Se o usuário marca uma linha vertical (um fio de prumo, por exemplo), `d̂` passa a ser a direção dessa linha, o que corrige uma câmera levemente inclinada.
- **Escala** `s` (m/px): `s = D / |P2 − P1|`, em que `P1` e `P2` são os pontos marcados sobre uma referência de comprimento real `D`.

Com `r̂ = (d̂y, −d̂x)` (direção "para a direita"), a conversão é:

```
x = s · ((P − O) · r̂)
y = −s · ((P − O) · d̂)        (y positivo para cima)
```

Sem referência de escala, `s = 1` e todos os resultados ficam em pixels. A interface avisa isso em destaque.

## 2. Tempo

O tempo de cada quadro vem do carimbo de tempo do contêiner (`CAP_PROP_POS_MSEC` no OpenCV), e não de `índice / FPS`. Isso preserva a precisão em vídeos de celular com **taxa de quadros variável**. Se o contêiner não fornecer tempos crescentes, o leitor recorre a `índice / FPS`.

## 3. Modelos do movimento vertical

Em todos os modelos, `τ = t − t₀`, em que `t₀` é o primeiro ponto usado na janela de ajuste.

### 3.1 Queda livre (modelo principal)

```
y(τ) = y₀ + v₀·τ + ½·a·τ²
```

É um problema **linear** nos parâmetros. Ele é resolvido por mínimos quadrados com a matriz de projeto `[1, τ, τ²]`, e os parâmetros saem diretamente, sem iteração. A aceleração estimada é `g_est = −a`.

### 3.2 Arrasto linear (proporcional a v)

```
dv/dt = −g − k·v
v(τ) = −v_t + (v₀ + v_t)·e^(−kτ)          com v_t = g/k
y(τ) = y₀ − v_t·τ + (v₀ + v_t)·(1 − e^(−kτ))/k
```

O código usa a solução analítica (com `expm1` para estabilidade quando `k → 0`). O ajuste é **não linear** (`scipy.optimize.least_squares`, região de confiança com restrição `k ≥ 0`), com chute inicial vindo da queda livre.

### 3.3 Arrasto quadrático (proporcional a v²)

```
dv/dt = −g − c·v·|v|
```

O termo `v·|v|` faz o arrasto sempre se opor ao movimento, então o mesmo modelo cobre subida e descida. Com `v_t = √(g/c)`, `T = v_t/g` e `L = v_t²/g`, a solução é analítica por trechos:

```
subida (antes do ápice t_a):  v = v_t·tan σ,    y = y_a + L·ln cos σ,        σ = (t_a − τ)/T
descida (depois do ápice):    v = −v_t·tanh s,  y = y_a − L·ln cosh s,       s = (τ − t_a)/T
acima da velocidade terminal: v = −v_t·coth ψ,  y = y₀ − L·[ln sinh ψ − ln sinh ψ₀]
```

As funções logarítmicas usam séries para argumentos pequenos, o que mantém a precisão quando `c → 0`. A implementação foi conferida contra integração numérica (RK45 com tolerância de 1e-11): a diferença máxima ficou abaixo de 1e-8 em todos os regimes. Ser analítica deixa o ajuste centenas de vezes mais rápido que integrar a cada iteração.

### 3.4 Gravidade nos modelos com arrasto

- **Com escala em metros**: `g` é fixado no valor de referência (padrão 9,80665 m/s², configurável) e só o coeficiente de arrasto é estimado. Estimar `g` e o arrasto ao mesmo tempo é mal condicionado em quedas curtas, porque os dois efeitos se compensam.
- **Sem escala (pixels)**: não há um `g` conhecido em px/s², então ele é estimado junto. As incertezas resultantes costumam ser grandes, e isso aparece no relatório.

### 3.5 Movimento horizontal

`x(τ)` é ajustado por um polinômio de grau 1 (uniforme) ou 2 (uniformemente variado). A trajetória 2D do modelo combina os dois ajustes.

## 4. Métricas de qualidade

| Métrica | Definição |
|---|---|
| Resíduo | `y_medido − y_modelo` em cada quadro |
| R² | `1 − RSS/TSS` |
| RMSE | `√(RSS/n)` |
| AIC | `n·ln(RSS/n) + 2p` |
| BIC | `n·ln(RSS/n) + p·ln(n)` |
| Incerteza | desvio padrão de cada parâmetro: `√diag(s²·(JᵀJ)⁻¹)`, com `s² = RSS/(n − p)` e `J` a jacobiana do modelo |

A comparação entre modelos usa o **ΔAIC**. Diferenças abaixo de cerca de 2 indicam que os dados não distinguem os modelos, e nesse caso o mais simples deve ser preferido.

A comparação com g reporta o erro relativo `(g_est − g_ref)/g_ref` e o escore `z = (g_est − g_ref)/σ_g`.

## 5. Outliers

Os resíduos do ajuste passam pelo **z-score modificado** de Iglewicz e Hoaglin:

```
z_i = 0,6745 · (r_i − mediana(r)) / MAD
```

Pontos com `|z| > limiar` (padrão 3,5) são marcados como outliers. Por padrão eles só são sinalizados. Com a opção de exclusão automática, o modelo é reajustado sem eles. O usuário também pode excluir ou corrigir pontos manualmente.

## 6. Velocidade e aceleração instantâneas

Derivar duas vezes por diferenças finitas amplifica o ruído de posição na ordem de `σ/Δt²`. Com ±1 px de ruído a 60 FPS, isso dá milhares de px/s² de oscilação. O FallTrack usa **Savitzky-Golay generalizado**: em cada ponto, ajusta um polinômio local (janela e ordem configuráveis) e lê a primeira e a segunda derivadas diretamente dos coeficientes. A forma generalizada aceita tempos não uniformes (quadros ausentes, FPS variável). O método "nenhuma" usa `numpy.gradient` e serve para comparação.

As grandezas principais (g, v₀, altura, tempo, velocidade de impacto) vêm do **modelo ajustado**, não das derivadas suavizadas, que servem para inspeção visual.

## 7. Grandezas da queda

- **Início da queda**: instante em que a velocidade vertical do modelo passa por zero, de ≥ 0 para < 0. Quando ele fica antes da janela observada, o valor é extrapolado e isso é indicado.
- **Altura de queda**: `y(início) − y(fim da janela)`.
- **Tempo de queda**: `fim da janela − início`.
- **Velocidade de impacto**: módulo da velocidade do modelo no fim da janela. Ela só é a velocidade de impacto se a janela terminar no impacto.

## 8. Hipóteses

1. O movimento acontece em um plano paralelo ao sensor da câmera.
2. A câmera está parada durante toda a gravação.
3. A referência de escala está no mesmo plano (mesma distância da câmera) que a trajetória.
4. A detecção segue um mesmo ponto do objeto (o centroide da mancha).

## 9. Fontes de erro

| Fonte | Efeito | Como reduzir |
|---|---|---|
| Distorção da lente (barril, comum em grande-angulares) | escala varia ao longo do quadro, e g sai enviesado | usar zoom óptico moderado e manter a queda perto do centro do quadro |
| Perspectiva (objeto fora do plano da referência) | escala errada por um fator d_ref/d_obj | referência no mesmo plano da queda, câmera longe e perpendicular |
| FPS baixo ou variável | menos pontos e tempos imprecisos | gravar a 60 FPS ou mais; o FallTrack usa os carimbos de tempo reais |
| Borrão de movimento | centroide deslocado e detecção falha | boa iluminação (exposição curta) e objeto contrastante |
| Rolling shutter | objeto rápido deformado | câmera com obturador global ou queda mais lenta no quadro |
| Arrasto do ar | aceleração menor que g, sobretudo em objetos leves | objetos densos; comparar com os modelos de arrasto |
| Calibração imprecisa | erro proporcional em todas as grandezas | referência longa (ocupando boa parte do quadro) e pontos marcados com zoom |
