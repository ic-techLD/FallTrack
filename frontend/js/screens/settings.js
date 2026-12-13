import { h, toast } from "../ui.js";
import { store, DEFAULT_SETTINGS } from "../store.js";

const GRAVIDADES = [
  ["Terra", 9.81], ["Lua", 1.62], ["Marte", 3.72], ["Júpiter", 24.79],
];

export function settingsScreen(navigate, params, health) {
  const gravityInput = h("input", {
    type: "number", step: "0.01", value: store.settings.gravity,
    onchange: (e) => { store.settings.gravity = parseFloat(e.target.value) || 9.81; },
  });

  const chips = h("div", { class: "chipset" },
    ...GRAVIDADES.map(([nome, valor]) => h("button", {
      class: "chip" + (Math.abs(store.settings.gravity - valor) < 0.01 ? " is-active" : ""),
      onclick: (e) => {
        store.settings.gravity = valor;
        gravityInput.value = valor;
        [...e.target.parentNode.children].forEach((c) => c.classList.remove("is-active"));
        e.target.classList.add("is-active");
      },
    }, nome)),
  );

  const toggle = (key, label, description) => h("label", {
    class: "checkline", style: "cursor:pointer",
  },
    h("input", {
      type: "checkbox", checked: store.settings[key],
      onchange: (e) => { store.settings[key] = e.target.checked; },
    }),
    h("span", {}, h("b", { style: "color:var(--ink)" }, label), h("br"), description),
  );

  return h("div", { class: "screen" },
    h("h1", {}, "Ajustes"),

    h("div", { class: "card" },
      h("h2", {}, "Gravidade"),
      chips,
      h("div", { class: "field" },
        h("label", {}, "Valor usado nos cálculos"),
        h("div", { class: "field__unit" }, gravityInput, h("span", {}, "m/s²")),
      ),
    ),

    h("div", { class: "card" },
      h("h2", {}, "Modelo de cálculo"),
      toggle("smooth_points", "Suavizar pontos",
        "Média móvel de 3 pontos, reduz o tremor da marcação manual."),
      toggle("calibrate_scale_by_gravity", "Estimar escala pela gravidade",
        "Sem referência de tamanho, supõe queda livre para converter pixels em metros. O resultado vira estimativa."),
      toggle("use_drag", "Resistência do ar (experimental)",
        "Arrasto quadrático. Exige massa e dimensões do objeto."),
    ),

    h("div", { class: "card" },
      h("h2", {}, "Sistema"),
      h("p", {}, health
        ? `API local ativa · limite de ${health.limits.max_upload_mb} MB por arquivo · ` +
          `vídeos de até ${health.limits.max_video_seconds} s`
        : "API local indisponível."),
      h("p", {}, "As mídias e as análises ficam apenas neste computador. Nada é enviado para a internet."),
    ),

    h("button", {
      class: "btn btn--ghost btn--wide",
      onclick: () => {
        Object.assign(store.settings, DEFAULT_SETTINGS);
        toast("Ajustes restaurados.");
        navigate("settings");
      },
    }, "Restaurar padrões"),
  );
}
