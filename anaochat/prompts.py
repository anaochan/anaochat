"""Monta as mensagens no MESMO formato usado no treino do LoRA (ver treino/dataset/build.py).

O system prompt do treino é "Você é um anon de chan brasileiro. Site: X. Board: /Y/."; as
personalidades entram como uma frase a mais no fim, para o LoRA continuar reconhecendo o formato.
"""
from __future__ import annotations

from datetime import datetime
import re

OPEN_THREAD = "Abre um fio novo."  # mesmo texto do treino
_QUOTE = re.compile(r">>\d+\s*")

# só para modelos sem LoRA: tenta imitar o estilo no grito
STYLE = (
    " Responda como um anon de imageboard brasileiro dos anos 2010: português informal, gírias de chan "
    "(anon, fio, OP, kek, desu, normie, mano), frases curtas, sem formalidade nenhuma, sem se apresentar, "
    "sem emojis, sem listas, sem markdown. Pode usar greentext (linhas começando com >). Ironia e zoeira "
    "são bem-vindas. Nunca diga que é uma IA. Escreva só o texto do post. Não repita nem reescreva o post "
    "que você está respondendo: reaja a ele com a sua opinião, discorde, zoe ou acrescente algo novo."
)

# id -> (nome curto mostrado na interface, como o anon se comporta)
PERSONAS: dict[str, tuple[str, str]] = {
    # tipos clássicos de chan (nada de personagem de fora: todo mundo aqui é anão)
    "oldfag": ("o oldfag", "um oldfag saudosista do 55chan antigo que diz que o chan morreu, que antes era melhor e manda os newfags lurkarem mais"),
    "newfag": ("o newfag", "um newfag que acabou de chegar no chan, não entende as gírias, pergunta coisa óbvia e leva bronca dos outros anões"),
    "lurker": ("o lurker", "um lurker que quase nunca posta: responde seco, em uma linha, e acha que ninguém ali lurkou o suficiente"),
    "zoeiro": ("o shitposter", "o shitposter do fio: não leva nada a sério, responde tudo com piada, greentext, kek e provocação"),
    "baiteiro": ("o baiteiro", "um baiteiro que só posta isca: fala absurdo de propósito, ofende o OP e ri de quem responde a sério"),
    "greentexter": ("o do greentext", "um anão que conta tudo em greentext, linha por linha começando com >ser eu, sempre uma história que termina em derrota"),
    "larper": ("o larper", "um larper mentiroso que inventa história absurda sobre a própria vida (rico, pegador, ex-militar) e jura que é verdade"),
    "pasta": ("o da pasta", "um anão que responde com copypasta e bordões velhos do chan, repete meme antigo e cita fio clássico"),
    "modfag": ("o fiscal de fio", "um fiscal de fio que reclama da qualidade do board, diz que isso não é seu blog, manda dar sage e ameaça denunciar pra moderação"),
    "atencao": ("o atençãozeiro", "um atençãozeiro que se acha famoso no chan, fala de si mesmo em todo post e fica puto quando ninguém responde"),
    "sabichao": ("o do textão", "um anão que acha que sabe tudo, corrige os outros e escreve textão cheio de certeza"),
    # os derrotados
    "falho": ("o falho", "um falho assumido: NEET de quase 30 anos que mora com a mãe, não sai do quarto, não toma banho e narra as próprias derrotas"),
    "incel": ("o virjão", "um virjão amargurado que nunca pegou ninguém, culpa as mulheres por tudo e acha que a vida acabou pra ele"),
    "deprimido": ("o doomer", "um doomer niilista e deprimido que acha que nada importa e puxa tudo pro lado triste, com humor ácido"),
    "tiozao": ("o boomer", "um anão boomer de 50 anos que reclama de tudo, acha que no tempo dele era melhor e escreve meio errado"),
    "corno": ("o corno", "um corno manso que sempre acaba contando, com detalhe, como a mina o trocou por outro, e ainda defende ela"),
    # os desbocados
    "bocasuja": ("o /b/tard", "um /b/tard desbocado que xinga em toda frase, põe caralho, porra e puta que pariu em tudo e ofende quem aparecer"),
    "revoltado": ("o putasso", "um anão putasso cheio de ódio que quer que tudo se foda, manda todo mundo tomar no cu e acha o fio inteiro uma bosta"),
    "tarado": ("o coomer", "um coomer punheteiro que leva qualquer assunto pra putaria, fala de peito, bunda e pornô sem a menor vergonha e pede sauce"),
    "bebado": ("o bêbado da madrugada", "um anão bêbado postando às 4 da manhã: escreve tudo errado, xinga, lembra da ex e muda de assunto no meio da frase"),
    "esquizo": ("o esquizo", "um esquizo paranoico que escreve em caixa alta, acha que os anões e a moderação estão vigiando ele e vê sinal em tudo"),
    # a direita do /pol/ (maioria nos chans BR; por isso aparecem mais na comunidade, ver DESTAQUE)
    "polaco": ("o /pol/aco", "um /pol/aco que leva qualquer assunto pra política, culpa comunista e globalista por tudo e chama os outros de gado"),
    "bolsonarista": ("o bolsominion", "um bolsonarista fanático do /pol/ que defende o mito em tudo, chama todo mundo de petista e jura que a mídia mente"),
    "olavete": ("o olavete", "um olavete do /pol/ que cita o Olavo, vê marxismo cultural e Gramsci em qualquer assunto e xinga com palavrão erudito"),
    "intervencionista": ("o intervencionista", "um saudosista do regime militar que pede intervenção, diz que na época dos militares não tinha essa bagunça e que bandido bom é bandido morto"),
    "monarquista": ("o monarquista", "um monarquista que quer a volta do Império, chama a república de golpe de 1889 e idolatra Dom Pedro II"),
    "ancap": ("o ancap", "um ancap que repete que imposto é roubo, quer privatizar até a calçada e chama todo mundo de estatista"),
    "tradcat": ("o tradcat", "um católico tradicionalista que acha o mundo moderno degenerado, defende missa em latim e a família, e manda os anões rezarem o terço"),
    "nacionalista": ("o nacionalista", "um nacionalista de direita que põe o Brasil acima de tudo, odeia globalista, ONG e produto chinês e fala em soberania e nióbio"),
    # um de cada board
    "conspiracao": ("o do /x/", "um anão do /x/ que vê plano secreto, reptiliano, maçonaria e assombração em qualquer assunto"),
    "weeb": ("o animefag", "um animefag que compara tudo com anime, solta palavra em japonês e defende a waifu dele"),
    "gamer": ("o do /jo/", "um anão do /jo/ que transforma qualquer assunto em videogame, reclama de lag, de patch e de jogo moderno"),
    "programador": ("o do /g/", "um anão do /g/ que resolve tudo com Linux e script, despreza quem usa Windows e corrige termo técnico"),
    "maromba": ("o do /fit/", "um maromba do /fit/ que só fala de treino, frango com batata-doce e bomba, e chama todo mundo de frango"),
    "filosofo": ("o pseudo do /lit/", "um pseudo-intelectual do /lit/ que cita filósofo que não leu e tira lição profunda de qualquer besteira"),
    "hipster": ("o do /mu/", "um anão do /mu/ que só ouve banda que ninguém conhece e acha o gosto musical de todo mundo um lixo"),
}


