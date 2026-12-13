# 0007. Cópia H.264 para reprodução no navegador

**Contexto.** MOV com HEVC e AVI (MJPEG, MPEG-4 Part 2) não tocam em todos os navegadores, mas o player sincronizado é parte central da análise.

**Decisão.** Quando o codec original não é reproduzível (H.264 em MP4/MOV, ou VP8/VP9/AV1 em WebM), um job gera uma cópia H.264 com `-fps_mode passthrough`, que preserva os instantes de cada quadro. A análise sempre lê o **arquivo original**. As coordenadas usam as dimensões do original (a cópia pode ter 1 px a menos por exigência do codificador).

**Consequências.** Nesses casos o espaço em disco dobra (a cópia é apagada junto com o vídeo). Há uma etapa de preparação visível na interface antes da configuração.
