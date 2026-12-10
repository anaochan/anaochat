"""Parsers: JSON vivo (vichan, LynxChan) e HTML arquivado (vichan/tinyboard, kusaba/wakaba, jschan, LynxChan).

Cada parser devolve a lista de posts de uma thread:
  {"no": int, "time": int|None, "subject": str, "text": str, "reply_to": [int], "op": bool}
"""
from __future__ import annotations

import json
import re
from datetime import datetime

from bs4 import BeautifulSoup

from common import html_to_text, quotes_in

NUM_RE = re.compile(r"(\d+)")


def _iso_to_ts(s):
    if not s:
        return None
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def _post(no, time_, subject, text, op):
    text = text or ""
    return {
        "no": int(no),
        "time": time_,
        "subject": (subject or "").strip(),
        "text": text,
        "reply_to": [q for q in quotes_in(text) if q != int(no)],
        "op": op,
    }


# ---------------------------------------------------------------- JSON vivo

def parse_vichan_json(raw: str):
    d = json.loads(raw)
    out = []
    for p in d.get("posts", []):
        text = html_to_text(p.get("com") or "")
        out.append(_post(p["no"], p.get("time"), html_to_text(p.get("sub") or ""), text, p.get("resto", 0) == 0))
    return out


def parse_lynxchan_json(raw: str):
    d = json.loads(raw)
    out = [_post(d["threadId"], _iso_to_ts(d.get("creation")), d.get("subject"), (d.get("message") or "").strip(), True)]
    for p in d.get("posts") or []:
        out.append(_post(p["postId"], _iso_to_ts(p.get("creation")), p.get("subject"), (p.get("message") or "").strip(), False))
    return out


# ---------------------------------------------------------------- HTML arquivado

def _clean_soup(soup):
    # remove a barra do Wayback se vier, e qualquer mídia
    for sel in ["#wm-ipp-base", "#wm-ipp", "#donato", "script", "style", "noscript", "img", "video", "audio", "iframe"]:
        for t in soup.select(sel):
            t.decompose()


def _vichan_html(soup):
    """vichan / tinyboard / infinity / OpenIB / bazukachan."""
    posts = soup.select("div.post")
    if not posts:
        return None
    out = []
    for p in posts:
        pid = p.get("id", "")
        m = NUM_RE.search(pid)
        if not m:
            a = p.select_one("a.post_no:not([id])") or p.select_one("a.post_no")
            m = NUM_RE.search(a.get_text()) if a else None
        if not m:
            continue
        body = p.select_one("div.body")
        if body is None:
            continue
        t = p.select_one("time[datetime]")
        sub = p.select_one("span.subject")
        out.append(_post(m.group(1), _iso_to_ts(t["datetime"]) if t else None,
                         sub.get_text() if sub else "", html_to_text(body), "op" in (p.get("class") or [])))
    return out or None


def _lynx_html(soup):
    cells = soup.select("div.opCell, div.postCell")
    if not cells:
        return None
    out = []
    for c in cells:
        cid = c.get("id") or ""
        m = NUM_RE.search(cid)
        msg = c.select_one(".divMessage")
        if not m or msg is None:
            continue
        sub = c.select_one(".labelSubject")
        out.append(_post(m.group(1), None, sub.get_text() if sub else "", html_to_text(msg), "opCell" in (c.get("class") or [])))
    return out or None


def _jschan_html(soup):
    posts = soup.select("div.post-container[data-post-id]")
    if not posts:
        return None
    out = []
    for p in posts:
        msg = p.select_one(".post-message")
        if msg is None:
            continue
        t = p.select_one("time[datetime]")
        sub = p.select_one(".post-subject")
        out.append(_post(p["data-post-id"], _iso_to_ts(t["datetime"]) if t else None,
                         sub.get_text() if sub else "", html_to_text(msg), "op" in (p.get("class") or [])))
    return out or None


def _neoboard_html(soup):
    """neoboard (favelachan): <article class="post" data-thread data-post>, blockquote.post-message."""
    arts = soup.select("article.post[data-post]")
    if not arts:
        return None
    out = []
    for a in arts:
        msg = a.select_one(".post-message")
        if msg is None:
            continue
        t = a.select_one("time[unixtime]")
        ts = int(t["unixtime"]) if t and t["unixtime"].isdigit() else None
        sub = a.select_one(".post-subject")
        out.append(_post(a["data-post"], ts, sub.get_text() if sub else "", html_to_text(msg),
                         a.get("data-post") == a.get("data-thread")))
    return out or None


def _kusaba_html(soup):
    """kusaba / kusabax / wakaba / futaba (55chan antigo).

    OP: conteúdo direto do <form id="delform"> até o primeiro <table>; respostas em <td class="reply" id="reply123">.
    """
    form = soup.select_one("form#delform") or soup.select_one("form[name=delform]") or soup
    out = []
    # OP
    op_bq = None
    op_no = None
    for el in form.find_all(["blockquote", "a", "span", "table"], recursive=True):
        if el.name == "table":
            break
        if op_no is None and el.name == "a" and el.get("name") and el["name"].isdigit():
            op_no = el["name"]
        if op_no is None and el.name == "span" and "reflink" in (el.get("class") or []):
            m = NUM_RE.findall(el.get_text())
            if m:
                op_no = m[-1]
        if el.name == "blockquote" and op_bq is None:
            op_bq = el
            break
    if op_bq is not None and op_no:
        st = form.select_one("span.filetitle")
        out.append(_post(op_no, None, st.get_text() if st else "", html_to_text(op_bq), True))
    for td in form.select("td.reply, td.replyhl"):
        m = NUM_RE.search(td.get("id") or "")
        if not m:
            ref = td.select_one("span.reflink")
            m = NUM_RE.search(ref.get_text().split(".")[-1]) if ref else None
        bq = td.find("blockquote")
        if not m or bq is None:
            continue
        st = td.select_one("span.filetitle, span.replytitle")
        out.append(_post(m.group(1), None, st.get_text() if st else "", html_to_text(bq), False))
    return out or None


def parse_archived_html(raw: bytes):
    soup = BeautifulSoup(raw, "lxml")
    _clean_soup(soup)
    for fn in (_vichan_html, _jschan_html, _lynx_html, _neoboard_html, _kusaba_html):
        res = fn(soup)
        if res:
            return res, fn.__name__.strip("_").replace("_html", "")
    return None, None
