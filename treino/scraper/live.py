"""Coleta dos sites vivos (somente JSON de texto, nenhuma mídia).

Salva cada thread em raw/live/<site>/<board>/<thread>.json.gz.
Re-executar só baixa threads novas ou que mudaram desde a última coleta.

uso: python -I scraper/live.py [--site 1500chan] [--board b] [--limit 5]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW, Http, write_gz  # noqa: E402
from sources import BLOCKED_BOARDS, LIVE  # noqa: E402

OUT = RAW / "live"
http = Http(min_interval=1.0)
print_lock = threading.Lock()


def log(*a):
    with print_lock:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


def discover_boards(src) -> list[str]:
    if src["boards"] != "auto":
        return list(src["boards"])
    r = http.get(src["base"] + "/sidebar.html")
    boards = []
    if r is not None:
        r.encoding = "utf-8"
        for b in re.findall(r'href="([^"/:.]+)/"', r.text):
            if b not in boards:
                boards.append(b)
    for b in src.get("extra_boards", []):
        if b not in boards:
            boards.append(b)
    return boards


def catalog_threads(src, board) -> list[tuple[int, object]]:
    """Retorna [(thread_no, marcador_de_mudança)]."""
    cat = http.get_json(f"{src['base']}/{board}/catalog.json")
    if not cat:
        return []
    out = []
    if src["engine"] == "vichan":
        for page in cat:
            for t in page.get("threads", []):
                out.append((int(t["no"]), int(t.get("last_modified") or t.get("time") or 0) + int(t.get("replies") or 0)))
    else:
        for t in cat:
            out.append((int(t["threadId"]), f"{t.get('postCount') or 0}|{t.get('lastBump') or ''}"))
    return out


def scrape_board(src, board, limit=None):
    if board in BLOCKED_BOARDS:
        return 0
    bdir = OUT / src["site"] / board
    state_path = bdir / "_state.json"
    state = json.loads(state_path.read_text("utf-8")) if state_path.exists() else {}
    threads = catalog_threads(src, board)
    if limit:
        threads = threads[:limit]
    n_new = 0
    for no, marker in threads:
        path = bdir / f"{no}.json.gz"
        if path.exists() and state.get(str(no)) == marker:
            continue
        r = http.get(f"{src['base']}/{board}/res/{no}.json")
        if r is None:
            continue
        r.encoding = "utf-8"
        try:
            json.loads(r.text)
        except ValueError:
            continue
        write_gz(path, r.text)
        state[str(no)] = marker
        n_new += 1
        if n_new % 25 == 0:
            state_path.write_text(json.dumps(state), "utf-8")
    bdir.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state), "utf-8")
    log(f"{src['site']}/{board}: {len(threads)} threads no catálogo, {n_new} baixadas/atualizadas")
    return n_new


def scrape_site(src, only_board=None, limit=None):
    boards = [only_board] if only_board else discover_boards(src)
    log(f"{src['site']}: {len(boards)} boards -> {' '.join(boards)}")
    total = 0
    for b in boards:
        try:
            total += scrape_board(src, b, limit)
        except Exception as e:  # segue para o próximo board
            log(f"ERRO {src['site']}/{b}: {e!r}")
    log(f"{src['site']}: fim, {total} threads novas/atualizadas")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site")
    ap.add_argument("--board")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    sources = [s for s in LIVE if not a.site or s["site"] == a.site]
    ths = [threading.Thread(target=scrape_site, args=(s, a.board, a.limit)) for s in sources]
    for t in ths:
        t.start()
    for t in ths:
        t.join()


if __name__ == "__main__":
    main()
