"""Executa o aplicativo em uma JANELA NATIVA com formato de celular.

Nada de navegador: o VS Code roda este arquivo com F5, uma janela do tamanho
exato de um aparelho abre na frente do editor e o app se comporta como um
aplicativo real. O servidor Python sobe em segundo plano, dentro do mesmo
processo, e morre junto quando a janela fecha.

    python run_app.py                      iPhone 15 (393 x 852)
    python run_app.py --device pixel8      Pixel 8  (412 x 915)
    python run_app.py --device se          iPhone SE (375 x 667)
    python run_app.py --device tablet      tablet  (768 x 1024)
    python run_app.py --list               mostra todos os aparelhos
    python run_app.py --debug              abre o inspetor de elementos

Por que a janela precisa ser estreita: a folha de estilo troca de layout
abaixo de 620 pixels de largura. Em uma janela de 393 pixels a moldura
decorativa some e a interface ocupa a tela inteira, exatamente como no
aparelho.
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
import threading
import time
import urllib.request

# Aparelhos: (largura, altura, descricao). Sao as medidas em pontos CSS,
# as mesmas que o DevTools do Chrome usa.
DEVICES = {
    "iphone15": (393, 852, "iPhone 15 / 15 Pro"),
    "iphone15max": (430, 932, "iPhone 15 Pro Max"),
    "se": (375, 667, "iPhone SE, tela pequena"),
    "pixel8": (412, 915, "Google Pixel 8"),
    "galaxy": (360, 800, "Samsung Galaxy S, tela estreita"),
    "tablet": (768, 1024, "tablet 4:3"),
}

ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")


def free_port(preferred: int) -> int:
    """Usa a porta desejada, ou a proxima livre se ela estiver ocupada."""
    for port in range(preferred, preferred + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return preferred


def start_server(host: str, port: int) -> threading.Thread:
    """Sobe o Uvicorn em uma thread daemon, sem bloquear a janela."""
    import uvicorn

    from backend.api.app import app

    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True, name="uvicorn")
    thread.start()
    return thread


def wait_until_ready(url: str, timeout: float = 25.0) -> bool:
    """Espera a API responder antes de abrir a janela, para evitar tela branca."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "api/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def fallback_to_browser(url: str, error: Exception | None) -> None:
    """Sem interface grafica disponivel, explica o que fazer em vez de quebrar."""
    print("\n  Nao foi possivel abrir a janela nativa.")
    if error:
        print(f"  Motivo: {error}")
    print("\n  Duas alternativas:")
    print("  1. Instale o motor de janela do seu sistema:")
    print("       Windows  ->  pip install pywebview  (usa o WebView2 do Edge)")
    print("       Linux    ->  sudo apt install python3-gi gir1.2-webkit2-4.1")
    print("       macOS    ->  ja vem pronto com o sistema")
    print("  2. Use a aba interna do VS Code:")
    print("       Ctrl+Shift+P  ->  Simple Browser: Show  ->  " + url)
    print("       Arraste a aba para a lateral e estreite ate ~400 px.\n")
    print(f"  O servidor continua rodando em {url}")
    print("  Ctrl+C para encerrar.\n")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trajectory Analyzer em janela de celular")
    parser.add_argument("--device", default="iphone15", choices=list(DEVICES),
                        help="aparelho simulado")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--debug", action="store_true",
                        help="habilita o inspetor de elementos (botao direito)")
    parser.add_argument("--resizable", action="store_true",
                        help="permite redimensionar a janela")
    parser.add_argument("--list", action="store_true",
                        help="lista os aparelhos disponiveis e sai")
    args = parser.parse_args()

    if args.list:
        print("\n  Aparelhos disponiveis:\n")
        for key, (w, h, desc) in DEVICES.items():
            print(f"    {key:<14} {w:>4} x {h:<4}  {desc}")
        print("\n  Uso: python run_app.py --device pixel8\n")
        return

    width, height, description = DEVICES[args.device]
    host = "127.0.0.1"
    port = free_port(args.port)
    url = f"http://{host}:{port}/"

    print("\n  Trajectory Analyzer")
    print(f"  aparelho: {description} ({width} x {height})")
    print(f"  servidor: {url}")
    print("  feche a janela para encerrar.\n")

    start_server(host, port)
    if not wait_until_ready(url):
        print("  O servidor Python nao respondeu a tempo. Verifique o terminal.")
        sys.exit(1)

    try:
        import webview
    except ImportError as exc:
        fallback_to_browser(url, exc)
        return

    # o pywebview escreve tracebacks longos enquanto testa cada motor de janela
    # do sistema; a mensagem util e a nossa, em fallback_to_browser
    if not args.debug:
        pywebview_log = logging.getLogger("pywebview")
        pywebview_log.setLevel(logging.CRITICAL)
        pywebview_log.propagate = False

    try:
        webview.create_window(
            title="Trajectory Analyzer",
            url=url,
            width=width,
            height=height,
            resizable=args.resizable,
            min_size=(320, 560),
            background_color="#12212B",
        )
        # O user agent movel faz o app se comportar como no aparelho, inclusive
        # nos eventos de toque do canvas de marcacao.
        webview.start(debug=args.debug, user_agent=ANDROID_UA, private_mode=False)
    except Exception as exc:
        fallback_to_browser(url, exc)


if __name__ == "__main__":
    main()
