/* Edição numérica de um ponto: alternativa acessível por teclado ao clique no vídeo. */

import type { Point } from "../api/types";
import { NumberField } from "./Field";

interface PointFieldsProps {
  label: string;
  point: Point;
  width: number;
  height: number;
  onChange: (point: Point) => void;
}

export function PointFields({ label, point, width, height, onChange }: PointFieldsProps) {
  return (
    <fieldset className="fields" style={{ border: 0, padding: 0, margin: 0 }}>
      <legend className="field__hint">{label}</legend>
      <NumberField
        label="x (px)"
        value={Math.round(point.x * 10) / 10}
        min={0}
        max={width}
        step={0.5}
        onChange={(x) => onChange({ ...point, x: Math.min(Math.max(x, 0), width) })}
      />
      <NumberField
        label="y (px)"
        value={Math.round(point.y * 10) / 10}
        min={0}
        max={height}
        step={0.5}
        onChange={(y) => onChange({ ...point, y: Math.min(Math.max(y, 0), height) })}
      />
    </fieldset>
  );
}
