"""Completa o arquivo com páginas de thread guardadas no Common Crawl (sem o limite apertado do Wayback).

1. Para cada coleta do CC e cada domínio, consulta o índice (URL + arquivo WARC + offset).
   Coletas que derem erro (o índice devolve 504 quando está sobrecarregado) ficam marcadas e são
   tentadas de novo na próxima execução; nada é contado como "vazio" por engano.
2. Mantém só a captura mais recente de cada thread e pula as que já existem em raw/wayback.
3. Baixa o trecho do WARC (HTTP Range em data.commoncrawl.org) e salva o HTML em
   raw/wayback/<domínio>/<board>/<thread>.html.gz, o mesmo formato do Wayback (build_records lê igual).

uso: python -I -X utf8 scraper/commoncrawl.py [indice|baixar|tudo] [--dominios 55chan.org,...]
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, write_gz  # noqa: E402
from sources import BLOCKED_BOARDS, BLOCKED_DOMAINS  # noqa: E402

OUT = ROOT / "raw" / "wayback"
DB = ROOT / "raw" / "commoncrawl.sqlite"
DOMINIOS = ["55chan.org", "brchan.org", "27chan.org", "1500chan.org", "vhschan.org", "magalichan.com",
            "favelachan.org", "ptchan.org", "salmaochan.org", "83tan.org", "reinchan.net", "110chan.org"]
THREAD_RE = re.compile(r"^/([^/]+)/(?:res|thread)/(\d+)(?:-[^/+]*)?(?:\.(?:html?|php))?/?$")  # sem as variantes +50 (parciais); magalichan novo: sem .html
UA = "anaochat-research/1.0 (+https://commoncrawl.org/terms-of-use)"
s = requests.Session()
s.headers["User-Agent"] = UA


def log(msg):
    print(time.strftime("%m-%d %H:%M:%S"), msg, flush=True)


def db():
    c = sqlite3.connect(DB)
    c.execute("create table if not exists feito(crawl text, dominio text, primary key(crawl, dominio))")
    c.execute("""create table if not exists paginas(chave text primary key, dominio text, board text, thread integer,
                 url text, ts text, arquivo text, offset integer, tamanho integer, status text default 'pendente')""")
    return c


def norm(host):
    host = host.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


DATA = "https://data.commoncrawl.org"
NL, TAB = b"\n", "\t"


def _range(url, ini, fim, tentativas=8):
    """Pedaço [ini, fim] de um arquivo em data.commoncrawl.org; None se não existir."""
    for t in range(tentativas):
        try:
            r = s.get(url, headers={"Range": f"bytes={ini}-{fim}"}, timeout=120)
            if r.status_code in (200, 206):
                return r.content
            if r.status_code in (403, 404, 416):
                return None
        except requests.RequestException:
            pass
        time.sleep(min(60, 5 * 2 ** t))  # 503 SlowDown / rede: espera e tenta de novo
    raise RuntimeError(f"data.commoncrawl.org não respondeu: {url}")


def _tamanho(url):
    for t in range(6):
        try:
            r = s.head(url, timeout=60)
            if r.status_code == 404:
                return None
            if r.ok:
                return int(r.headers["Content-Length"])
        except requests.RequestException:
            pass
        time.sleep(5 * 2 ** t)
    raise RuntimeError(f"sem resposta: {url}")


def _linha_em(url, pos, tam):
    """Primeira linha completa que começa depois do byte pos -> (offset da linha, texto)."""
    pedaco = _range(url, pos, min(tam - 1, pos + 16383)) or b""
    k = 0 if pos == 0 else pedaco.find(NL) + 1
    fim = pedaco.find(NL, k)
    if k == 0 and pos != 0 or fim < 0:
        return None, None
    return pos + k, pedaco[k:fim].decode("utf-8", "replace")


def surt(dom):
    return ",".join(reversed(dom.split(".")))


def blocos(cid, dom):
    """Blocos (arquivo cdx, offset, tamanho) do cluster.idx que podem conter o domínio (e subdomínios)."""
    url = f"{DATA}/cc-index/collections/{cid}/indexes/cluster.idx"
    tam = _tamanho(url)
    if tam is None:
        return None
    lo, hi = surt(dom), surt(dom) + "~"
    a, b = 0, tam  # busca binária: maior offset de linha com chave < lo
    melhor = 0
    while b - a > 16384:
        meio = (a + b) // 2
        off, linha = _linha_em(url, meio, tam)
        if linha is None:
            b = meio
            continue
        if linha.split(" ", 1)[0] < lo:
            melhor, a = off, meio
        else:
            b = meio
    res, pos = [], melhor
    while pos < tam:  # lê para a frente até passar do domínio
        pedaco = _range(url, pos, min(tam - 1, pos + 65535)) or b""
        linhas = pedaco.split(NL)
        completo = linhas if pos + len(pedaco) >= tam else linhas[:-1]
        for ln in completo:
            if not ln.strip():
                continue
            chave, resto = ln.decode("utf-8", "replace").split(" ", 1)
            campos = resto.split(TAB)
            if chave > hi:
                return res
            bloco = (campos[1], int(campos[2]), int(campos[3]), chave)
            if chave < lo:  # antes do domínio: só o último bloco importa (ele pode conter o começo do domínio)
                res = [bloco]
            else:
                res.append(bloco)
        if not completo:
            break
        pos += sum(len(x) + 1 for x in completo)
    return res


def consulta(cid, dom):
    """Capturas de páginas do domínio nesta coleta, lidas direto dos arquivos de índice (sem o servidor de consulta)."""
    bl = blocos(cid, dom)
    if bl is None:
        return []
    lo, hi = surt(dom), surt(dom) + "~"
    # a 1ª linha do cluster.idx que encosta no domínio pode começar antes dele: o bloco anterior também conta
    linhas = []
    if len(bl) > 60:  # o domínio cabe em poucos blocos; muitos = índice num formato inesperado
        raise RuntimeError(f"{len(bl)} blocos para {dom}, formato de índice inesperado")
    for arq, off, tam, _ in bl:
        if not 0 < tam <= 8_000_000:  # blocos normais têm ~200 KB; algo gigante é linha mal lida (estourou a RAM)
            raise RuntimeError(f"bloco de tamanho estranho ({tam} bytes) em {arq}")
        gz = _range(f"{DATA}/cc-index/collections/{cid}/indexes/{arq}", off, off + tam - 1)
        if not gz:
            continue
        try:
            texto = gzip.decompress(gz).decode("utf-8", "replace")
        except (OSError, EOFError, MemoryError) as e:
            raise RuntimeError(f"bloco ilegível em {arq}: {e}") from None
        for ln in texto.splitlines():
            chave = ln.split(" ", 1)[0]
            if not (lo <= chave <= hi):
                continue
            try:
                j = json.loads(ln[ln.index("{"):])
            except ValueError:
                continue
            if str(j.get("status")) != "200":
                continue
            linhas.append({"url": j["url"], "timestamp": ln.split(" ")[1], "filename": j["filename"],
                           "offset": j["offset"], "length": j["length"]})
    return linhas


def indice(c, dominios, anos=None):
    crawls = None
    for tent in range(10):  # lista de coletas (o servidor de consulta às vezes cai)
        try:
            crawls = [x["id"] for x in s.get("https://index.commoncrawl.org/collinfo.json", timeout=60).json()]
            break
        except (requests.RequestException, ValueError):
            time.sleep(30 * (tent + 1))
    if not crawls:
        log("não consegui a lista de coletas do Common Crawl; tente mais tarde")
        return
    if anos:
        crawls = [c for c in crawls if any(f"-{a}" in c for a in anos)]
    log(f"{len(crawls)} coletas a varrer, {len(dominios)} domínios")
    feitos = set(c.execute("select crawl||'|'||dominio from feito").fetchall())
    feitos = {f[0] for f in feitos}
    falhas = 0
    for cid in crawls:
        for dom in dominios:
            if f"{cid}|{dom}" in feitos:
                continue
            try:
                res = consulta(cid, dom)
            except RuntimeError as e:
                log(f"{cid} {dom}: {e}")
                res = None
            if res is None:
                falhas += 1
                log(f"{cid} {dom}: índice falhou, fica para a próxima")
                continue
            n = 0
            for x in res:
                u = urlparse(x["url"])
                d = norm(u.netloc)
                m = THREAD_RE.match(u.path)
                if not m or d in BLOCKED_DOMAINS or m.group(1) in BLOCKED_BOARDS:
                    continue
                chave = f"{d}/{m.group(1)}/{int(m.group(2))}"
                c.execute("""insert into paginas(chave,dominio,board,thread,url,ts,arquivo,offset,tamanho)
                             values(?,?,?,?,?,?,?,?,?) on conflict(chave) do update set url=excluded.url,
                             ts=excluded.ts, arquivo=excluded.arquivo, offset=excluded.offset, tamanho=excluded.tamanho
                             where excluded.ts > paginas.ts and paginas.status != 'feito'""",
                          (chave, d, m.group(1), int(m.group(2)), x["url"], x["timestamp"], x["filename"],
                           int(x["offset"]), int(x["length"])))
                n += 1
            c.execute("insert or ignore into feito values(?,?)", (cid, dom))
            c.commit()
            if n:
                log(f"{cid} {dom}: {n} capturas de thread")
            time.sleep(1)
    tot = c.execute("select count(*) from paginas").fetchone()[0]
    log(f"índice: {tot} threads únicas no Common Crawl; {falhas} consultas falharam (rode de novo para completar)")


def ja_tem(dom, board, thread):
    safe = re.sub(r"[^\w\-$%.]", "_", board)
    return (OUT / dom / safe / f"{thread}.html.gz").exists()


def baixar(c):
    c.execute("update paginas set status='pendente' where status='erro'")  # erros da rodada anterior: tenta de novo
    pend = c.execute("select chave,dominio,board,thread,arquivo,offset,tamanho from paginas where status='pendente'").fetchall()
    ok = pulei = erro = 0
    for i, (chave, dom, board, thread, arq, off, tam) in enumerate(pend):
        if ja_tem(dom, board, thread):  # o Wayback já trouxe essa thread
            c.execute("update paginas set status='duplicada' where chave=?", (chave,))
            pulei += 1
            continue
        try:
            dados = _range(f"{DATA}/{arq}", off, off + tam - 1)  # com espera e nova tentativa em 503 SlowDown
            if not dados:
                raise ValueError("registro não encontrado")
            warc = gzip.GzipFile(fileobj=io.BytesIO(dados)).read()
            # WARC: cabeçalho WARC \r\n\r\n cabeçalho HTTP \r\n\r\n corpo
            partes = warc.split(b"\r\n\r\n", 2)
            corpo = partes[2] if len(partes) == 3 else b""
            if b"<html" not in corpo[:5000].lower() and b"<!doctype" not in corpo[:5000].lower():
                raise ValueError("sem HTML")
            safe = re.sub(r"[^\w\-$%.]", "_", board)
            write_gz(OUT / dom / safe / f"{thread}.html.gz", corpo)
            c.execute("update paginas set status='feito' where chave=?", (chave,))
            ok += 1
        except Exception as e:  # noqa: BLE001
            c.execute("update paginas set status='erro' where chave=?", (chave,))
            erro += 1
            if erro <= 5:
                log(f"erro em {chave}: {e}")
        if i % 100 == 0:
            c.commit()
            log(f"baixar: {ok} novas, {pulei} já tinha, {erro} erros ({i + 1}/{len(pend)})")
        time.sleep(0.2)
    c.commit()
    log(f"baixar: fim. {ok} threads novas, {pulei} já existiam, {erro} erros")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["indice", "baixar", "tudo"])
    ap.add_argument("--dominios", default=",".join(DOMINIOS))
    ap.add_argument("--anos", default="", help="ex.: 2013,2014,...; vazio = todas as coletas")
    a = ap.parse_args()
    c = db()
    if a.cmd in ("indice", "tudo"):
        indice(c, a.dominios.split(","), [x for x in a.anos.split(",") if x])
    if a.cmd in ("baixar", "tudo"):
        baixar(c)
