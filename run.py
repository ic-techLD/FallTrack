"""Ponto de entrada. Execute com:  python run.py

Sobe a API interna e a interface no mesmo endereco local.
"""

from __future__ import annotations

import argparse
import webbrowser

import uvicorn

from backend.core.config import settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Trajectory Analyzer")
    parser.add_argument("--host", default=settings.host)
    parser.add_argument("--port", type=int, default=settings.port)
    parser.add_argument("--reload", action="store_true",
                        help="recarrega ao salvar (desenvolvimento)")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}/"
    print("\n  Trajectory Analyzer")
    print("  interface: " + url)
    print("  API:       " + url + "api/docs")
    print("  Ctrl+C para encerrar.\n")

    if not args.no_browser and not args.reload:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    uvicorn.run("backend.api.app:app", host=args.host, port=args.port,
                reload=args.reload, log_level="info")


if __name__ == "__main__":
    main()

