"""Fontes de coleta. Veja o plano para o motivo de cada inclusão/exclusão."""

# --- Sites vivos -----------------------------------------------------------
# engine: "vichan" (catalog.json = páginas com threads, res/<n>.json = {"posts": [...]})
#         "lynxchan" (catalog.json = lista, res/<n>.json = OP + "posts")
LIVE = [
    {
        "site": "1500chan",
        "base": "https://1500chan.org",
        "engine": "vichan",
        # descoberta automática pelo sidebar.html + extras vistos na navegação
        "boards": "auto",
        "extra_boards": ["sci", "pinto", "arquivo"],
    },
    {
        "site": "8kun",
        "base": "https://8kun.top",
        "engine": "vichan",
        "boards": ["55chan", "magali", "55sync", "fio"],
    },
    {
        "site": "endchan",
        "base": "https://endchan.org",
        "engine": "lynxchan",
        "boards": [
            "55chan", "vhs", "terrachan", "27ch",
            "brasil", "pt", "luso", "canudos", "86s", "manauschan",
            "fubachan", "rodonchan", "reinchan", "lunacult",
        ],
    },
]

# Boards nunca coletados (glorificação de atiradores / extremismo violento).
BLOCKED_BOARDS = {"dogolaxry", "shootersBR", "firechan", "carlos1995br"}

# --- Wayback Machine --------------------------------------------------------
# Domínios de chans BR antigos/mortos. 83channel e mewch ficam de fora (opt-out explícito).
WAYBACK_DOMAINS = [
    "83tan.org",
    "salmaochan.org",
    "favelachan.org",
    "bananalchan.org",
    "28chan.org",
    "vhschan.org",
    "magalichan.com",
    "ptchan.org",
    "reinchan.net",
    "110chan.org",
    "1500chan.org",
    "brchan.org",
    "27chan.org",
    "55chan.org",  # o maior, por último
]

BLOCKED_DOMAINS = {"83channel.net", "mewch.net", "dogolachan.org", "dogolachan.net"}
