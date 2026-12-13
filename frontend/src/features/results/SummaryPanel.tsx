/* Resumo numérico: comparação com g, queda, parâmetros e comparação de modelos. */

import type { AnalysisResult, Fit } from "../../api/types";
import { Notice } from "../../components/Notice";
import { formatNumber, formatPercent, formatQuantity, formatWithError } from "../../lib/format";
import { MODEL_LABELS, PARAMETER_LABELS, label } from "../../lib/labels";

function bestByAic(fits: Fit[]): string | null {
  let best: Fit | null = null;
  for (const fit of fits) {
    if (fit.metrics.aic === null) continue;
    if (!best || (best.metrics.aic !== null && fit.metrics.aic < best.metrics.aic)) best = fit;
  }
  return best?.model ?? null;
}

export function MetricCards({ result }: { result: AnalysisResult }) {
  const unit = result.unit;
  const gravity = result.gravity;
  const fall = result.fall;
  const accel =
    result.vertical_fit?.acceleration ??
    result.comparisons.find((f) => f.model === "free_fall")?.acceleration;
  return (
    <div className="metrics">
      <div className="metric metric--accent">
        <div className="metric__label">Aceleração estimada</div>
        <div className="metric__value">
          {formatWithError(
            gravity?.estimate ?? accel?.value,
            gravity?.stderr ?? accel?.stderr,
            `${unit}/s²`,
            3,
          )}
        </div>
        <div className="metric__note">
          {gravity
            ? `g de referência ${formatNumber(gravity.reference, 5)} m/s², erro ${formatPercent(gravity.relative_error, 2)}`
            : "Calibre a escala para comparar com g"}
        </div>
      </div>
      <div className="metric">
        <div className="metric__label">Altura de queda</div>
        <div className="metric__value">{formatQuantity(fall?.fall_height, unit, 3)}</div>
        <div className="metric__note">
          {fall?.release_extrapolated ? "início extrapolado pelo modelo" : "na janela observada"}
        </div>
      </div>
      <div className="metric">
        <div className="metric__label">Tempo de queda</div>
        <div className="metric__value">{formatQuantity(fall?.fall_time, "s", 3)}</div>
        <div className="metric__note">
          {fall?.release_time != null
            ? `início em ${formatNumber(fall.release_time, 3)} s`
            : "desde o início da janela"}
        </div>
      </div>
      <div className="metric">
        <div className="metric__label">Velocidade de impacto</div>
        <div className="metric__value">{formatQuantity(fall?.impact_speed, `${unit}/s`, 3)}</div>
        <div className="metric__note">no fim da janela de ajuste</div>
      </div>
      <div className="metric">
        <div className="metric__label">Qualidade do ajuste</div>
        <div className="metric__value">
          R² {formatNumber(result.vertical_fit?.metrics.r_squared, 5)}
        </div>
        <div className="metric__note">
          RMSE {formatQuantity(result.vertical_fit?.metrics.rmse, unit, 4)} · {result.counts.used}{" "}
          pontos
        </div>
      </div>
    </div>
  );
}

export function SummaryPanel({ result }: { result: AnalysisResult }) {
  const fit = result.vertical_fit;
  const best = bestByAic(result.comparisons);
  const bestAic = result.comparisons.find((f) => f.model === best)?.metrics.aic ?? null;
  return (
    <div className="stack">
      {result.fit_error ? (
        <Notice tone="error" title="Ajuste indisponível">
          {result.fit_error}
        </Notice>
      ) : null}
      {result.warnings.length ? (
        <Notice tone="info" title="Avisos">
          <ul className="warnings">
            {result.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Notice>
      ) : null}

      {fit ? (
        <section className="panel" aria-labelledby="params-title">
          <h2 id="params-title" className="panel__title">
            Parâmetros: {label(MODEL_LABELS, fit.model)}
          </h2>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Parâmetro</th>
                  <th scope="col">Valor ± incerteza (1σ)</th>
                </tr>
              </thead>
              <tbody>
                {fit.parameters.map((p) => (
                  <tr key={p.name}>
                    <td className="text">{label(PARAMETER_LABELS, p.name)}</td>
                    <td>{formatWithError(p.value, p.stderr, p.unit, 4)}</td>
                  </tr>
                ))}
                {result.horizontal_fit?.parameters.map((p) => (
                  <tr key={`h-${p.name}`}>
                    <td className="text">{label(PARAMETER_LABELS, p.name)}</td>
                    <td>{formatWithError(p.value, p.stderr, p.unit, 4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {result.comparisons.length > 1 ? (
        <section className="panel" aria-labelledby="compare-title">
          <h2 id="compare-title" className="panel__title">
            Comparação de modelos
          </h2>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Modelo</th>
                  <th scope="col">R²</th>
                  <th scope="col">RMSE</th>
                  <th scope="col">ΔAIC</th>
                  <th scope="col">BIC</th>
                </tr>
              </thead>
              <tbody>
                {result.comparisons.map((f) => (
                  <tr key={f.model}>
                    <td className="text">
                      {label(MODEL_LABELS, f.model)}{" "}
                      {f.model === best ? (
                        <span className="badge badge--accent">melhor AIC</span>
                      ) : null}
                    </td>
                    <td>{formatNumber(f.metrics.r_squared, 5)}</td>
                    <td>{formatNumber(f.metrics.rmse, 5)}</td>
                    <td>
                      {f.metrics.aic !== null && bestAic !== null
                        ? formatNumber(f.metrics.aic - bestAic, 2)
                        : "—"}
                    </td>
                    <td>{formatNumber(f.metrics.bic, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="field__hint" style={{ marginTop: 8 }}>
            Diferenças de AIC abaixo de 2 indicam que os modelos são praticamente equivalentes para
            estes dados; o mais simples deve ser preferido.
          </p>
        </section>
      ) : null}
    </div>
  );
}
