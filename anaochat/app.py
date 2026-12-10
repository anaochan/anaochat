"""Ponto de entrada do anãochat: sobe o servidor local e abre a janela."""
from __future__ import annotations

import argparse
import os
import sys
import time
import webbrowser

from . import APP_NAME, core, engine, server


def main():
    ap = argparse.ArgumentParser(prog="anaochat")
    ap.add_argument("--navegador", action="store_true", help="abre no navegador em vez da janela própria")
    ap.add_argument("--porta", type=int, default=0)
    a = ap.parse_args()

    # sem console (exe em modo janela) o Python não tem stdout; manda pro log
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(core.LOGS / "app.log", "w", encoding="utf-8", errors="replace")

    srv = server.serve(a.porta)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"

    cfg = core.load_settings()
    if cfg.get("modelo"):
        m = core.get_model(cfg["modelo"])
        if m and m["instalado"]:
            engine.load(m["id"])  # já vai acordando o anão enquanto a janela abre

    if not a.navegador:
        try:
            import webview  # pywebview (Edge WebView2 no Windows)

            webview.create_window(APP_NAME, url, width=1180, height=860, min_size=(420, 500),
                                  background_color="#EEF2FF")
            # private_mode=False: senão o WebView2 apaga tudo ao fechar
            webview.start(private_mode=False, storage_path=str(core.DATA / "webview"))
            engine.stop()
            os._exit(0)
        except Exception as e:  # sem WebView2/pywebview: usa o navegador
            print("janela própria indisponível, usando o navegador:", e)
    webbrowser.open(url)
    print(f"{APP_NAME} rodando em {url}  (Ctrl+C ou o botão 'Desligar' para sair)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        engine.stop()


if __name__ == "__main__":
    main()
