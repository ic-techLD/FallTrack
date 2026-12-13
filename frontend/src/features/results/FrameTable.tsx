/* Tabela quadro a quadro, ordenável e paginada. */

import { useEffect, useMemo, useState } from "react";

import type { Row } from "../../api/types";
import { formatNumber } from "../../lib/format";
import { POINT_STATUS_LABELS } from "../../lib/labels";

type SortKey = "frame" | "t" | "x" | "y" | "vx" | "vy" | "ay" | "residual";

interface FrameTableProps {
  rows: Row[];
  unit: string;
  currentFrame: number | null;
  excluded: Set<number>;
  onSelect: (row: Row) => void;
  onToggleExclude: (frame: number) => void;
}

const PAGE_SIZE = 50;

export function FrameTable({
  rows,
  unit,
  currentFrame,
  excluded,
  onSelect,
  onToggleExclude,
}: FrameTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("frame");
  const [ascending, setAscending] = useState(true);
  const [page, setPage] = useState(0);
  const [onlyWindow, setOnlyWindow] = useState(true);

  const columns: { key: SortKey; label: string }[] = [
    { key: "frame", label: "Quadro" },
    { key: "t", label: "t (s)" },
    { key: "x", label: `x (${unit})` },
    { key: "y", label: `y (${unit})` },
    { key: "vx", label: `vx (${unit}/s)` },
    { key: "vy", label: `vy (${unit}/s)` },
    { key: "ay", label: `ay (${unit}/s²)` },
    { key: "residual", label: `resíduo (${unit})` },
  ];

  const sorted = useMemo(() => {
    const filtered = onlyWindow ? rows.filter((r) => r.in_window) : rows;
    const direction = ascending ? 1 : -1;
    return [...filtered].sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (va === null) return 1;
      if (vb === null) return -1;
      return (va - vb) * direction;
    });
  }, [rows, sortKey, ascending, onlyWindow]);

  const pages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  useEffect(() => {
    if (page >= pages) setPage(pages - 1);
  }, [page, pages]);
  const visible = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  const goToCurrent = () => {
    const index = sorted.findIndex((r) => r.frame === currentFrame);
    if (index >= 0) setPage(Math.floor(index / PAGE_SIZE));
  };

  const sortBy = (key: SortKey) => {
    if (key === sortKey) setAscending(!ascending);
    else {
      setSortKey(key);
      setAscending(true);
    }
  };

  return (
    <section className="panel stack" aria-labelledby="table-title">
      <div className="row row--spread">
        <h2 id="table-title" className="panel__title" style={{ margin: 0 }}>
          Quadro a quadro
        </h2>
        <div className="row">
          <label className="check">
            <input
              type="checkbox"
              checked={onlyWindow}
              onChange={(e) => setOnlyWindow(e.currentTarget.checked)}
            />
            Só a janela do ajuste
          </label>
          <button type="button" className="button button--small" onClick={goToCurrent}>
            Ir ao quadro atual
          </button>
        </div>
      </div>
      <div className="table-wrap" style={{ maxHeight: 520 }}>
        <table className="table">
          <thead>
            <tr>
              {columns.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  aria-sort={
                    sortKey === column.key ? (ascending ? "ascending" : "descending") : "none"
                  }
                >
                  <button type="button" onClick={() => sortBy(column.key)}>
                    {column.label}
                    {sortKey === column.key ? (ascending ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
              <th scope="col" className="text">
                Situação
              </th>
              <th scope="col">Usar</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => (
              <tr
                key={row.frame}
                data-current={row.frame === currentFrame}
                data-status={row.status}
                onClick={() => onSelect(row)}
              >
                <td>{row.frame}</td>
                <td>{formatNumber(row.t, 4)}</td>
                <td>{formatNumber(row.x, 4)}</td>
                <td>{formatNumber(row.y, 4)}</td>
                <td>{formatNumber(row.vx, 3)}</td>
                <td>{formatNumber(row.vy, 3)}</td>
                <td>{formatNumber(row.ay, 3)}</td>
                <td>{formatNumber(row.residual, 4)}</td>
                <td className="text">
                  {POINT_STATUS_LABELS[row.status]}
                  {row.outlier ? (
                    <span className="badge" style={{ marginLeft: 6 }}>
                      outlier
                    </span>
                  ) : null}
                </td>
                <td onClick={(event) => event.stopPropagation()}>
                  <input
                    type="checkbox"
                    aria-label={`Usar o quadro ${row.frame} no ajuste`}
                    checked={!excluded.has(row.frame)}
                    disabled={row.status === "missing"}
                    onChange={() => onToggleExclude(row.frame)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row row--spread">
        <span className="field__hint">
          {sorted.length} linhas · página {page + 1} de {pages}
        </span>
        <div className="row">
          <button
            type="button"
            className="button button--small"
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
          >
            Anterior
          </button>
          <button
            type="button"
            className="button button--small"
            disabled={page >= pages - 1}
            onClick={() => setPage(page + 1)}
          >
            Próxima
          </button>
        </div>
      </div>
    </section>
  );
}
