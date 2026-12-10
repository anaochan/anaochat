"""Notícias do dia para os anões comentarem (só manchete e um resumo curto, de feeds RSS públicos).

O app só pede os feeds de feeds.json (e os que o usuário acrescentar), sem enviar nada sobre o usuário, e só se "internet" estiver ligado nas
configurações. O texto que volta é tratado como dado: perde as tags, é cortado e nunca vira instrução.
"""
from __future__ import annotations

import html
import json
import random
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_GN = "https://news.google.com/rss{}?hl=pt-BR&gl=BR&ceid=BR:pt-419"
_FONTES: dict | None = None
# tema das fontes (feeds.json) por board; boards que não estão aqui recebem de tudo
TEMA = {
    "pol": "politica", "tech": "tech", "g": "tech", "comp": "tech", "jo": "jogos", "vg": "jogos", "an": "anime", "ani": "anime",
    "fut": "esporte", "esp": "esporte", "sp": "esporte", "$": "economia", "biz": "economia", "mu": "cultura", "tv": "cultura",
    "lit": "cultura", "cu": "cultura", "ci": "ciencia", "his": "ciencia",
}
# assunto de busca por board; boards que não estão aqui recebem as notícias gerais
ASSUNTO = {
    "pol": "governo Congresso STF eleição", "jo": "jogo lançamento PlayStation Xbox Nintendo Steam", "mu": "música", "lit": "livros literatura", "an": "anime mangá", "tech": "tecnologia",
    "g": "tecnologia", "comp": "tecnologia", "fut": "futebol", "esp": "futebol", "sp": "futebol", "cu": "cultura",
    "tv": "séries filmes", "fit": "academia saúde", "x": "ovni mistério", "ci": "ciência", "biz": "economia", "$": "economia",
    "mil": "forças armadas", "his": "história arqueologia", "c": "carros", "vg": "jogo lançamento PlayStation Xbox Nintendo Steam", "ani": "anime mangá",
}
_TTL = 15 * 60
_cache: dict[str, tuple[float, list[dict]]] = {}
_lock = threading.Lock()
_buscando: set[str] = set()
_TAG = re.compile(r"<[^>]+>")
_ESPACO = re.compile(r"\s+")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def _limpa(s: str | None, n: int) -> str:
    s = html.unescape(_TAG.sub(" ", html.unescape(s or "")))
    s = _ESPACO.sub(" ", _CTRL.sub(" ", s)).strip()
    return s[:n].rsplit(" ", 1)[0] + "…" if len(s) > n else s


