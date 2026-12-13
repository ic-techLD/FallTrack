/* Entrada de midia: camera do dispositivo ou galeria.

   No navegador a camera vem do getUserMedia e a gravacao do MediaRecorder.
   No aplicativo Android essa mesma tela usara os plugins nativos de camera;
   o resto do fluxo nao muda, porque tudo termina em um arquivo enviado para
   /api/media/upload. */

import { api } from "../api.js";
import { h, toast } from "../ui.js";
import { store } from "../store.js";

const MIME_VIDEO = ["video/webm;codecs=vp9", "video/webm", "video/mp4"];

export function captureScreen(navigate, params) {
  const source = params.source || "video";
  const status = h("div");
  const preview = h("div");
  let stream = null;
  let recorder = null;
  let chunks = [];

  const screen = h("div", { class: "screen" },
    h("button", { class: "backlink", onclick: () => { stop(); navigate("home"); } }, "‹ Início"),
    h("h1", {}, source === "camera" ? "Câmera" : source === "video" ? "Escolher vídeo" : "Escolher foto"),
    status,
    preview,
  );

  function stop() {
    if (recorder && recorder.state === "recording") recorder.stop();
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
  screen.addEventListener("screen:leave", stop);

  /* ------------------------------------------------------ upload */

  async function upload(file) {
    const bar = h("span", { style: "display:block;height:100%;width:0;background:var(--cobalt)" });
    status.replaceChildren(h("div", { class: "card" },
      h("h2", {}, "Enviando para o processador"),
      h("div", { class: "meter" }, bar),
      h("p", {}, file.name || "arquivo"),
    ));
    try {
      const { media } = await api.uploadMedia(file, (p) => {
        bar.style.width = `${Math.round(p * 100)}%`;
      });
      store.reset();
      store.media = media;
      showPreview(media);
    } catch (e) {
      status.replaceChildren(h("div", { class: "note" }, e.message));
    }
  }

  function showPreview(media) {
    const info = media.type === "video"
      ? `${media.info.width}×${media.info.height} · ${Number(media.info.fps).toFixed(1)} FPS · ` +
        `${media.info.frame_count} quadros · ${Number(media.info.duration).toFixed(2)} s`
      : `${media.info.width}×${media.info.height} pixels`;

    status.replaceChildren(h("div", { class: "card" },
      h("h2", {}, "Mídia carregada"),
      h("p", {}, info),
      media.type === "image"
        ? h("div", { class: "note note--info" },
            "Fotos não têm informação de tempo. Na próxima tela informe o intervalo " +
            "entre os pontos e marque uma referência de escala.")
        : null,
      h("button", { class: "btn btn--wide", onclick: () => { stop(); navigate("mark"); } },
        "Marcar a trajetória"),
    ));

    preview.replaceChildren(h("div", { class: "stage" },
      media.type === "video"
        ? h("video", { class: "stage__media", controls: true, playsInline: true,
                       src: api.mediaUrl(media.id) })
        : h("img", { class: "stage__media", src: api.mediaUrl(media.id), alt: "prévia" }),
    ));
  }

  /* ------------------------------------------------------ galeria */

  if (source !== "camera") {
    const isVideo = source === "video";
    const input = h("input", {
      type: "file",
      accept: isVideo ? "video/*" : "image/*",
      style: "display:none",
      onchange: (e) => { if (e.target.files[0]) upload(e.target.files[0]); },
    });
    status.replaceChildren(h("div", { class: "card" },
      h("h2", {}, isVideo ? "Selecione um vídeo" : "Selecione uma foto"),
      h("p", {}, isVideo
        ? "Vídeos com mais quadros por segundo dão resultados melhores. Prefira 60 FPS quando possível."
        : "Fotos de longa exposição ou com o objeto em posições sucessivas funcionam melhor."),
      input,
      h("button", { class: "btn btn--wide", onclick: () => input.click() }, "Abrir arquivos"),
    ));
    return screen;
  }

  /* ------------------------------------------------------- camera */

  const video = h("video", { class: "stage__media", autoplay: true, muted: true, playsInline: true });
  const stage = h("div", { class: "stage" }, video);
  const actions = h("div", { class: "btn-row" });

  status.replaceChildren(h("div", { class: "card" },
    h("h2", {}, "Permissão de câmera"),
    h("p", {}, "O app precisa da câmera para gravar o movimento. A imagem é processada " +
      "no seu computador e nada é enviado para a internet."),
    h("button", {
      class: "btn btn--wide",
      onclick: async (e) => {
        e.target.disabled = true;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "environment", width: { ideal: 1280 } }, audio: false,
          });
          video.srcObject = stream;
          status.replaceChildren(h("div", { class: "card" },
            h("h2", {}, "Câmera ativa"),
            h("p", {}, "Mantenha o aparelho parado durante a gravação."),
            actions,
          ));
          preview.replaceChildren(stage);
          renderCameraActions();
        } catch (err) {
          e.target.disabled = false;
          status.replaceChildren(h("div", { class: "note" },
            "Permissão negada ou câmera indisponível. Você ainda pode escolher um " +
            "arquivo da galeria."),
            h("button", { class: "btn btn--ghost btn--wide", style: "margin-top:12px",
              onclick: () => navigate("capture", { source: "video" }) }, "Usar a galeria"));
        }
      },
    }, "Permitir câmera"),
  ));

  function renderCameraActions() {
    actions.replaceChildren(
      h("button", { class: "btn", onclick: takePhoto }, "Tirar foto"),
      h("button", { class: "btn btn--ghost", onclick: startRecording }, "Gravar vídeo"),
    );
  }

  function takePhoto() {
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      stop();
      upload(new File([blob], `foto_${Date.now()}.jpg`, { type: "image/jpeg" }));
    }, "image/jpeg", 0.92);
  }

  function startRecording() {
    const mime = MIME_VIDEO.find((m) => MediaRecorder.isTypeSupported(m));
    if (!mime) { toast("Este navegador não permite gravar vídeo. Use a galeria."); return; }
    chunks = [];
    recorder = new MediaRecorder(stream, { mimeType: mime });
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    recorder.onstop = () => {
      const ext = mime.includes("mp4") ? "mp4" : "webm";
      const blob = new Blob(chunks, { type: mime });
      stop();
      upload(new File([blob], `gravacao_${Date.now()}.${ext}`, { type: blob.type }));
    };
    recorder.start();

    const started = Date.now();
    const timer = h("span", { class: "timeline__time" }, "00:00.00");
    const tick = setInterval(() => {
      timer.textContent = ((Date.now() - started) / 1000).toFixed(2) + " s";
    }, 100);

    actions.replaceChildren(
      h("button", {
        class: "btn btn--danger",
        onclick: () => { clearInterval(tick); recorder.stop(); },
      }, "Parar gravação"),
      timer,
    );
  }

  return screen;
}
