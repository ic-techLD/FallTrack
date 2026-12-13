/* Ajustes do cálculo que não exigem reprocessar o vídeo. */

import type { AnalysisResult, AnalysisSettings, ModelName } from "../../api/types";
import { STANDARD_GRAVITY } from "../../api/defaults";
import { CheckField, NumberField, SelectField } from "../../components/Field";
import { formatNumber } from "../../lib/format";
import { MODEL_LABELS } from "../../lib/labels";

interface ControlsPanelProps {
  settings: AnalysisSettings;
  result: AnalysisResult | null;
  onChange: (settings: AnalysisSettings) => void;
}

const MODELS: ModelName[] = ["free_fall", "linear_drag", "quadratic_drag"];

function oddWindow(value: number): number {
  const rounded = Math.max(3, Math.min(101, Math.round(value)));
  return rounded % 2 === 0 ? rounded + 1 : rounded;
}

export function ControlsPanel({ settings, result, onChange }: ControlsPanelProps) {
  const { fit, smoothing, window, edits } = settings;
  const setFit = (patch: Partial<AnalysisSettings["fit"]>) =>
    onChange({ ...settings, fit: { ...fit, ...patch } });
  const setSmoothing = (patch: Partial<AnalysisSettings["smoothing"]>) =>
    onChange({ ...settings, smoothing: { ...smoothing, ...patch } });
  const effective = result?.window;

  return (
    <section className="panel stack" aria-labelledby="controls-title">
      <h2 id="controls-title" className="panel__title">
        Modelo e cálculo
      </h2>
      <SelectField
        label="Modelo vertical"
        value={fit.model}
        options={MODELS.map((m) => ({ value: m, label: MODEL_LABELS[m] ?? m }))}
        onChange={(model) => setFit({ model })}
        hint={
          fit.model === "free_fall"
            ? "y(t) = y₀ + v₀t + ½at²"
            : "Com escala em metros, g é fixado na referência e o arrasto é estimado."
        }
      />
      <div className="fields">
        <SelectField
          label="Movimento horizontal"
          value={String(fit.horizontal_degree) as "1" | "2"}
          options={[
            { value: "1", label: "Uniforme" },
            { value: "2", label: "Uniformemente variado" },
          ]}
          onChange={(value) => setFit({ horizontal_degree: value === "2" ? 2 : 1 })}
        />
        <NumberField
          label="g de referência (m/s²)"
          value={fit.g_reference}
          min={0.01}
          max={100}
          step={0.00001}
          onChange={(g) => g > 0 && setFit({ g_reference: g })}
          hint={fit.g_reference === STANDARD_GRAVITY ? "padrão: 9,80665" : undefined}
        />
      </div>
      <CheckField
        label="Comparar os três modelos"
        checked={fit.compare_models}
        onChange={(compare_models) => setFit({ compare_models })}
      />

      <h3 className="panel__title" style={{ marginTop: 8 }}>
        Suavização das derivadas
      </h3>
      <div className="fields">
        <SelectField
          label="Método"
          value={smoothing.method}
          options={[
            { value: "savgol", label: "Savitzky-Golay" },
            { value: "none", label: "Nenhuma" },
          ]}
          onChange={(method) => setSmoothing({ method })}
        />
        <NumberField
          label="Janela (pontos)"
          value={smoothing.window}
          min={3}
          max={101}
          step={2}
          disabled={smoothing.method === "none"}
          onChange={(value) => {
            const window = oddWindow(value);
            setSmoothing({ window, polyorder: Math.min(smoothing.polyorder, window - 1) });
          }}
        />
        <NumberField
          label="Ordem"
          value={smoothing.polyorder}
          min={2}
          max={5}
          disabled={smoothing.method === "none"}
          onChange={(value) =>
            setSmoothing({
              polyorder: Math.max(2, Math.min(5, Math.round(value), smoothing.window - 1)),
            })
          }
        />
      </div>

      <h3 className="panel__title" style={{ marginTop: 8 }}>
        Outliers
      </h3>
      <div className="fields">
        <NumberField
          label="Limiar (z robusto)"
          value={fit.outlier_threshold}
          min={1.5}
          max={10}
          step={0.5}
          onChange={(value) => setFit({ outlier_threshold: Math.max(1.5, Math.min(10, value)) })}
        />
      </div>
      <CheckField
        label="Excluir outliers do ajuste automaticamente"
        checked={fit.exclude_outliers}
        onChange={(exclude_outliers) => setFit({ exclude_outliers })}
      />

      <h3 className="panel__title" style={{ marginTop: 8 }}>
        Janela do ajuste
      </h3>
      <p className="field__hint mono">
        {effective
          ? `${formatNumber(effective.start_s, 3)} s a ${formatNumber(effective.end_s, 3)} s`
          : "todo o intervalo rastreado"}
      </p>
      {window ? (
        <div className="fields">
          <NumberField
            label="Início (s)"
            value={Math.round(window.start_s * 1000) / 1000}
            step={0.001}
            min={0}
            onChange={(start_s) =>
              start_s < window.end_s && onChange({ ...settings, window: { ...window, start_s } })
            }
          />
          <NumberField
            label="Fim (s)"
            value={Math.round(window.end_s * 1000) / 1000}
            step={0.001}
            min={0}
            onChange={(end_s) =>
              end_s > window.start_s && onChange({ ...settings, window: { ...window, end_s } })
            }
          />
        </div>
      ) : null}
      <div className="row">
        {window ? (
          <button
            type="button"
            className="button button--small"
            onClick={() => onChange({ ...settings, window: null })}
          >
            Usar todo o intervalo
          </button>
        ) : (
          <span className="field__hint">
            Arraste em um gráfico de tempo para escolher a janela.
          </span>
        )}
      </div>

      <h3 className="panel__title" style={{ marginTop: 8 }}>
        Edições manuais
      </h3>
      <p className="field__hint">
        {edits.excluded_frames.length} ponto(s) excluído(s), {edits.corrections.length}{" "}
        corrigido(s).
      </p>
      {edits.excluded_frames.length || edits.corrections.length ? (
        <div className="row">
          <button
            type="button"
            className="button button--small button--ghost"
            onClick={() =>
              onChange({ ...settings, edits: { excluded_frames: [], corrections: [] } })
            }
          >
            Desfazer todas as edições
          </button>
        </div>
      ) : null}
    </section>
  );
}
