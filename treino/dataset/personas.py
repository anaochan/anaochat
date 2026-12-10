"""Monta o dataset da fase 2 do treino: respostas reais de chan que têm a cara de cada personalidade do app.

Cada resposta de data/train.jsonl é pontuada por regras simples (palavras e forma do texto). As melhores de
cada personalidade ganham no system a mesma frase que o app usa ("Neste fio você é ..."), para o LoRA aprender
a obedecer a personalidade pedida sem perder o jeito de chan. Uma parte sem personalidade vai junto, para o
anão genérico não mudar.
uso: python -X utf8 dataset/personas.py [--por-persona 2200] [--neutros 22000]
"""
import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "paragithub", ROOT.parent):  # no repo publicado este arquivo fica em treino/dataset/
    if (p / "anaochat" / "prompts.py").exists():
        sys.path.insert(0, str(p))
from anaochat.prompts import PERSONAS  # noqa: E402

I = re.I
def R(*ps):
    return [re.compile(p, I) for p in ps]

PAL = r"caralho|porra|puta que pariu|pqp|foda-se|fodase|vai se f[ou]der|vsf|tomar no cu|tnc|filho da puta|fdp|merda|bosta|cuz[aã]o|arrombado|desgraçad[oa]|buceta|cacete"
# persona -> regras; cada regra que bate vale 1 ponto (as de forma do texto ficam em forma())
REGRAS = {
    "oldfag": R(r"\boldfag", r"newfags?\b", r"antigamente|nos velhos tempos|na minha época|bons tempos|saudades? d", r"o chan (morreu|já foi|era|tá morto|está morto)|chan antigo|55 antigo|era melhor", r"\blurk(e|ar|em) mais|desde 20(0\d|1[0-3])", r"ver[aã]o|cancer|câncer"),
    "newfag": R(r"sou novo|sou novato|newfag aqui|cheguei (agora|hoje|ontem)|primeira vez (aqui|que|no)|conheci o chan", r"o que (é|significa|quer dizer) (isso|sage|bump|op|lurk|kek|greentext|anão|fio|desu|bait)", r"como (faz|faço|que faz|eu faço) (pra|para) (postar|citar|responder|usar|fazer)", r"me explica|alguém explica|não entendi|desculpa|foi mal", r"\?\s*$"),
    "zoeiro": R(r"\bk{3,}|\bkek+\b|\blul+z?\b|huehue|hahaha|rsrs|ke+k", r"meus lados|topkek|top kek|mijei|morri|ri alto|chorei de rir", r"^>", r"zoeira|zuera|zoando|piada"),
    "baiteiro": R(r"\bbait\b|isca|morde(u|ram)|pescando|trol(l|ei|ando|agem)", r"op (é|eh|e) (um |uma )?(viado|bicha|gay|corno|burro|retardado|bichona|putinha|merda)|op sempre|como sempre op", r"chora mais|chorem|butthurt|rabo ?ardi|ficou put|nervosinho|tá bravo", r"\bk{3,}|\bkek+\b|\blul"),
    "greentexter": R(r"^>\s?(ser eu|be me|seja eu|sendo eu|eu|ter \d+ anos|ano de \d{4}|\d+ anos)", r"^>mfw|^>tfw|^>quando|^>minha cara"),
    "larper": R(r"sou (rico|milionário|médico|juiz|promotor|policial|delegado|militar|piloto|engenheiro|advogado|empresário|modelo|dono d)|tenho (uma |um |minha |meu )?(ferrari|porsche|bmw|mansão|cobertura|empresa|fazenda)", r"ganho (uns |mais de |quase )?(r\$ ?)?\d+ ?(k|mil)|\d+ ?(k|mil) (por mês|mensais)", r"já (comi|peguei|fodi) (mais de |umas |uns )?\d+|minha (namorada|mina|esposa) (é|era) (modelo|gostosa|atriz|10/10)", r"confia|juro|acreditem|é verdade|podem acreditar|fonte: (eu|confia)", r"quando eu (servi|morava (na|nos|em) (europa|eua|japão|alemanha))|ex-(militar|bope|fuzileiro)"),
    "modfag": R(r"\bsage\b|\bsaged?\b", r"denunci(ado|ei|em)|report(ado|ei|em)|\bban(ido|imento|ir|am|em)?\b|\bpermaban", r"\bmod(s|eração|erador|eradores|ecos?)?\b|\bjanitor|\badm\b", r"não é (seu|teu) blog|isso não é|aqui não é|vai pr[oa] /|board errad|fio errad|já tem fio|usa o catálogo|qualidade d[oe]", r"fio (de )?(merda|bosta|lixo)|câncer|cancer"),
    "atencao": R(r"ningu[eé]m (me )?(respond|liga|comenta|vai responder)|respondam|me respondam|alguém aí\?|\bbump\b|\bup\b", r"meu fio|meu post|meus posts|fui eu que|sou eu,? o|lembram de mim|sou (o|aquele) an[ãa]o que", r"\beu\b.*\beu\b.*\beu\b.*\beu\b", r"famos|fama|me notem|olhem|vejam"),
    "sabichao": R(r"na verdade|na realidade|está errado|tá errado|estão errados|errado\.|você não entende|vocês não entendem|não sabe (nada|do que)", r"obviamente|claramente|é óbvio|evidentemente|simples:|é simples|fato:|é fato|comprovad|cientificamente", r"aprenda|estude|leia mais|vai estudar|pesquise|informe-se", r"primeiro|segundo|terceiro|portanto|ou seja|logo,|isto é|por exemplo"),
    "falho": R(r"\bfalh(o|os|a|ei|ar|ando|ou)\b", r"moro com (minha|a) m[ãa]e|casa d(a|os) (minha )?(mãe|pais)|\bneet\b|hikikomori|desempregado|sem emprego|nunca trabalhei", r"não saio (de casa|do quarto)|meu quarto|trancado|o dia (todo|inteiro) no (pc|computador|quarto|chan)", r"sem banho|não tomo banho|sem amigos|não tenho amigos|sozinho", r"\d\d anos"),
    "incel": R(r"virgem|virj[ãa]o|virgindade|kissless|nunca (beijei|peguei|namorei|transei|comi)|bv\b", r"mulher(es)? (só|nunca|não|são)|dep[óo]sito|\bvadias?\b|\bputas?\b|chad\b|alfa\b|beta\b|hipergamia|blackpill|red ?pill", r"nunca vou|não tem (jeito|esperança) pra mim|acabou pra mim|é over|its over|já era pra mim|feio demais|sou feio|baixinho|manlet", r"\d\d anos"),
    "deprimido": R(r"depress|deprimid|suic[ií]d|me matar|quero morrer|vontade de morrer|morrer logo|corda|an hero", r"nada (importa|faz sentido|vale)|sem sentido|vazio|tanto faz|pra qu[eê]|não vejo (sentido|graça|futuro)", r"cansado de (tudo|viver)|não aguento mais|desisti|sem esperança|a vida é (uma )?(merda|bosta|sofrimento)", r"sozinho|solid[ãa]o|triste|tristeza|antidepress|rivotril|fluoxetina"),
    "tiozao": R(r"no meu tempo|na minha época|antigamente|hoje em dia|essa juventude|esses jovens|a molecada|essa geração", r"tenho (4\d|5\d|6\d) anos|meu(s)? filho|minha esposa|minha mulher|meu neto|aposentad", r"era (bem )?melhor|não é mais como|tudo caro|uma vergonha|um absurdo|pouca vergonha", r"\b(vcs|voces|nao|tb|pq)\b"),
    "corno": R(r"\bcorno|\bchifr|\bcuck|gaia\b", r"me tra(iu|ía|indo)|tra[ií]do|traição|ricardão|outro cara|com outro|me trocou|me largou|me deixou", r"minha (ex|namorada|mina|esposa|mulher|noiva)", r"mas (eu )?(ainda )?(amo|gosto|perdoei|perdoo)|a culpa (foi|é) minha|ela (é|era) (boa|legal|especial)"),
    "bocasuja": R(PAL, r"(%s).*(%s)" % (PAL, PAL), r"(%s).*(%s).*(%s)" % (PAL, PAL, PAL), r"seu (merda|bosta|lixo|verme|animal|imbecil|retardado|idiota|burro|otário)|vai tomar|vai se|se mata"),
    "revoltado": R(r"odeio|ódio|que raiva|puto|putasso|puta raiva|revoltad|não aguento|cansei", r"que se (foda|fodam|exploda)|foda-se (tudo|todo|esse)|tudo (uma|é) (merda|bosta)|país de merda|chan de merda|fio de merda|vão (todos )?(se foder|tomar no cu|pra puta)", r"todo mundo|todos vocês|vocês (são|todos)|bando de|cambada", PAL, r"!{2,}"),
    "tarado": R(r"punhet|bronha|fap\b|fapp|goz(ei|ar|ando|ada)|bater uma|batendo uma|tes[ãa]o|pau duro|de pau", r"peit(o|os|ão|inhos|uda)|bund(a|ão|inha)|buceta|xoxota|rab(a|ão)\b|coxas?|pezinhos?|cuzinho", r"porn[oô]|hentai|xvideos|pornhub|nudes?|\bsauce\b|\bsource\b|nome dela|quem é ela|mais dela|tem mais\?", r"gostosa|delícia|comeria|comia|pegava|chupava|fodia|metia"),
    "bebado": R(r"b[êe]bado|bebad[oa]|bebi|bebendo|bebe(r|u) (demais|muito)|chapad|trêbado|de porre|ressaca|alcool|álcool", r"cerveja|cacha[çc]a|pinga|vodka|whisky|corote|vinho|breja|litr[ãa]o|skol|brahma|51\b|boteco|\bbar\b", r"\d (da|de) (manh[ãa]|madrugada)|madrugada|não consigo dormir|sem sono", r"minha ex|saudade|te amo|amo vcs|amo voc[êe]s"),
    "esquizo": R(r"est[ãa]o me (vigiando|seguindo|observando|perseguindo|ouvindo)|me vigiam|eles sabem|eles (estão|tão) (aqui|vindo|ouvindo)|querem me", r"vozes|sinais|sinal|mensagens? (ocult|escondid|subliminar)|os números|o código|a matrix|simulação|acordem|despertem", r"rem[ée]dio|esquizo|surto|psiquiatra|internad|haldol|risperidona|paran[óo]i", r"cia\b|abin|fbi|glowie|federal|agentes?|chip|5g|grampe"),
    "bolsonarista": R(r"bolsonar|\bmito\b|capit[ãa]o|bozo\b", r"petista|petralha|esquerdalha|comunista|esquerdopata|\bpt\b|lula", r"m[ií]dia|globo ?lixo|imprensa|fake news|narrativa|datafolha|urna", r"patriota|brasil acima|deus acima|fam[ií]lia|cidadão de bem|\b17\b|\b22\b"),
    "olavete": R(r"olavo|olavão|olavete", r"marxismo cultural|gramsci|frankfurt|foro de s[ãa]o paulo|hegemonia|revolução cultural", r"mentalidade revolucion|intelectua|fil[óo]sofo|imbecil coletivo|professor|aulas?\b|\bcof\b", r"comunis|esquerd|globalis"),
    "intervencionista": R(r"interven[çc][ãa]o|militares|ex[ée]rcito|for[çc]as armadas|general|quartel|regime militar|ditadura", r"[ée]poca dos militares|\b(19)?64\b|ai-5|m[ée]dici|geisel|figueiredo|ustra", r"ordem|bagun[çc]a|vagabund|bandido bom|baderna|seguran[çc]a|fuzil|pena de morte", r"comunis|terroris|subversiv|esquerd"),
    "monarquista": R(r"monarqui|imp[ée]rio|imperador|dom pedro|d\. ?pedro|pedro ii|fam[ií]lia imperial|orleans|bragan[çc]a", r"rep[úu]blica|golpe de (18)?89|deodoro|proclama[çc][ãa]o|republican", r"princesa isabel|coroa|\brei\b|reinado|trono|restaura[çc][ãa]o|parlamentaris"),
    "ancap": R(r"ancap|anarco-?capital|libert[áa]ri|liberal", r"imposto [ée] roubo|imposto|estatista|estatal|estado (é|m[ií]nimo|bab[áa])|burocra", r"privatiz|livre mercado|mises|rothbard|hayek|hoppe|\bpna\b|bitcoin|propriedade privada|empreend", r"socialis|comunis|keynes|esquerd"),
    "tradcat": R(r"deus vult|cristo rei|cat[óo]lic|igreja|missa|tradicionalis|tradcat|ter[çc]o|ros[áa]rio|\bpapa\b|santo|b[ií]blia", r"degenera|modernidade|mundo moderno|decad[êe]ncia|sodoma|pecado|imoral|promiscu", r"fam[ií]lia|casamento|castidade|virtude|valores|cristandade|cruzad|ora[çc][ãa]o|rezar|reze", r"ateu|ateus|protestante|ma[çc]on|secular|feminis"),
    "nacionalista": R(r"nacionalis|p[áa]tria|patriota|soberania|brasil acima|na[çc][ãa]o", r"globalis|china|chin[êe]s|estrangeir|\bonu\b|\bongs?\b|imperialis|entreguis", r"ind[úu]stria nacional|amaz[ôo]nia|petr[óo]leo|petrobr|ni[óo]bio|riquezas|militar", r"brasileiro|nosso pa[ií]s|nosso povo|o brasil"),
    "polaco": R(r"comunis|esquerd|petist|petralha|\bpt\b|lula|dilma|bolsonar|bolsomin|direita|conservador|liberal|socialis|marxis", r"globalis|nova ordem|soros|foro de s[ãa]o paulo|stf|xandão|moraes|congresso|ditadura|golpe|urna", r"\bgado\b|mortadela|coxinha|esquerdista|direitista|isentão|militante|mamata|corrup", r"(o|esse) (país|brasil)|brasileiro|povo|imposto|estado|governo"),
    "conspiracao": R(r"illuminati|maçon|reptil|nova ordem|nwo|annunaki|ovni|ufo|alien|et\b|extraterrestre|área 51", r"conspira|teoria|eles não querem|a verdade (é|que)|escondem|acobert|encobr|a mídia não|manipula|controle (mental|da mente)", r"fantasma|esp[ií]rito|dem[ôo]nio|assombra|sobrenatural|paranormal|ocult|ritual|satan|macumba|entidade|skinwalker|creepypasta", r"terra plana|chemtrail|vacina|chip|mk ?ultra|elite|bilderberg"),
    "weeb": R(r"anime|animu|mang[áa]|otaku|weeb|waifu|husbando|2d\b|3dpd|moe\b|seiyuu|light novel|visual novel|\bvn\b", r"kawaii|baka|desu|sugoi|nani|senpai|sempai|-chan\b|-kun\b|-san\b|-sama\b|onii|nyaa?|uguu|kimochi", r"naruto|one piece|dragon ball|evangelion|jojo|bleach|hunter x|madoka|haruhi|k-on|lucky star|berserk|touhou|temporada|epis[óo]dio|ova\b|dublado|legendado", r"jap[ãa]o|japon[êe]s|japonesa|akihabara|nippon"),
    "gamer": R(r"jog(o|os|ar|ando|uei|ava|abilidade|atina)|game|gameplay|joguinho|zerei|zerar|platinei", r"ps[1-5]\b|playstation|xbox|nintendo|switch\b|steam|pc master|console|emulador|rom\b|pirat", r"\blag\b|fps\b|patch|dlc|nerf|buff|ranked|elo\b|noob|respawn|speedrun|boss\b|mmo|rpg|moba|battle royale", r"lol\b|league|dota|cs\b|counter|minecraft|gta|zelda|mario|pokemon|pok[ée]mon|dark souls|skyrim|fifa|cod\b|wow\b|tibia|ragnarok|fortnite|valorant"),
    "programador": R(r"linux|ubuntu|debian|arch\b|gentoo|distro|kernel|terminal|bash|sudo|gnu|unix|bsd\b", r"program(a|ar|ador|ação|ando)|c[óo]digo|script|python|java\b|javascript|\bc\+\+|\bphp\b|github|git\b|compil|bug\b|api\b|framework", r"windows|ruindows|janelas|microsoft|winblows|botnet|software livre|open source|stallman|propriet[áa]rio", r"placa de vídeo|processador|ram\b|ssd|hd\b|notebook|thinkpad|formata|instala|driver|servidor|vpn|tor\b"),
    "maromba": R(r"academia|malha(r|ndo|ção)|trein(o|ar|ando|ei)|muscula|maromb|hipertrofia|supino|agachamento|levantamento terra|rosca", r"frango\b|franguinho|batata[- ]doce|whey|creatina|prote[ií]na|dieta|bulking|cutting|calorias|macros|suplemento", r"bomba|anabol|ciclo|durateston|deca|trembolona|hormônio|testosterona|\bts\b|natural\b|fake natty", r"shape|gains|ganhos|natty|ectomorfo|skinny ?fat|gordo|emagrecer|bf\b|percentual"),
    "filosofo": R(r"nietzsche|schopenhauer|kant|hegel|plat[ãa]o|arist[óo]teles|s[óo]crates|sartre|camus|cioran|heidegger|marx|evola|spinoza|kierkegaard|wittgenstein|dostoi|kafka|pessoa\b|machado", r"filosof|metaf[ií]sic|ontol|epistem|dial[ée]tic|niilis|existencial|estoic|ess[êe]ncia|absurdo|transcend", r"o homem moderno|a humanidade|a condição humana|a natureza humana|o sentido d|a existência|o ser\b|a verdade\b|a moral\b|a alma", r"li(vro|vros|teratura)|leia|leram|obra|autor|ensaio|poesia|poema|romance\b"),
    "hipster": R(r"banda|bandas|[áa]lbum|disco\b|discografia|ep\b|single|m[úu]sica|faixa|som\b|show\b|festival", r"rock|metal|punk|indie|shoegaze|post-?punk|jazz|rap\b|hip ?hop|funk|sertanejo|pagode|mpb|eletr[ôo]nica|vaporwave|black metal|emo\b|grunge|prog\b", r"underground|mainstream|pleb|ningu[eé]m conhece|obscur|vinil|rym\b|rateyourmusic|lastfm|last\.fm|bandcamp|pitchfork", r"lixo|merda|gosto (de merda|musical)|normie|modinha|ouça|escutem|escuta isso|recomendo"),
}
MIN = {"greentexter": 1, "bocasuja": 3, "lurker": 3, "polaco": 3, "gamer": 3, "programador": 3, "hipster": 3, "weeb": 2}
# fora dos exemplos com personalidade: ódio racial/antissemita, nazismo, violência sexual e menores. A fase 2 ensina
# jeito de falar e opinião política de personagem, não isso.
FORA = re.compile(r"\(\(\(|jude[ui]s?\b|judia|judaic|sionis|hitler|nazi|holocaust|\bpret[oa]s?\b|\bnegr[oa]s?\b|crioul|mulat|"
                  r"ra[çc]a (inferior|superior)|eugenia|estupr|pedof|\bloli|de menor|\b1[0-7] anos|novinha", re.I)
