"""Chat de terminal com o chanbot (llama.cpp: GGUF base Q4_K_M + adapter LoRA).

uso: .venv\\Scripts\\python.exe -X utf8 chat.py [--site 1500chan] [--board b] [--sem-lora]
Comandos no chat: /board <nome>   /site <nome>   /novo (limpa a conversa)   /fio (pede pra abrir um fio)   /sair
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "tools" / "llama-bin" / "llama-server.exe"
BASE = ROOT / "models" / "gguf" / "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf"
LORA = ROOT / "models" / "chanbot-lora.gguf"
PORT = 8765


def system(site, board):
    return f"Você é um anon de chan brasileiro. Site: {site}. Board: /{board}/."


def ask(messages, temp):
    body = json.dumps({
        "messages": messages, "temperature": temp, "top_p": 0.95, "max_tokens": 400,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", body,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"].strip()


def wait_ready(proc):
    for _ in range(240):
        if proc.poll() is not None:
            sys.exit("llama-server encerrou; veja logs/chat_server.log")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)
            return
        except Exception:
            time.sleep(1)
    sys.exit("llama-server não respondeu")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="1500chan")
    ap.add_argument("--board", default="b")
    ap.add_argument("--temp", type=float, default=0.9)
    ap.add_argument("--sem-lora", action="store_true", help="roda só o modelo base, para comparar")
    a = ap.parse_args()

    cmd = [str(SERVER), "-m", str(BASE), "-ngl", "99", "-c", "4096", "--port", str(PORT), "--jinja"]
    if not a.sem_lora:
        if not LORA.exists():
            sys.exit(f"adapter não encontrado: {LORA} (rode o treino e train/export.py)")
        cmd += ["--lora", str(LORA)]
    (ROOT / "logs").mkdir(exist_ok=True)
    log = open(ROOT / "logs" / "chat_server.log", "w", encoding="utf-8")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    try:
        print("carregando modelo...", flush=True)
        wait_ready(proc)
        site, board = a.site, a.board
        msgs = [{"role": "system", "content": system(site, board)}]
        print(f"pronto. {site} /{board}/  (/board X, /site X, /novo, /fio, /sair)")
        while True:
            try:
                line = input("\nvocê> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                continue
            if line == "/sair":
                break
            if line.startswith("/board ") or line.startswith("/site ") or line == "/novo":
                if line.startswith("/board "):
                    board = line.split(maxsplit=1)[1].strip("/ ")
                elif line.startswith("/site "):
                    site = line.split(maxsplit=1)[1].strip()
                msgs = [{"role": "system", "content": system(site, board)}]
                print(f"[conversa nova em {site} /{board}/]")
                continue
            if line == "/fio":
                line = "Abre um fio novo."
            msgs.append({"role": "user", "content": line})
            reply = ask(msgs, a.temp)
            msgs.append({"role": "assistant", "content": reply})
            print(f"\nanon> {reply}")
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
