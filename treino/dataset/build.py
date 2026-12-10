"""Limpeza + cadeias de resposta -> data/train.jsonl e data/val.jsonl (formato chat).

- Mantém greentext, palavrões e filtros de palavra do site como estão.
- Troca identificadores pessoais diretos (CPF, CNPJ, telefone, e-mail, CEP, endereço com número) por marcadores.
- Troca URLs por [link]. Descarta posts vazios / só-citação, flood repetido e posts que trocam CSAM.
- Dedup: thread (mesmo site/board/número entre live e wayback, fica a versão com mais posts) e texto de post.
- Cada resposta vira um exemplo: OP -> ... -> post citado -> resposta (assistant).
  Os papéis alternam (user/assistant) e o post citado é sempre o último 'user'. Quando a conta não fecha,
  o post mais antigo da cadeia vai no mesmo turno do OP, separado por uma linha em branco
  (anaochat/prompts.py monta igual na hora de conversar).
  OPs também viram exemplos ("abre um fio") para o modelo aprender a criar threads.

Seleção (v2):
- Boards temáticas (tudo que não é /b/ ou clone de /b/): entram TODOS os posts.
- /b/ e clones (/55chan/, /magali/, /escoria/): seleção por relevância, sem teto por board, espalhada
  no tempo: a cota de cada dia (ou faixa de threads, se não houver data) é proporcional ao volume daquele dia.
  Dentro de cada dia: 80% os de maior pontuação (citado por outros, tamanho, engajamento da thread) e 20% aleatórios.
- Peso por ano no /b/: a cota de cada ano é proporcional ao movimento dos chans naquele ano (posts por ano,
  medido pelo avanço dos números de post de cada board). Ano com poucos exemplos entra inteiro.
  Posts sem data usam o ano em que o Wayback/Common Crawl guardou a página.
- Textões são mantidos (até ~7 mil caracteres na resposta).

uso: python -I -X utf8 dataset/build.py [--b-alvo 300000]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "raw" / "records" / "threads.jsonl"
OUT = ROOT / "data"

SITE_NAMES = {
    "1500chan": "1500chan", "8kun": "8kun", "endchan": "endchan", "55chan": "55chan",
    "27chan": "27chan", "brchan": "brchan", "vhschan": "vhschan", "favelachan": "favelachan",
    "salmaochan": "salmãochan", "magalichan": "magalichan", "ptchan": "ptchan", "reinchan": "reinchan",
    "110chan": "110chan", "28chan": "28chan", "bananalchan": "bananalchan",
}

# ---------------------------------------------------------------- PII mínimo
PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)"), "[cpf]"),  # vale também em greentext (">123.456.789-00")
    (re.compile(r"(?i)(cpf\s*[:=]?\s*)\d{11}(?!\d)"), r"\1[cpf]"),
    (re.compile(r"(?<![>\d])\d{2}\.?\d{3}\.?\d{3}/\d{4}-?\d{2}(?!\d)"), "[cnpj]"),
    (re.compile(r"(?<!>>)(?<!\w)(?:\+?55[\s-]?)?\(\d{2}\)\s?9?\d{4}[\s-]?\d{4}(?!\d)"), "[telefone]"),
    (re.compile(r"(?<!>>)(?<!\w)(?:\+?55[\s-]?)?\d{2}[\s-]9\d{4}[\s-]?\d{4}(?!\d)"), "[telefone]"),
    (re.compile(r"(?<!>>)(?<!\w)9\d{4}-\d{4}(?!\d)"), "[telefone]"),
    # fixo ou celular antigo de 8 dígitos: "+55 31 8529-7224", "32 9915-1626" (o "-" antes evita faixas de anos)
    (re.compile(r"(?<![\w-])\+?55[\s-]?\d{2}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"), "[telefone]"),
    (re.compile(r"(?<![\w-])\d{2}\s\d{4}-\d{4}(?!\d)"), "[telefone]"),
    (re.compile(r"(?i)(tel|telefone|cel|celular|whats(?:app)?|zap)\s*[:=]?\s*\+?[\d\s().-]{10,16}\d"), r"\1 [telefone]"),
    (re.compile(r"(?<!\d)\d{5}-\d{3}(?!\d)"), "[cep]"),
    (re.compile(r"(?i)\b(rua|r\.|avenida|av\.|travessa|alameda|estrada|rodovia|pra[çc]a)\s+[^\n,;]{2,60}?,?\s*(?:n[º°o.]?\s*)?\d{1,5}\b"), "[endereço]"),
]
# domínio solto ("site.com.br/x"): exige fim de palavra depois do sufixo, senão "ok.comprei" e "sim.meu" viram [link]
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b[\w-]+\.(?:onion|com|org|net|br|io|xyz|top|su|ru|cc)(?:\.[a-z]{2})?(?![\w.-]*\w)(?:/\S*)?")
QUOTE_LINE_RE = re.compile(r"(?m)^\s*(?:>>\d+\s*)+$")
QUOTE_INLINE_RE = re.compile(r">>\d+")

# CSAM: termos inequívocos ou termo de menor + termo de troca/link -> descarta o post
CSAM_HARD = re.compile(r"(?i)\b(pthc|hussyfan|cp\s*(?:link|pack|zip|br)|pack\s+de\s+cp|links?\s+de\s+cp|child\s*porn|pedo\s*(?:pack|link|zip))\b")
MINOR = re.compile(r"(?i)\b(cp|loli|lolis|novinha de \d{1,2}|menor(?:es|zinha)?|crian[çc]as?|\d{1,2}\s*anos|pedo\w*)\b")
TRADE = re.compile(r"(?i)\b(link|mega|telegram|t\.me|drive|zip|rar|pack|torrent|onion|manda|passa|compartilh\w+|vend\w+|baix\w+)\b|\[link\]")

BOILERPLATE = [
    re.compile(r"(?i)coment[aá]rio muito longo\.?.*?(texto completo|ver o resto)\.?"),
    re.compile(r"(?i)comment too long\. click here to view the full text\."),
    re.compile(r"(?i)\(user was (banned|warned) for this post\)"),
]


def scrub(text: str) -> str:
    for rx in BOILERPLATE:
        text = rx.sub("", text)
    text = URL_RE.sub("[link]", text)
    for rx, rep in PII:
        text = rx.sub(rep, text)
    return text


def is_csam_trade(text: str) -> bool:
    if CSAM_HARD.search(text):
        return True
    return bool(MINOR.search(text) and TRADE.search(text) and re.search(r"(?i)\b(cp|pedo\w*|loli\w*)\b", text))


def strip_quotes(text: str) -> str:
    text = QUOTE_LINE_RE.sub("", text)
    text = QUOTE_INLINE_RE.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return sem_repeticao(text.strip())


def sem_repeticao(text: str) -> str:
    """Mesmo parágrafo colado 3+ vezes seguidas (flood dentro do post) fica uma vez só."""
    ps = text.split("\n\n")
    out, i = [], 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1].strip() == ps[i].strip():
            j += 1
        out += [ps[i]] if j - i >= 2 else ps[i:j + 1]
        i = j + 1
    return "\n\n".join(out)


CIRILICO = re.compile(r"[Ѐ-ӿ]")
PT_RE = re.compile(r"(?i)\b(não|nao|que|uma|com|pra|para|você|voce|isso|mas|esse|essa|tem|são|muito|meu|ele|por|como|mais|foi|está|eu|um|é|de|do|da|em|os|as|no|na|se|já|só)\b")
EN_RE = re.compile(r"(?i)\b(the|and|you|is|are|this|that|with|for|not|have|what|was|they|your|it's|just|like)\b")


def idioma(text: str) -> str:
    """'ru' (maioria em cirílico), 'en' (inglês domina) ou '' (português ou curto demais para dizer)."""
    if len(CIRILICO.findall(text)) > 0.3 * len(text):
        return "ru"
    e = len(EN_RE.findall(text))
    return "en" if e >= 2 and e > len(PT_RE.findall(text)) else ""


def boards_estrangeiras(threads) -> set[tuple]:
    """(site, board) em que mais de 40% dos posts estão em russo ou inglês.

    O brchan antigo hospedava boards de usuários, várias em russo (/rus/, /mlp/, /polru/...).
    """
    n, fora = Counter(), Counter()
    for t in threads:
        k = (t["site"], t["board"])
        for p in t["posts"]:
            txt = p["text"] or ""
            if len(txt) >= 20:
                n[k] += 1
                fora[k] += bool(idioma(txt))
    return {k for k in n if n[k] >= 30 and fora[k] > 0.4 * n[k]}


B_LIKE = {"b", "55chan", "magali", "escoria"}  # /b/ e clones de /b/; o resto é board temática
CTX_CHARS, RESP_CHARS = 2000, 7000


def clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def est_tokens(s: str) -> int:
    return len(s) // 3 + 1


def load_threads():
    best: dict[tuple, dict] = {}
    with open(REC, encoding="utf-8") as f:
        for line in f:
            t = json.loads(line)
            site = t["site"]
            key = (site, t["board"], t["thread"])
            if key not in best or len(t["posts"]) > len(best[key]["posts"]):
                best[key] = t
    # dedup entre sites (ex.: 55chan espelhado em vários lugares): hash do texto do OP + 3 primeiras respostas
    by_sig: dict[str, dict] = {}
    for t in best.values():
        texts = [p["text"].strip() for p in t["posts"][:4] if p["text"].strip()]
        if not texts:
            continue
        sig = hashlib.sha1("\x00".join(texts).encode()).hexdigest()
        if sig not in by_sig or len(t["posts"]) > len(by_sig[sig]["posts"]):
            by_sig[sig] = t
    return list(by_sig.values())


def system_prompt(t) -> str:
    site = SITE_NAMES.get(t["site"], t["site"])
    return f"Você é um anon de chan brasileiro. Site: {site}. Board: /{t['board']}/."


def bucket(t, p) -> str:
    """Dia do post (ou faixa de números de thread, se o post não tem data)."""
    ts = p.get("time")
    try:
        if ts:
            d = datetime.datetime.fromtimestamp(int(ts), datetime.UTC)
            if 2005 <= d.year <= 2030:
                return f"{t['site']}/{t['board']}/{d:%Y-%m-%d}"
    except (ValueError, OverflowError, OSError):
        pass
    return f"{t['site']}/{t['board']}/t{int(t['thread']) // 500}"


def ano_de(t, p):
    """Ano do post (data do próprio post; se não tiver, o ano em que o arquivo guardou a página)."""
    ts = p.get("time")
    try:
        if ts:
            ano = datetime.datetime.fromtimestamp(int(ts), datetime.UTC).year
            if 2005 <= ano <= 2030:
                return ano
    except (ValueError, OverflowError, OSError):
        pass
    return t.get("ano_captura")


def movimento_por_ano(maxno: dict, minno: dict) -> dict[int, int]:
    """Quantos posts os chans receberam em cada ano, medido pelo avanço do número dos posts de cada board.

    Num imageboard o número do post é sequencial por board: se o /b/ terminou 2016 no post 14 milhões e 2015
    no 10 milhões, 2016 teve ~4 milhões de posts. É o melhor indicador de "movimento" (acessos) por ano que os
    próprios dados permitem medir. Saltos implausíveis (troca de software com numeração nova) são descartados.
    """
    por_board = defaultdict(list)
    for (site, board, ano), n in maxno.items():
        por_board[(site, board)].append(ano)
    mov = Counter()
    for (site, board), anos in por_board.items():
        anos.sort()
        anterior = None
        for ano in anos:
            k = (site, board, ano)
            if anterior is not None and maxno[k] > anterior:
                delta = maxno[k] - anterior
            else:  # primeiro ano visto (ou numeração reiniciada): só o que se vê dentro do ano
                delta = maxno[k] - minno[k]
            if 0 < delta < 50_000_000:
                mov[ano] += delta
            anterior = maxno[k]
    return dict(mov)


def score(body: str, quoted_by: int, thread_size: int) -> float:
    # citado por outros = "pegou"; textão vale mais que "kek"; thread movimentada vale um pouco mais
    return 2.0 * math.log1p(quoted_by) + math.log1p(len(body) / 40) + 0.5 * math.log1p(thread_size)


def build(b_alvo: int, seed: int = 0):
    threads = load_threads()
    text_count: Counter = Counter()
    stats = Counter()
    samples_by_thread: dict[str, list] = defaultdict(list)
    meta: dict[int, tuple] = {}  # id(msgs) -> (b_like, bucket, score, ano)

    maxno: dict[tuple, int] = {}  # (site, board, ano) -> maior número de post visto naquele ano
    minno: dict[tuple, int] = {}
    for t in threads:
        for p in t["posts"]:
            ano, no = ano_de(t, p), p.get("no")
            if ano and isinstance(no, int) and no > 0:
                k = (t["site"], t["board"], ano)
                maxno[k] = max(maxno.get(k, 0), no)
                minno[k] = min(minno.get(k, no), no)
    atividade = movimento_por_ano(maxno, minno)

    estrangeiras = boards_estrangeiras(threads)
    for t in threads:
        if (t["site"], t["board"]) in estrangeiras:
            stats["drop_board_estrangeira"] += len(t["posts"])
            continue
        tid = f"{t['site']}/{t['board']}/{t['thread']}"
        posts = {}
        order = []
        for p in sorted(t["posts"], key=lambda p: p["no"]):
            raw = p["text"] or ""
            stats["posts_total"] += 1
            if is_csam_trade(raw):
                stats["drop_csam"] += 1
                continue
            if idioma(raw) == "ru":  # post em russo solto numa board em português
                stats["drop_russo"] += 1
                continue
            body = strip_quotes(scrub(raw))
            if len(body) < 2:
                stats["drop_empty"] += 1
                continue
            norm = re.sub(r"\W+", "", body.lower())[:300]
            text_count[norm] += 1
            if text_count[norm] > 3 and len(norm) > 0:
                stats["drop_flood"] += 1
                continue
            p = dict(p, body=body)
            posts[p["no"]] = p
            order.append(p["no"])
        if not order:
            continue
        op_no = t["thread"] if t["thread"] in posts else order[0]
        op = posts[op_no]
        sysm = system_prompt(t)
        op_turn = clip((f"[{op['subject']}]\n" if op.get("subject") else "") + op["body"], CTX_CHARS)
        b_like = t["board"] in B_LIKE
        citado = Counter(q for p in posts.values() for q in set(p["reply_to"]) if q in posts)
        size = len(order)

        def guarda(msgs, p):
            samples_by_thread[tid].append(msgs)
            meta[id(msgs)] = (b_like, bucket(t, p), score(p["body"], citado[p["no"]], size), ano_de(t, p),
                              f"{t['site']}/{t['board']}")

        # exemplo de abertura de fio
        if len(op["body"]) >= 20:
            guarda([
                {"role": "system", "content": sysm},
                {"role": "user", "content": "Abre um fio novo."},
                {"role": "assistant", "content": clip((f"[{op['subject']}]\n" if op.get("subject") else "") + op["body"], RESP_CHARS)},
            ], op)
        for no in order:
            if no == op_no:
                continue
            p = posts[no]
            # sobe pela cadeia de citações (primeira citação válida da mesma thread)
            chain = [p]
            cur = p
            seen = {no}
            while len(chain) < 6:
                parent = next((q for q in cur["reply_to"] if q in posts and q not in seen and q < cur["no"]), None)
                if parent is None or parent == op_no:
                    break
                seen.add(parent)
                cur = posts[parent]
                chain.append(cur)
            chain.reverse()  # ancestral mais antigo primeiro, resposta por último
            ctx = chain[:-1]
            # turnos alternados terminando no assistant, com o OP sempre como primeiro user:
            # user(OP), assistant, user, ..., user(post citado), assistant(resp) -> ctx precisa ter tamanho par.
            # Se for ímpar, o ancestral mais antigo entra no turno do OP (antes ele era descartado, e quando
            # era o único, a resposta ficava sem o post que ela respondia).
            primeiro = op_turn
            if len(ctx) % 2 == 1:
                primeiro = op_turn + "\n\n" + clip(ctx[0]["body"], CTX_CHARS)
                ctx = ctx[1:]
            msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": primeiro}]
            role = "assistant"
            for c in ctx:
                msgs.append({"role": role, "content": clip(c["body"], CTX_CHARS)})
                role = "user" if role == "assistant" else "assistant"
            msgs.append({"role": "assistant", "content": clip(p["body"], RESP_CHARS)})
            guarda(msgs, p)

    # split por thread
    tids = sorted(samples_by_thread)
    rnd = random.Random(seed)
    rnd.shuffle(tids)
    n_val = max(1, len(tids) // 20)
    val_ids = set(tids[:n_val])

    def tok(msgs):
        return sum(est_tokens(m["content"]) for m in msgs)

    train, val = [], []
    for tid in tids:
        (val if tid in val_ids else train).extend(samples_by_thread[tid])
    stats["train_samples_before_selection"] = len(train)
    stats["train_tokens_before_selection"] = sum(tok(m) for m in train)
    tema = [m for m in train if not meta[id(m)][0]]
    blike = [m for m in train if meta[id(m)][0]]
    stats["tema_samples"], stats["b_samples_total"] = len(tema), len(blike)
    cotas_ano = {}
    if b_alvo and len(blike) > b_alvo:
        # 1) cota de cada ano proporcional ao movimento (posts/ano) dos chans naquele ano;
        #    ano com menos exemplos que a cota entra inteiro e a sobra vai para os outros anos
        por_ano = defaultdict(list)
        for m in blike:
            por_ano[meta[id(m)][3]].append(m)
        sem_ano = por_ano.pop(None, [])
        alvo = b_alvo * (1 - len(sem_ano) / len(blike))  # sem data nem captura: mantém a proporção natural
        cotas_ano = {None: round(b_alvo * len(sem_ano) / len(blike))} if sem_ano else {}
        abertos = {a for a in por_ano if atividade.get(a, 0) > 0}
        for a in set(por_ano) - abertos:  # ano sem medida de movimento: proporção natural
            cotas_ano[a] = round(b_alvo * len(por_ano[a]) / len(blike))
            alvo -= cotas_ano[a]
        while abertos:
            soma = sum(atividade[a] for a in abertos)
            cheios = {a for a in abertos if len(por_ano[a]) <= alvo * atividade[a] / soma}
            if not cheios:
                for a in abertos:
                    cotas_ano[a] = round(alvo * atividade[a] / soma)
                break
            for a in cheios:
                cotas_ano[a] = len(por_ano[a])
                alvo -= len(por_ano[a])
            abertos -= cheios
        if sem_ano:
            por_ano[None] = sem_ano
        # 2) dentro de cada ano: cota de cada dia proporcional ao volume do dia, 80% mais relevantes + 20% sorteio
        escolhidos = []
        for ano, lista in por_ano.items():
            frac = min(1.0, cotas_ano.get(ano, 0) / len(lista))
            by_day = defaultdict(list)
            for m in lista:
                by_day[meta[id(m)][1]].append(m)
            for dia, lst in by_day.items():
                cota = min(len(lst), max(1 if frac > 0 else 0, round(frac * len(lst))))
                lst.sort(key=lambda m: meta[id(m)][2], reverse=True)
                n_top = math.ceil(cota * 0.8)
                resto = lst[n_top:]
                escolhidos += lst[:n_top] + rnd.sample(resto, min(len(resto), cota - n_top))
        blike = escolhidos
    stats["b_samples_selected"] = len(blike)
    train = tema + blike
    rnd.shuffle(train)
    rnd.shuffle(val)
    OUT.mkdir(exist_ok=True)
    for name, data in (("train", train), ("val", val)):
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for m in data:
                f.write(json.dumps({"messages": m}, ensure_ascii=False) + "\n")
    stats["threads"] = len(tids)
    stats["train_samples"] = len(train)
    stats["val_samples"] = len(val)
    stats["train_tokens"] = sum(tok(m) for m in train)
    src = Counter(m[0]["content"].split("Site: ")[1].split(".")[0] for m in train)
    anos = Counter(str(meta[id(m)][3] or "sem data") for m in train)
    boards = Counter(meta[id(m)][4] for m in train)
    textoes = sum(1 for m in train if len(m[-1]["content"]) > 1500)
    stats["textoes_na_resposta"] = textoes
    report = {"stats": dict(stats), "movimento_por_ano (posts estimados)": dict(sorted(atividade.items())),
              "cota_b_por_ano": {str(k): v for k, v in sorted(cotas_ano.items(), key=lambda x: str(x[0]))},
              "train_by_site": dict(src), "train_by_year": dict(sorted(anos.items())),
              "top_boards": dict(boards.most_common(40))}
    with open(OUT / "amostras_revisao.txt", "w", encoding="utf-8") as f:  # 30 exemplos sorteados para revisão humana
        for i, m in enumerate(random.Random(seed + 1).sample(train, min(30, len(train))), 1):
            f.write(f"===== {i} | {meta[id(m)][4]} | {meta[id(m)][3] or 'sem data'}\n")
            for msg in m[1:]:
                f.write(f"--- {msg['role']}\n{msg['content']}\n")
            f.write("\n")
    report["boards_estrangeiras_fora"] = sorted(f"{a}/{b}" for a, b in estrangeiras)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--b-alvo", type=int, default=300_000, help="exemplos do /b/ (e clones) a selecionar; 0 = todos")
    ap.add_argument("--max-tokens", type=int, default=None, help="(obsoleto, ignorado)")
    a = ap.parse_args()
    build(a.b_alvo)
