#!/bin/sh
# Fila de treino no PC (RTX de 12 GB), depois que a máquina alugada perdeu a GPU em 09/12.
# Cada etapa retoma do último checkpoint se o script for chamado de novo, e pula o que já tem resultado.
#   sh train/fila_local.sh            log: logs/fila_local.log e logs/local_<etapa>.log
cd "$(dirname "$0")/.."
PY=".venv/Scripts/python.exe -I -X utf8 -u"
L=logs/fila_local.log
diz() { echo "$(date '+%m-%d %H:%M') $*" | tee -a "$L"; }

fase1() {  # tamanho exemplos tokens-por-lote
  s=$1; min=$(echo "$s" | tr 'B' 'b')
  if [ -f "models/adapter-$s/adapter_model.safetensors" ]; then diz "$s fase 1 já treinada"; else
    diz "começa $s fase 1 ($2 exemplos)"
    $PY train/train_lora.py --size "$s" --sem-4bit --gc-padrao --tokens-lote "$3" --max-samples "$2" --passos-salva 250 --resume >> "logs/local_$s.log" 2>&1
    diz "fim $s fase 1 (exit $?)"
  fi
  [ -f "models/adapter-$s/adapter_model.safetensors" ] || return 1
  [ -f "paragithub/adapters/anaochat-qwen3.5-$min-lora.gguf" ] || {
    .venv/Scripts/python.exe -X utf8 train/export.py --size "$s" >> "logs/local_$s.log" 2>&1 && cp "models/anaochat-qwen3.5-$min-lora.gguf" paragithub/adapters/ && diz "$s exportado"; }
}

fase2() {  # tamanho exemplos tokens-por-lote [opções]
  s=$1; n=$2; lote=$3; shift 3; min=$(echo "$s" | tr 'B' 'b')
  a=models/adapter-$s-personas; [ "$s" = 9B ] && a=models/adapter-personas
  if [ -f "$a/adapter_model.safetensors" ]; then diz "$s personas já treinada"; else
    diz "começa $s personas ($n exemplos)"
    $PY train/train_lora.py --size "$s" --fase personas --gc-padrao --tokens-lote "$lote" --max-samples "$n" --lr 1e-4 --passos-salva 200 --resume "$@" >> "logs/local_$s-personas.log" 2>&1
    diz "fim $s personas (exit $?)"
  fi
  [ -f "$a/adapter_model.safetensors" ] || return 1
  g="models/anaochat-qwen3.5-$min-lora-personas.gguf"
  [ -f "paragithub/adapters/$(basename "$g")" ] || {
    .venv/Scripts/python.exe -X utf8 train/export.py --size "$s" --adapter "$a" --out "$g" >> "logs/local_$s-personas.log" 2>&1 && cp "$g" paragithub/adapters/ && diz "$s personas exportado"; }
}

diz "fila local começa"
fase1 0.8B 100000 12000 && fase2 0.8B 20000 12000 --sem-4bit
fase1 2B 70000 8000 && fase2 2B 20000 8000 --sem-4bit
fase2 4B 20000 6000
fase2 9B 20000 4000
diz "FILA LOCAL PRONTA"
