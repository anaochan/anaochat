"""Caminhos, configurações, hardware e catálogo de modelos."""
from __future__ import annotations

import ctypes
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
# onde ficam web/ e catalog.json (dentro do exe quando empacotado)
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if FROZEN:
    RES = RES / "anaochat"
# pasta do programa (ao lado do .exe) ou raiz do repositório
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
IS_WIN = os.name == "nt"
EXE = ".exe" if IS_WIN else ""
LLAMA_BUILD = "b12855"


def data_dir() -> Path:
    if (APP_DIR / "portatil.txt").exists():
        d = APP_DIR / "dados"
    elif IS_WIN:
        d = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "anaochat"
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / "anaochat"
    else:
        d = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "anaochat"
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA = data_dir()
MODELS = DATA / "modelos"
MODELS.mkdir(exist_ok=True)
LOGS = DATA / "logs"
LOGS.mkdir(exist_ok=True)

# ---------------------------------------------------------------- configurações
_DEFAULTS = {
    "aceitou_termos": False,
    "tema": "favela",
    "site": "55chan",
    "board": "b",
    "modelo": None,
    "temperatura": 0.9,
    "max_tokens": 350,
    "anons": 2,
    "continuar": 4,          # posts extras que o fio anda sozinho depois do seu (-1 = até mandar parar)
    "mostrar_persona": True,  # mostra "(o tiozão)" ao lado do ID
    "modo": "fio",           # fio | chat
    "persona_chat": "normal",
    "comunidade": 24,         # quantos anons diferentes frequentam os fios
    "erros": 2,              # erros de português dos anons: 0 ninguém erra, 2 como num chan, 3 todo mundo erra
    "rolar": False,
    "links_reais": True,     # [link] vira endereço clicável (a matéria, ou uma busca pelo assunto do fio)          # rola a tela sozinho até cada post novo
    "memoria": True,         # anons lembram de fios anteriores
    "internet": True,        # busca manchetes do dia (RSS) para os anões comentarem
    "feeds_mundo": True,     # inclui a imprensa internacional da lista do app
    "feeds_extra": [],       # feeds RSS/Atom que o usuário acrescentou à lista de notícias
    "versao_lora": "personas",  # personas = treino com personalidades (fase 2); original = só o acervo de chans (fase 1)
    "chan_ritmo": 20,        # modo chan: segundos entre um post e outro (0 = no limite da placa de vídeo)
    "chan_noticias": True,   # modo chan: parte dos fios novos é sobre notícia de verdade
    "setup_feito": False,    # o setup automático (pelo hardware) já rodou
    "midia": None,           # olhos/ouvidos (mmproj): None = ainda não perguntou no setup
    "nome": "Anônimo",
    "so_cpu": False,
    "contexto": 4096,
}
_cfg_lock = threading.Lock()


