"""Gera um vídeo sintético de queda livre com parâmetros conhecidos.

Uso:
    python scripts/make_synthetic_video.py [saida.mp4] [--duration 4] [--fps 60]
        [--noise 0.0] [--gravity 9.80665]

O vídeo mostra uma esfera laranja caindo sobre fundo cinza, com uma régua de
1,000 m desenhada à direita. O script imprime as coordenadas da régua (para a
calibração) e o valor de g usado, para comparar com o resultado da análise.

Se o ffmpeg estiver instalado, o vídeo sai em H.264 (reproduzível no navegador);
caso contrário, sai em MPEG-4 Part 2 e o FallTrack gera a cópia de reprodução.
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 1280, 720
PIXELS_PER_METER = 450.0
BALL_RADIUS = 14
BALL_COLOR_BGR = (30, 120, 255)
BACKGROUND = 128
FLOOR_Y = 690
START_Y = 40
BALL_X = 520
RELEASE_TIME_S = 1.0
RULER_X = 1100
RULER_TOP = 120


def ball_position(t: float, gravity: float) -> float:
    """Centro da esfera em pixels (y cresce para baixo)."""
    if t <= RELEASE_TIME_S:
        return START_Y
    fall = 0.5 * gravity * (t - RELEASE_TIME_S) ** 2 * PIXELS_PER_METER
    return min(START_Y + fall, FLOOR_Y - BALL_RADIUS)


def render(t: float, gravity: float, noise: float, rng: np.random.Generator) -> np.ndarray:
    """Desenha um quadro."""
    frame = np.full((HEIGHT, WIDTH, 3), BACKGROUND, dtype=np.uint8)
    cv2.line(frame, (0, FLOOR_Y), (WIDTH, FLOOR_Y), (90, 90, 90), 3)
    ruler_bottom = int(RULER_TOP + PIXELS_PER_METER)
    cv2.line(frame, (RULER_X, RULER_TOP), (RULER_X, ruler_bottom), (20, 20, 20), 3)
    for y in (RULER_TOP, ruler_bottom):
        cv2.line(frame, (RULER_X - 15, y), (RULER_X + 15, y), (20, 20, 20), 3)
    cv2.putText(frame, "1,000 m", (RULER_X + 22, (RULER_TOP + ruler_bottom) // 2),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2, cv2.LINE_AA)
    jitter = rng.normal(0.0, noise, size=2) if noise > 0 else (0.0, 0.0)
    center = (BALL_X + jitter[0], ball_position(t, gravity) + jitter[1])
    shift = 4
    cv2.circle(frame, (round(center[0] * 2**shift), round(center[1] * 2**shift)),
               BALL_RADIUS * 2**shift, BALL_COLOR_BGR, -1, cv2.LINE_AA, shift)
    return frame


def main() -> int:
    """Gera o vídeo e imprime a verdade de referência."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", default="falltrack-sintetico.mp4")
    parser.add_argument("--duration", type=float, default=4.0)
    parser.add_argument("--fps", type=float, default=60.0)
    parser.add_argument("--noise", type=float, default=0.0, help="ruído de posição (px)")
    parser.add_argument("--gravity", type=float, default=9.80665)
    args = parser.parse_args()

    output = Path(args.output)
    total = math.ceil(args.duration * args.fps)
    rng = np.random.default_rng(42)
    ffmpeg = shutil.which("ffmpeg")

    if ffmpeg:
        process = subprocess.Popen(  # noqa: S603 - argumentos fixos, sem shell
            [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
             "-s", f"{WIDTH}x{HEIGHT}", "-r", str(args.fps), "-i", "-", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", "-crf", "18", str(output)],
            stdin=subprocess.PIPE,
        )
        assert process.stdin is not None  # noqa: S101
        for i in range(total):
            process.stdin.write(render(i / args.fps, args.gravity, args.noise, rng).tobytes())
        process.stdin.close()
        if process.wait() != 0:
            print("O ffmpeg falhou ao gerar o vídeo.", file=sys.stderr)
            return 1
    else:
        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), args.fps,
                                 (WIDTH, HEIGHT))
        for i in range(total):
            writer.write(render(i / args.fps, args.gravity, args.noise, rng))
        writer.release()

    fall_end = RELEASE_TIME_S + math.sqrt(
        2 * (FLOOR_Y - BALL_RADIUS - START_Y) / PIXELS_PER_METER / args.gravity)
    print(f"Vídeo: {output} ({total} quadros, {args.fps:g} FPS)")
    print(f"g usado: {args.gravity} m/s²")
    print(f"Régua de 1,000 m: ({RULER_X}, {RULER_TOP}) a ({RULER_X}, "
          f"{RULER_TOP + PIXELS_PER_METER:.0f}) px")
    print(f"Queda entre {RELEASE_TIME_S:.3f} s e {fall_end:.3f} s; use essa janela no ajuste.")
    print("Objeto: esfera laranja (detecção por cor).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
