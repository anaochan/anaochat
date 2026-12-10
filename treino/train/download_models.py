"""Baixa o modelo base (safetensors, para treino) e o GGUF Q4_K_M (para rodar)."""
from pathlib import Path
from huggingface_hub import snapshot_download, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"

BASE_REPO = "huihui-ai/Huihui-Qwen3.5-9B-abliterated"
GGUF_REPO = "mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF"
GGUF_FILE = "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf"

if __name__ == "__main__":
    MODELS.mkdir(exist_ok=True)
    p = snapshot_download(BASE_REPO, local_dir=MODELS / "base")
    print("base ->", p, flush=True)
    g = hf_hub_download(GGUF_REPO, GGUF_FILE, local_dir=MODELS / "gguf")
    print("gguf ->", g, flush=True)
