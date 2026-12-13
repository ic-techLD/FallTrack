"""Comandos de desenvolvimento do FallTrack, iguais no Windows e no Linux.

    python scripts/dev.py setup      instala dependências (backend e frontend)
    python scripts/dev.py dev        sobe backend e frontend com recarga automática
    python scripts/dev.py start      compila a interface e sobe tudo em um único processo
    python scripts/dev.py check      lint, formatação e checagem de tipos
    python scripts/dev.py test       testes do backend com cobertura
    python scripts/dev.py audit      auditoria de dependências (pip-audit e npm audit)

Requisitos: Python 3.12 ou superior, Node.js 20.19 ou superior e FFmpeg no PATH.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
import webbrowser
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
IS_WINDOWS = os.name == "nt"
HOST = os.environ.get("FALLTRACK_HOST", "127.0.0.1")
PORT = os.environ.get("FALLTRACK_PORT", "8000")
FRONTEND_URL = "http://127.0.0.1:5173"
STARTUP_WAIT_S = 4.0


def say(message: str) -> None:
    """Mensagem de progresso no terminal."""
    print(f"\n[falltrack] {message}", flush=True)


def run(command: Sequence[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    """Executa um comando e interrompe em caso de erro."""
    result = subprocess.run(list(command), cwd=cwd, env=env, check=False)  # noqa: S603
    if result.returncode != 0:
        sys.exit(result.returncode)


def uv_command() -> list[str]:
    """Localiza o uv; instala com pip se necessário."""
    if shutil.which("uv"):
        return ["uv"]
    probe = subprocess.run([sys.executable, "-m", "uv", "--version"],  # noqa: S603
                           capture_output=True, check=False)
    if probe.returncode != 0:
        say("Instalando o gerenciador de pacotes uv (pip install --user uv)")
        run([sys.executable, "-m", "pip", "install", "--user", "--quiet", "uv"], ROOT)
    return [sys.executable, "-m", "uv"]


def npm_command() -> str:
    """Executável do npm (npm.cmd no Windows)."""
    npm = shutil.which("npm")
    if npm is None:
        say("Node.js não encontrado. Instale a versão 20.19 ou superior: https://nodejs.org")
        sys.exit(1)
    return npm


def check_ffmpeg() -> None:
    """Avisa se ffmpeg/ffprobe não estiverem no PATH."""
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if not missing:
        return
    say("Atenção: " + ", ".join(missing) + " não encontrado(s) no PATH.")
    if IS_WINDOWS:
        print("  Instale com:  winget install Gyan.FFmpeg   (e abra um novo terminal)")
    else:
        print("  Instale com:  sudo apt install ffmpeg   (ou o gerenciador da sua distribuição)")


def setup() -> None:
    """Instala dependências e prepara o .env."""
    uv = uv_command()
    say("Instalando dependências do backend")
    run([*uv, "sync", "--python-preference", "system"], BACKEND)
    say("Instalando dependências do frontend")
    npm = npm_command()
    run([npm, "ci" if (FRONTEND / "package-lock.json").exists() else "install", "--no-fund"],
        FRONTEND)
    env_file = ROOT / ".env"
    if not env_file.exists():
        shutil.copy(ROOT / ".env.example", env_file)
        say("Arquivo .env criado a partir de .env.example")
    if (ROOT / ".git").exists():
        subprocess.run([*uv, "run", "--project", str(BACKEND), "pre-commit", "install"],  # noqa: S603
                       cwd=ROOT, check=False)
    check_ffmpeg()
    say("Pronto. Rode: python scripts/dev.py dev")


def backend_command(reload: bool) -> list[str]:
    """Comando do servidor da API."""
    command = [*uv_command(), "run", "--project", str(BACKEND), "uvicorn",
               "falltrack.api.app_factory:create_app", "--factory", "--host", HOST,
               "--port", PORT]
    if reload:
        command += ["--reload", "--reload-dir", str(BACKEND / "src")]
    return command


def spawn(command: Sequence[str], cwd: Path, env: dict[str, str] | None = None
          ) -> subprocess.Popen[bytes]:
    """Inicia um processo em grupo próprio, para encerrar a árvore inteira depois."""
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0
    return subprocess.Popen(list(command), cwd=cwd, env=env, creationflags=flags,  # noqa: S603
                            start_new_session=not IS_WINDOWS)


def stop(process: subprocess.Popen[bytes]) -> None:
    """Encerra o processo e seus filhos."""
    if process.poll() is not None:
        return
    if IS_WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)],  # noqa: S603, S607
                       capture_output=True, check=False)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=10)


def supervise(processes: list[subprocess.Popen[bytes]], url: str) -> None:
    """Abre o navegador e espera Ctrl+C ou o fim de algum processo."""
    time.sleep(STARTUP_WAIT_S)
    say(f"Aplicação em {url} (Ctrl+C para encerrar)")
    webbrowser.open(url)
    try:
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            stop(process)


def dev() -> None:
    """Backend com recarga e Vite com HMR; o Vite repassa /api ao backend."""
    check_ffmpeg()
    env = {**os.environ, "FALLTRACK_API_URL": f"http://{HOST}:{PORT}"}
    backend = spawn(backend_command(reload=True), ROOT)
    frontend = spawn([npm_command(), "run", "dev"], FRONTEND, env)
    supervise([backend, frontend], FRONTEND_URL)


def start() -> None:
    """Compila a interface e a serve pelo próprio backend (um único processo)."""
    check_ffmpeg()
    run([npm_command(), "run", "build"], FRONTEND)
    env = {**os.environ, "FALLTRACK_ENVIRONMENT": "production"}
    backend = spawn(backend_command(reload=False), ROOT, env)
    supervise([backend], f"http://{HOST}:{PORT}")


def check() -> None:
    """Lint, formatação e tipos nos dois lados."""
    uv = uv_command()
    run([*uv, "run", "ruff", "check", "src"], BACKEND)
    run([*uv, "run", "ruff", "format", "--check", "src"], BACKEND)
    run([*uv, "run", "mypy"], BACKEND)
    npm = npm_command()
    run([npm, "run", "lint"], FRONTEND)
    run([npm, "run", "format:check"], FRONTEND)
    run([npm, "run", "typecheck"], FRONTEND)
    say("Verificações concluídas sem pendências.")


def test() -> None:
    """Testes do backend com relatório de cobertura."""
    run([*uv_command(), "run", "pytest", "--cov", "--cov-report=term-missing"], BACKEND)


def audit() -> None:
    """Vulnerabilidades conhecidas nas dependências."""
    run([*uv_command(), "run", "pip-audit"], BACKEND)
    run([npm_command(), "audit", "--omit=dev"], FRONTEND)


COMMANDS = {"setup": setup, "dev": dev, "start": start, "check": check, "test": test,
            "audit": audit}


def main() -> None:
    """Ponto de entrada."""
    parser = argparse.ArgumentParser(description="Comandos do FallTrack")
    parser.add_argument("command", choices=sorted(COMMANDS))
    COMMANDS[parser.parse_args().command]()


if __name__ == "__main__":
    main()
