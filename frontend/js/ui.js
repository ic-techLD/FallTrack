/* Pequena camada de interface: criacao de elementos, avisos e formatacao.
   Nao ha framework: o app tem poucas telas e o DOM direto mantem o bundle
   em zero dependencias, o que facilita empacotar como aplicativo depois. */

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "html") el.innerHTML = value;
    else if (key.startsWith("on") && typeof value === "function") {
      el.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (key === "dataset") {
      Object.assign(el.dataset, value);
    } else if (key in el && key !== "list") {
      el[key] = value;
    } else {
      el.setAttribute(key, value);
    }
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

export function icon(path) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.innerHTML = path;
  return svg;
}

let toastTimer = null;
export function toast(message, ms = 3200) {
  const node = document.getElementById("toast");
  node.textContent = message;
  node.classList.add("is-visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove("is-visible"), ms);
}

/* Folha inferior reutilizavel. Retorna uma Promise com o valor ou null. */
export function sheet({ title, body, confirmLabel = "Confirmar", cancelLabel = "Cancelar", onConfirm }) {
  const root = document.getElementById("sheet");
  const titleEl = document.getElementById("sheet-title");
  const bodyEl = document.getElementById("sheet-body");
  const actionsEl = document.getElementById("sheet-actions");

  return new Promise((resolve) => {
    titleEl.textContent = title;
    bodyEl.replaceChildren(body);
    const close = (value) => {
      root.hidden = true;
      actionsEl.replaceChildren();
      bodyEl.replaceChildren();
      resolve(value);
    };
    actionsEl.replaceChildren(
      h("button", { class: "btn btn--ghost", onclick: () => close(null) }, cancelLabel),
      h("button", {
        class: "btn",
        onclick: () => close(onConfirm ? onConfirm() : true),
      }, confirmLabel),
    );
    root.querySelector("[data-close]").onclick = () => close(null);
    root.hidden = false;
  });
}

export function askNumber({ title, label, unit, value = "", hint }) {
  const input = h("input", { type: "number", step: "any", inputmode: "decimal", value });
  const body = h("div", { class: "field" },
    h("label", {}, label),
    h("div", { class: "field__unit" }, input, unit ? h("span", {}, unit) : null),
    hint ? h("p", { style: "margin-top:6px" }, hint) : null,
  );
  setTimeout(() => input.focus(), 60);
  return sheet({ title, body, onConfirm: () => {
    const n = parseFloat(input.value.replace(",", "."));
    return Number.isFinite(n) ? n : null;
  } });
}

/* ---------------------------------------------------------- formato */

export function num(value, decimals = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "sem dados";
  return Number(value).toLocaleString("pt-BR", {
    minimumFractionDigits: decimals, maximumFractionDigits: decimals,
  });
}

export function fmt(field) {
  if (!field || field.value === null || field.value === undefined) return "sem dados";
  return `${num(field.value, decimalsFor(field))} ${field.unit || ""}`.trim();
}

function decimalsFor(field) {
  if (field.unit === "pontos") return 0;
  if (field.unit === "s") return 3;
  return 2;
}

export function tag(kind) {
  const labels = {
    informado: "DADO INFORMADO", medido: "MEDIDO",
    estimado: "DADO ESTIMADO", ausente: "SEM DADO",
  };
  return h("span", { class: `tag tag--${kind}` }, labels[kind] || kind);
}

export function readout(field, showTag = true) {
  return h("div", { class: "readout" },
    h("span", { class: "readout__label" }, field.label, showTag ? tag(field.kind) : null),
    h("span", { class: "readout__value" }, fmt(field)),
  );
}

export function clockTime(seconds) {
  const s = Math.max(0, seconds || 0);
  const m = Math.floor(s / 60);
  return `${String(m).padStart(2, "0")}:${(s - m * 60).toFixed(2).padStart(5, "0")}`;
}

export function busy(message = "Processando") {
  return h("div", { class: "card", style: "justify-items:center;text-align:center" },
    h("div", { class: "spinner" }),
    h("p", {}, message),
  );
}
