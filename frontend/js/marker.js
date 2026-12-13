/* Editor da midia: video ou imagem com uma camada de desenho por cima.

   Ideia central: os pontos sao guardados SEMPRE em pixels da midia original
   (por exemplo 1920x1080), nunca em pixels da tela. Assim a marcacao continua
   valida quando a tela muda de tamanho, quando o celular gira e quando os
   mesmos pontos vao para o Python. As funcoes toMedia() e toScreen() sao as
   unicas que conhecem o fator de conversao.

   Modos:
     marcar    - toque adiciona um ponto
     mover     - arraste um ponto existente
     apagar    - toque em um ponto para remove-lo
     escala    - dois toques definem um segmento de tamanho conhecido
     objeto    - arraste um retangulo em volta do objeto (rastreio automatico)
*/

import { h, toast } from "./ui.js";

const HIT_RADIUS = 18;      // raio de toque, em pixels de tela
const COLOR_OBSERVED = "#1b4fa8";
const COLOR_PREDICTED = "#e0641c";
const COLOR_SCALE = "#1b7f5a";

export class MediaEditor {
  constructor({ media, points, scaleSegment, mode = "marcar", onChange, onFrame, timeOf }) {
    this.media = media;
    this.points = points;
    this.scaleSegment = scaleSegment || null;
    this.prediction = null;
    this.bbox = null;
    this.mode = mode;
    this.onChange = onChange || (() => {});
    this.onFrame = onFrame || (() => {});
    this.timeOf = timeOf || ((index) => index);
    this.dragIndex = -1;
    this.dragStart = null;

    this.canvas = h("canvas", { class: "stage__canvas" });
    this.ctx = this.canvas.getContext("2d");

    this.isVideo = media.type === "video";
    this.el = this.isVideo ? this.buildVideo() : this.buildImage();

    this.bindPointer();
    window.addEventListener("resize", this.resize);
  }

  /* ------------------------------------------------------- montagem */

  buildVideo() {
    this.usesFrames = false;     // true quando o navegador nao decodifica o video
    this._frame = 0;

    this.video = h("video", {
      class: "stage__media", playsInline: true, preload: "auto",
      src: `/api/media/${this.media.id}/file`,
    });
    // camada alternativa: quadros JPEG renderizados pelo OpenCV no servidor
    this.frameImg = h("img", {
      class: "stage__media", alt: "quadro do vídeo", style: "display:none",
    });
    this.frameImg.addEventListener("load", () => { this.resize(); this.draw(); this.report(); });

    this.video.addEventListener("loadedmetadata", () => {
      this.resize();
      // sem isto o navegador nao decodifica nenhum quadro ate o video tocar,
      // e a area de marcacao aparece em branco
      if (this.video.currentTime === 0) this.video.currentTime = 0.001;
      this.draw();
    });
    this.video.addEventListener("seeked", () => { this.draw(); this.report(); });
    this.video.addEventListener("timeupdate", () => { this.draw(); this.report(); });
    this.video.addEventListener("error", () => this.useServerFrames());

    // alguns codecs (MPEG-4 parte 2, HEVC antigo) o OpenCV le mas o navegador
    // nao. Se nenhum quadro aparecer, passamos a pedir os quadros ao Python.
    setTimeout(() => {
      if (!this.usesFrames && !this.video.videoWidth) this.useServerFrames();
    }, 2500);

    return h("div", { class: "stage" }, this.video, this.frameImg, this.canvas);
  }

  /** Troca o <video> pelos quadros JPEG vindos do OpenCV. */
  useServerFrames() {
    if (this.usesFrames) return;
    this.usesFrames = true;
    this.video.pause();
    this.video.style.display = "none";
    this.frameImg.style.display = "block";
    this.seekFrame(this._frame || 0);
    if (this.onFallback) this.onFallback();
  }

  /** O navegador consegue reproduzir este vídeo? */
  get canPlay() {
    return this.isVideo && !this.usesFrames;
  }

  buildImage() {
    this.image = h("img", {
      class: "stage__media", alt: "midia analisada",
      src: `/api/media/${this.media.id}/file`,
    });
    this.image.addEventListener("load", () => { this.resize(); this.draw(); });
    return h("div", { class: "stage" }, this.image, this.canvas);
  }

  get naturalSize() {
    if (this.isVideo) {
      return { w: this.video.videoWidth || this.media.info.width,
               h: this.video.videoHeight || this.media.info.height };
    }
    return { w: this.image.naturalWidth || this.media.info.width,
             h: this.image.naturalHeight || this.media.info.height };
  }