def load_settings() -> dict:
    p = DATA / "config.json"
    s = dict(_DEFAULTS)
    try:
        s.update(json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        pass
    return s


def save_settings(upd: dict) -> dict:
    with _cfg_lock:
        s = load_settings()
        for k, v in upd.items():
            if k in _DEFAULTS:
                s[k] = v
        (DATA / "config.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        return s


# ---------------------------------------------------------------- catálogo
def catalog() -> list[dict]:
    models = json.loads((RES / "catalog.json").read_text(encoding="utf-8"))["models"]
    for m in models:
        m["instalado"] = model_path(m).exists()
        m["olhos"] = bool(m.get("mmproj")) and mmproj_path(m).exists()
        m["treinado"] = adapter_path(m) is not None
        m["versoes_lora"] = list(adapter_versoes(m))
    return models


def get_model(mid: str) -> dict | None:
    return next((m for m in catalog() if m["id"] == mid), None)


def model_path(m: dict) -> Path:
    return MODELS / m["file"]


def mmproj_path(m: dict) -> Path:
    return MODELS / m["mmproj"]["file"] if m.get("mmproj") else MODELS / "_sem_mmproj"


def _acha_adapter(nome: str) -> Path | None:
    for d in (APP_DIR / "adapters", DATA / "adapters", RES / "adapters"):
        p = d / nome
        if p.exists():
            return p
    return None


def adapter_versoes(m: dict) -> dict[str, Path]:
    """Versões do LoRA que existem para o modelo: 'original' (fase 1) e 'personas' (fase 2)."""
    if not m.get("adapter"):
        return {}
    nome = m["adapter"]
    achados = {"original": _acha_adapter(nome), "personas": _acha_adapter(nome.replace("-lora.gguf", "-lora-personas.gguf"))}
    return {k: v for k, v in achados.items() if v}


def adapter_versao(m: dict) -> str | None:
    """Qual versão vai ser carregada: a escolhida nas configurações, ou a que existir."""
    v = adapter_versoes(m)
    quer = load_settings().get("versao_lora", "personas")
    return quer if quer in v else next(iter(v), None)


def adapter_path(m: dict) -> Path | None:
    v = adapter_versao(m)
    return adapter_versoes(m)[v] if v else None


# ---------------------------------------------------------------- hardware
def ram_gb() -> float:
    try:
        if IS_WIN:
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = MS()
            ms.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            return ms.ullTotalPhys / 2**30
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) / 2**30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:
        return 8.0


def cpu_name() -> str:
    try:
        if IS_WIN:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        if sys.platform == "darwin":
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        for line in open("/proc/cpuinfo", encoding="utf-8"):
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "CPU misteriosa"


_INTEGRATED = re.compile(r"intel|uhd|iris|radeon\(tm\) graphics|radeon graphics|vega \d+ graphics|llvmpipe|microsoft basic|adreno", re.I)


def llama_server() -> Path | None:
    cands = [APP_DIR / "llama" / f"llama-server{EXE}", DATA / "llama" / f"llama-server{EXE}"]
    for c in cands:
        if c.exists():
            return c
    w = shutil.which("llama-server")
    return Path(w) if w else None


def gpus() -> list[dict]:
    """Lista as GPUs que o llama.cpp enxerga (Vulkan/CUDA/Metal)."""
    exe = llama_server()
    if not exe:
        return []
    try:
        out = subprocess.run([str(exe), "--list-devices"], capture_output=True, text=True, timeout=60,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        return []
    res = []
    for m in re.finditer(r"^\s*(\w+\d+): (.+?) \((\d+) MiB, (\d+) MiB free\)", out, re.M):
        dev, name, total, free = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
        res.append({"dev": dev, "nome": name, "total_gb": total / 1024, "livre_gb": free / 1024,
                    "integrada": bool(_INTEGRATED.search(name)) and "arc" not in name.lower()})
    return res


def hardware() -> dict:
    g = gpus()
    dedicated = [x for x in g if not x["integrada"]]
    vram = max((x["livre_gb"] for x in dedicated), default=0.0)
    ram = ram_gb()
    return {"cpu": cpu_name(), "ram_gb": round(ram, 1), "gpus": g, "vram_gb": round(vram, 1),
            "orcamento_gb": round(vram + ram * 0.55, 1), "so": platform.system()}


def recommend(hw: dict, models: list[dict]) -> str:
    """Maior modelo treinado que cabe na máquina; sem treino só se nada treinado couber."""
    budget = hw["orcamento_gb"]
    fits = [m for m in models if m["mem_gb"] <= budget]
    trained = [m for m in fits if m["treinado"] or m.get("adapter")]
    pool = trained or fits or models[:1]
    # na CPU pura, prefere modelos pequenos (velocidade > tamanho)
    if hw["vram_gb"] < 3:
        pool = [m for m in pool if m["mem_gb"] <= 5] or pool[:1]
    return max(pool, key=lambda m: m["mem_gb"])["id"]


def auto_setup(hw: dict) -> dict:
    """Quantos anons e quanto o fio anda sozinho, conforme a força da máquina (posts = tempo de geração)."""
    v, budget = hw["vram_gb"], hw["orcamento_gb"]
    if v >= 8:
        return {"comunidade": 40, "anons": 3, "continuar": 8}
    if v >= 4 or budget >= 12:
        return {"comunidade": 30, "anons": 2, "continuar": 4}
    if budget >= 6:
        return {"comunidade": 24, "anons": 1, "continuar": 4}
    return {"comunidade": 16, "anons": 1, "continuar": 0}


# ---------------------------------------------------------------- dados da interface (fios, chats, comunidade)
UI = DATA / "interface"
UI.mkdir(exist_ok=True)
_UI_KEYS = {"fios", "chats", "comunidade", "chan"}
_ui_lock = threading.Lock()


def ui_get(key: str):
    if key not in _UI_KEYS:
        return None
    try:
        return json.loads((UI / f"{key}.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def ui_set(key: str, value) -> bool:
    if key not in _UI_KEYS:
        return False
    with _ui_lock:  # o servidor atende em várias threads: duas gravações da mesma chave não podem se atropelar
        tmp = UI / f"{key}.json.tmp"
        tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        tmp.replace(UI / f"{key}.json")
    return True


def verdict(hw: dict) -> str:
    """Comentário irônico sobre o PC do usuário."""
    v, r = hw["vram_gb"], hw["ram_gb"]
    if v >= 16:
        return "Placa de vídeo com mais memória que o seu salário. Tá podendo, hein, burguesinho."
    if v >= 8:
        return "PC gamer detectado. Finalmente vai usar essa placa pra algo além de jogar LoL."
    if v >= 4:
        return "Placa de vídeo modesta. O anão é humilde, vai dar certo."
    if r >= 16:
        return "Sem placa de vídeo boa, mas com RAM de sobra. O anão vai pensar devagar, mas vai."
    if r >= 8:
        return "PC de escritório da firma. Tudo bem, o anão também já trabalhou em escritório."
    return "Isso aqui é um PC ou uma calculadora da Casio? Vamos com o modelo batata mesmo."
