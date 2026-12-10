"""Servidor HTTP local: entrega a interface (web/) e a API que ela usa."""
from __future__ import annotations

import json
import mimetypes
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import __version__, core, downloader, engine, noticias, prompts

WEB = core.RES / "web"
_hw: dict | None = None
_hw_lock = threading.Lock()


def hardware(refresh=False) -> dict:
    global _hw
    with _hw_lock:
        if _hw is None or refresh:
            _hw = core.hardware()
            _hw["veredito"] = core.verdict(_hw)
        return _hw


def state() -> dict:
    models = core.catalog()
    hw = hardware()
    if not core.load_settings().get("setup_feito"):
        core.save_settings({**core.auto_setup(hw), "setup_feito": True})
    return {
        "versao": __version__,
        "config": core.load_settings(),
        "hardware": hw,
        "recomendado": core.recommend(hw, models),
        "modelos": models,
        "downloads": {k: downloader.public(v) for k, v in downloader.jobs.items()},
        "motor": engine.state,
        "personas": {k: v[0] for k, v in prompts.PERSONAS.items()},
        "personas_destaque": list(prompts.DESTAQUE),
        "pasta_dados": str(core.DATA),
        "espaco_livre_gb": round(shutil.disk_usage(core.DATA).free / 2**30, 1),
    }


_LOCAIS = {"127.0.0.1", "localhost", "::1"}


def _num(v, padrao, lo, hi, tipo=float):
    try:
        return max(lo, min(hi, tipo(v)))
    except (TypeError, ValueError):
        return padrao



# Força do LoRA por situação, medida nos testes de qualidade (diario/qualidade.py): com força total o modelo
# fala como o chan mas ignora a personalidade pedida e, no chat 1 a 1, responde sem ligar para a pergunta.
# Cada modelo pode trocar esses valores no catalog.json (campo "lora").
_FORCA = {"fio": 1.0, "persona": 0.55, "chat": 0.5}
# versão "personas" (fase 2 do treino): o LoRA já aprendeu a obedecer a personalidade, não precisa enfraquecer
_FORCA_PERSONAS = {"fio": 1.0, "persona": 1.0, "chat": 0.6}


