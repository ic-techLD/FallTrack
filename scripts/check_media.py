"""Teste rapido de camera e midia, fora da interface.

    python scripts/check_media.py                  -> testa a camera
    python scripts/check_media.py caminho/do.mp4   -> le um video
    python scripts/check_media.py foto.jpg         -> le uma imagem
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2

from backend.image_processing import image_service
from backend.video_processing import video_service


def check_camera() -> None:
    print("Procurando cameras...")
    found = False
    for index in range(3):
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                print(f"  camera {index}: OK  resolucao {frame.shape[1]}x{frame.shape[0]}")
                found = True
        cap.release()
    if not found:
        print("  nenhuma camera disponivel.")
        print("  No navegador a camera e acessada pela propria pagina, entao a")
        print("  interface pode funcionar mesmo se este teste falhar.")


def check_file(path: Path) -> None:
    if not path.exists():
        print(f"arquivo nao encontrado: {path}")
        return
    if path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}:
        info = video_service.probe(path)
        print(f"video  {path.name}")
        print(f"  {info.width}x{info.height}  {info.fps:.2f} FPS")
        print(f"  {info.frame_count} frames  {info.duration:.2f} s")
        frame = video_service.read_frame(path, min(5, max(0, info.frame_count - 1)))
        print(f"  frame de teste lido: {frame.shape}")
    else:
        info = image_service.probe(path)
        print(f"imagem {path.name}: {info.width}x{info.height}, {info.channels} canais")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        check_file(Path(sys.argv[1]))
    else:
        check_camera()
