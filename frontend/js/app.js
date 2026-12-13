/* Roteador. Sem biblioteca: um mapa de rotas e uma funcao que troca o
   conteudo de <main>. Cada tela e uma funcao pura que devolve um elemento. */

import { api } from "./api.js";
import { store } from "./store.js";
import { toast } from "./ui.js";
import { homeScreen } from "./screens/home.js";
import { captureScreen } from "./screens/capture.js";
import { markScreen } from "./screens/mark.js";
import { propertiesScreen } from "./screens/properties.js";
import { resultsScreen, renderResult } from "./screens/results.js";
import { analysesScreen, savedAnalysisScreen } from "./screens/analyses.js";
import { settingsScreen } from "./screens/settings.js";

const main = document.getElementById("app");
const titleEl = document.getElementById("screen-title");
const tabbar = document.getElementById("tabbar");
let health = null;

const ROUTES = {
  home: { title: "Início", tab: "home", render: homeScreen },
  capture: { title: "Nova análise", tab: "home", render: captureScreen },
  mark: { title: "Trajetória", tab: "home", render: markScreen },
  properties: { title: "Objeto", tab: "home", render: propertiesScreen },
  results: { title: "Resultados", tab: "home", render: resultsScreen },
  analyses: { title: "Análises", tab: "analyses", render: analysesScreen },
  saved: {
    title: "Análise", tab: "analyses",
    render: (nav, params) => savedAnalysisScreen(nav, params, renderResult),
  },
  settings: {
    title: "Ajustes", tab: "settings",
    render: (nav, params) => settingsScreen(nav, params, health),
  },
};

export function navigate(name, params = {}) {
  const route = ROUTES[name] || ROUTES.home;

  // avisa a tela anterior para soltar camera, video e listeners
  const current = main.firstElementChild;
  if (current) current.dispatchEvent(new CustomEvent("screen:leave"));

  titleEl.textContent = route.title;
  [...tabbar.children].forEach((b) =>
    b.classList.toggle("is-active", b.dataset.route === route.tab));

  try {
    main.replaceChildren(route.render(navigate, params));
  } catch (e) {
    console.error(e);
    toast("Erro ao abrir a tela: " + e.message);
  }
  main.scrollTop = 0;
  history.replaceState({ name, params }, "", `#${name}`);
}

tabbar.addEventListener("click", (e) => {
  const button = e.target.closest("[data-route]");
  if (button) navigate(button.dataset.route);
});

/* relogio da barra de status, so para a simulacao ficar convincente */
function tickClock() {
  document.getElementById("clock").textContent =
    new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}
tickClock();
setInterval(tickClock, 20000);

/* estado do servidor Python */
api.health()
  .then((data) => {
    health = data;
    document.getElementById("server-state").className = "statusbar__state is-on";
    document.getElementById("server-state").title = "API local ativa";
  })
  .catch(() => {
    document.getElementById("server-state").className = "statusbar__state is-off";
    toast("API Python indisponível. Rode `python run.py` na pasta do projeto.");
  });

const start = (location.hash || "#home").slice(1);
navigate(ROUTES[start] && start !== "results" && start !== "mark" ? start : "home");