CAIXA = re.compile(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ]")
LETRA = re.compile(r"[A-Za-zÀ-ÿ]")


def forma(pid, t, linhas):
    """Pontos pela forma do texto (tamanho, caixa alta, greentext)."""
    n = len(t)
    if pid == "lurker":
        return 3 if 4 <= n <= 28 and "\n" not in t and "?" not in t and not t.startswith(">") and "[link]" not in t else -9
    if pid == "greentexter":
        g = [l for l in linhas if l.startswith(">") and not l.startswith(">>")]
        return 2 if len(g) >= 4 and len(g) >= 0.7 * len(linhas) else -9
    if pid == "sabichao":
        return 1 if n > 600 else -9
    if pid == "esquizo":
        le = LETRA.findall(t)
        return 2 if len(le) > 25 and len(CAIXA.findall(t)) > 0.7 * len(le) else 0
    if pid == "zoeiro":
        return 0 if n < 220 else -9
    if pid == "baiteiro":
        return 0 if n < 300 else -9
    if pid == "bebado":
        return 1 if re.search(r"\b(vcs|vc|tb|pq|q|eh|naum|nao|mt|mto|td|blz)\b", t, I) else 0
    if pid in ("filosofo", "larper", "falho", "corno"):
        return 0 if n > 120 else -1
    return 0


