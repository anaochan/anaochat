"""Tokeniza data/train.jsonl e data/val.jsonl UMA vez e grava data/tok/<split>.npz.

Os quatro tamanhos do Qwen3.5 usam a mesma tokenização, então o resultado serve para todos e o
treino não gasta tempo de GPU alugada tokenizando. Formato do .npz: ids (int32, tudo concatenado),
mask (bits: 1 = token de fala do assistant, entra no loss) e fim (int64, onde cada exemplo termina).

uso: python -X utf8 train/tokenizar.py [--seq 3072] [--proc 16]
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
DATA = ROOT / "data"
TOK = DATA / "tok"

_tok = None
_seq = 3072


def _init(base, seq):
    global _tok, _seq
    from transformers import AutoTokenizer
    _tok = AutoTokenizer.from_pretrained(base)
    _seq = seq


def _lote(linhas):
    from train_lora import encode
    ids, mask, fim, n = [], [], [], 0
    for l in linhas:
        r = encode(_tok, json.loads(l)["messages"], _seq)
        if r is None:
            continue
        ids.append(r["input_ids"])
        mask.append(r["labels"] != -100)
        n += len(r["input_ids"])
        fim.append(n)
    if not ids:
        return np.zeros(0, np.int32), np.zeros(0, bool), np.zeros(0, np.int64)
    return np.concatenate(ids), np.concatenate(mask), np.asarray(fim, np.int64)


def _pedacos(path, n=2000):
    buf = []
    with open(path, encoding="utf-8") as f:
        for l in f:
            buf.append(l)
            if len(buf) == n:
                yield buf
                buf = []
    if buf:
        yield buf


def carrega(split):
    """-> (ids, mask, ini, fim) do split já tokenizado; None se não existir."""
    p = TOK / f"{split}.npz"
    if not p.exists():
        return None
    z = np.load(p)
    fim = z["fim"]
    ini = np.concatenate([[0], fim[:-1]])
    mask = np.unpackbits(z["mask"], count=int(fim[-1])).astype(bool)
    return z["ids"], mask, ini, fim


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seq", type=int, default=3072)
    ap.add_argument("--proc", type=int, default=max(1, mp.cpu_count() - 4))
    ap.add_argument("--base", default=str(ROOT / "models" / "base"))
    ap.add_argument("--dados", default=str(DATA), help="pasta com train.jsonl e val.jsonl (saída em <pasta>/tok)")
    a = ap.parse_args()
    DATA = Path(a.dados)
    TOK = DATA / "tok"
    TOK.mkdir(parents=True, exist_ok=True)
    with mp.Pool(a.proc, initializer=_init, initargs=(a.base, a.seq)) as pool:
        for split in ("val", "train"):
            t0 = time.time()
            ids, mask, fim, base = [], [], [], 0
            for i, m, f in pool.imap(_lote, _pedacos(DATA / f"{split}.jsonl")):  # imap mantém a ordem do arquivo
                ids.append(i)
                mask.append(m)
                fim.append(f + base)
                base += len(i)
            ids, mask, fim = np.concatenate(ids), np.concatenate(mask), np.concatenate(fim)
            np.savez(TOK / f"{split}.npz", ids=ids, mask=np.packbits(mask), fim=fim, seq=np.asarray(a.seq))
            tam = np.diff(np.concatenate([[0], fim]))
            print(f"{split}: {len(fim)} exemplos, {len(ids) / 1e6:.1f} M tokens ({mask.sum() / 1e6:.1f} M no loss), "
                  f"média {tam.mean():.0f}, mediana {np.median(tam):.0f}, p99 {np.percentile(tam, 99):.0f}, "
                  f"no teto {int((tam >= a.seq).sum())}; {time.time() - t0:.0f}s", flush=True)
