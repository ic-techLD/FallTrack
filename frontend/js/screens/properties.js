/* Caracteristicas do objeto.

   Nenhum campo e obrigatorio: a queda livre e calculada so com os pontos e o
   tempo. Cada campo preenchido melhora um resultado especifico, e a tela diz
   qual. Isso evita a sensacao de formulario burocratico. */

import { h, toast } from "../ui.js";
import { store } from "../store.js";

const FORMATOS = [
  ["irregular", "Irregular"], ["esfera", "Esfera"], ["cubo", "Cubo"],
  ["cilindro", "Cilindro"], ["placa", "Placa"], ["gota", "Gota"],
];

const MATERIAIS = ["", "aco", "aluminio", "madeira", "plastico", "borracha",
                   "vidro", "isopor", "papel"];

function field(label, key, unit, hint) {
  const input = h("input", {
    type: "number", step: "any", inputmode: "decimal",
    value: store.object[key] ?? "",
    placeholder: "não informado",
    onchange: (e) => {
      const v = parseFloat(String(e.target.value).replace(",", "."));
      store.object[key] = Number.isFinite(v) ? v : null;
    },
  });
  return h("div", { class: "field" },
    h("label", {}, label),
    h("div", { class: "field__unit" }, input, unit ? h("span", {}, unit) : null),
    hint ? h("p", { style: "font-size:11.5px" }, hint) : null,
  );
}

export function propertiesScreen(navigate) {
  if (!store.media) { navigate("home"); return h("div"); }

  return h("div", { class: "screen" },
    h("button", { class: "backlink", onclick: () => navigate("mark") }, "‹ Trajetória"),
    h("div", { class: "crumbs" }, "Marcar", "›", h("b", {}, "Características"), "›", "Resultados"),
    h("h1", {}, "Características do objeto"),
    h("p", { class: "lead" },
      "Tudo aqui é opcional. Os campos preenchidos entram nos cálculos como " +
      "dado informado; o que faltar o app estima e sinaliza."),

    h("div", { class: "card" },
      h("h2", {}, "Identificação"),
      h("div", { class: "field" },
        h("label", {}, "Nome"),
        h("input", {
          type: "text", value: store.object.name || "", placeholder: "bola de tênis",
          onchange: (e) => { store.object.name = e.target.value || "Objeto"; },
        }),
      ),
      h("div", { class: "grid-2" },
        h("div", { class: "field" },
          h("label", {}, "Formato"),
          h("select", {
            onchange: (e) => { store.object.shape = e.target.value; },
          }, ...FORMATOS.map(([v, t]) => h("option", {
            value: v, selected: store.object.shape === v,
          }, t))),
        ),
        h("div", { class: "field" },
          h("label", {}, "Material"),
          h("select", {
            onchange: (e) => { store.object.material = e.target.value || null; },
          }, ...MATERIAIS.map((m) => h("option", {
            value: m, selected: store.object.material === m,
          }, m || "não informado"))),
        ),
      ),
    ),

    h("div", { class: "card" },
      h("h2", {}, "Massa e dimensões"),
      h("div", { class: "grid-2" },
        field("Massa", "mass", "kg", "Sem massa, o arrasto não pode ser calculado."),
        field("Densidade", "density", "kg/m³", "Se faltar massa, ela é estimada por densidade × volume."),
      ),
      h("div", { class: "grid-2" },
        field("Largura", "width", "m"),
        field("Altura", "height", "m"),
      ),
      field("Profundidade", "depth", "m", "Usada no volume e na área frontal."),
    ),

    h("div", { class: "card" },
      h("h2", {}, "Condições iniciais"),
      field("Altura inicial", "initial_height", "m",
        "Distância até o solo no primeiro ponto marcado. É o que permite prever o tempo total de queda."),
      h("div", { class: "grid-2" },
        field("Velocidade inicial", "initial_velocity", "m/s"),
        field("Ângulo inicial", "initial_angle", "graus"),
      ),
    ),

    h("div", { class: "note note--info" },
      "Use metros e quilogramas. 30 cm são 0,3 m; 250 g são 0,25 kg."),

    h("button", {
      class: "btn btn--wide",
      onclick: () => {
        if (store.points.length < 3) { toast("Marque pelo menos 3 pontos."); return; }
        navigate("results");
      },
    }, "Calcular"),
  );
}
