/* Calibração: referência de escala, origem e direção vertical. Usada na configuração e nos resultados. */

import type { CalibrationConfig } from "../../api/types";
import { NumberField, SelectField } from "../../components/Field";
import { Notice } from "../../components/Notice";
import { PointFields } from "../../components/PointFields";
import { distance } from "../../lib/geometry";
import { formatNumber } from "../../lib/format";

export type CalibrationTool = "scale" | "origin" | "vertical";

interface CalibrationPanelProps {
  calibration: CalibrationConfig;
  onChange: (calibration: CalibrationConfig) => void;
  activeTool: CalibrationTool | null;
  onTool: (tool: CalibrationTool | null) => void;
  width: number;
  height: number;
}

export function CalibrationPanel({
  calibration,
  onChange,
  activeTool,
  onTool,
  width,
  height,
}: CalibrationPanelProps) {
  const scale = calibration.scale;
  const toggle = (tool: CalibrationTool) => onTool(activeTool === tool ? null : tool);

  return (
    <section className="panel stack" aria-labelledby="calibration-title">
      <h2 id="calibration-title" className="panel__title">
        Calibração
      </h2>

      <div className="stack">
        <div className="row row--spread">
          <strong>Escala</strong>
          <div className="row">
            <button
              type="button"
              className="button button--small"
              aria-pressed={activeTool === "scale"}
              onClick={() => toggle("scale")}
            >
              {activeTool === "scale" ? "Clique nos dois pontos" : "Marcar referência"}
            </button>
            {scale ? (
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() => onChange({ ...calibration, scale: null })}
              >
                Remover
              </button>
            ) : null}
          </div>
        </div>
        {scale ? (
          <>
            <div className="fields">
              <NumberField
                label="Distância real"
                value={scale.distance}
                min={0.0001}
                step={0.01}
                onChange={(value) =>
                  value > 0 && onChange({ ...calibration, scale: { ...scale, distance: value } })
                }
              />
              <SelectField
                label="Unidade"
                value={scale.unit}
                options={[
                  { value: "m", label: "metros" },
                  { value: "cm", label: "centímetros" },
                ]}
                onChange={(unit) => onChange({ ...calibration, scale: { ...scale, unit } })}
              />
            </div>
            <PointFields
              label="Ponto inicial da referência"
              point={scale.start}
              width={width}
              height={height}
              onChange={(start) => onChange({ ...calibration, scale: { ...scale, start } })}
            />
            <PointFields
              label="Ponto final da referência"
              point={scale.end}
              width={width}
              height={height}
              onChange={(end) => onChange({ ...calibration, scale: { ...scale, end } })}
            />
            <span className="field__hint mono">
              {formatNumber(distance(scale.start, scale.end), 1)} px entre os pontos
            </span>
          </>
        ) : (
          <Notice tone="info" title="Sem calibração de escala">
            Os resultados serão mostrados em pixels. Marque dois pontos sobre algo de tamanho
            conhecido (uma régua, por exemplo) e informe a distância real.
          </Notice>
        )}
      </div>

      <div className="stack">
        <div className="row row--spread">
          <strong>Origem</strong>
          <div className="row">
            <button
              type="button"
              className="button button--small"
              aria-pressed={activeTool === "origin"}
              onClick={() => toggle("origin")}
            >
              {activeTool === "origin" ? "Clique na origem" : "Marcar origem"}
            </button>
            {calibration.origin ? (
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() => onChange({ ...calibration, origin: null })}
              >
                Usar primeiro ponto
              </button>
            ) : null}
          </div>
        </div>
        {calibration.origin ? (
          <PointFields
            label="Origem do referencial"
            point={calibration.origin}
            width={width}
            height={height}
            onChange={(origin) => onChange({ ...calibration, origin })}
          />
        ) : (
          <span className="field__hint">A origem será o primeiro ponto rastreado.</span>
        )}
      </div>

      <div className="stack">
        <div className="row row--spread">
          <strong>Eixo vertical</strong>
          <div className="row">
            <button
              type="button"
              className="button button--small"
              aria-pressed={activeTool === "vertical"}
              onClick={() => toggle("vertical")}
            >
              {activeTool === "vertical" ? "Clique em cima e depois embaixo" : "Marcar vertical"}
            </button>
            {calibration.vertical_top ? (
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() =>
                  onChange({ ...calibration, vertical_top: null, vertical_bottom: null })
                }
              >
                Usar vertical da imagem
              </button>
            ) : null}
          </div>
        </div>
        <span className="field__hint">
          Opcional. Marque uma linha que você sabe ser vertical (um fio de prumo, a quina de uma
          parede) para corrigir uma câmera levemente inclinada.
        </span>
      </div>
    </section>
  );
}
