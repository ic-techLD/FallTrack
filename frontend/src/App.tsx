/* Raiz da interface: fluxo em quatro etapas com indicador sempre visível. */

import { useCallback, useMemo, useState } from "react";

import { api, errorMessage } from "./api/client";
import type { Analysis, AnalysisView, Video } from "./api/types";
import { SelectField } from "./components/Field";
import { Notice } from "./components/Notice";
import { Stepper } from "./components/Stepper";
import { ProcessingStep } from "./features/processing/ProcessingStep";
import { ResultsStep } from "./features/results/ResultsStep";
import { SetupStep } from "./features/setup/SetupStep";
import { UploadStep } from "./features/upload/UploadStep";
import type { Step } from "./lib/steps";
import { useTheme } from "./lib/themeContext";
import type { ThemeChoice } from "./lib/themeContext";

interface FlowState {
  step: Step;
  video: Video | null;
  analysis: Analysis | null;
}

function stepFor(analysis: Analysis): Step {
  if (analysis.status === "ready") return "results";
  if (analysis.status === "tracking") return "processing";
  return "processing";
}

export function App() {
  const [flow, setFlow] = useState<FlowState>({ step: "video", video: null, analysis: null });
  const [error, setError] = useState<string | null>(null);
  const { choice, setChoice } = useTheme();

  const available = useMemo(() => {
    const steps = new Set<Step>(["video"]);
    if (flow.video?.status === "ready") steps.add("setup");
    if (flow.analysis) steps.add("processing");
    if (flow.analysis?.status === "ready") steps.add("results");
    return steps;
  }, [flow]);

  const setVideo = useCallback((video: Video | null) => {
    setFlow((current) => ({ ...current, video, analysis: null }));
  }, []);

  const openAnalysis = async (id: string) => {
    try {
      const analysis = await api.getAnalysis(id);
      setError(null);
      setFlow({ step: stepFor(analysis), video: analysis.video, analysis });
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const updateAnalysis = useCallback((analysis: Analysis) => {
    setFlow((current) => ({ ...current, analysis, step: stepFor(analysis) }));
  }, []);

  const reprocess = useCallback((view: AnalysisView) => {
    setFlow({ step: "setup", video: view.analysis.video, analysis: view.analysis });
  }, []);

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand__name">
            Fall<span>Track</span>
          </span>
          <span className="brand__tag">Análise de trajetória de objetos em queda</span>
        </div>
        <div style={{ width: 160 }}>
          <SelectField<ThemeChoice>
            label="Tema"
            value={choice}
            options={[
              { value: "system", label: "Do sistema" },
              { value: "light", label: "Claro" },
              { value: "dark", label: "Escuro" },
            ]}
            onChange={setChoice}
          />
        </div>
      </header>

      <Stepper
        current={flow.step}
        available={available}
        onSelect={(step) => setFlow((current) => ({ ...current, step }))}
      />

      {error ? <Notice tone="error" title={error} /> : null}

      <main key={flow.step} className="step-enter">
        {flow.step === "video" ? (
          <UploadStep
            video={flow.video}
            onVideo={setVideo}
            onContinue={() => setFlow((current) => ({ ...current, step: "setup" }))}
            onOpenAnalysis={(id) => void openAnalysis(id)}
          />
        ) : null}
        {flow.step === "setup" && flow.video ? (
          <SetupStep
            video={flow.video}
            analysis={flow.analysis}
            onStarted={(analysis) =>
              setFlow((current) => ({ ...current, analysis, step: "processing" }))
            }
          />
        ) : null}
        {flow.step === "processing" && flow.analysis ? (
          <ProcessingStep
            key={flow.analysis.job_id ?? flow.analysis.id}
            analysis={flow.analysis}
            onUpdate={updateAnalysis}
            onReconfigure={() => setFlow((current) => ({ ...current, step: "setup" }))}
          />
        ) : null}
        {flow.step === "results" && flow.analysis ? (
          <ResultsStep analysisId={flow.analysis.id} onReprocess={reprocess} />
        ) : null}
      </main>

      <p className="footer-note">
        Projeto em construção. Os valores são estimativas obtidas do vídeo: perspectiva, distorção
        da lente, FPS e borrão de movimento afetam o resultado.
      </p>
    </div>
  );
}
