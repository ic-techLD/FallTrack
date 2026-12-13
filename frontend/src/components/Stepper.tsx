import { STEPS } from "../lib/steps";
import type { Step } from "../lib/steps";

interface StepperProps {
  current: Step;
  available: Set<Step>;
  onSelect: (step: Step) => void;
}

/* Indicador de etapa sempre visível; etapas já liberadas são navegáveis. */
export function Stepper({ current, available, onSelect }: StepperProps) {
  const currentIndex = STEPS.findIndex((s) => s.id === current);
  return (
    <nav aria-label="Etapas da análise">
      <ol className="stepper">
        {STEPS.map((step, index) => {
          const state = index === currentIndex ? "current" : index < currentIndex ? "done" : "todo";
          return (
            <li key={step.id} className="stepper__item" data-state={state}>
              <button
                type="button"
                className="stepper__button"
                disabled={!available.has(step.id) || index === currentIndex}
                aria-current={index === currentIndex ? "step" : undefined}
                onClick={() => onSelect(step.id)}
              >
                <span className="stepper__index">{String(index + 1).padStart(2, "0")}</span>
                <span className="stepper__label">{step.label}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