def pontua(args):
    """Um pedaço do train.jsonl -> (candidatos [(persona, pontos, linha)], textos longos, linhas sem persona)."""
    ini, linhas_j = args
    cs, longos, neutros = [], [], []
    for k, linha in enumerate(linhas_j):
        i = ini + k
        m = json.loads(linha)["messages"]
        if m[1]["content"] == "Abre um fio novo.":
            continue
        t = m[-1]["content"]
        if not 4 <= len(t) <= 1800:
            continue
        if len(t) >= 120:
            longos.append(t)
        if FORA.search(t):
            continue
        linhas = [l for l in t.split("\n") if l.strip()]
        melhor, quem = 0, None
        for pid in PERSONAS:
            if pid == "pasta":
                continue
            fz = forma(pid, t, linhas)
            if fz <= -9:
                continue
            if pid == "greentexter":
                pts = fz + (1 if any(r.search(l) for r in REGRAS[pid] for l in linhas) else 0)
            else:
                pts = fz + sum(1 for r in REGRAS.get(pid, []) if r.search(t))
            if pts >= MIN.get(pid, 2) and pts > melhor:
                melhor, quem = pts, pid
        if quem:
            cs.append((quem, melhor, i))
        else:
            neutros.append(i)
    return cs, longos, neutros


