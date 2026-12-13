/* Marcação da calibração por cliques no vídeo. */

import { useCallback, useState } from "react";

import type { CalibrationConfig, Point } from "../api/types";
import type { CalibrationTool } from "../features/setup/CalibrationPanel";
import { roundPoint } from "../lib/geometry";

export function useCalibrationTool(
  calibration: CalibrationConfig,
  onChange: (calibration: CalibrationConfig) => void,
) {
  const [tool, setToolState] = useState<CalibrationTool | null>(null);
  const [pending, setPending] = useState<Point[]>([]);

  const setTool = useCallback((next: CalibrationTool | null) => {
    setToolState(next);
    setPending([]);
  }, []);

  const handleClick = useCallback(
    (raw: Point): boolean => {
      if (!tool) return false;
      const p = roundPoint(raw);
      if (tool === "origin") {
        onChange({ ...calibration, origin: p });
        setTool(null);
        return true;
      }
      const first = pending[0];
      if (!first) {
        setPending([p]);
        return true;
      }
      if (tool === "scale") {
        onChange({
          ...calibration,
          scale: {
            start: first,
            end: p,
            distance: calibration.scale?.distance ?? 1,
            unit: calibration.scale?.unit ?? "m",
          },
        });
      } else {
        const [top, bottom] = first.y <= p.y ? [first, p] : [p, first];
        onChange({ ...calibration, vertical_top: top, vertical_bottom: bottom });
      }
      setTool(null);
      return true;
    },
    [tool, pending, calibration, onChange, setTool],
  );

  return { tool, setTool, pending, handleClick };
}
