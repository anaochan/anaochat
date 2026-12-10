"""Coleta de threads arquivadas no Wayback Machine (só HTML, nenhuma mídia).

Etapas (retomáveis, estado em raw/wayback/queue.sqlite):
  enumerate  -> lista via CDX todas as capturas 200 de páginas de thread e guarda a mais recente por URL
  fetch      -> baixa o HTML original (web.archive.org/web/<ts>id_/<url>) para raw/wayback/<dom>/<board>/<thread>.html.gz
  stats      -> mostra o progresso

uso: python -I -X utf8 scraper/wayback.py enumerate [--domain 55chan.org]
     python -I -X utf8 scraper/wayback.py fetch [--domain X] [--limit N]
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW, Http, write_gz  # noqa: E402
from sources import BLOCKED_BOARDS, BLOCKED_DOMAINS, WAYBACK_DOMAINS  # noqa: E402

OUT = RAW / "wayback"
DB = OUT / "queue.sqlite"
CDX = "https://web.archive.org/cdx/search/cdx"
# páginas de thread: vichan/kusaba/wakaba (/b/res/123.html), jschan (/b/thread/123.html)
THREAD_RE = re.compile(r"^/([^/]+)/(?:res|thread)/(\d+)\.(?:html?|php)$", re.I)
CDX_FILTER = r"original:.*/(res|thread)/[0-9]+\.(html|htm|php)"

http = Http(min_interval=1.1, timeout=90)
dblock = threading.Lock()


def log(*a):
    print(time.strftime("%m-%d %H:%M:%S"), *a, flush=True)


def db() -> sqlite3.Connection:
    OUT.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, check_same_thread=False, timeout=60)
    c.execute("pragma journal_mode=wal")
    c.execute(
        """create table if not exists pages(
            key text primary key, domain text, board text, thread integer,
            original text, ts text, status text default 'pending', tries integer default 0)"""
    )
    c.execute("create table if not exists enum_progress(domain text, page integer, primary key(domain, page))")
    c.execute("create table if not exists enum_meta(domain text primary key, pages integer)")
    c.execute("create index if not exists idx_status on pages(status, domain)")
    return c


def is_offline(r) -> bool:
    return b"Temporarily Offline" in r.content[:3000]  # bytes: r.text decodificaria a página inteira à toa


def cdx_get(params: str) -> str | None:
    """CDX com espera longa se o Archive estiver fora do ar."""
    for attempt in range(30):
        r = http.get(f"{CDX}?{params}", tries=4)
        if r is not None and not is_offline(r):
            return r.text
        wait = min(60 * (attempt + 1), 900)
        log(f"CDX indisponível, aguardando {wait}s")
        time.sleep(wait)
    return None


def norm_domain(host: str) -> str:
    host = host.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def enumerate_domain(c: sqlite3.Connection, domain: str):
    row = c.execute("select pages from enum_meta where domain=?", (domain,)).fetchone()
    if row:
        npages = row[0]
    else:
        txt = cdx_get(f"url={domain}&matchType=domain&showNumPages=true")
        if txt is None:
            log(f"{domain}: não consegui obter número de páginas")
            return
        npages = int(txt.strip())
        c.execute("insert or replace into enum_meta values(?,?)", (domain, npages))
        c.commit()
    done = {p for (p,) in c.execute("select page from enum_progress where domain=?", (domain,))}
    log(f"{domain}: {npages} páginas CDX ({len(done)} já feitas)")
    flt = quote(CDX_FILTER, safe=":.*()|[]")
    for page in range(npages):
        if page in done:
            continue
        txt = cdx_get(
            f"url={domain}&matchType=domain&page={page}&fl=original,timestamp"
            f"&filter=statuscode:200&filter={flt}"
        )
        if txt is None:
            log(f"{domain}: desisti na página {page}")
            return
        rows = []
        for line in txt.splitlines():
            parts = line.split(" ")
            if len(parts) != 2:
                continue
            original, ts = parts
            u = urlparse(original)
            dom = norm_domain(u.netloc)
            if dom in BLOCKED_DOMAINS:
                continue
            m = THREAD_RE.match(u.path)
            if not m:
                continue
            board, thread = m.group(1), int(m.group(2))
            if board in BLOCKED_BOARDS:
                continue
            rows.append((f"{dom}/{board}/{thread}", dom, board, thread, original, ts))
        with dblock:
            # mantém a captura mais recente (mais respostas); reseta para pending se ficou mais nova
            c.executemany(
                """insert into pages(key,domain,board,thread,original,ts) values(?,?,?,?,?,?)
                   on conflict(key) do update set original=excluded.original, ts=excluded.ts,
                   status=case when pages.status='done' then 'stale' else pages.status end
                   where excluded.ts > pages.ts""",
                rows,
            )
            c.execute("insert or ignore into enum_progress values(?,?)", (domain, page))
            c.commit()
        if page % 50 == 0:
            n = c.execute("select count(*) from pages where domain=?", (domain,)).fetchone()[0]
            log(f"{domain}: página {page}/{npages}, {n} threads únicas até agora")
    n = c.execute("select count(*) from pages where domain=?", (domain,)).fetchone()[0]
    log(f"{domain}: enumeração completa, {n} threads únicas")


def out_path(domain: str, board: str, thread: int) -> Path:
    safe_board = re.sub(r"[^\w\-$%.]", "_", board)
    return OUT / domain / safe_board / f"{thread}.html.gz"


def fetch_one(c, row):
    key, domain, board, thread, original, ts = row
    url = f"https://web.archive.org/web/{ts}id_/{original}"
    r = http.get(url, tries=4)
    offline = r is not None and is_offline(r)
    if offline:
        r = None
        time.sleep(120)
    with dblock:
        if r is None and (offline or http.foi_limitado()):
            pass  # Archive fora do ar ou limitando o IP: a página não tem culpa, continua na fila sem gastar tentativa
        elif r is None:
            c.execute("update pages set tries=tries+1, status=case when tries>=3 then 'failed' else 'pending' end where key=?", (key,))
        else:
            write_gz(out_path(domain, board, thread), r.content)
            c.execute("update pages set status='done' where key=?", (key,))
        c.commit()
    return r is not None


def fetch(c, domain=None, limit=None, workers=2):
    order = {d: i for i, d in enumerate(WAYBACK_DOMAINS)}
    total_ok = total = 0
    t0 = time.time()
    while True:
        with dblock:
            q = "select key,domain,board,thread,original,ts from pages where status in ('pending','stale')"
            args: list = []
            if domain:
                q += " and domain=?"
                args.append(domain)
            rows = c.execute(q, args).fetchall()
        if not rows:
            break
        # por ano de captura (ano ~ época do conteúdo), começando pelo ano com MENOS páginas faltando e
        # seguindo em ordem crescente: os anos pequenos (lacunas) fecham primeiro. Dentro de cada ano,
        # espalha pelos números de thread (thread % 16) em vez de ir em sequência.
        por_ano: dict[str, list] = {}
        for r in sorted(rows, key=lambda r: ((r[3] * 7) % 16, order.get(r[1], 99), r[2], r[3])):
            por_ano.setdefault((r[5] or "????")[:4], []).append(r)
        rows = [r for a in sorted(por_ano, key=lambda a: (len(por_ano[a]), a)) for r in por_ano[a]]
        batch = rows[:200]
        if limit:
            batch = batch[: max(0, limit - total)]
            if not batch:
                break
        with ThreadPoolExecutor(workers) as ex:
            for ok in ex.map(lambda r: fetch_one(c, r), batch):
                total += 1
                total_ok += ok
        rate = total / max(1, time.time() - t0)
        log(f"fetch: {total_ok}/{total} ok nesta execução, {len(rows) - len(batch)} restantes, {rate:.2f} pág/s"
            f" (intervalo {http.min_interval:.2f}s, 429: {http.n429})")
        if limit and total >= limit:
            break


def stats(c):
    for d, st, n in c.execute("select domain,status,count(*) from pages group by domain,status order by domain"):
        print(f"{d:20s} {st:8s} {n}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["enumerate", "fetch", "stats", "all"])
    ap.add_argument("--domain")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--intervalo", type=float, default=1.1, help="segundos mínimos entre requisições ao Archive")
    a = ap.parse_args()
    c = db()
    domains = [a.domain] if a.domain else WAYBACK_DOMAINS
    if a.cmd in ("enumerate", "all"):
        for d in domains:
            enumerate_domain(c, d)
    if a.cmd in ("fetch", "all"):
        http.min_interval = http.piso = a.intervalo
        fetch(c, a.domain, a.limit, a.workers)
    if a.cmd == "stats":
        stats(c)


if __name__ == "__main__":
    main()
