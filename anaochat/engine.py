"""Liga/desliga o llama-server com o modelo escolhido (+ LoRA de chan, se houver)."""
from __future__ import annotations

import atexit
import json
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import core, downloader

state = {"fase": "parado", "modelo": None, "treinado": False, "versao_lora": None, "midia": [], "erro": None, "porta": None, "detalhe": ""}
_proc: subprocess.Popen | None = None
_lock = threading.Lock()
_ger = 0  # muda a cada load()/stop(): um carregamento antigo percebe que foi substituído e sai quieto


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _mata(proc: subprocess.Popen | None):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except Exception:
            proc.kill()


def stop():
    global _proc, _ger
    _ger += 1
    proc, _proc = _proc, None
    _mata(proc)
    state.update(fase="parado", porta=None)


atexit.register(stop)


def _log_tail(n=15) -> str:
    try:
        return "\n".join((core.LOGS / "motor.log").read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except Exception:
        return ""


def _warmup(port: int):
    """Primeira inferência compila os shaders da GPU (10+ s no Vulkan); faz isso antes do usuário postar."""
    state.update(detalhe="esquentando a placa de vídeo")
    body = {"prompt": "anon " * 200, "n_predict": 2, "cache_prompt": False}
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/completion", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=300).read()
    except Exception:
        pass


def _run(m: dict, ger: int):
    global _proc
    proc = None
    try:
        exe = downloader.ensure_llama(state)
        if not exe:
            raise RuntimeError("Não achei o llama-server. No Linux/Mac instale o llama.cpp e deixe o "
                               "llama-server no PATH.")
        settings = core.load_settings()
        port = _free_port()
        cmd = [str(exe), "-m", str(core.model_path(m)), "--host", "127.0.0.1", "--port", str(port),
               "-c", str(settings["contexto"]), "--jinja", "-np", "1"]
        ad = core.adapter_path(m)
        if ad:
            cmd += ["--lora", str(ad)]
        midia = []
        if settings.get("midia") and m.get("mmproj") and core.mmproj_path(m).exists():
            cmd += ["--mmproj", str(core.mmproj_path(m))]
            midia = list(m.get("midia", []))
            ctx_i = cmd.index("-c") + 1  # imagem/vídeo gastam muitos tokens: garante contexto folgado
            cmd[ctx_i] = str(max(int(cmd[ctx_i]), 8192))
            if settings["so_cpu"]:
                cmd += ["--no-mmproj-offload"]
        if settings["so_cpu"]:
            cmd += ["-dev", "none"]
        else:
            g = core.gpus()
            dedicated = [x["dev"] for x in g if not x["integrada"]]
            if dedicated:  # evita dividir o modelo com a GPU integrada (fica mais lento)
                cmd += ["-dev", ",".join(dedicated)]
        with _lock:
            if ger != _ger:  # o usuário já pediu outro modelo (ou mandou parar) enquanto isso
                return
            state.update(fase="carregando", detalhe="acordando o anão", porta=port, treinado=bool(ad), midia=midia,
                         versao_lora=core.adapter_versao(m) if ad else None)
            with open(core.LOGS / "motor.log", "w", encoding="utf-8", errors="replace") as log:
                log.write(" ".join(cmd) + "\n\n")
                log.flush()
                proc = _proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,
                                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t0 = time.time()
        while time.time() - t0 < 600:
            if ger != _ger:
                return
            if proc.poll() is not None:
                raise RuntimeError("O motor morreu ao carregar o modelo. Talvez falte memória: "
                                   "tente um modelo menor ou marque 'só CPU'.\n\n" + _log_tail())
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    if json.loads(r.read()).get("status") == "ok":
                        _warmup(port)
                        if ger == _ger:
                            state.update(fase="pronto", detalhe="")
                        return
            except Exception:
                pass
            time.sleep(0.7)
        raise RuntimeError("O modelo demorou mais de 10 minutos pra carregar. Desisti.")
    except Exception as e:
        if ger == _ger:  # só mexe no estado se este carregamento ainda é o atual
            stop()
            state.update(fase="erro", erro=str(e))
        else:
            _mata(proc)


def load(mid: str) -> dict:
    m = core.get_model(mid)
    if not m or not m["instalado"]:
        state.update(fase="erro", erro="Esse modelo ainda não foi baixado.")
        return state
    with _lock:
        # já está no ar: só recarrega se a versão do treino escolhida nas configurações mudou
        mesma_versao = not m.get("treinado") or state["fase"] == "carregando" or core.adapter_versao(m) == state.get("versao_lora")
        if state["modelo"] == mid and state["fase"] in ("pronto", "carregando") and mesma_versao:
            return state
        stop()
        state.update(fase="carregando", modelo=mid, erro=None, detalhe="ligando o motor", midia=[], treinado=False)
        core.save_settings({"modelo": mid})
        threading.Thread(target=_run, args=(m, _ger), daemon=True).start()
    return state


def chat_stream(body: dict):
    """Repassa a resposta do llama-server em streaming (SSE)."""
    if state["fase"] != "pronto":
        raise RuntimeError("O anão ainda não acordou.")
    req = urllib.request.Request(f"http://127.0.0.1:{state['porta']}/v1/chat/completions",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as e:  # mostra a mensagem do llama-server em vez de só "400"
        try:
            msg = json.loads(e.read()).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        raise RuntimeError(f"o motor recusou o pedido ({e.code}): {msg}") from None
    except OSError:
        if _proc is None or _proc.poll() is not None:  # o llama-server morreu depois de carregar
            state.update(fase="erro", erro="O motor do anão fechou sozinho. Recarregue o cérebro (ou use um menor).")
            raise RuntimeError("o motor do anão fechou sozinho; recarregue o cérebro") from None
        raise