  /* ---------------------------------------------------- coordenadas */

  toMedia(clientX, clientY) {
    const rect = this.canvas.getBoundingClientRect();
    const { w, h: nh } = this.naturalSize;
    return {
      x: ((clientX - rect.left) / rect.width) * w,
      y: ((clientY - rect.top) / rect.height) * nh,
    };
  }

  toScreen(point) {
    const rect = this.canvas.getBoundingClientRect();
    const { w, h: nh } = this.naturalSize;
    return { x: (point.x / w) * rect.width, y: (point.y / nh) * rect.height };
  }

  /* -------------------------------------------------------- eventos */

  bindPointer() {
    this.canvas.addEventListener("pointerdown", (e) => {
      this.canvas.setPointerCapture(e.pointerId);
      const p = this.toMedia(e.clientX, e.clientY);

      if (this.mode === "objeto") { this.dragStart = p; return; }
      if (this.mode === "escala") { this.addScalePoint(p); return; }

      const index = this.hitTest(e.clientX, e.clientY);
      if (this.mode === "apagar") {
        if (index >= 0) { this.points.splice(index, 1); this.commit(); }
        else toast("Toque exatamente sobre um ponto para apagar.");
        return;
      }
      if (this.mode === "mover") {
        if (index >= 0) this.dragIndex = index;
        else toast("Toque em um ponto para arrasta-lo.");
        return;
      }
      if (this.mode === "marcar") this.addPoint(p);
    });

    this.canvas.addEventListener("pointermove", (e) => {
      if (this.dragIndex >= 0) {
        const p = this.toMedia(e.clientX, e.clientY);
        this.points[this.dragIndex].x = p.x;
        this.points[this.dragIndex].y = p.y;
        this.draw();
      } else if (this.dragStart && this.mode === "objeto") {
        const p = this.toMedia(e.clientX, e.clientY);
        this.bbox = {
          x: Math.min(this.dragStart.x, p.x), y: Math.min(this.dragStart.y, p.y),
          w: Math.abs(p.x - this.dragStart.x), h: Math.abs(p.y - this.dragStart.y),
        };
        this.draw();
      }
    });

    const finish = () => {
      if (this.dragIndex >= 0) { this.dragIndex = -1; this.commit(); }
      if (this.dragStart) { this.dragStart = null; this.onChange(); }
    };
    this.canvas.addEventListener("pointerup", finish);
    this.canvas.addEventListener("pointercancel", finish);
  }

  hitTest(clientX, clientY) {
    const rect = this.canvas.getBoundingClientRect();
    const local = { x: clientX - rect.left, y: clientY - rect.top };
    let best = -1, bestDist = HIT_RADIUS;
    this.points.forEach((point, i) => {
      const s = this.toScreen(point);
      const d = Math.hypot(s.x - local.x, s.y - local.y);
      if (d < bestDist) { bestDist = d; best = i; }
    });
    return best;
  }

  /* --------------------------------------------------------- pontos */

  addPoint(p) {
    const frame = this.isVideo ? this.currentFrame() : null;
    if (this.isVideo && this.points.some((pt) => pt.frame === frame)) {
      toast("Este frame já tem um ponto. Avance um frame antes de marcar.");
      return;
    }
    const fps = Number(this.media.info.fps) || 30;
    this.points.push({
      x: p.x, y: p.y, frame,
      t: this.isVideo
        ? (this.usesFrames ? frame / fps : this.video.currentTime)
        : this.timeOf(this.points.length),
      source: "manual",
    });
    this.commit();
  }

  addScalePoint(p) {
    if (!this.scaleSegment || this.scaleSegment.length >= 2) this.scaleSegment = [];
    this.scaleSegment.push(p);
    this.draw();
    if (this.scaleSegment.length === 2) this.onChange({ scaleReady: true });
  }

  setPoints(points) { this.points = points; this.draw(); }
  setPrediction(points) { this.prediction = points; this.draw(); }
  setMode(mode) { this.mode = mode; this.draw(); }
  clearBox() { this.bbox = null; this.draw(); }

  commit() {
    this.points.sort((a, b) => (a.t ?? 0) - (b.t ?? 0));
    this.draw();
    this.onChange();
  }

  /* --------------------------------------------------------- video */

  currentFrame() {
    if (this.usesFrames) return this._frame;
    const fps = Number(this.media.info.fps) || 30;
    return Math.round(this.video.currentTime * fps);
  }

