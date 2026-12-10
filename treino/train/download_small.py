"""Baixa bases HF (para treinar LoRA) e GGUF Q4_K_M dos Qwen3.5 menores."""
from huggingface_hub import snapshot_download, hf_hub_download
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for size in ["0.8B", "2B", "4B"]:
    snapshot_download(f"huihui-ai/Huihui-Qwen3.5-{size}-abliterated", local_dir=ROOT / "models" / f"base-{size}",
                      ignore_patterns=["*.gguf", "*.md", ".gitattributes"])
    hf_hub_download(f"mradermacher/Huihui-Qwen3.5-{size}-abliterated-GGUF",
                    f"Huihui-Qwen3.5-{size}-abliterated.Q4_K_M.gguf", local_dir=ROOT / "models" / "gguf")
    print("ok", size, flush=True)