def _forca_lora(b: dict, persona: str) -> float:
    if persona == "normal":
        return 0.0
    com_personas = engine.state.get("versao_lora") == "personas"
    m = core.get_model(engine.state.get("modelo") or "") or {}
    f = {**(_FORCA_PERSONAS if com_personas else _FORCA), **(m.get("lora_personas" if com_personas else "lora") or {})}
    if b.get("modo") == "chat":
        return float(f["persona"] if persona in prompts.PERSONAS else f["chat"])
    return float(f["persona"] if b.get("personalidade") in prompts.PERSONAS else f["fio"])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _de_casa(self, escrita: bool) -> bool:
        """Só atende a própria interface. Barra página de outro site tentando falar com o servidor local
        (DNS rebinding pelo cabeçalho Host; POST vindo de outra origem pelo cabeçalho Origin)."""
        host = (self.headers.get("Host") or "").strip()
        nome = host.rsplit(":", 1)[0] if not host.endswith("]") else host
        if nome.strip("[]").lower() not in _LOCAIS:
            return False
        origem = self.headers.get("Origin")
        if escrita and origem:
            o = urlparse(origem)
            if (o.hostname or "").lower() not in _LOCAIS or o.port != self.server.server_address[1]:
                return False
        return True

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads((self.rfile.read(n) or b"{}").decode("utf-8", "replace"))
        except Exception:
            return {}

    def do_GET(self):
        if not self._de_casa(False):
            return self._json({"erro": "só atendo o próprio anãochat"}, 403)
        path = self.path.split("?")[0]
        if path == "/api/state":
            return self._json(state())
        if path == "/api/hardware":
            return self._json(hardware(refresh=True))
        if path.startswith("/api/dados/"):
            return self._json({"valor": core.ui_get(path.rsplit("/", 1)[1])})
        if path == "/api/fontes":
            f = noticias.fontes()
            return self._json({g: [x["nome"] for x in f[g]] for g in f})
        if path.startswith("/api/noticias/"):
            if not core.load_settings().get("internet"):
                return self._json({"itens": [], "desligado": True})
            cfg = core.load_settings()
            return self._json({"itens": noticias.pegar(unquote(path.rsplit("/", 1)[1])[:20], extras=cfg.get("feeds_extra"), mundo=bool(cfg.get("feeds_mundo", True)))})
        f = (WEB / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
        if not f.is_relative_to(WEB.resolve()) or not f.is_file():
            return self._json({"erro": "404, anon. Isso aqui não existe."}, 404)
        data = f.read_bytes()
        self.send_response(200)
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path, b = self.path.split("?")[0], self._body()
        if not self._de_casa(True):
            return self._json({"erro": "só atendo o próprio anãochat"}, 403)
        if not isinstance(b, dict):
            b = {}
        if path == "/api/config":
            if "feeds_extra" in b:
                b["feeds_extra"] = noticias.valida_feeds(b["feeds_extra"])
            if "feeds_extra" in b or "feeds_mundo" in b:
                noticias.limpa_cache()
            return self._json(core.save_settings(b))
        if path == "/api/testar-feed":
            if not core.load_settings().get("internet"):
                return self._json({"ok": False, "erro": "a internet do anão está desligada"})
            return self._json(noticias.testa_feed(str(b.get("url", ""))[:300]))
        if path.startswith("/api/dados/"):
            return self._json({"ok": core.ui_set(path.rsplit("/", 1)[1], b.get("valor"))})
        if path == "/api/auto":  # refaz o setup automático pelo hardware
            return self._json(core.save_settings(core.auto_setup(hardware())))
        if path == "/api/baixar":
            m = core.get_model(b.get("id", ""))
            if not m:
                return self._json({"erro": "modelo desconhecido"}, 400)
            cfg = core.load_settings()
            olhos = bool(b.get("olhos", cfg.get("midia")))
            return self._json(downloader.public(downloader.start_model(m, olhos, bool(b.get("so_olhos")))))
        if path == "/api/cancelar":
            downloader.cancel(b.get("id", ""))
            downloader.cancel(b.get("id", "") + ":olhos")
            return self._json({"ok": True})
        if path == "/api/apagar":
            m = core.get_model(b.get("id", ""))
            if m:
                if engine.state["modelo"] == m["id"]:
                    engine.stop()
                    engine.state["modelo"] = None
                downloader.cancel(m["id"])
                downloader.cancel(m["id"] + ":olhos")
                arquivos = [core.model_path(m)] + ([core.mmproj_path(m)] if m.get("mmproj") else [])
                for arq in arquivos:
                    arq.unlink(missing_ok=True)
                    arq.with_suffix(arq.suffix + ".part").unlink(missing_ok=True)
            return self._json({"ok": True})
        if path == "/api/carregar":
            return self._json(engine.load(b.get("id", "")))
        if path == "/api/parar":
            engine.stop()
            return self._json(engine.state)
        if path == "/api/abrir":  # link de um post: abre no navegador do sistema, só http(s)
            url = str(b.get("url", ""))[:800]
            u = urlparse(url)
            if u.scheme not in ("http", "https") or not u.netloc or any(c in url for c in "\r\n\t \"'<>"):
                return self._json({"ok": False, "erro": "endereço inválido"}, 400)
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
            return self._json({"ok": True})
        if path == "/api/postar":
            return self._chat(b)
        if path == "/api/sair":
            self._json({"ok": True})
            engine.stop()
            threading.Timer(0.3, lambda: __import__("os")._exit(0)).start()
            return None
        return self._json({"erro": "rota inexistente"}, 404)

    def _chat(self, b: dict):
        cfg = core.load_settings()
        site, board = b.get("site") or cfg["site"], b.get("board") or cfg["board"]
        trained = engine.state.get("treinado", False)
        caps = engine.state.get("midia") or []
        persona = b.get("persona", "anao")
        if b.get("modo") == "chat":
            man = [n["titulo"] for n in noticias.pegar("", esperar=False, extras=cfg.get("feeds_extra"), mundo=bool(cfg.get("feeds_mundo", True)))[:6]] if cfg.get("internet") else []
            msgs = prompts.build_chat(b.get("historico") or [], persona, site, board, trained, b.get("memoria"), caps, man)
        else:
            msgs = prompts.build(site, board, b.get("cadeia") or [], trained, b.get("personalidade"), b.get("memoria"), caps)
            persona = "anao"
        body = {
            "messages": msgs, "stream": True,
            "temperature": _num(b.get("temperatura", cfg["temperatura"]), 0.9, 0.0, 2.0),
            "top_p": 0.95, "min_p": 0.05, "repeat_penalty": 1.1,
            "max_tokens": _num(b.get("max_tokens", cfg["max_tokens"]), 350, 16, 4096, int),
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if trained:  # LoRA de chan ligado só para o anão; o assistente normal usa o modelo puro
            body["lora"] = [{"id": 0, "scale": _forca_lora(b, persona)}]
        if persona != "normal":
            # DRY: pune repetir trechos do contexto (sem isso o anon copia o post que está respondendo)
            body.update(dry_multiplier=0.9, dry_base=1.75, dry_allowed_length=3, dry_penalty_last_n=4096,
                        presence_penalty=0.3)
            if b.get("modo") == "chat":  # conversa 1 a 1: menos sorteio, senão o anão responde outra coisa
                body["temperature"] = min(body["temperature"], 0.8)
        if persona == "normal":
            body.update(temperature=min(body["temperature"], 0.7), repeat_penalty=1.05,
                        max_tokens=max(body["max_tokens"], 1200))
        _cabe_no_contexto(msgs, int(cfg.get("contexto") or 4096), body["max_tokens"])
        try:
            up = engine.chat_stream(body)
        except Exception as e:
            return self._json({"erro": str(e)}, 503)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            with up:
                for line in up:
                    self.wfile.write(line)
                    self.wfile.flush()
        except OSError:
            pass  # usuário clicou em parar (ou o motor caiu no meio da resposta)


def _cabe_no_contexto(msgs: list, contexto: int, max_tokens: int) -> None:
    """Corta as mensagens mais antigas até a conversa caber na janela do modelo (conta ~3 caracteres por token).
    Sem isso, uma conversa longa passa do contexto e o motor recusa todas as mensagens seguintes."""
    def tam(m):
        c = m.get("content")
        return len(c) if isinstance(c, str) else sum(len(p.get("text", "")) + (1500 if p.get("type") != "text" else 0) for p in c or [])
    verba = max(1500, (contexto - min(max_tokens, contexto // 2) - 150) * 3)
    while len(msgs) > 2 and sum(tam(m) for m in msgs) > verba:
        del msgs[1]
        while len(msgs) > 2 and msgs[1].get("role") != "user":  # o template exige começar pelo usuário
            del msgs[1]


def serve(port: int = 0) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=hardware, daemon=True).start()  # detecta hardware em paralelo
    return srv
