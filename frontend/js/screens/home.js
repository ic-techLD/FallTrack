import { h } from "../ui.js";
import { store } from "../store.js";

const ICONS = {
  camera: '<path d="M4 8h3l1.5-2h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.4"/>',
  photo: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 16l5-4 4 3 3-2 6 4"/><circle cx="8.5" cy="9.5" r="1.4"/>',
  video: '<rect x="3" y="6" width="12" height="12" rx="2"/><path d="M15 10.5l6-3.5v10l-6-3.5z"/>',
  resume: '<path d="M12 3v9l5 3"/><circle cx="12" cy="12" r="9"/>',
};

function choice(iconPath, title, subtitle, onclick) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.innerHTML = iconPath;
  return h("button", { class: "choice", onclick },
    svg,
    h("span", {}, h("strong", {}, title), h("small", {}, subtitle)),
    h("em", {}, "›"),
  );
}

export function homeScreen(navigate) {
  const hasDraft = store.media && store.points.length > 0;

  return h("div", { class: "screen" },
    h("h1", {}, "Analisar um movimento"),
    h("p", { class: "lead" },
      "Grave ou escolha uma mídia, marque o objeto quadro a quadro e o app calcula velocidade, aceleração e a trajetória prevista."),

    hasDraft ? h("div", { class: "card" },
      h("h2", {}, "Análise em andamento"),
      h("p", {}, `${store.points.length} ponto(s) marcado(s) em ${store.media.filename}.`),
      h("div", { class: "btn-row" },
        h("button", { class: "btn", onclick: () => navigate("mark") }, "Continuar"),
        h("button", { class: "btn btn--ghost", onclick: () => { store.reset(); navigate("home"); } }, "Descartar"),
      ),
    ) : null,

    h("h3", {}, "Nova análise"),
    choice(ICONS.camera, "Câmera", "Gravar um vídeo ou tirar uma foto agora",
      () => navigate("capture", { source: "camera" })),
    choice(ICONS.video, "Vídeo da galeria", "Melhor precisão: tem tempo e vários quadros",
      () => navigate("capture", { source: "video" })),
    choice(ICONS.photo, "Foto da galeria", "Exige escala e intervalo entre os pontos",
      () => navigate("capture", { source: "photo" })),

    h("div", { class: "card card--flat" },
      h("h3", {}, "Para um bom resultado"),
      h("p", {}, "Câmera parada e perpendicular ao movimento, objeto bem visível, " +
        "e algo de tamanho conhecido no enquadramento para servir de escala."),
    ),
  );
}