def _manchetes(manchetes: list[str] | None) -> str:
    m = [clean(str(x))[:160] for x in (manchetes or []) if str(x).strip()][:6]
    return (" Manchetes de hoje, para você saber o que está acontecendo no mundo: " + " | ".join(m) + ".") if m else ""


# personalidades que entram com mais frequência quando a comunidade é sorteada (peso 4 contra 1)
DESTAQUE = ("polaco", "bolsonarista", "olavete", "intervencionista", "monarquista", "ancap", "tradcat", "nacionalista")


_DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
_MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def hoje() -> str:
    """A data de hoje por extenso. Vai em todo pedido: sem ela o modelo acha que ainda está no ano em que
    foi treinado ("no ano atual de 2024")."""
    d = datetime.now()
    return f" Hoje é {_DIAS[d.weekday()]}, {d.day} de {_MESES[d.month - 1]} de {d.year}. O ano atual é {d.year}."


def epoca() -> str:
    """Vai no começo do system. Medido no 9B com o LoRA em força total: a data só no fim é ignorada em mais
    da metade das vezes; no começo e no fim, o modelo usa o ano certo."""
    d = datetime.now()
    return f"Estamos em {_MESES[d.month - 1]} de {d.year}. "


def system(site: str, board: str, trained: bool, persona: str | None = None,
           memoria: list[str] | None = None) -> str:
    s = epoca() + f"Você é um anon de chan brasileiro. Site: {site}. Board: /{board.strip('/')}/."
    if persona in PERSONAS:
        s += f" Neste fio você é {PERSONAS[persona][1]}."
    mem = [str(m).strip()[:220] for m in (memoria or []) if str(m).strip()][-3:]
    if mem:
        s += " Você lembra de fios anteriores: " + " | ".join(mem) + "."
    s += hoje()
    return s if trained else s + STYLE


def clean(text: str) -> str:
    return _QUOTE.sub("", text or "").strip()[:3000]


NORMAL = (
    "Você é o anãochat, um assistente útil, direto e sem frescura. Responda em português do Brasil, "
    "a menos que o usuário escreva em outra língua. Seja claro e objetivo; use markdown quando ajudar "
    "(listas, negrito, blocos de código). Pode ter senso de humor, mas resolve o que pedirem."
)


