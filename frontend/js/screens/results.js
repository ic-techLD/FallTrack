/* Tela de resultados.

   Ordem proposital: primeiro o veredito (qualidade), depois os numeros,
   depois a trajetoria desenhada, depois os graficos. Quem so quer o resultado
   para no primeiro cartao; quem quer entender continua descendo. */

import { api } from "../api.js";
import { chartCard } from "../charts.js";
import { MediaEditor } from "../marker.js";
import { store } from "../store.js";
import { busy, h, readout, tag, toast } from "../ui.js";

export function resultsScreen(navigate) {
  const wrap = h("div", { class: "screen" }, busy("Calculando com o Python"));

  api.analyze(store.analysisPayload())
    .then((result) => {
      store.result = result;
      if (!result.ok) {
        wrap.replaceChildren(
          h("button", { class: "backlink", onclick: () => navigate("mark") }, "‹ Trajetória"),
          h("h1", {}, "Sem previsão"),
          h("div", { class: "note" }, result.message),
          h("p", {}, result.reason),
          h("div", { class: "note note--info" }, result.hint),
          h("button", { class: "btn btn--wide", onclick: () => navigate("mark") },
            "Voltar e marcar mais pontos"),
        );
        return;
      }
      wrap.replaceChildren(
        h("button", { class: "backlink", onclick: () => navigate("properties") }, "‹ Características"),
        ...renderResult(result, { onSave: () => saveAnalysis(result, navigate) }),
      );
    })
    .catch((e) => {
      wrap.replaceChildren(
        h("div", { class: "note" }, e.message),
        h("button", { class: "btn btn--wide", onclick: () => navigate("mark") }, "Voltar"),
      );
    });

  return wrap;
}

/* Reaproveitada pela tela de analises salvas. */
export function renderResult(result, { onSave, readOnly = false, title,
                                       media: mediaOverride, points } = {}) {
  if (!result || !result.ok) {
    return [h("div", { class: "note" }, (result && result.message) || "Análise indisponível.")];
  }

  const rel = result.reliability;
  const nodes = [];

  nodes.push(h("h1", {}, title || "Resultados"));

  /* ---------------------------------------------------- qualidade */
  nodes.push(h("div", { class: "card" },
    h("h2", {}, `Qualidade da análise: ${rel.label}`),
    h("div", { class: "meter" }, h("span", { style: `width:${rel.score}%` })),
    ...rel.checks.map((c) => h("div", { class: "checkline" },
      h("i", { class: c.ok ? "ok" : "no" }, c.ok ? "✓" : "!"),
      h("span", {}, h("b", { style: "color:var(--ink)" }, c.label), " — ", c.detail),
    )),
  ));

  (result.warnings || []).forEach((w) => nodes.push(h("div", { class: "note" }, w)));

  /* ------------------------------------------------------- resumo */
  nodes.push(h("div", { class: "card" },
    h("h2", {}, "Resumo"),
    h("p", {}, `${result.object.name} · ${result.input.n_points} pontos · ` +
      `${result.media.type === "video" ? "vídeo" : "imagem"}`),
    h("div", { class: "readout__grid" }, ...result.summary.map((f) => readout(f))),
  ));

  /* ---------------------------------------------------- trajetoria */
  if (result.media && result.media.id) {
    const media = mediaOverride
      || (store.media && store.media.id === result.media.id ? store.media : null);
    if (media) {
      const viewer = new MediaEditor({
        media, points: points || store.points, mode: "ver",
        onChange: () => {}, timeOf: (i) => i,
      });
      viewer.canvas.style.pointerEvents = "none";
      if (result.prediction && result.prediction.available) {
        viewer.setPrediction(result.prediction.points_px);
      }
      nodes.push(h("div", { class: "card" },
        h("h2", {}, "Trajetória sobre a mídia"),
        viewer.el,
        h("div", { class: "legend" },
          h("span", {}, h("i", { style: "background:#1b4fa8" }), "observada"),
          h("span", {}, h("i", { style: "background:#e0641c" }), "prevista"),
        ),
        result.prediction && result.prediction.available
          ? h("p", { style: "font-size:12px" }, result.prediction.note)
          : h("div", { class: "note" }, "Não existem dados suficientes para uma previsão confiável."),
      ));
      requestAnimationFrame(() => viewer.resize());
    }
  }

  /* ------------------------------------------------------ graficos */
  const series = result.series || {};
  Object.keys(series).forEach((key) => nodes.push(chartCard(series[key])));

  /* -------------------------------------------------- dados fisicos */
  const p = result.physics;
  nodes.push(h("div", { class: "card" },
    h("h2", {}, "Dados físicos utilizados"),
    h("p", {}, `Modelo: ${p.model}`),
    h("div", { class: "readout__grid" },
      readout(p.gravity_used), readout(p.measured_gravity),
      readout(p.initial_velocity_x), readout(p.initial_velocity_y),
      readout(p.mass), readout(p.terminal_velocity),
    ),
    h("p", { style: "font-size:12px" },
      `Ajuste da parábola: R² = ${p.fit_quality_r2}` +
      (p.gravity_error_percent !== null && p.gravity_error_percent !== undefined
        ? ` · diferença para g: ${p.gravity_error_percent}%` : "")),
  ));

  /* ---------------------------------------------------- objeto */
  nodes.push(h("div", { class: "card" },
    h("h2", {}, "Características informadas"),
    h("div", { class: "readout__grid" }, ...result.object.fields.map((f) => readout(f))),
  ));

  nodes.push(h("div", { class: "note" }, result.disclaimer));

  if (!readOnly) {
    nodes.push(h("div", { class: "btn-row" },
      h("button", { class: "btn", onclick: onSave }, "Salvar análise"),
      h("button", { class: "btn btn--ghost", onclick: () => exportChart(series) }, "Exportar gráfico"),
    ));
  }

  return nodes;
}

async function saveAnalysis(result, navigate) {
  try {
    await api.saveAnalysis({
      title: `${store.object.name} · ${new Date().toLocaleString("pt-BR")}`,
      media: result.media,
      points: store.points,
      scale: store.scale,
      object: store.object,
      settings: store.settings,
      result,
    });
    toast("Análise salva.");
    navigate("analyses");
  } catch (e) {
    toast(e.message);
  }
}

/* Gera um PNG no Matplotlib e abre em outra aba, pronto para o relatorio. */
async function exportChart(series) {
  const chart = series.trajectory_xy || Object.values(series)[0];
  if (!chart) return;
  try {
    const res = await fetch(api.chartPngUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chart }),
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "trajetoria.png";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  } catch (e) {
    toast("Não foi possível gerar a imagem do gráfico.");
  }
}
