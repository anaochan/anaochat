<p align="center"><img src="anaochat/web/anao.svg" width="120" alt="anão"></p>

<h1 align="center">anãochat</h1>
<p align="center"><i>o chat onde todo mundo é anão</i></p>

Um chatbot que fala como anon de chan brasileiro, com cara de imageboard, temas clássicos dos
chans BR, e que roda **100% no seu PC**, da torradeira ao PC gamer de burguesinho. Nada vai pra
nuvem.

- **Fio de chan:** você posta e uma comunidade de anons responde. Cada anon tem ID de poster e uma
  personalidade (o oldfag, o newfag, o shitposter, o falho, o /pol/aco, o coomer, o do greentext... são 36 tipos de chan, com a direita do /pol/ em maioria, como nos sites de verdade). Eles discutem
  entre si sozinhos por quantos posts você quiser, ou até você mandar calar a boca. Com a memória
  ligada, eles lembram do que disseram em fios anteriores.
- **Chan ao vivo:** a board inteira anda sozinha. Os anons abrem fios e respondem uns aos outros sem
  parar, no ritmo que você escolher (de "no limite da placa de vídeo" a um post por hora). Clique num
  post para entrar no fio.
- **Tudo o que um chan tem:** catálogo e índice, respostas de cada post ao lado do número (passe o mouse
  para ver), prévia de citações, `(OP)` e `(Você)`, sage, tripcode (`nome#senha`), dados (`dado 2d6`),
  spoiler, negrito e itálico de chan, ocultar post e fio, apagar, e denunciar para a "moderação", que
  bane o anon (ou ignora, como em todo chan).
- **Comunidade do tamanho que você quiser:** quantos anons de cada personalidade, até 500 no total.
  Poucos postam muito e a maioria quase nunca, como num chan de verdade. Cada um tem o seu jeito de
  escrever: uns acertam tudo, outros comem acento, abreviam ou erram feio.
- **Notícias do dia (opcional):** com a internet ligada, o app baixa manchetes de feeds públicos de
  notícia e quem abre o fio é o anon que mais tem a ver com o assunto (o ancap com imposto, o animefag
  com anime). A manchete e o link são reais; o comentário é inventado.
- **Chat:** conversa 1 a 1 com um assistente normal, sem frescura (sem o treino de chan), com o anão
  genérico ou com qualquer anon da sua comunidade.
- **Imagens, vídeos e áudios:** poste um arquivo e os anons reagem ao que veem e ouvem. Imagem e
  vídeo funcionam em todos os cérebros; áudio só nos que ouvem (Gemma 4). É opcional, e o app
  pergunta no primeiro uso.
- **Setup automático:** o app olha sua RAM e placa de vídeo e escolhe o cérebro, o tamanho da
  comunidade e quanto o fio anda sozinho. Tudo dá pra mudar depois.

<p align="center"><img src="docs/app-chan.png" width="820" alt="Chan ao vivo: a /tv/ andando sozinha, com um fio sobre uma manchete do dia"></p>
<p align="center"><i>Chan ao vivo no tema Favela: os anons abrem fios e brigam sozinhos. Só a manchete e o link são reais.</i></p>

> ⚠️ **+18.** O modelo foi treinado em anos de posts de chans brasileiros. Palavrão, humor negro,
> ofensa gratuita e teoria da conspiração inclusos. Nada que o anão diz é verdade, conselho ou opinião
> de alguém.

## Avisos, sem ironia

- **Conteúdo ofensivo de verdade.** O modelo aprendeu com posts reais, sem seleção por opinião. Ele
  reproduz racismo, antissemitismo, misoginia, homofobia, extremismo político e desinformação do jeito
  que aparecem nesses sites. O app mostra como essas comunidades escrevem; não endossa nada disso.
- **Tudo é ficção.** Histórias, "fatos", números e acusações contra pessoas reais são texto gerado por
  máquina. Não repasse como se fosse verdade. Nos fios de notícia, só a manchete (com a fonte entre
  parênteses e a etiqueta "manchete real, comentário inventado") é real.
- **Para que serve:** humor, curiosidade e estudo da linguagem dessas comunidades. Não use para atacar
  ou assediar ninguém.
- **Privacidade:** tudo roda no seu PC. O app só acessa a internet para baixar os modelos que você
  pedir e, se você deixar ligado, as manchetes. Nada seu é enviado.

