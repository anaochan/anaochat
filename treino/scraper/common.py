"""Utilidades comuns: HTTP com rate limit por host, conversão de HTML de post em texto."""
from __future__ import annotations

import gzip
import html
import json
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
LOGS = ROOT / "logs"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


class Http:
    """Sessão HTTP com intervalo mínimo entre requisições por host e retry com backoff."""

    def __init__(self, min_interval: float = 1.0, timeout: int = 40):
        self.min_interval = min_interval
        self.timeout = timeout
        self._last: dict[str, float] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._glock = threading.Lock()
        self._local = threading.local()
        self.n429 = 0  # quantas vezes o servidor pediu para ir mais devagar
        self.piso = min_interval  # o intervalo nunca desce abaixo disto
        self._ok = 0
        self._pausa: dict[str, float] = {}  # host -> até quando ninguém fala com ele (depois de um 429)
        self._ok_host: dict[str, int] = {}  # host -> páginas boas desde o último 429
        self._seguidos: dict[str, int] = {}  # host -> 429 seguidos sem nenhuma página boa no meio

    def _session(self) -> requests.Session:
        s = getattr(self._local, "s", None)
        if s is None:
            s = requests.Session()
            s.headers["User-Agent"] = UA
            self._local.s = s
        return s

    def _wait(self, host: str):
        with self._glock:
            lock = self._locks.setdefault(host, threading.Lock())
        with lock:  # a pausa vale para todas as conexões: quem espera segura a fila do host
            while True:
                wait = max(self._last.get(host, 0) + self.min_interval, self._pausa.get(host, 0)) - time.monotonic()
                if wait <= 0:
                    break
                time.sleep(wait)
            self._last[host] = time.monotonic()

    def foi_limitado(self) -> bool:
        """O último get() desta thread levou 429? (falha por limite não é culpa da página)"""
        return getattr(self._local, "limitado", False)

    def get(self, url: str, tries: int = 5) -> requests.Response | None:
        host = urlparse(url).netloc
        delay = 5.0
        self._local.limitado = False
        for attempt in range(tries):
            self._wait(host)
            try:
                r = self._session().get(url, timeout=self.timeout)
            except requests.RequestException:
                time.sleep(delay)
                delay = min(delay * 2, 300)
                continue
            if r.status_code == 200:
                self._ok += 1
                self._ok_host[host] = self._ok_host.get(host, 0) + 1
                if self._ok_host[host] >= 25:  # punição acabou de verdade: algumas páginas soltas entre 429 não contam
                    self._seguidos[host] = 0
                if self._ok % 25 == 0 and self.min_interval > self.piso:  # tudo calmo: acelera de volta aos poucos
                    self.min_interval = max(self.piso, self.min_interval * 0.9)
                return r
            if r.status_code in (404, 410):
                return None
            if r.status_code == 429:  # pediu calma: freia sozinho
                self.n429 += 1
                self._local.limitado = True
                if self._ok_host.get(host, 0) >= 25:
                    # veio depois de páginas boas: o ritmo era alto demais (intervalo x1,5, até 6 s).
                    # O piso também sobe, senão o intervalo volta ao valor antigo em ~100 páginas
                    # e o bloqueio se repete de hora em hora
                    self.min_interval = min(self.min_interval * 1.5, 6.0)
                    self.piso = min(self.piso * 1.2, 6.0)
                # senão é só uma sondagem barrada durante a punição: não diz nada sobre o ritmo
                self._ok_host[host] = 0
                n = self._seguidos[host] = self._seguidos.get(host, 0) + 1
                # insistir durante a punição só prolonga o bloqueio: ninguém fala com este host
                # por 10 min; se a sondagem seguinte também for barrada, 20, 40 e no máximo 60 min
                pausa = min(600 * 2 ** (n - 1), 3600)
                ra = (r.headers.get("Retry-After") or "").strip()
                if ra.isdigit():  # o servidor disse quanto esperar: respeita, se for mais que a nossa pausa
                    pausa = max(pausa, min(int(ra), 6 * 3600))
                self._pausa[host] = time.monotonic() + pausa
                print(time.strftime("%m-%d %H:%M:%S"), f"429 de {host} (nº {self.n429}, Retry-After: {ra or '-'}): pausa de {pausa // 60} min, "
                      f"depois 1 pedido a cada {self.min_interval:.2f}s. É o freio funcionando, não precisa matar "
                      "o processo.", flush=True)
                continue
            # 5xx / outros: backoff
            time.sleep(delay)
            delay = min(delay * 2, 300)
        return None

    def get_json(self, url: str):
        r = self.get(url)
        if r is None:
            return None
        try:
            return r.json()
        except ValueError:
            return None


def write_gz(path: Path, data: str | bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wb") as f:
        f.write(data)
    tmp.replace(path)


def read_gz(path: Path) -> str:
    with gzip.open(path, "rb") as f:
        return f.read().decode("utf-8", errors="replace")


def read_gz_bytes(path: Path) -> bytes:
    with gzip.open(path, "rb") as f:
        return f.read()


# ---------------------------------------------------------------------------
# HTML de post -> texto (mantém greentext ">" e citações ">>123")

QUOTE_RE = re.compile(r">>(\d+)")
BLOCK_TAGS = {"p", "div", "li", "pre", "blockquote", "tr"}


def _walk(node, out: list[str]):
    for child in node.children:
        if isinstance(child, NavigableString):
            out.append(str(child))
            continue
        if not isinstance(child, Tag):
            continue
        name = child.name
        if name in ("script", "style", "img", "video", "audio", "iframe"):
            continue
        if name == "br":
            out.append("\n")
            continue
        if name in BLOCK_TAGS:
            if out and not out[-1].endswith("\n"):
                out.append("\n")
            _walk(child, out)
            out.append("\n")
            continue
        _walk(child, out)


def html_to_text(fragment: str | Tag) -> str:
    if isinstance(fragment, str):
        if "<" not in fragment:
            return normalize_text(html.unescape(fragment))
        soup = BeautifulSoup(fragment, "lxml")
        node = soup.body or soup
    else:
        node = fragment
    out: list[str] = []
    _walk(node, out)
    return normalize_text("".join(out))


def normalize_text(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    lines = [ln.rstrip() for ln in t.split("\n")]
    t = "\n".join(lines)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def quotes_in(text: str) -> list[int]:
    seen, out = set(), []
    for m in QUOTE_RE.finditer(text):
        n = int(m.group(1))
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def append_jsonl(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
