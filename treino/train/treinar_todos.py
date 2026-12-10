"""Treina um LoRA para cada tamanho do Qwen3.5 do anãochat, exporta para GGUF e copia para ../paragithub/adapters
(ou para --destino). Rode depois de scraper/build_records.py e dataset/build.py.

uso: python -X utf8 train/treinar_todos.py [--tamanhos 9B,4B,2B,0.8B] [--amostras 9B=60000,4B=90000]
Cada tamanho que já tiver o .gguf exportado é pulado (dá pra interromper e continuar).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
# limites de exemplos por tamanho: mantém cada treino em poucas horas numa GPU de 12 GB
PADRAO = {"9B": 60000, "4B": 90000, "2B": 120000, "0.8B": 150000}


def nome_gguf(size):
    return f"anaochat-qwen3.5-{size.lower()}-lora.gguf"


def run(args, log):
    print(">>", " ".join(map(str, args)), flush=True)
    with open(ROOT / "logs" / log, "w", encoding="utf-8") as f:
        r = subprocess.call(args, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT)
    print(f"   exit {r} (logs/{log})", flush=True)
    if r != 0:
        sys.exit(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamanhos", default="9B,4B,2B,0.8B")
    ap.add_argument("--amostras", default="")
    # no repositório do anãochat esta pasta é treino/, e os adapters ficam em ../adapters
    padrao = ROOT / "paragithub" / "adapters" if (ROOT / "paragithub").exists() else ROOT.parent / "adapters"
    ap.add_argument("--destino", default=str(padrao))
    a = ap.parse_args()
    lim = dict(PADRAO)
    for kv in filter(None, a.amostras.split(",")):
        k, v = kv.split("=")
        lim[k] = int(v)
    dest = Path(a.destino)
    dest.mkdir(parents=True, exist_ok=True)
    for size in a.tamanhos.split(","):
        out = ROOT / "models" / nome_gguf(size)
        if not out.exists():
            run(PY + ["train/train_lora.py", "--size", size, "--max-samples", str(lim[size]), "--resume"], f"train_{size}.log")
            run(PY + ["train/export.py", "--size", size, "--out", str(out)], f"export_{size}.log")
        shutil.copy2(out, dest / out.name)
        print(f"ok {size}: {dest / out.name}", flush=True)