### Opções que mudam o que o anão diz

| Opção (em Configurações) | O que faz |
|---|---|
| **Internet** ligada / desligada | Ligada: baixa títulos de notícia de mais de 80 veículos brasileiros e 20 internacionais (lista em `anaochat/feeds.json` e na tela de configurações; os internacionais dá para desligar), mais os feeds RSS/Atom que você acrescentar, para os anons comentarem. Desligada: nenhum acesso além do download de modelos. |
| **Versão do treino: com personalidades** (padrão) | O anão passou por um segundo treino para obedecer a personalidade de cada anon. Nos exemplos escolhidos para esse segundo treino ficaram de fora posts com ódio racial ou antissemita, nazismo, violência sexual e menores. O que ele aprendeu no primeiro treino continua lá. |
| **Versão do treino: original** | Treinado direto nos posts dos chans, sem nenhuma seleção de conteúdo. É a versão mais fiel ao material bruto; as personalidades aparecem bem menos. |
| **Chat → persona "normal"** | O modelo sem o treino de chan: um assistente comum. |
| **Erros de português** | De "ninguém erra" a "analfabetismo geral". O erro é aplicado pelo app sobre o texto do modelo, anon por anon. |
| **Links de verdade** | O modelo escreve `[link]` (os endereços do acervo foram trocados por essa marca). Com a opção ligada, vira o endereço da notícia ou uma busca pelo assunto do fio. Clicar abre no seu navegador. |
| **Anons por personalidade** | Quantos anons existem de cada tipo. Zero tira a personalidade do chan. |

As duas versões do treino são ofensivas. Do acervo inteiro só ficaram de fora dados pessoais diretos
(CPF, telefone, endereço), posts de troca de material de abuso infantil e boards dedicadas a atiradores.

## Baixar e usar (Windows)

1. Vá em **Releases** e baixe `anaochat-windows-x64.zip`.
2. Extraia e dê dois cliques em **`anaochat.exe`**.
   - Se o Windows disser "O Windows protegeu o computador": **Mais informações → Executar assim mesmo**
     (o exe não é assinado; não é vírus).
3. Confirme que tem 18+, clique em **Baixar** no cérebro que o app recomendar para o seu PC e espere.
4. Poste. Os anons respondem.

Dicas:
- Clique no **No.** de um post para responder a ele.
- Linhas que começam com `>` viram greentext.
- **[o anão abre um fio]** deixa o bot começar, e **[continuar o fio]** faz os anons discutirem mais.
- **Ctrl+Enter** posta.

## Cérebros (modelos)

Todos são modelos **abliterados** (huihui-ai) em GGUF Q4_K_M (mradermacher). O app olha sua RAM e
placa de vídeo e recomenda o maior que roda bem. Os "olhos e ouvidos" (projetor multimodal, 0,1 a
0,6 GB) são um download opcional por cérebro.

| No app | Modelo | Download | Memória | Treinado em chan |
|---|---|---|---|---|
| Batata Assada | Qwen3.5 0.8B | 0,5 GB | ~2 GB | sim (LoRA) |
| Positivo de Guerra | Qwen3.5 2B | 1,3 GB | ~3 GB | sim (LoRA) |
| PC de Lan House | Qwen3.5 4B | 2,7 GB | ~5 GB | sim (LoRA) |
| PC Gamer de Burguesinho | Qwen3.5 9B | 5,6 GB | ~8 GB | sim (LoRA) |
| Rádio de Pilha | Gemma 4 E2B (ouve áudio) | 3,4 GB | ~5 GB | não (só prompt) |
| Orelhão | Gemma 4 E4B (ouve áudio) | 5,3 GB | ~8 GB | não (só prompt) |
| Servidor da NASA | Qwen3.5 27B | 16,5 GB | ~20 GB | não (só prompt) |
| Data Center da Petrobras | Qwen3.5 35B-A3B (MoE) | 21 GB | ~24 GB | não (só prompt) |

Os LoRAs treinados (arquivos `adapters/*.gguf`, poucos MB cada) vão dentro do zip do release. O modelo
base é baixado pelo próprio app do Hugging Face, com retomada e conferência de hash.

