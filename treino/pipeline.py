"""Etapas depois da coleta: registros -> dataset -> smoke test -> treino -> exportação.

uso: .venv\\Scripts\\python.exe -X utf8 pipeline.py [--skip-smoke] [--b-alvo 300000]
Feche jogos e outros programas que usam a GPU antes de rodar (o treino usa ~10 GB de VRAM).
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = [sys.executable, "-X", "utf8"]


def run(args, log):
    print(">>", " ".join(map(str, args)), flush=True)
    with open(ROOT / "logs" / log, "w", encoding="utf-8") as f:
        r = subprocess.call(args, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT)
    print(f"   exit {r} (log: logs/{log})", flush=True)
    if r != 0:
        sys.exit(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-smoke", action="store_true")
    ap.add_argument("--resume", action="store_true", help="(sem efeito: o treino sempre retoma do último checkpoint)")
    ap.add_argument("--b-alvo", default="300000", help="exemplos do /b/ selecionados (boards temáticas entram todas)")
    a = ap.parse_args()
    run(PY + ["scraper/build_records.py"], "build_records.log")
    run(PY + ["dataset/build.py", "--b-alvo", a.b_alvo], "dataset.log")
    if not a.skip_smoke:
        run(PY + ["train/train_lora.py", "--smoke"], "smoke.log")
    # um LoRA por tamanho (9B, 4B, 2B, 0.8B), exportado e copiado para paragithub/adapters (retoma sozinho)
    run(PY + ["train/treinar_todos.py"], "treinar_todos.log")
    print("pronto: LoRAs em paragithub/adapters; gere o app com paragithub\\build\\build.ps1", flush=True)
