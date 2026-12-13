/* Controles do vídeo: reproduzir, avançar quadro a quadro, linha do tempo e velocidade. */

import { useEffect, useId, useState } from "react";
import type { RefObject } from "react";

import { formatClock } from "../lib/format";

interface PlayerBarProps {
  videoRef: RefObject<HTMLVideoElement | null>;
  duration: number;
  fps: number;
}

const RATES = [0.1, 0.25, 0.5, 1];

export function PlayerBar({ videoRef, duration, fps }: PlayerBarProps) {
  const [time, setTime] = useState(0);
  const [paused, setPaused] = useState(true);
  const [rate, setRate] = useState(1);
  const sliderId = useId();

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return undefined;
    const sync = () => {
      setTime(video.currentTime);
      setPaused(video.paused);
    };
    const events = ["timeupdate", "seeked", "play", "pause", "loadeddata"] as const;
    events.forEach((name) => video.addEventListener(name, sync));
    return () => events.forEach((name) => video.removeEventListener(name, sync));
  }, [videoRef]);

  const seek = (t: number) => {
    const video = videoRef.current;
    if (video) video.currentTime = Math.min(Math.max(t, 0), duration);
  };

  const step = (frames: number) => {
    videoRef.current?.pause();
    seek(time + frames / fps);
  };

  const toggle = () => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) void video.play();
    else video.pause();
  };

  return (
    <div className="player-bar">
      <button type="button" className="button button--small" onClick={toggle}>
        {paused ? "Reproduzir" : "Pausar"}
      </button>
      <button
        type="button"
        className="button button--small"
        onClick={() => step(-1)}
        aria-label="Voltar um quadro"
      >
        −1 q
      </button>
      <button
        type="button"
        className="button button--small"
        onClick={() => step(1)}
        aria-label="Avançar um quadro"
      >
        +1 q
      </button>
      <label htmlFor={sliderId} className="sr-only">
        Posição no vídeo
      </label>
      <input
        id={sliderId}
        type="range"
        min={0}
        max={duration}
        step={1 / fps}
        value={time}
        onChange={(event) => seek(event.currentTarget.valueAsNumber)}
      />
      <span className="player-time" aria-live="off">
        {formatClock(time)} / {formatClock(duration)}
      </span>
      <label className="sr-only" htmlFor={`${sliderId}-rate`}>
        Velocidade de reprodução
      </label>
      <select
        id={`${sliderId}-rate`}
        className="select"
        style={{ width: "auto" }}
        value={rate}
        onChange={(event) => {
          const next = Number(event.currentTarget.value);
          setRate(next);
          if (videoRef.current) videoRef.current.playbackRate = next;
        }}
      >
        {RATES.map((r) => (
          <option key={r} value={r}>
            {String(r).replace(".", ",")}x
          </option>
        ))}
      </select>
    </div>
  );
}
