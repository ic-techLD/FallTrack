# 0005. Frontend em React, TypeScript e Plotly

**Contexto.** A interface anterior era em JavaScript puro, com gráficos desenhados à mão em canvas, sem zoom nem seleção, e com moldura de celular. Os requisitos novos pedem zoom, seleção de janela, hover sincronizado com o vídeo, tipagem estrita e testes de componentes.

**Decisão.** Reescrever com React, Vite e TypeScript estrito. Os gráficos usam Plotly (`plotly.js-basic-dist-min`), que já traz zoom, seleção por caixa no eixo do tempo e eventos de hover e clique. A trajetória sobre o vídeo usa um canvas sobreposto. As fontes são servidas localmente (sem CDN), compatíveis com a CSP.

**Consequências.** O pacote JavaScript fica em cerca de 470 KB comprimido, quase todo do Plotly. A interface é responsiva e pode virar PWA. A CSP precisa de `'unsafe-inline'` em `style-src` por causa do Plotly.
