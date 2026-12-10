"""Download retomável com verificação sha256 (modelos do Hugging Face e o llama.cpp)."""
from __future__ import annotations

import hashlib
import io
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from . import core

UA = "anaochat/1.0"
jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _open(url: str, start: int = 0):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if start:
        req.add_header("Range", f"bytes={start}-")
    return urllib.request.urlopen(req, timeout=60)


def _sha256(path: Path, job: dict) -> str:
    h = hashlib.sha256()
    job["fase"] = "conferindo"
    done = 0
    with open(path, "rb") as f:
        while chunk := f.read(8 << 20):
            h.update(chunk)
            done += len(chunk)
            job["conferido"] = done
    return h.hexdigest()


def _download(job: dict, url: str, dest: Path, size: int | None, sha: str | None):
    part = dest.with_suffix(dest.suffix + ".part")
    tries = 0
    while True:
        if job["cancelar"]:
            job.update(fase="cancelado")
            return
        have = part.stat().st_size if part.exists() else 0
        if size and have >= size:
            break
        try:
            r = _open(url, have)
            if have and r.status != 206:  # servidor ignorou o Range
                have = 0
                part.unlink(missing_ok=True)
            total = size or (have + int(r.headers.get("Content-Length", 0)))
            job.update(fase="baixando", total=total)
            t0, b0 = time.time(), have
            with open(part, "ab") as f:
                while chunk := r.read(1 << 20):
                    if job["cancelar"]:
                        job.update(fase="cancelado")
                        return
                    f.write(chunk)
                    have += len(chunk)
                    dt = time.time() - t0
                    job.update(baixado=have, velocidade=(have - b0) / dt if dt > 0.5 else 0)
            if not size:
                break
            tries = 0
        except Exception as e:  # rede caiu: tenta de novo do ponto onde parou
            tries += 1
            job.update(fase="tentando de novo", erro=str(e)[:200])
            if tries > 30:
                job.update(fase="erro", erro=f"A internet desistiu de você: {e}")
                return
            time.sleep(min(5 * tries, 60))
    if sha and _sha256(part, job) != sha:
        part.unlink(missing_ok=True)
        job.update(fase="erro", erro="Arquivo veio corrompido (hash não bate). Baixa de novo.")
        return
    part.replace(dest)
    job.update(fase="pronto", baixado=job.get("total", 0))


def _start(jid: str, repo: str, file: str, size: int, sha: str, dest: Path) -> dict:
    with _lock:
        j = jobs.get(jid)
        if j and j["fase"] in ("baixando", "conferindo", "tentando de novo", "iniciando"):
            return j
        j = jobs[jid] = {"id": jid, "fase": "iniciando", "baixado": 0, "total": size,
                         "velocidade": 0, "erro": None, "cancelar": False}
    url = f"https://huggingface.co/{repo}/resolve/main/{file}"
    threading.Thread(target=_download, args=(j, url, dest, size, sha), daemon=True).start()
    return j


def start_model(m: dict, olhos: bool = False, so_olhos: bool = False) -> dict:
    """Baixa o modelo e, se pedido, os olhos/ouvidos (mmproj). Job dos olhos: '<id>:olhos'."""
    j = None
    if not so_olhos and not core.model_path(m).exists():
        j = _start(m["id"], m["repo"], m["file"], m["size"], m["sha256"], core.model_path(m))
    mm = m.get("mmproj")
    if (olhos or so_olhos) and mm and not core.mmproj_path(m).exists():
        jo = _start(m["id"] + ":olhos", m["repo"], mm["file"], mm["size"], mm["sha256"], core.mmproj_path(m))
        j = j or jo
    return j or {"id": m["id"], "fase": "pronto"}


def cancel(mid: str):
    j = jobs.get(mid)
    if j:
        j["cancelar"] = True


def public(j: dict) -> dict:
    return {k: v for k, v in j.items() if k != "cancelar"}


# ---------------------------------------------------------------- llama.cpp (modo código-fonte no Windows)
def ensure_llama(job: dict) -> Path | None:
    """Se não houver llama-server, baixa o build Vulkan (roda em GPU de qualquer marca e cai pra CPU)."""
    exe = core.llama_server()
    if exe or not core.IS_WIN:
        return exe
    url = (f"https://github.com/ggml-org/llama.cpp/releases/download/{core.LLAMA_BUILD}/"
           f"llama-{core.LLAMA_BUILD}-bin-win-vulkan-x64.zip")
    job.update(fase="baixando o motor (llama.cpp)")
    with _open(url) as r:
        data = r.read()
    dest = core.DATA / "llama"
    dest.mkdir(exist_ok=True)
    zipfile.ZipFile(io.BytesIO(data)).extractall(dest)
    return core.llama_server()
