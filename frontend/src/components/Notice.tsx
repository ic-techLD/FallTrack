import type { ReactNode } from "react";

interface NoticeProps {
  tone?: "info" | "error" | "neutral";
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}

/* Mensagem de estado (vazio, erro, cancelado, aviso). */
export function Notice({ tone = "neutral", title, children, action }: NoticeProps) {
  const className = tone === "neutral" ? "notice" : `notice notice--${tone}`;
  return (
    <div className={className} role={tone === "error" ? "alert" : "status"}>
      <p className="notice__title">{title}</p>
      {children ? <div className="muted">{children}</div> : null}
      {action ? <div className="row">{action}</div> : null}
    </div>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <div className="row muted" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
