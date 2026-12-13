/* Estado da analise em andamento.
   Um objeto so, simples de inspecionar. Cada tela le e escreve aqui. */

const DEFAULT_SETTINGS = {
  gravity: 9.81,
  use_drag: false,
  air_density: 1.225,
  smooth_points: true,
  calibrate_scale_by_gravity: true,
};

function blankObject() {
  return {
    name: "Objeto", mass: null, width: null, height: null, depth: null,
    shape: "irregular", material: null, density: null,
    initial_velocity: null, initial_height: null, initial_angle: null, notes: "",
  };
}

export const store = {
  media: null,          // {id, type, info:{fps,...}}
  points: [],           // [{x,y,frame,t,source}] em pixels da midia
  scale: null,          // {reference_pixels, reference_meters}
  scaleSegment: null,   // [{x,y},{x,y}] para desenhar a referencia
  object: blankObject(),
  settings: { ...DEFAULT_SETTINGS },
  result: null,
  currentTime: 0,
  currentFrame: 0,

  reset() {
    this.media = null;
    this.points = [];
    this.scale = null;
    this.scaleSegment = null;
    this.object = blankObject();
    this.result = null;
    this.currentTime = 0;
    this.currentFrame = 0;
  },

  get fps() {
    return this.media && this.media.type === "video"
      ? Number(this.media.info.fps) : null;
  },

  get mediaHeight() {
    return this.media ? Number(this.media.info.height) : null;
  },

  analysisPayload() {
    return {
      points: this.points,
      scale: this.scale,
      fps: this.fps,
      image_height: this.mediaHeight,
      object: this.object,
      settings: this.settings,
      media: this.media
        ? { id: this.media.id, type: this.media.type, name: this.media.filename }
        : {},
    };
  },
};

export { DEFAULT_SETTINGS };
