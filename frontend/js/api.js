/* Comunicacao com a API local em Python.
   Todo erro do servidor vira um Error com mensagem em portugues, pronta para
   ser mostrada ao usuario. Nenhuma tela precisa saber de HTTP. */

const BASE = "";

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(BASE + path, options);
  } catch (e) {
    throw new Error("Servidor Python indisponivel. Verifique se `python run.py` esta rodando.");
  }
  const isJson = (response.headers.get("content-type") || "").includes("json");
  const data = isJson ? await response.json() : null;
  if (!response.ok) {
    const msg = (data && (data.error || data.detail)) || "Falha ao processar a requisicao.";
    const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    err.hint = data && data.hint;
    throw err;
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),

  uploadMedia(file, onProgress) {
    // XMLHttpRequest em vez de fetch: precisamos do progresso do upload.
    return new Promise((resolve, reject) => {
      const form = new FormData();
      form.append("file", file, file.name || "midia");
      const xhr = new XMLHttpRequest();
      xhr.open("POST", BASE + "/api/media/upload");
      xhr.upload.onprogress = (e) => {
        if (onProgress && e.lengthComputable) onProgress(e.loaded / e.total);
      };
      xhr.onload = () => {
        let data = {};
        try { data = JSON.parse(xhr.responseText); } catch (_) {}
        if (xhr.status >= 200 && xhr.status < 300) resolve(data);
        else reject(new Error(data.error || data.detail || "Falha no envio do arquivo."));
      };
      xhr.onerror = () => reject(new Error("Falha de conexao ao enviar o arquivo."));
      xhr.send(form);
    });
  },

  mediaUrl: (id) => `${BASE}/api/media/${id}/file`,
  frameUrl: (id, index) => `${BASE}/api/media/${id}/frame/${index}`,
  candidates: (id, frame = 0) => request(`/api/media/${id}/candidates?frame=${frame}`),

  track: (body) => request("/api/tracking/auto", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }),

  analyze: (body) => request("/api/analysis", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }),

  listAnalyses: () => request("/api/analyses"),
  getAnalysis: (id) => request(`/api/analyses/${id}`),
  saveAnalysis: (body) => request("/api/analyses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }),
  deleteAnalysis: (id) => request(`/api/analyses/${id}`, { method: "DELETE" }),

  chartPngUrl: BASE + "/api/charts/png",
};