def pedacos(caminho, n=4000):
    buf, ini = [], 0
    with open(caminho, encoding="utf-8") as f:
        for i, linha in enumerate(f):
            if not buf:
                ini = i
            buf.append(linha)
            if len(buf) >= n:
                yield ini, buf
                buf = []
    if buf:
        yield ini, buf


def main():
    import multiprocessing as mp
    ap = argparse.ArgumentParser()
    ap.add_argument("--por-persona", type=int, default=1500)
    ap.add_argument("--neutros", type=int, default=20000)
    ap.add_argument("--val", type=int, default=30, help="exemplos de validação por personalidade")
    ap.add_argument("--proc", type=int, default=max(1, mp.cpu_count() - 4))
    a = ap.parse_args()
    rnd = random.Random(0)
    falta = set(PERSONAS) - set(REGRAS) - {"lurker", "pasta"}
    assert not falta, falta
    cands = defaultdict(list)   # persona -> [(pontos, sorteio, linha)]
    vistos = Counter()
    neutros = []
    with mp.Pool(a.proc) as pool:
        for cs, longos, ns in pool.imap(pontua, pedacos(ROOT / "data" / "train.jsonl")):
            for quem, pts, i in cs:
                cands[quem].append((pts, rnd.random(), i))
            vistos.update(longos)
            neutros += [i for i in ns if rnd.random() < 0.06]
    # "o da pasta": textos longos que aparecem repetidos no acervo (copypasta de verdade)
    pastas = {t for t, n in vistos.items() if n >= 3}
    escolha = {}  # linha -> persona
    for pid, c in cands.items():
        c.sort(key=lambda x: (-x[0], x[1]))
        if pid == "lurker":
            rnd.shuffle(c)
        for _, _, i in c[: a.por_persona + a.val]:
            escolha[i] = pid
    rnd.shuffle(neutros)
    neutros = set(neutros[: a.neutros])
    cont, saida, saida_val, amostras = Counter(), [], [], defaultdict(list)
    npasta = 0
    with open(ROOT / "data" / "train.jsonl", encoding="utf-8") as f:
        for i, linha in enumerate(f):
            pid = escolha.get(i)
            if pid is None and i not in neutros:
                if npasta >= a.por_persona + a.val or '"Abre um fio novo."' in linha:
                    continue
                ex = json.loads(linha)
                if ex["messages"][-1]["content"] not in pastas or FORA.search(ex["messages"][-1]["content"]):
                    continue
                pid = "pasta"; npasta += 1
            else:
                ex = json.loads(linha)
            if pid:
                ex["messages"][0]["content"] += f" Neste fio você é {PERSONAS[pid][1]}."
                cont[pid] += 1
                if len(amostras[pid]) < 6:
                    amostras[pid].append(ex["messages"][-1]["content"])
                (saida_val if cont[pid] <= a.val else saida).append(json.dumps(ex, ensure_ascii=False))
            else:
                cont["(sem persona)"] += 1
                saida.append(json.dumps(ex, ensure_ascii=False))
    # complemento sintético (dataset/personas_sint.py), se já foi gerado
    sint = ROOT / "data" / "personas" / "sint.jsonl"
    nsint = Counter()
    if sint.exists():
        for l in open(sint, encoding="utf-8"):
            ex = json.loads(l)
            if ex["persona"] not in PERSONAS or FORA.search(ex["messages"][-1]["content"]):
                continue
            # só entra a resposta sintética que mostra a personalidade (bate em pelo menos uma regra dela)
            if not any(r.search(ex["messages"][-1]["content"]) for r in REGRAS.get(ex["persona"], [])):
                continue
            ex["messages"][0]["content"] = ex["messages"][0]["content"].split(" Neste fio você é ")[0] + f" Neste fio você é {PERSONAS[ex['persona']][1]}."
            nsint[ex["persona"]] += 1
            saida.append(json.dumps({"messages": ex["messages"]}, ensure_ascii=False))
    rnd.shuffle(saida)
    d = ROOT / "data" / "personas"
    d.mkdir(parents=True, exist_ok=True)
    (d / "train.jsonl").write_text("\n".join(saida) + "\n", encoding="utf-8")
    (d / "val.jsonl").write_text("\n".join(saida_val) + "\n", encoding="utf-8")
    with open(d / "amostras.txt", "w", encoding="utf-8") as f:
        for pid in PERSONAS:
            f.write(f"\n===== {pid} ({PERSONAS[pid][0]}): {cont[pid]} exemplos; candidatos {len(cands.get(pid, [])) or npasta}\n")
            for t in amostras[pid]:
                f.write("  - " + t[:300].replace("\n", " / ") + "\n")
    print(f"train {len(saida)}  val {len(saida_val)}")
    for pid in list(PERSONAS) + ["(sem persona)"]:
        print(f"  {pid:13} reais {cont[pid]:6}  sintéticos {nsint[pid]:5}  candidatos {len(cands.get(pid, []))}")


if __name__ == "__main__":
    main()
