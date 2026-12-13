/* Vídeo com camada de desenho (canvas) sobreposta, em coordenadas de pixel do vídeo. */

import { useCallback, useEffect, useRef } from "react";
import type { CSSProperties, PointerEvent as ReactPointerEvent, RefObject } from "react";

import type { Point } from "../api/types";
import type { StageDraw } from "./draw";

interface VideoStageProps {
  src: string;
  width: number;
  height: number;
  label: string;
  videoRef: RefObject<HTMLVideoElement | null>;
  draw?: (stage: StageDraw) => void;
  cursor?: string;
  maxHeightVh?: number;
  onPointerDown?: (p: Point) => void;
  onPointerMove?: (p: Point) => void;
  onPointerUp?: (p: Point) => void;
  onTime?: (t: number) => void;
  onError?: () => void;
}

export function VideoStage({
  src,
  width,
  height,
  label,
  videoRef,
  draw,
  cursor = "default",
  maxHeightVh = 68,
  onPointerDown,
  onPointerMove,
  onPointerUp,
  onTime,
  onError,
}: VideoStageProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawRef = useRef(draw);
  const onTimeRef = useRef(onTime);
  const dragging = useRef(false);

  useEffect(() => {
    drawRef.current = draw;
    onTimeRef.current = onTime;
  });

  const redraw = useCallback(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const pixelWidth = Math.round(rect.width * dpr);
    const pixelHeight = Math.round(rect.height * dpr);
    if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
      canvas.width = pixelWidth;
      canvas.height = pixelHeight;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, rect.width, rect.height);
    const factor = rect.width / width;
    drawRef.current?.({
      ctx,
      scale: 1 / factor,
      toCanvas: (p) => ({ x: p.x * factor, y: p.y * factor }),
      time: videoRef.current?.currentTime ?? 0,
    });
  }, [width, videoRef]);

  useEffect(() => {
    redraw();
  });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const observer = new ResizeObserver(() => redraw());
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [redraw]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return undefined;
    let frame = 0;
    const report = () => {
      onTimeRef.current?.(video.currentTime);
      redraw();
    };
    const loop = () => {
      redraw();
      if (!video.paused && !video.ended) frame = requestAnimationFrame(loop);
    };
    const onPlay = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(loop);
    };
    const events = ["timeupdate", "seeked", "loadeddata", "pause"] as const;
    events.forEach((name) => video.addEventListener(name, report));
    video.addEventListener("play", onPlay);
    return () => {
      cancelAnimationFrame(frame);
      events.forEach((name) => video.removeEventListener(name, report));
      video.removeEventListener("play", onPlay);
    };
  }, [videoRef, redraw, src]);

  const toVideo = (event: ReactPointerEvent<HTMLCanvasElement>): Point => {
    const rect = event.currentTarget.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * width,
      y: ((event.clientY - rect.top) / rect.height) * height,
    };
  };

  const style: CSSProperties = {
    aspectRatio: `${width} / ${height}`,
    maxWidth: `min(100%, calc(${maxHeightVh}vh * ${width / height}))`,
  };

  return (
    <div className="stage" style={style}>
      <video
        ref={videoRef}
        src={src}
        preload="auto"
        playsInline
        muted
        aria-label={label}
        onError={onError}
      />
      <canvas
        ref={canvasRef}
        style={{ cursor }}
        aria-hidden="true"
        onPointerDown={(event) => {
          if (!onPointerDown) return;
          dragging.current = true;
          event.currentTarget.setPointerCapture(event.pointerId);
          onPointerDown(toVideo(event));
        }}
        onPointerMove={(event) => {
          if (dragging.current) onPointerMove?.(toVideo(event));
        }}
        onPointerUp={(event) => {
          if (!dragging.current) return;
          dragging.current = false;
          onPointerUp?.(toVideo(event));
        }}
      />
    </div>
  );
}
