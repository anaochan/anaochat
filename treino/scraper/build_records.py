"""Converte o cache bruto (raw/live, raw/wayback) em registros de posts: raw/records/threads.jsonl

Uma linha por thread: {"site","board","thread","source","engine","ano_captura","posts":[...]}
"ano_captura": ano em que o Wayback/Common Crawl guardou a página (serve de época para posts sem data).
Pode ser re-executado a qualquer momento (reprocessa tudo do zero).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW, read_gz, read_gz_bytes  # noqa: E402
from parsers import parse_archived_html, parse_lynxchan_json, parse_vichan_json  # noqa: E402
from sources import BLOCKED_BOARDS, LIVE  # noqa: E402

OUT = RAW / "records" / "threads.jsonl"
ENGINE = {s["site"]: s["engine"] for s in LIVE}


def live_threads():
    base = RAW / "live"
    for f in base.glob("*/*/*.json.gz"):
        site, board = f.parent.parent.name, f.parent.name
        if board in BLOCKED_BOARDS:
            continue
        raw = read_gz(f)
        try:
            posts = parse_vichan_json(raw) if ENGINE.get(site) == "vichan" else parse_lynxchan_json(raw)
        except Exception:
            yield None, f"live:{site}:erro"
            continue
        yield {"site": site, "board": board, "thread": int(f.name.split(".")[0]), "source": "live",
               "engine": ENGINE.get(site), "posts": posts}, f"live:{site}"


def anos_captura() -> dict[str, int]:
    """chave 'dominio/board/thread' -> ano da captura usada (fila do Wayback e do Common Crawl)."""
    anos = {}
    for db, q in ((RAW / "wayback" / "queue.sqlite", "select key, ts from pages where status='done'"),
                  (RAW / "commoncrawl.sqlite", "select chave, ts from paginas where status='feito'")):
        if db.exists():
            for k, ts in sqlite3.connect(db).execute(q):
                if ts and str(ts)[:4].isdigit():
                    anos[k] = int(str(ts)[:4])
    return anos


def wayback_threads():
    base = RAW / "wayback"
    anos = anos_captura()
    for f in base.glob("*/*/*.html.gz"):
        domain, board = f.parent.parent.name, f.parent.name
        if board in BLOCKED_BOARDS:
            continue
        posts, engine = parse_archived_html(read_gz_bytes(f))
        if not posts:
            yield None, f"wb:{domain}:falhou"
            continue
        site = domain.split(".")[0]
        thread = int(f.name.split(".")[0])
        yield {"site": site, "board": board, "thread": thread, "source": "wayback", "engine": engine,
               "ano_captura": anos.get(f"{domain}/{board}/{thread}"), "posts": posts}, f"wb:{domain}:{engine}"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    nposts = Counter()
    with open(OUT, "w", encoding="utf-8") as fo:
        for gen in (live_threads(), wayback_threads()):
            for rec, tag in gen:
                stats[tag] += 1
                if rec:
                    nposts[f"{rec['source']}:{rec['site']}"] += len(rec["posts"])
                    fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
    for k, v in sorted(stats.items()):
        print(f"threads {k:35s} {v}")
    for k, v in sorted(nposts.items()):
        print(f"posts   {k:35s} {v}")
    print("total posts:", sum(nposts.values()))


if __name__ == "__main__":
    main()