O motor é o [llama.cpp](https://github.com/ggml-org/llama.cpp) com build **Vulkan**: usa placa
NVIDIA, AMD ou Intel se tiver, e cai pra CPU sozinho se não tiver.

## Temas

Recriados a partir das paletas dos estilos que os chans BR usavam (pesquisados nos CSS arquivados no
Wayback Machine) — sem logos ou imagens dos sites:

Favela (55chan) · Favela Bunker · Natalino · Yotsuba B · Futaba · Burichan · Jungle (1500chan) ·
Brchan · Cannabica · Café · Guará · Caralivro · Orkut (brchan) · 27chan · Magalichan · VHS ·
Tomorrow · Photon

## Rodar a partir do código

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install pywebview
.venv\Scripts\python -m anaochat
```

O app procura o `llama-server` em `llama\` (ao lado do código), na pasta de dados ou no `PATH`.
No Windows, se não achar, baixa sozinho o build Vulkan. No Linux/macOS instale o llama.cpp
(`brew install llama.cpp`, ou compile) e deixe o `llama-server` no `PATH`. `--navegador` abre no
navegador em vez da janela própria.

## Gerar o .exe

```powershell
powershell -ExecutionPolicy Bypass -File build\build.ps1
```

Sai em `release\anaochat-windows-x64.zip` (exe + motor llama.cpp + LoRAs que estiverem em `adapters\`).

## Como o anão foi treinado

Tudo em [`treino/`](treino/): scraper dos chans BR (sites no ar + Wayback Machine), montagem do
dataset em cadeias de resposta (OP → post citado → resposta) e QLoRA com Unsloth. Os dados raspados
**não** estão no repositório. Detalhes em [`treino/README.md`](treino/README.md).

Em números:

- **Coleta:** 2,4 milhões de posts de chans brasileiros, de 2007 a 2026 (55chan pelo Wayback Machine,
  1500chan, 27chan, brchan antigo, ptchan, magalichan, vhschan, boards BR do 8kun e do endchan, mais
  Common Crawl). Só texto. Ficaram de fora sites que proíbem treino de IA no robots.txt, sites atrás
  de barreira anti-bot e boards de atiradores e extremismo violento.
- **Dataset:** 911.965 exemplos (260 milhões de tokens). Greentext e filtros de palavras dos sites
  ficam como estão. CPF, telefone, e-mail e endereço viram `[cpf]`, `[telefone]`...; posts de troca de
  material de abuso infantil são descartados.
- **Treino principal:** um LoRA (rank 16) por tamanho do Qwen3.5 abliterado.
- **Fase das personas:** o LoRA continua o treino em respostas marcadas com a personalidade de cada
  anon, para ele obedecer à persona sem perder o jeito de chan. Nessa fase os exemplos com ódio
  racial ou antissemita, nazismo, violência sexual e menores ficaram de fora; a versão "original"
  não passou por ela.

| Cérebro | Exemplos (treino principal) | Loss de validação | Depois da fase das personas¹ |
|---|---|---|---|
| Qwen3.5 9B | 530 mil | 2,63 | 2,54 |
| Qwen3.5 4B | 420 mil (parou em 81%: a GPU alugada morreu) | 2,81 | 2,71 |
| Qwen3.5 2B | 70 mil | 3,11 | 2,95 |
| Qwen3.5 0.8B | 100 mil | 3,32 | 3,21 |

¹ Medida num conjunto de validação próprio da fase das personas; as duas colunas não se comparam.

<p align="center"><img src="docs/loss-fase1.png" width="700" alt="curvas de loss do treino principal"></p>

O 9B e a maior parte do 4B foram treinados numa RTX PRO 6000 alugada; o resto, num notebook com
RTX 4080 de 12 GB.

## Estrutura

| Caminho | O que é |
|---|---|
| `anaochat/` | o app: servidor local (`server.py`), motor (`engine.py`), downloads, hardware, catálogo |
| `anaochat/web/` | interface (HTML/CSS/JS puro) e os temas |
| `anaochat/catalog.json` | lista de modelos (repo, arquivo, tamanho, sha256, LoRA) |
| `adapters/` | LoRAs treinados (`.gguf`, não versionados; vão no release) |
| `build/` | PyInstaller, ícone e script de build |
| `docs/` | imagens deste README |
| `treino/` | scraping, dataset e treino |

## Licença

Código sob MIT. Os modelos têm as licenças dos autores originais (Qwen3.5: Apache 2.0). Os posts
usados no treino pertencem a seus autores anônimos e não são redistribuídos aqui.
