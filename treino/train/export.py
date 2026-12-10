"""Converte o adapter LoRA treinado em GGUF.

9B: models/adapter -> models/chanbot-lora.gguf; outros tamanhos: models/adapter-<size> ->
models/anaochat-qwen3.5-<size>-lora.gguf (treinar_todos.py passa --out e usa esse nome para todos).
Não cria cópia "merged" do modelo: o chat roda o GGUF base Q4_K_M + este adapter.
uso: python -X utf8 train/export.py [--size 4B] [--adapter pasta] [--out arquivo.gguf]
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="9B")
    ap.add_argument("--adapter")
    ap.add_argument("--out")
    a = ap.parse_args()
    nine = a.size == "9B"
    a.adapter = a.adapter or str(ROOT / "models" / ("adapter" if nine else f"adapter-{a.size}"))
    a.out = a.out or str(ROOT / "models" / ("chanbot-lora.gguf" if nine else f"anaochat-qwen3.5-{a.size.lower()}-lora.gguf"))
    base = ROOT / "models" / ("base" if nine else f"base-{a.size}")
    # o adapter_config guarda o caminho local da base; troca pelo repo público para não vazar no GGUF
    import json
    cfgp = Path(a.adapter) / "adapter_config.json"
    if cfgp.exists():
        c = json.loads(cfgp.read_text(encoding="utf-8"))
        c["base_model_name_or_path"] = f"huihui-ai/Huihui-Qwen3.5-{a.size}-abliterated"
        cfgp.write_text(json.dumps(c, indent=2), encoding="utf-8")
    # o README.md do adapter (model card) também guarda esse caminho, e o conversor copia para o GGUF
    card = Path(a.adapter) / "README.md"
    if card.exists():
        repo = f"huihui-ai/Huihui-Qwen3.5-{a.size}-abliterated"
        linhas = card.read_text(encoding="utf-8").split("\n")
        for i, l in enumerate(linhas):
            if "base_model:adapter:" in l:
                linhas[i] = l.split("base_model:adapter:")[0] + "base_model:adapter:" + repo
            elif l.startswith("base_model:"):
                linhas[i] = "base_model: " + repo
        card.write_text("\n".join(linhas), encoding="utf-8")
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "tools" / "llama.cpp" / "convert_lora_to_gguf.py"),
           "--base", str(base), "--outtype", "f16", "--outfile", a.out, a.adapter]
    print(" ".join(cmd), flush=True)
    r = subprocess.call(cmd)
    if r == 0:  # confere que o GGUF não leva nome de usuário/pasta pessoal
        r = subprocess.call([sys.executable, str(ROOT / "paragithub" / "build" / "checar_rastros.py"), a.out]
                            if (ROOT / "paragithub").exists() else
                            [sys.executable, str(ROOT.parent / "build" / "checar_rastros.py"), a.out])
    sys.exit(r)
