import { api } from "../api.js";
import { h, toast, busy } from "../ui.js";

export function analysesScreen(navigate) {
  const list = h("div", { class: "list" }, busy("Carregando análises salvas"));

  const screen = h("div", { class: "screen" },
    h("h1", {}, "Análises"),
    h("p", { class: "lead" }, "Tudo fica salvo apenas neste computador, na pasta data/analyses."),
    list,
  );

  api.listAnalyses().then(({ items }) => {
    if (!items.length) {
      list.replaceChildren(h("div", { class: "empty" },
        h("h2", {}, "Nenhuma análise salva"),
        h("p", {}, "As análises que você salvar aparecem aqui."),
        h("button", { class: "btn", onclick: () => navigate("home") }, "Fazer uma análise"),
      ));
      return;
    }
    list.replaceChildren(...items.map((item) => h("button", {
      class: "list__item",
      onclick: () => navigate("saved", { id: item.id }),
    },
      h("span", {},
        h("strong", {}, item.title || "Análise"),
        h("br"),
        h("small", {}, `${item.media_type === "video" ? "Vídeo" : "Imagem"} · ` +
          `${item.n_points || 0} pontos · qualidade ${item.quality || "?"}`),
      ),
      h("small", {}, new Date(item.created_at).toLocaleDateString("pt-BR")),
    )));
  }).catch((e) => {
    list.replaceChildren(h("div", { class: "note" }, e.message));
  });

  return screen;
}

export function savedAnalysisScreen(navigate, params, renderResult) {
  const wrap = h("div", { class: "screen" }, busy("Abrindo análise"));
  api.getAnalysis(params.id).then(async ({ analysis }) => {
    // a midia original pode ter sido apagada: nesse caso mostramos so os numeros
    let media = null;
    const mediaId = (analysis.media || {}).id;
    if (mediaId) {
      try {
        const response = await fetch(`/api/media/${mediaId}`);
        if (response.ok) media = (await response.json()).media;
      } catch (_) {
        media = null;
      }
    }
    wrap.replaceChildren(
      h("button", { class: "backlink", onclick: () => navigate("analyses") }, "‹ Análises"),
      ...renderResult(analysis.result, {
        readOnly: true, title: analysis.title,
        media, points: analysis.points,
      }),
      h("button", {
        class: "btn btn--danger btn--wide",
        onclick: async () => {
          await api.deleteAnalysis(params.id);
          toast("Análise excluída.");
          navigate("analyses");
        },
      }, "Excluir análise"),
    );
  }).catch((e) => wrap.replaceChildren(h("div", { class: "note" }, e.message)));
  return wrap;
}
