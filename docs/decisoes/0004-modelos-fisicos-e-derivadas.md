# 0004. Ajuste por modelo e derivadas por Savitzky-Golay generalizado

**Contexto.** A versão anterior aplicava média móvel com bordas replicadas antes do ajuste (o que enviesa a aceleração) e derivava duas vezes por diferenças finitas (o que amplifica o ruído). Ela também calibrava a escala supondo g, o que torna circular a comparação com g.

**Decisão.** As grandezas principais saem do ajuste do modelo aos dados brutos: mínimos quadrados lineares para a queda livre e não lineares para os modelos com arrasto, com covariância dos parâmetros. As curvas de velocidade e aceleração por quadro usam Savitzky-Golay generalizado para tempos não uniformes. A calibração pela gravidade foi removida: sem escala, os resultados saem em pixels com aviso.

**Consequências.** A aceleração estimada tem incerteza associada e a comparação com g passa a ser uma medida independente. Com escala em metros, os modelos com arrasto fixam g na referência para evitar um problema mal condicionado.
