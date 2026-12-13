/* Histórico de análises salvas: reabrir, renomear e apagar. */

import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import type { AnalysisListItem } from "../../api/types";
import { Loading, Notice } from "../../components/Notice";
import { formatClock, formatDate } from "../../lib/format";
import { ANALYSIS_STATUS_LABELS } from "../../lib/labels";

interface HistoryPanelProps {
  onOpen: (analysisId: string) => void;
}

export function HistoryPanel({ onOpen }: HistoryPanelProps) {
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

  const load = useCallback(async () => {
    try {
      setItems(await api.listAnalyses());
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const rename = async (id: string) => {
    try {
      await api.renameAnalysis(id, draft);
      setEditing(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const remove = async (item: AnalysisListItem) => {
    if (!window.confirm(`Apagar a análise "${item.name}"? Esta ação não pode ser desfeita.`)) {
      return;
    }
    try {
      await api.deleteAnalysis(item.id);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <section className="panel" aria-labelledby="history-title">
      <h2 id="history-title" className="panel__title">
        Análises salvas
      </h2>
      {error ? <Notice tone="error" title={error} /> : null}
      {items === null && !error ? <Loading label="Carregando histórico" /> : null}
      {items !== null && items.length === 0 ? (
        <p className="muted">Nenhuma análise salva ainda.</p>
      ) : null}
      {items?.map((item) => (
        <div key={item.id} className="history-item">
          {editing === item.id ? (
            <form
              className="row"
              onSubmit={(event) => {
                event.preventDefault();
                void rename(item.id);
              }}
            >
              <label className="sr-only" htmlFor={`rename-${item.id}`}>
                Novo nome
              </label>
              <input
                id={`rename-${item.id}`}
                className="input"
                value={draft}
                maxLength={120}
                onChange={(event) => setDraft(event.currentTarget.value)}
                autoFocus
              />
              <button type="submit" className="button button--small">
                Salvar
              </button>
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() => setEditing(null)}
              >
                Cancelar
              </button>
            </form>
          ) : (
            <div>
              <div className="history-item__name">{item.name}</div>
              <div className="history-item__meta">
                {formatDate(item.updated_at)} · {ANALYSIS_STATUS_LABELS[item.status]}
                {item.video_name ? ` · ${item.video_name}` : ""}
                {item.duration_s !== null ? ` · ${formatClock(item.duration_s)}` : ""}
              </div>
            </div>
          )}
          {editing === item.id ? null : (
            <div className="row">
              <button
                type="button"
                className="button button--small"
                onClick={() => onOpen(item.id)}
              >
                Abrir
              </button>
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() => {
                  setEditing(item.id);
                  setDraft(item.name);
                }}
              >
                Renomear
              </button>
              <button
                type="button"
                className="button button--small button--ghost button--danger"
                onClick={() => void remove(item)}
              >
                Apagar
              </button>
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