  seekFrame(frame) {
    const fps = Number(this.media.info.fps) || 30;
    const total = Number(this.media.info.frame_count) || 0;
    const clamped = Math.max(0, Math.min(frame, Math.max(0, total - 1)));
    if (this.usesFrames) {
      this._frame = clamped;
      this.frameImg.src = `/api/media/${this.media.id}/frame/${clamped}`;
      return;
    }
    this.video.currentTime = clamped / fps;
  }

  stepFrame(delta) {
    if (!this.usesFrames) this.video.pause();
    this.seekFrame(this.currentFrame() + delta);
  }

  report() {
    if (!this.isVideo) return;
    const fps = Number(this.media.info.fps) || 30;
    const frame = this.currentFrame();
    const time = this.usesFrames ? frame / fps : this.video.currentTime;
    this.onFrame({ time, frame });
  }

  /* -------------------------------------------------------- desenho */

  resize = () => {
    const rect = this.canvas.getBoundingClientRect();
    if (!rect.width) return;
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(rect.width * dpr);
    this.canvas.height = Math.round(rect.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.draw();
  };

  draw() {
    const ctx = this.ctx;
    const rect = this.canvas.getBoundingClientRect();
    if (!rect.width) return;
    ctx.clearRect(0, 0, rect.width, rect.height);

    // trajetoria prevista, por baixo
    if (this.prediction && this.prediction.length > 1) {
      ctx.save();
      ctx.setLineDash([7, 6]);
      ctx.strokeStyle = COLOR_PREDICTED;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      this.prediction.forEach((p, i) => {
        const s = this.toScreen(p);
        i === 0 ? ctx.moveTo(s.x, s.y) : ctx.lineTo(s.x, s.y);
      });
      ctx.stroke();
      ctx.restore();
    }

    // segmento de escala
    if (this.scaleSegment && this.scaleSegment.length) {
      ctx.save();
      ctx.strokeStyle = COLOR_SCALE;
      ctx.fillStyle = COLOR_SCALE;
      ctx.lineWidth = 2;
      const a = this.toScreen(this.scaleSegment[0]);
      ctx.beginPath(); ctx.arc(a.x, a.y, 4, 0, Math.PI * 2); ctx.fill();
      if (this.scaleSegment[1]) {
        const b = this.toScreen(this.scaleSegment[1]);
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        ctx.beginPath(); ctx.arc(b.x, b.y, 4, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }

    // caixa do objeto
    if (this.bbox) {
      const a = this.toScreen({ x: this.bbox.x, y: this.bbox.y });
      const b = this.toScreen({ x: this.bbox.x + this.bbox.w, y: this.bbox.y + this.bbox.h });
      ctx.save();
      ctx.strokeStyle = COLOR_PREDICTED;
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 4]);
      ctx.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y);
      ctx.restore();
    }

    // trajetoria observada
    if (this.points.length > 1) {
      ctx.save();
      ctx.strokeStyle = COLOR_OBSERVED;
      ctx.lineWidth = 2;
      ctx.beginPath();
      this.points.forEach((p, i) => {
        const s = this.toScreen(p);
        i === 0 ? ctx.moveTo(s.x, s.y) : ctx.lineTo(s.x, s.y);
      });
      ctx.stroke();
      ctx.restore();
    }

    const activeFrame = this.isVideo ? this.currentFrame() : null;
    this.points.forEach((p, i) => {
      const s = this.toScreen(p);
      const isCurrent = activeFrame !== null && p.frame === activeFrame;
      ctx.save();
      ctx.beginPath();
      ctx.arc(s.x, s.y, isCurrent ? 8 : 6, 0, Math.PI * 2);
      ctx.fillStyle = p.source === "auto" ? "#ffffff" : COLOR_OBSERVED;
      ctx.fill();
      ctx.lineWidth = isCurrent ? 3 : 2;
      ctx.strokeStyle = isCurrent ? COLOR_PREDICTED : COLOR_OBSERVED;
      ctx.stroke();
      if (i === 0 || i === this.points.length - 1) {
        ctx.fillStyle = COLOR_OBSERVED;
        ctx.font = "600 11px -apple-system, system-ui, sans-serif";
        const rotulo = i === 0 ? "início" : "fim";
        const dentro = Math.max(14, Math.min(s.y - 8, rect.height - 6));
        ctx.fillText(rotulo, Math.min(s.x + 10, rect.width - 44), dentro);
      }
      ctx.restore();
    });
  }

  destroy() {
    window.removeEventListener("resize", this.resize);
    if (this.video && !this.usesFrames) this.video.pause();
  }
}
