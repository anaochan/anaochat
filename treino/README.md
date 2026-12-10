# Treino do anãochat

Como os LoRAs em `adapters/` foram feitos. Nenhum dado raspado está no repositório: rodar isto
recria tudo do zero (leva dias de coleta e horas de GPU).

## Requisitos

- Python 3.12, GPU NVIDIA com ~12 GB de VRAM, ~60 GB de disco.
- `torch` com CUDA, `unsloth`, `transformers`, `peft`, `bitsandbytes`, `huggingface_hub`,
  `requests`, `beautifulsoup4`, `lxml`.
- Um clone do [llama.cpp](https://github.com/ggml-org/llama.cpp) em `treino/tools/llama.cpp`
  (o `convert_lora_to_gguf.py` dele transforma o LoRA em GGUF), com o `gguf-py` instalado.

## Passo a passo (de dentro de `treino/`)

```powershell
python -X utf8 scraper\live.py          # sites no ar (1500chan, 8kun, endchan), API JSON, só texto
python -X utf8 scraper\wayback.py all   # chans mortos via Wayback Machine (55chan.org, brchan, 27chan...)
python -X utf8 train\download_models.py # Qwen3.5 9B base (safetensors) + GGUF
python -X utf8 train\download_small.py  # 0.8B, 2B, 4B
python -X utf8 pipeline.py              # registros -> dataset -> smoke test -> LoRA de cada tamanho -> GGUF
```

Os LoRAs saem em `../adapters/anaochat-qwen3.5-<tamanho>-lora.gguf`. Depois é só rodar
`build\build.ps1` na raiz para gerar o zip do app.

## Fontes

- **No ar:** 1500chan (todas as boards, incluindo /arquivo/), 8kun (/55chan/, /magali/, /55sync/, /fio/),
  endchan (/55chan/, /vhs/, /terrachan/, /27ch/, /brasil/, /pt/ e outras BR).
- **Wayback Machine:** 55chan.org, brchan.org, 27chan.org, 1500chan.org (threads antigas), magalichan,
  vhschan, favelachan, ptchan, reinchan, salmaochan, 110chan, 83tan.
- **Fora, de propósito:** sites cujo robots.txt proíbe treino de IA (`ai-train=no`) ou bloqueia tudo
  (83channel, brchan atual, mewch), sites atrás de verificação anti-bot (27chan atual, ptchan), e boards
  dedicadas a atiradores ou extremismo violento (lista em `scraper/sources.py`).

## Dataset

- Cada post vira um exemplo com a cadeia de respostas: **OP → post citado → … → resposta**. Os turnos
  anteriores são `user`, o post final é `assistant`. System prompt:
  `Você é um anon de chan brasileiro. Site: <site>. Board: /<board>/.` — o app usa exatamente o mesmo.
- Greentext, filtros de palavras dos sites, gírias e palavrões ficam como estão.
- Tirado: posts vazios, flood repetido, links (viram `[link]`), números `>>123` e identificadores
  pessoais diretos (CPF, CNPJ, telefone, e-mail, CEP, endereço viram marcadores como `[cpf]`), para o
  modelo não decorar dados de pessoas reais de threads de doxx. Posts de troca de CSAM são descartados.
- Split 95/5 por thread.

## Treino

QLoRA 4-bit com Unsloth, r=16, alpha=32, em todas as projeções de atenção (inclusive as de atenção
linear do Qwen3.5) e MLP; seq 2048, batch efetivo 16, lr 2e-4 cosseno, 1 época, perda só nos tokens
do `assistant`, modo "thinking" desligado. `train/treinar_todos.py` treina 9B, 4B, 2B e 0.8B em
sequência com um limite de exemplos por tamanho, exporta cada um com `train/export.py` e copia para
`../adapters/`. `chat.py` é um chat de terminal simples para testar sem o app.
