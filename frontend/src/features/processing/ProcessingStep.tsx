/* Etapa 3: progresso em tempo real e cancelamento do rastreamento. */

import { useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import type { Analysis } from "../../api/types";
import { Notice } from "../../components/Notice";
import { isTerminal, useJob } from "../../hooks/useJob";
import { formatNumber } from "../../lib/format";
import { JOB_STATE_LABELS } from "../../lib/labels";

interface ProcessingStepProps {
  analysis: Analysis;
  /* Recebe a análise atualizada; o App decide a etapa pelo status. */
  onUpdate: (analysis: Analysis) => void;
  onReconfigure: () => void;
}

export function ProcessingStep({ analysis, onUpdate, onReconfigure }: ProcessingStepProps) {
  const { job, error: streamError } = useJob(
    analysis.status === "tracking" ? analysis.job_id : null,
  );
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [final, setFinal] = useState<Analysis | null>(
    analysis.status === "tracking" ? null : analysis,
  );

  useEffect(() => {
    if (!isTerminal(job)) return;
    api.getAnalysis(analysis.id).then(
      (updated) => {
        setFinal(updated);
        onUpdate(updated);
      },
      (err: unknown) => setError(errorMessage(err)),
    );
  }, [job, analysis.id, onUpdate]);

  const cancel = async () => {
    if (!analysis.job_id) return;
    setCancelling(true);
    try {
      await api.cancelJob(analysis.job_id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setCancelling(false);
    }
  };

  const retry = async () => {
    try {
      const restarted = await api.retrack(analysis.id, analysis.tracking);
      onUpdate(restarted);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const progress = job?.progress ?? 0;
  const status = final?.status;

  return (
    <div className="stack" style={{ maxWidth: 720 }}>
      <div>
        <h1 className="section-title">Processamento</h1>
        <p className="lead">
          O vídeo é lido quadro a quadro em segundo plano, sem carregá-lo inteiro na memória. Você
          pode cancelar a qualquer momento.
        </p>
      </div>

      {status === undefined ? (
        <section className="panel stack">
          <div className="row row--spread">
            <strong>{analysis.name}</strong>
            <span className="mono">{formatNumber(progress * 100, 1)} %</span>
          </div>
          <div
            className="progress"
            role="progressbar"
            aria-label="Progresso do processamento"
            aria-valuenow={Math.round(progress * 100)}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div className="progress__bar" style={{ width: `${progress * 100}%` }} />
          </div>
          <p className="muted" aria-live="polite">
            {job ? `${JOB_STATE_LABELS[job.state]}: ${job.message}` : "Conectando ao servidor"}
          </p>
          <div className="row">
            <button
              type="button"
              className="button"
              disabled={cancelling || !job || isTerminal(job)}
              onClick={() => void cancel()}
            >
              {cancelling ? "Cancelando" : "Cancelar processamento"}
            </button>
          </div>
        </section>
      ) : null}

      {status === "cancelled" ? (
        <Notice
          title="Processamento cancelado"
          action={
            <>
              <button type="button" className="button" onClick={onReconfigure}>
                Voltar à configuração
              </button>
              <button type="button" className="button button--primary" onClick={() => void retry()}>
                Processar de novo
              </button>
            </>
          }
        >
          Nenhum resultado foi gerado. As configurações foram mantidas.
        </Notice>
      ) : null}

      {status === "failed" ? (
        <Notice
          tone="error"
          title="O processamento falhou"
          action={
            <>
              <button type="button" className="button" onClick={onReconfigure}>
                Ajustar configuração
              </button>
              <button type="button" className="button button--primary" onClick={() => void retry()}>
                Tentar novamente
              </button>
            </>
          }
        >
          {final?.error ?? "Erro desconhecido."}
        </Notice>
      ) : null}

      {error || streamError ? <Notice tone="error" title={error ?? streamError ?? ""} /> : null}
    </div>
  );
}
