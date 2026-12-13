export type Step = "video" | "setup" | "processing" | "results";

export const STEPS: { id: Step; label: string }[] = [
  { id: "video", label: "Vídeo" },
  { id: "setup", label: "Calibração e objeto" },
  { id: "processing", label: "Processamento" },
  { id: "results", label: "Resultados" },
];
