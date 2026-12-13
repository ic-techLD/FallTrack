/* Marcacao da trajetoria.

   Regra do briefing (item 4): a marcacao manual e sempre possivel e o
   rastreamento automatico e apenas um atalho. Se o CSRT perder o objeto,
   os pontos obtidos ficam e o usuario completa o resto tocando na tela. */

import { api } from "../api.js";
import { store } from "../store.js";
import { MediaEditor } from "../marker.js";
import { askNumber, h, toast, clockTime } from "../ui.js";

const MODOS = [
  ["marcar", "Marcar"],
  ["mover", "Mover"],
  ["apagar", "Apagar"],
  ["escala", "Escala"],
];

export function markScreen(navigate) {
  if (!store.media) { navigate("home"); return h("div"); }

  const isVideo = store.media.type === "video";
  const counter = h("p", {});
  const timeLabel = h("span", { class: "timeline__time" }, "00:00.00");
  const scaleLabel = h("p", {});
  let imageInterval = 0.1;   // segundos entre pontos, so para fotos

  const editor = new MediaEditor({
    media: store.media,
    points: store.points,
    scaleSegment: store.scaleSegment,
    timeOf: (index) => index * imageInterval,
    onChange: (e) => {
      store.points = editor.points;
      store.scaleSegment = editor.scaleSegment;
      updateCounter();
      if (e && e.scaleReady) askScale();
    },
    onFallback: () => {
      const play = controls && controls.querySelector("[data-play]");
      if (play) { play.disabled = true; play.title = "reprodução indisponível neste codec"; }
      toast("Este vídeo não é reproduzível no aparelho. Os quadros passaram a " +
            "vir do OpenCV, e a marcação continua exata.");
    },
    onFrame: ({ time, frame }) => {
      store.currentTime = time;
      store.currentFrame = frame;
      timeLabel.textContent = `${clockTime(time)} · q${frame}`;
      if (scrub && document.activeElement !== scrub) scrub.value = frame;
    },
  });

  /* --------------------------------------------------- modos */

  const modeChips = h("div", { class: "chipset" },
    ...MODOS.map(([id, label]) => h("button", {
      class: "chip" + (id === "marcar" ? " is-active" : ""),
      onclick: (e) => {
        editor.setMode(id);
        [...e.target.parentNode.children].forEach((c) => c.classList.remove("is-active"));
        e.target.classList.add("is-active");
        if (id === "escala") {
          editor.scaleSegment = [];
          toast("Toque nas duas pontas de algo cujo tamanho real você conhece.");
        }
      },
    }, label)),
    isVideo ? h("button", {
      class: "chip",
      onclick: (e) => {
        editor.setMode("objeto");
        [...e.target.parentNode.children].forEach((c) => c.classList.remove("is-active"));
        e.target.classList.add("is-active");
        toast("Arraste um retângulo em volta do objeto e toque em Rastrear.");
      },
    }, "Objeto") : null,
  );

  /* ------------------------------------------------- linha do tempo */

  let scrub = null;
  let controls = null;

  if (isVideo) {
    const total = Number(store.media.info.frame_count) || 1;
    scrub = h("input", {
      type: "range", min: 0, max: Math.max(0, total - 1), value: 0, step: 1,
      oninput: (e) => editor.seekFrame(Number(e.target.value)),
    });
    controls = h("div", { class: "timeline" },
      h("div", { class: "timeline__row" },
        h("button", { class: "iconbtn", title: "quadro anterior",
                      onclick: () => editor.stepFrame(-1) }, "◀"),
        h("button", { class: "iconbtn", title: "reproduzir ou pausar",
          dataset: { play: "1" },
          onclick: (e) => {
            if (!editor.canPlay) { toast("Use os botões de quadro a quadro."); return; }
            if (editor.video.paused) { editor.video.play(); e.target.textContent = "❚❚"; }
            else { editor.video.pause(); e.target.textContent = "▶"; }
          } }, "▶"),
        h("button", { class: "iconbtn", title: "próximo quadro",
                      onclick: () => editor.stepFrame(1) }, "▶|"),
        timeLabel,
      ),
      h("div", { class: "timeline__row" }, scrub),
    );
  } else {
    controls = h("div", { class: "field" },
      h("label", {}, "Intervalo entre os pontos marcados"),
      h("div", { class: "field__unit" },
        h("input", {
          type: "number", step: "0.01", value: imageInterval,
          onchange: (e) => {
            imageInterval = parseFloat(e.target.value) || 0;
            store.points.forEach((p, i) => { p.t = i * imageInterval; });
            editor.draw();
            updateCounter();
          },
        }),
        h("span", {}, "s"),
      ),
      h("p", { style: "font-size:12px" },
        "Em uma foto não existe tempo. Informe de quanto em quanto tempo cada " +
        "posição foi registrada (por exemplo, o intervalo do flash estroboscópico)."),
    );
  }

  /* ------------------------------------------------------- escala */

  async function askScale() {
    const [a, b] = editor.scaleSegment;
    const pixels = Math.hypot(b.x - a.x, b.y - a.y);
    const meters = await askNumber({
      title: "Referência de escala",
      label: `O segmento marcado tem ${pixels.toFixed(0)} pixels. Qual o tamanho real?`,
      unit: "m",
      hint: "Uma régua, a altura de uma porta, o comprimento de uma mesa.",
    });
    if (meters && meters > 0) {
      store.scale = { reference_pixels: pixels, reference_meters: meters };
      toast(`Escala definida: 1 pixel = ${(meters / pixels * 100).toFixed(3)} cm.`);
    } else {
      editor.scaleSegment = [];
      editor.draw();
    }
    updateCounter();
  }

  /* -------------------------------------------- rastreio automatico */

  async function autoTrack(button) {
    if (!editor.bbox || editor.bbox.w < 5) {
      toast("Antes selecione o objeto: escolha o modo Objeto e arraste um retângulo.");
      return;
    }
    button.disabled = true;
    button.textContent = "Rastreando...";
    try {
      const res = await api.track({
        media_id: store.media.id,
        x: editor.bbox.x, y: editor.bbox.y, w: editor.bbox.w, h: editor.bbox.h,
        start_frame: store.currentFrame || 0,
        end_frame: null,
        step: 1,
      });
      store.points = res.points;
      editor.setPoints(store.points);
      editor.clearBox();
      updateCounter();
      toast(res.message);
    } catch (e) {
      toast(e.message);
    } finally {
      button.disabled = false;
      button.textContent = "Rastrear automaticamente";
    }
  }

  /* ------------------------------------------------------ contador */

  function updateCounter() {
    const n = store.points.length;
    counter.textContent = n === 0
      ? "Nenhum ponto marcado ainda."
      : `${n} ponto(s) marcado(s)${n < 3 ? " — são necessários pelo menos 3" : ""}.`;
    scaleLabel.textContent = store.scale
      ? `Escala: 1 px = ${(store.scale.reference_meters / store.scale.reference_pixels * 100).toFixed(3)} cm`
      : "Sem escala. Os resultados sairão estimados.";
    next.disabled = n < 3;
  }

  const next = h("button", {
    class: "btn btn--wide",
    onclick: () => navigate("properties"),
  }, "Características do objeto");

  updateCounter();

  const screen = h("div", { class: "screen" },
    h("div", { class: "crumbs" }, h("b", {}, "Marcar"), "›", "Características", "›", "Resultados"),
    h("h1", {}, "Trajetória"),
    h("p", { class: "lead" }, isVideo
      ? "Avance quadro a quadro e toque no objeto em cada posição."
      : "Toque em cada posição do objeto, do início para o fim."),

    editor.el,
    controls,
    modeChips,

    h("div", { class: "card" },
      counter,
      scaleLabel,
      isVideo ? h("button", {
        class: "btn btn--ghost btn--wide",
        onclick: (e) => autoTrack(e.target),
      }, "Rastrear automaticamente") : null,
      h("button", {
        class: "btn btn--quiet",
        onclick: () => {
          store.points.length = 0;
          editor.setPoints(store.points);
          updateCounter();
        },
      }, "Limpar todos os pontos"),
    ),

    next,
  );

  screen.addEventListener("screen:leave", () => editor.destroy());
  requestAnimationFrame(() => editor.resize());
  return screen;
}