def _feed(url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (leitor de RSS)", "Accept": "application/rss+xml, application/xml, text/xml"})
    with urllib.request.urlopen(req, timeout=8) as r:
        dados = r.read(2_000_000)
    if b"<!ENTITY" in dados[:4000]:  # feed de notícia não declara entidade; se declarar, não confio
        return []
    out = []
    raiz = ET.fromstring(dados)
    canal = _limpa(raiz.findtext("./channel/title"), 40)
    atom = "{http://www.w3.org/2005/Atom}"
    canal = canal or _limpa(raiz.findtext(atom + "title"), 40)
    for it in list(raiz.iter("item")) + list(raiz.iter(atom + "entry")):  # RSS e Atom
        titulo = _limpa(it.findtext("title") or it.findtext(atom + "title"), 180)
        fonte = _limpa(it.findtext("source"), 40) or canal
        if fonte and titulo.endswith(" - " + fonte):  # o Google News repete a fonte no fim do título
            titulo = titulo[: -len(fonte) - 3]
        resumo = _limpa(it.findtext("description") or it.findtext(atom + "summary"), 260)
        if resumo.startswith(titulo[:40]):  # resumo que só repete o título não ajuda
            resumo = ""
        link = (it.findtext("link") or "").strip()
        if not link:  # Atom: <link href="...">
            el = it.find(atom + "link")
            link = (el.get("href") if el is not None else "") or ""
        if not link.startswith(("http://", "https://")) or len(link) > 600:
            link = ""
        if len(titulo) > 15:
            out.append({"titulo": titulo, "resumo": resumo, "fonte": fonte, "link": link})
        if len(out) >= 25:
            break
    return out


def valida_feeds(texto) -> list[str]:
    """Feeds que o usuário acrescentou (um endereço por linha): só http(s), sem repetir, no máximo 20."""
    linhas = texto if isinstance(texto, list) else str(texto or "").replace(",", "\n").split("\n")
    out = []
    for l in linhas:
        u = str(l).strip()[:300]
        p = urllib.parse.urlparse(u)
        if p.scheme in ("http", "https") and p.netloc and " " not in u and u not in out:
            out.append(u)
    return out[:20]


def testa_feed(url: str) -> dict:
    """Para a tela de configurações: diz se o endereço é um feed que o app consegue ler."""
    if not valida_feeds([url]):
        return {"ok": False, "erro": "endereço inválido (precisa começar com http:// ou https://)"}
    try:
        itens = _feed(url)
    except Exception as e:
        return {"ok": False, "erro": f"não consegui ler: {type(e).__name__}"}
    return {"ok": bool(itens), "n": len(itens), "exemplo": itens[0]["titulo"] if itens else "", "erro": "" if itens else "não achei notícias nesse endereço (é um feed RSS ou Atom?)"}


_VAZIAS = set("para com como mais sobre apos entre pela pelo pelos pelas esta este essa esse isso ainda quando onde quem qual sera seus suas "
              "dizem afirma veja saiba entenda novo nova anos pode deve contra desde tambem muito depois antes video brasil the and for with from "
              "that this after over says will".split())


def _chaves(t: str) -> set[str]:
    t = unicodedata.normalize("NFD", t.lower())
    ps = re.split(r"[^a-z0-9]+", "".join(c for c in t if not unicodedata.combining(c)))
    return {p[:6] for p in ps if (len(p) >= 4 or (p.isdigit() and len(p) >= 2)) and p not in _VAZIAS}


def _mesma_historia(a: set, b: set) -> bool:
    """A mesma notícia contada por dois veículos: 60% das palavras-chave do título menor estão no outro."""
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= 0.6 and len(a & b) >= 3


def fontes() -> dict:
    """A lista de fontes que vem com o app (feeds.json): {"brasil": [...], "mundo": [...]}."""
    global _FONTES
    if _FONTES is None:
        try:
            d = json.loads((Path(__file__).resolve().parent / "feeds.json").read_text(encoding="utf-8"))
            _FONTES = {g: [f for f in d.get(g, []) if valida_feeds([f.get("url", "")])] for g in ("brasil", "mundo")}
        except Exception:
            _FONTES = {"brasil": [], "mundo": []}
    return _FONTES


def _escolhe(board: str, mundo: bool) -> list[str]:
    """Os feeds de uma rodada. São muitas fontes, então cada atualização sorteia algumas: em 15 min vêm outras."""
    f = fontes()
    tema, chave = TEMA.get(board), ASSUNTO.get(board)
    urls = []
    if chave:
        urls.append(_GN.format("/search") + "&q=" + urllib.parse.quote(chave + " when:2d"))
    if tema:
        do_tema = [x["url"] for x in f["brasil"] if x["tema"] == tema]
        urls += random.sample(do_tema, min(8, len(do_tema)))
        if mundo:
            la = [x["url"] for x in f["mundo"] if x["tema"] == tema]
            urls += random.sample(la, min(2, len(la)))
    if not tema or len(urls) < 4:
        urls.append(_GN.format(""))
        br = [x["url"] for x in f["brasil"]]
        urls += random.sample(br, min(10, len(br)))
        if mundo:
            la = [x["url"] for x in f["mundo"] if x["tema"] == "geral"]
            urls += random.sample(la, min(3, len(la)))
    return list(dict.fromkeys(urls))


def _busca(board: str, extras: list[str], mundo: bool) -> list[dict]:
    urls = list(dict.fromkeys(extras + _escolhe(board, mundo)))  # os feeds do usuário entram sempre, em todas as boards

    def um(u):
        try:
            return _feed(u)[:12]
        except Exception:
            return []

    with ThreadPoolExecutor(8) as ex:
        porfeed = list(ex.map(um, urls))
    itens, vistos = [], []
    for k in range(12):  # uma de cada fonte por vez, para nenhuma dominar
        for f in porfeed:
            if k >= len(f):
                continue
            c = _chaves(f[k]["titulo"])
            if any(_mesma_historia(c, v) for v in vistos):  # a mesma história em vários veículos entra uma vez só
                continue
            vistos.append(c)
            itens.append(f[k])
    return itens[:120]


def _atualiza(chave: str, extras: list[str], mundo: bool):
    try:
        itens = _busca(chave, extras, mundo)
        with _lock:
            if itens:  # busca que falhou não vira "sem notícias" por 15 minutos
                _cache[chave] = (time.time(), itens)
    finally:
        with _lock:
            _buscando.discard(chave)


def limpa_cache():
    with _lock:
        _cache.clear()


def pegar(board: str = "", esperar: bool = True, extras: list[str] | None = None, mundo: bool = True) -> list[dict]:
    """Notícias para a board (ou gerais). esperar=False devolve o que já tiver e atualiza em segundo plano."""
    extras = valida_feeds(extras or [])
    chave = (board or "").strip("/").lower()
    chave = chave if chave in ASSUNTO or chave in TEMA else ""
    with _lock:
        quando, itens = _cache.get(chave, (0.0, []))
        velho = time.time() - quando > _TTL
        dispara = velho and chave not in _buscando
        if dispara:
            _buscando.add(chave)
    if dispara:
        t = threading.Thread(target=_atualiza, args=(chave, extras, mundo), daemon=True)
        t.start()
        if esperar and not itens:
            t.join(30)
            with _lock:
                itens = _cache.get(chave, (0.0, []))[1]
    return itens
