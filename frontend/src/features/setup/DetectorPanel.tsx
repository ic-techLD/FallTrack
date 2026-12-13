/* Escolha e ajuste do detector de objeto. */

import type { DetectorConfig, Hsv } from "../../api/types";
import { DEFAULT_COLOR_DETECTOR } from "../../api/defaults";
import { NumberField, SelectField } from "../../components/Field";
import { hsvCenter, hsvToCss } from "../../lib/color";
import { DETECTOR_LABELS } from "../../lib/labels";

interface DetectorPanelProps {
  detector: DetectorConfig;
  seedChosen: boolean;
  picking: boolean;
  previewing: boolean;
  onChange: (detector: DetectorConfig) => void;
  onPick: () => void;
  onPreview: () => void;
  frameCenter: { x: number; y: number };
}

const HSV_LIMITS: Hsv = [179, 255, 255];
const CHANNELS = ["H", "S", "V"] as const;

function defaultFor(
  kind: DetectorConfig["kind"],
  center: { x: number; y: number },
): DetectorConfig {
  if (kind === "color") return DEFAULT_COLOR_DETECTOR;
  if (kind === "background") {
    return { kind: "background", history: 200, var_threshold: 32, min_area_px: 20 };
  }
  return { kind: "template", seed: center, template_size: 40, search_margin: 120, min_score: 0.55 };
}

export function DetectorPanel({
  detector,
  seedChosen,
  picking,
  previewing,
  onChange,
  onPick,
  onPreview,
  frameCenter,
}: DetectorPanelProps) {
  const setHsv = (bound: "hsv_lower" | "hsv_upper", index: number, value: number) => {
    if (detector.kind !== "color") return;
    const next: Hsv = [...detector[bound]];
    next[index] = Math.round(Math.min(Math.max(value, 0), HSV_LIMITS[index] ?? 255));
    onChange({ ...detector, [bound]: next });
  };

  return (
    <section className="panel stack" aria-labelledby="detector-title">
      <h2 id="detector-title" className="panel__title">
        Objeto
      </h2>
      <SelectField
        label="Método de detecção"
        value={detector.kind}
        options={(Object.keys(DETECTOR_LABELS) as DetectorConfig["kind"][]).map((kind) => ({
          value: kind,
          label: DETECTOR_LABELS[kind],
        }))}
        onChange={(kind) => onChange(defaultFor(kind, frameCenter))}
      />

      {detector.kind !== "background" ? (
        <div className="row">
          <button type="button" className="button" aria-pressed={picking} onClick={onPick}>
            {picking ? "Clique sobre o objeto no vídeo" : "Escolher objeto com clique"}
          </button>
          {detector.kind === "template" && !seedChosen ? (
            <span className="field__hint">Obrigatório para este método.</span>
          ) : null}
        </div>
      ) : null}

      {detector.kind === "color" ? (
        <>
          <div className="row">
            <span
              className="swatch"
              style={{ background: hsvToCss(hsvCenter(detector.hsv_lower, detector.hsv_upper)) }}
              aria-hidden="true"
            />
            <span className="field__hint">
              Faixa em HSV (H de 0 a 179). Uma matiz inicial maior que a final cobre os vermelhos.
            </span>
          </div>
          <div className="fields">
            {CHANNELS.map((channel, index) => (
              <NumberField
                key={`lo-${channel}`}
                label={`${channel} mínimo`}
                value={detector.hsv_lower[index] ?? 0}
                min={0}
                max={HSV_LIMITS[index]}
                onChange={(v) => setHsv("hsv_lower", index, v)}
              />
            ))}
            {CHANNELS.map((channel, index) => (
              <NumberField
                key={`hi-${channel}`}
                label={`${channel} máximo`}
                value={detector.hsv_upper[index] ?? 0}
                min={0}
                max={HSV_LIMITS[index]}
                onChange={(v) => setHsv("hsv_upper", index, v)}
              />
            ))}
          </div>
          <NumberField
            label="Área mínima (px²)"
            value={detector.min_area_px}
            min={1}
            onChange={(v) => onChange({ ...detector, min_area_px: Math.max(1, Math.round(v)) })}
          />
        </>
      ) : null}

      {detector.kind === "background" ? (
        <div className="fields">
          <NumberField
            label="Histórico (quadros)"
            value={detector.history}
            min={10}
            max={5000}
            onChange={(v) => onChange({ ...detector, history: Math.round(v) })}
          />
          <NumberField
            label="Sensibilidade"
            value={detector.var_threshold}
            min={2}
            max={500}
            hint="Menor detecta mais movimento"
            onChange={(v) => onChange({ ...detector, var_threshold: v })}
          />
          <NumberField
            label="Área mínima (px²)"
            value={detector.min_area_px}
            min={1}
            onChange={(v) => onChange({ ...detector, min_area_px: Math.max(1, Math.round(v)) })}
          />
        </div>
      ) : null}

      {detector.kind === "template" ? (
        <div className="fields">
          <NumberField
            label="Tamanho do modelo (px)"
            value={detector.template_size}
            min={8}
            max={400}
            onChange={(v) => onChange({ ...detector, template_size: Math.round(v) })}
          />
          <NumberField
            label="Margem de busca (px)"
            value={detector.search_margin}
            min={16}
            max={2000}
            onChange={(v) => onChange({ ...detector, search_margin: Math.round(v) })}
          />
          <NumberField
            label="Semelhança mínima"
            value={detector.min_score}
            min={0.1}
            max={1}
            step={0.05}
            onChange={(v) => onChange({ ...detector, min_score: v })}
          />
        </div>
      ) : null}

      <div className="row">
        <button type="button" className="button" onClick={onPreview} disabled={previewing}>
          {previewing ? "Gerando pré-visualização" : "Pré-visualizar detecção neste quadro"}
        </button>
      </div>
    </section>
  );
}
