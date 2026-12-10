"""QLoRA do modelo abliterado nas conversas de chan.

Formato ChatML idêntico ao chat_template do Qwen3.5 com enable_thinking=False:
  <|im_start|>system\n...<|im_end|>\n<|im_start|>user\n...<|im_end|>\n
  ... <|im_start|>assistant\n<think>\n\n</think>\n\n{resposta}<|im_end|>\n
Loss só nos tokens das falas do assistant.

uso:
  python -I -X utf8 train/train_lora.py --smoke            # 20 passos, seq 512 (teste de memória/kernels)
  python -I -X utf8 train/train_lora.py                    # treino completo (placa de 12 GB: 4 bits, 1 exemplo por vez)
  opções: --backend unsloth|hf  --seq 2048  --epochs 1  --resume

GPU grande (alugada): modelo inteiro em bf16 e lotes por orçamento de tokens, com o dataset já
tokenizado por train/tokenizar.py:
  python -I -X utf8 train/train_lora.py --size 9B --sem-4bit --tokens-lote 16000 --bench 30   # mede tokens/s
  python -I -X utf8 train/train_lora.py --size 9B --sem-4bit --tokens-lote 16000 --resume
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "models" / "base"
DATA = ROOT / "data"
CKPT = ROOT / "checkpoints"
ADAPTER = ROOT / "models" / "adapter"

import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # para importar tokenizar.py

THINK_EMPTY = "<think>\n\n</think>\n\n"


def encode(tok, messages, max_len):
    """Tokeniza a conversa; labels = -100 fora das falas do assistant. Trunca o contexto pela esquerda."""
    last_user = max(i for i, m in enumerate(messages) if m["role"] == "user")
    pieces = []  # (ids, train?)
    for i, m in enumerate(messages):
        head = f"<|im_start|>{m['role']}\n"
        if m["role"] == "assistant" and i > last_user:
            head += THINK_EMPTY
        pieces.append((tok(head, add_special_tokens=False)["input_ids"], False))
        body = tok(m["content"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        pieces.append((body, m["role"] == "assistant"))
        pieces.append((tok("\n", add_special_tokens=False)["input_ids"], False))
    ids, labels = [], []
    for p, train in pieces:
        ids += p
        labels += p if train else [-100] * len(p)
    if len(ids) > max_len:
        # mantém o system (primeiros tokens) e o final da conversa
        sys_len = len(pieces[0][0]) + len(pieces[1][0]) + len(pieces[2][0])
        keep_tail = max_len - sys_len
        ids = ids[:sys_len] + ids[-keep_tail:]
        labels = labels[:sys_len] + labels[-keep_tail:]
    if all(l == -100 for l in labels):
        return None
    # int32 compacto: lista de int do Python gasta ~9x mais RAM (o dataset inteiro não caberia)
    return {"input_ids": np.asarray(ids, dtype=np.int32), "labels": np.asarray(labels, dtype=np.int32)}


def load_split(tok, name, max_len, limit=None):
    out = []
    with open(DATA / f"{name}.jsonl", encoding="utf-8") as f:
        for line in f:
            r = encode(tok, json.loads(line)["messages"], max_len)
            if r:
                out.append(r)
            if limit and len(out) >= limit:
                break
    return out


def carrega_tok(split, limit=None):
    """Exemplos já tokenizados por train/tokenizar.py (visões do .npz, sem copiar); None se não houver."""
    from tokenizar import carrega
    r = carrega(split)
    if r is None:
        return None
    ids, mask, ini, fim = r
    n = len(fim) if not limit else min(limit, len(fim))
    # "mask" em vez de "labels": o Collator monta os labels na hora, sem uma segunda cópia do dataset na RAM
    return [{"input_ids": ids[ini[i]:fim[i]], "mask": mask[ini[i]:fim[i]]} for i in range(n)]


def faz_lotes(tamanhos, orcamento, seed=0):
    """Agrupa exemplos de tamanho parecido em lotes de até `orcamento` tokens (contando o padding).

    Embaralha, ordena por tamanho dentro de blocos de 4096 e corta: um textão de 3 mil tokens vai
    quase sozinho, e respostas curtas vão às dezenas. A ordem dos lotes é embaralhada no fim.
    """
    rng = random.Random(seed)
    idx = list(range(len(tamanhos)))
    rng.shuffle(idx)
    lotes = []
    for b in range(0, len(idx), 4096):
        bloco = sorted(idx[b:b + 4096], key=lambda i: tamanhos[i])
        atual = []
        for i in bloco:  # crescente: o exemplo novo é sempre o maior do lote
            if atual and (len(atual) + 1) * tamanhos[i] > orcamento:
                lotes.append(atual)
                atual = []
            atual.append(i)
        if atual:
            lotes.append(atual)
    rng.shuffle(lotes)
    return lotes


class Lotes:
    """Dataset em que cada item já é um lote inteiro (o Trainer roda com batch_size=1)."""

    def __init__(self, exemplos, lotes):
        self.ex, self.lotes = exemplos, lotes

    def __len__(self):
        return len(self.lotes)

    def __getitem__(self, i):
        return [self.ex[j] for j in self.lotes[i]]


class Collator:
    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, batch):
        import torch
        if batch and isinstance(batch[0], list):  # veio de Lotes: um item = um lote pronto
            batch = [b for lote in batch for b in lote]
        n = max(len(b["input_ids"]) for b in batch)
        ids = torch.full((len(batch), n), self.pad_id, dtype=torch.long)
        lab = torch.full((len(batch), n), -100, dtype=torch.long)
        att = torch.zeros((len(batch), n), dtype=torch.long)
        for i, b in enumerate(batch):
            L = len(b["input_ids"])
            x = np.asarray(b["input_ids"])
            ids[i, :L] = torch.from_numpy(x)
            lab[i, :L] = torch.from_numpy(b["labels"] if "labels" in b else np.where(b["mask"], x, -100))
            att[i, :L] = 1
        return {"input_ids": ids, "labels": lab, "attention_mask": att}


TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj", "in_proj_qkv", "in_proj_z", "out_proj"]


def load_model(backend, seq, BASE=BASE, quatro_bits=True, rank=16, gc="unsloth"):
    import torch
    if backend == "unsloth":
        from unsloth import FastModel
        model, tok = FastModel.from_pretrained(
            str(BASE), max_seq_length=seq, load_in_4bit=quatro_bits, dtype=torch.bfloat16,
            full_finetuning=False,
        )
        tok = getattr(tok, "tokenizer", tok)
        model = FastModel.get_peft_model(
            model, r=rank, lora_alpha=2 * rank, lora_dropout=0.0, target_modules=TARGETS,
            finetune_vision_layers=False, finetune_language_layers=True,
            finetune_attention_modules=True, finetune_mlp_modules=True,
            use_gradient_checkpointing=gc, random_state=0,
        )
        return model, tok
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    tok = AutoTokenizer.from_pretrained(str(BASE))
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                           bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(str(BASE), quantization_config=q, dtype=torch.bfloat16,
                                                 device_map={"": 0})
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, task_type="CAUSAL_LM",
                     target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj|in_proj_qkv|in_proj_z|out_proj)")
    model = get_peft_model(model, cfg)
    return model, tok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--backend", default="unsloth", choices=["unsloth", "hf"])
    ap.add_argument("--seq", type=int, default=3072)  # cabe textão de ~7 mil caracteres + contexto
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--grad-acc", type=int, default=16)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--size", default="9B", help="0.8B, 2B, 4B ou 9B (pasta models/base-<size>; 9B usa models/base)")
    ap.add_argument("--max-samples", type=int, default=None, help="limita exemplos de treino (orçamento de tempo)")
    # GPU grande: sem compressão de 4 bits e com lotes por orçamento de tokens
    ap.add_argument("--sem-4bit", action="store_true", help="carrega o modelo inteiro em bf16 (precisa de VRAM)")
    ap.add_argument("--sem-gc", action="store_true", help="desliga gradient checkpointing (mais rápido, mais VRAM)")
    ap.add_argument("--gc-padrao", action="store_true", help="gradient checkpointing comum do PyTorch em vez do do Unsloth")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--tokens-lote", type=int, default=0, help="tokens por lote, contando padding; 0 = 1 exemplo por vez")
    ap.add_argument("--passos-salva", type=int, default=250, help="avalia e salva checkpoint a cada N passos")
    ap.add_argument("--fase", default="", help="segunda fase: continua o adapter já treinado com os dados de data/<fase>/tok "
                    "e salva em models/adapter[-<size>]-<fase> (ex.: --fase personas)")
    ap.add_argument("--bench", type=int, default=0, help="roda só N passos e mostra tokens/s e pico de VRAM")
    a = ap.parse_args()
    global ADAPTER
    base = BASE if a.size == "9B" else ROOT / "models" / f"base-{a.size}"
    ADAPTER = ROOT / "models" / ("adapter" if a.size == "9B" else f"adapter-{a.size}")
    inicial = None
    if a.fase:
        import tokenizar
        tokenizar.TOK = ROOT / "data" / a.fase / "tok"
        inicial, ADAPTER = ADAPTER, ADAPTER.parent / f"{ADAPTER.name}-{a.fase}"
        assert (inicial / "adapter_model.safetensors").exists(), f"falta o adapter da primeira fase em {inicial}"
        assert (tokenizar.TOK / "train.npz").exists(), f"falta {tokenizar.TOK / 'train.npz'} (rode train/tokenizar.py --dados data/{a.fase})"
    if a.smoke:
        a.seq = min(a.seq, 512)

    import torch
    from transformers import Trainer, TrainingArguments

    t0 = time.time()
    model, tok = load_model(a.backend, a.seq, base, quatro_bits=not a.sem_4bit, rank=a.rank,
                           gc=False if a.sem_gc else True if a.gc_padrao else "unsloth")
    print(f"modelo carregado em {time.time() - t0:.0f}s; VRAM {torch.cuda.memory_allocated() / 2**30:.2f} GiB", flush=True)
    model.print_trainable_parameters() if hasattr(model, "print_trainable_parameters") else None
    if inicial:  # parte dos pesos do LoRA da primeira fase
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file
        r = set_peft_model_state_dict(model, load_file(str(inicial / "adapter_model.safetensors")))
        assert not r.unexpected_keys, r.unexpected_keys[:5]
        soma = sum(float(p.detach().abs().sum()) for n, p in model.named_parameters() if "lora_B" in n)
        assert soma > 0, "os pesos da primeira fase não entraram (lora_B continua zerado)"
        print(f"fase {a.fase}: partindo de {inicial} (|lora_B| = {soma:.1f})", flush=True)

    # train.jsonl já sai embaralhado do dataset/build.py: as primeiras N linhas são uma amostra aleatória.
    # Cortar ANTES de tokenizar evita tokenizar (e guardar na RAM) o arquivo inteiro para usar só um pedaço.
    lim_t, lim_v = (400, 50) if a.smoke else (a.max_samples, 1000)
    train = None if a.smoke else carrega_tok("train", lim_t)  # tokenizado antes (train/tokenizar.py), se houver
    val = None if a.smoke else carrega_tok("val", lim_v)
    if train is None or val is None:
        train = load_split(tok, "train", a.seq, limit=lim_t)
        val = load_split(tok, "val", a.seq, limit=lim_v)
    random.Random(0).shuffle(train)
    ntok = sum(len(x["input_ids"]) for x in train)
    print(f"train: {len(train)} exemplos, {ntok / 1e6:.2f} M tokens; val: {len(val)}", flush=True)
    if a.tokens_lote:  # um passo = um lote de até --tokens-lote tokens (sem acumular gradiente)
        lt = faz_lotes([len(x["input_ids"]) for x in train], a.tokens_lote)
        lv = faz_lotes([len(x["input_ids"]) for x in val], a.tokens_lote)
        print(f"lotes de até {a.tokens_lote} tokens: {len(lt)} de treino (média {len(train) / len(lt):.1f} exemplos), "
              f"{len(lv)} de validação", flush=True)
        train, val = Lotes(train, lt), Lotes(val, lv)
        a.grad_acc = 1

    out = CKPT / ("smoke" if a.smoke else "bench" if a.bench else ("run" if a.size == "9B" else f"run-{a.size}") + (f"-{a.fase}" if a.fase else ""))
    steps_per_epoch = math.ceil(len(train) / a.grad_acc)
    args = TrainingArguments(
        output_dir=str(out),
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=a.grad_acc if not a.smoke else 2,
        num_train_epochs=a.epochs,
        max_steps=20 if a.smoke else (a.bench or -1),
        learning_rate=a.lr,
        lr_scheduler_type="cosine",
        warmup_steps=0 if a.smoke else min(100, steps_per_epoch // 20),
        weight_decay=0.0,
        bf16=True,
        optim="adamw_torch_fused" if a.sem_4bit else "paged_adamw_8bit",
        logging_steps=1 if a.smoke else 10,
        eval_strategy="no" if a.smoke or a.bench else "steps",
        eval_steps=a.passos_salva,
        save_strategy="no" if a.smoke or a.bench else "steps",
        save_steps=a.passos_salva,
        save_total_limit=3,
        gradient_checkpointing=a.backend == "hf",
        dataloader_num_workers=0,
        report_to="none",
        remove_unused_columns=False,
    )
    trainer = Trainer(model=model, args=args, train_dataset=train, eval_dataset=val,
                      data_collator=Collator(tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id))
    t1 = time.time()
    resume = a.resume and any(out.glob("checkpoint-*"))
    trainer.train(resume_from_checkpoint=True if resume else None)
    dt = time.time() - t1
    print(f"treino: {dt:.0f}s, pico VRAM {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB", flush=True)
    if a.bench:
        # tokens reais (sem padding) por segundo, na média do dataset: é o número que dá o tempo total
        passos = len(train) if a.tokens_lote else len(train) / a.grad_acc
        print(f"BENCH {a.size}: {a.bench} passos em {dt:.0f}s; estimativa {ntok / passos * a.bench / dt:.0f} tokens/s, "
              f"época inteira em ~{passos / a.bench * dt / 3600:.1f} h", flush=True)
        return
    if a.smoke:
        steps = 20
        toks = steps * 2 * (ntok / max(1, len(train)))
        print(f"SMOKE OK: ~{toks / dt:.0f} tokens/s", flush=True)
        return
    m = trainer.evaluate()
    print("eval final:", m, flush=True)
    ADAPTER.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(ADAPTER))
    tok.save_pretrained(str(ADAPTER))
    print("adapter salvo em", ADAPTER, flush=True)


if __name__ == "__main__":
    main()
