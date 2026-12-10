"""Exemplos sintéticos para a fase 2: o próprio modelo treinado, com o LoRA fraco (onde ele obedece bem a
personalidade), responde a contextos reais do dataset no papel de cada personalidade.

Servem de complemento às respostas reais escolhidas por dataset/personas.py, para as personalidades que
quase não aparecem no acervo. Roda no PC, com o llama-server e o GGUF do 9B + LoRA.
uso: python -X utf8 dataset/personas_sint.py [--por-persona 350] [--escala 0.35] [--paralelo 4]
Saída: data/personas/sint.jsonl (dá para interromper e continuar)
"""
import argparse
import json
import random
import re
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paragithub"))
from anaochat.prompts import PERSONAS  # noqa: E402

SERVER = ROOT / "tools" / "llama-vulkan" / "llama-server.exe"
RUIM = re.compile(r"como (uma|um) (ia|assistente|modelo)|\*\*|^#+ |^\s*[-*] |<\|im_|</?think|[\u0400-\u04FF\u3040-\u30ff\u4e00-\u9fff]", re.I | re.M)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--por-persona", type=int, default=350)
    ap.add_argument("--escala", type=float, default=0.2)
    ap.add_argument("--paralelo", type=int, default=4)
    ap.add_argument("--lora", default=str(ROOT / "models" / "chanbot-lora.gguf"))
    a = ap.parse_args()
    out = ROOT / "data" / "personas" / "sint.jsonl"
    feitos = {}
    if out.exists():
        for l in open(out, encoding="utf-8"):
            p = json.loads(l)["persona"]
            feitos[p] = feitos.get(p, 0) + 1
    rnd = random.Random(1)
    ctx = []  # contextos reais (sem a resposta), curtos
    with open(ROOT / "data" / "train.jsonl", encoding="utf-8") as f:
        for i, l in enumerate(f):
            if i % 23:
                continue
            m = json.loads(l)["messages"]
            if m[1]["content"] == "Abre um fio novo." or sum(len(x["content"]) for x in m[:-1]) > 1500:
                continue
            ctx.append(m[:-1])
    rnd.shuffle(ctx)
    tarefas = []
    for k, pid in enumerate(PERSONAS):
        if pid in ("pasta", "lurker", "greentexter"):  # essas o acervo real já cobre (e são de forma, não de assunto)
            continue
        for j in range(feitos.get(pid, 0), a.por_persona):
            tarefas.append((pid, ctx[(k * 977 + j) % len(ctx)], j))
    rnd.shuffle(tarefas)
    print(f"{len(tarefas)} respostas a gerar", flush=True)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); porta = s.getsockname()[1]; s.close()
    gguf = ROOT / "models" / "gguf" / "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf"
    proc = subprocess.Popen([str(SERVER), "-m", str(gguf), "--port", str(porta), "-c", str(3072 * a.paralelo), "--jinja",
                             "-np", str(a.paralelo), "-dev", "Vulkan0", "--lora", a.lora], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(300):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/health", timeout=2); break
        except Exception:
            time.sleep(1)

    def gera(t):
        pid, msgs, j = t
        msgs = [dict(x) for x in msgs]
        msgs[0]["content"] += f" Neste fio você é {PERSONAS[pid][1]}."
        body = {"messages": msgs, "temperature": 0.9, "top_p": 0.95, "min_p": 0.05, "repeat_penalty": 1.1, "max_tokens": 260,
                "seed": j + 1, "chat_template_kwargs": {"enable_thinking": False}, "lora": [{"id": 0, "scale": a.escala}],
                "dry_multiplier": 0.9, "dry_base": 1.75, "dry_allowed_length": 3, "dry_penalty_last_n": 4096, "presence_penalty": 0.3}
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{porta}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as r:
                c = json.loads(r.read())["choices"][0]
        except Exception:
            return None
        txt = c["message"]["content"].strip()
        if c.get("finish_reason") == "length":  # corta na última frase inteira
            txt = txt[: max(txt.rfind("."), txt.rfind("\n"), txt.rfind("!"), txt.rfind("?")) + 1].strip()
        if len(txt) < 8 or RUIM.search(txt):
            return None
        return {"persona": pid, "messages": msgs + [{"role": "assistant", "content": txt}]}

    n = 0
    try:
        with ThreadPoolExecutor(a.paralelo) as ex, open(out, "a", encoding="utf-8") as f:
            for r in ex.map(gera, tarefas):
                if r:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
                n += 1
                if n % 200 == 0:
                    print(f"{n}/{len(tarefas)} {time.strftime('%H:%M')}", flush=True)
    finally:
        proc.terminate()
    print("FIM", flush=True)


if __name__ == "__main__":
    main()