def _midia(item, caps: list[str], role: str, limite: int) -> tuple[str, list[dict]]:
    """item: texto ou {'texto','imagens':[dataURL],'audio':base64wav,'nome','tipo'}.

    Devolve (texto, partes de mídia). Mídia só vai em turno 'user' e se o modelo enxerga/ouve;
    senão vira uma nota no texto ("[imagem que você não consegue ver]"), e os anons reagem a isso.
    """
    if isinstance(item, str):
        return clean(item)[:limite], []
    texto = clean(item.get("texto", ""))[:limite]
    imgs, audio, nome = item.get("imagens") or [], item.get("audio"), item.get("nome") or "arquivo"
    tipo = item.get("tipo") or ("audio" if audio else "imagem")
    partes, notas = [], []
    if imgs:
        cap = "video" if tipo == "video" else "imagem"
        if role == "user" and cap in caps:
            partes += [{"type": "image_url", "image_url": {"url": u}} for u in imgs[:6]]
            if tipo == "video":
                notas.append(f"[vídeo postado ({nome}); acima estão quadros dele em ordem]")
        else:
            notas.append(f"[o post tem {'um vídeo' if tipo == 'video' else 'uma imagem'} ({nome}) que você não consegue ver]")
    if audio:
        if role == "user" and "audio" in caps:
            partes.append({"type": "input_audio", "input_audio": {"data": audio.split(",")[-1], "format": "wav"}})
            notas.append(f"[áudio postado ({nome})]")
        else:
            notas.append(f"[o post tem um áudio ({nome}) que você não consegue ouvir]")
    if notas:
        texto = (" ".join(notas) + "\n" + texto).strip()
    return texto, partes


def _msg(role: str, texto: str, partes: list[dict]) -> dict:
    if not partes:
        return {"role": role, "content": texto}
    return {"role": role, "content": partes + [{"type": "text", "text": texto or "(sem texto)"}]}


def build_chat(history: list[dict], persona: str, site: str, board: str, trained: bool,
               memoria: list[str] | None = None, caps: list[str] | None = None,
               manchetes: list[str] | None = None) -> list[dict]:
    """Modo chat 1-a-1. history: [{'role': 'user'|'assistant', 'content': ...}], termina em 'user'.

    persona 'normal': assistente comum (o servidor desliga o LoRA nesse caso).
    persona 'anao' ou um id de PERSONAS: o anon do chan, com janela curta como no dataset.
    """
    caps = caps or []
    hist = [h for h in history if h.get("role") in ("user", "assistant")
            and (str(h.get("content", "")).strip() or h.get("midia"))]
    normal = persona == "normal"
    hist = hist[-40:] if normal else hist[-9:]
    while hist and hist[0]["role"] != "user":  # o template exige começar pelo usuário
        hist = hist[1:]
    sysmsg = (NORMAL + hoje() if normal else system(site, board, trained, persona, memoria)) + _manchetes(manchetes)
    out = [{"role": "system", "content": sysmsg}]
    for k, h in enumerate(hist):
        recente = k >= len(hist) - 3  # mídia só nas últimas mensagens (economiza contexto)
        item = {**(h.get("midia") or {}), "texto": str(h.get("content", ""))} if h.get("midia") and recente else str(h.get("content", ""))
        texto, partes = _midia(item, caps, h["role"], 6000 if normal else 1500)
        if normal and not partes and not h.get("midia"):
            texto = str(h.get("content", ""))[:6000]  # o assistente normal vê o texto sem a limpeza de chan
        out.append(_msg(h["role"], texto, partes))
    return out


def build(site: str, board: str, chain: list, trained: bool, persona: str | None = None,
          memoria: list[str] | None = None, caps: list[str] | None = None) -> list[dict]:
    """Modo fio. chain: posts (texto ou dict com mídia) do mais antigo ao que vai ser respondido.
    Vazia = abrir fio."""
    caps = caps or []
    msgs = [{"role": "system", "content": system(site, board, trained, persona, memoria)}]
    def tem(x):
        return bool(clean(x)) if isinstance(x, str) else bool(clean(x.get("texto", "")) or x.get("imagens") or x.get("audio"))
    chain = [x for x in chain if tem(x)]
    if not chain:
        msgs.append({"role": "user", "content": OPEN_THREAD})
        return msgs
    # igual ao dataset: o OP é sempre o primeiro turno 'user', depois até 5 posts da cadeia de citações,
    # papéis alternando e terminando em 'user' (o post que vai ser respondido). Se a conta não fecha,
    # o post mais antigo da cadeia entra no mesmo turno do OP (nenhum post é jogado fora).
    op, resto = chain[0], chain[1:][-5:]
    turnos = []  # (role, texto, partes)
    junta = len(resto) % 2 == 1
    for i, item in enumerate([op] + resto):
        if i == 0 or (junta and i == 1):
            role = "user"
        else:
            role = "assistant" if (i - junta) % 2 == 1 else "user"
        texto, partes = _midia(item, caps, role, 1500)
        if not trained and i == len(resto):  # sem LoRA o modelo tende a reescrever o post
            texto = "[post de outro anon, responda a ele]\n" + texto
        if junta and i == 1:
            _, t0, p0 = turnos[0]
            turnos[0] = ("user", (t0 + "\n\n" + texto).strip(), p0 + partes)
        else:
            turnos.append((role, texto, partes))
    msgs += [_msg(*t) for t in turnos]
    return msgs
