/* Acompanha um job por Server-Sent Events, com consulta periódica como reserva. */

import { useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import type { Job } from "../api/types";

const POLL_MS = 1000;
const TERMINAL = new Set(["succeeded", "failed", "cancelled"]);

export function isTerminal(job: Job | null): boolean {
  return job !== null && TERMINAL.has(job.state);
}

export function useJob(jobId: string | null): { job: Job | null; error: string | null } {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setJob(null);
    setError(null);
    if (!jobId) return undefined;
    let closed = false;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const current = await api.getJob(jobId);
        if (closed) return;
        setJob(current);
        if (!isTerminal(current)) timer = window.setTimeout(poll, POLL_MS);
      } catch (err) {
        if (!closed) setError(errorMessage(err));
      }
    };

    const source = new EventSource(api.jobEventsUrl(jobId));
    source.addEventListener("progress", (event) => {
      const current = JSON.parse((event as MessageEvent<string>).data) as Job;
      setJob(current);
      if (isTerminal(current)) source.close();
    });
    source.addEventListener("gone", () => {
      source.close();
      setError("O processamento não está mais disponível.");
    });
    source.onerror = () => {
      source.close();
      if (!closed) void poll();
    };

    return () => {
      closed = true;
      source.close();
      window.clearTimeout(timer);
    };
  }, [jobId]);

  return { job, error };
}
