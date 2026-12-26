#!/bin/bash
# Builds the whole workshop in this folder: two Python setups (about 13 GB) and the models (about 36 GB).
# Safe to run again: finished parts are skipped. Needs Linux, Python 3.12, git, curl, ffmpeg, and Node.js with Playwright.
set -euo pipefail
cd "$(dirname "$0")"
export HF_HOME="$PWD/hf" HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_PROGRESS_BARS=1
fetch() { [ -s "$2" ] || { mkdir -p "$(dirname "$2")"; curl -fsSL --retry 8 --retry-delay 4 --retry-all-errors -C - -o "$2.part" "$1"; mv "$2.part" "$2"; }; }
source_at() { [ -d "src/$1/.git" ] || git clone -q "$2" "src/$1"; git -C "src/$1" checkout -q "$3"; }

echo "1/5 Python setup for pictures, motion and editing"
[ -x venv/bin/python ] || python3.12 -m venv venv
venv/bin/pip install -q -r requirements.txt

echo "2/5 Python setup for voices"
[ -x voice-venv/bin/python ] || python3.12 -m venv voice-venv
voice-venv/bin/pip install -q --upgrade pip wheel "setuptools<81"
voice-venv/bin/pip install -q -r requirements-voice.txt
source_at chatterbox https://github.com/resemble-ai/chatterbox ab55923c27757c90cfcc407baa57dc25a7d25217
source_at kokoro https://github.com/hexgrad/kokoro dfb907a02bba8152ca444717ca5d78747ccb4bec
source_at taehv https://github.com/madebyollin/taehv.git 9055eee0391548d1787938d040a161cbe396bf98
voice-venv/bin/pip install -q --no-deps ./src/chatterbox ./src/kokoro
fetch https://huggingface.co/spacy/en_core_web_sm/resolve/main/en_core_web_sm-any-py3-none-any.whl src/spacy/en_core_web_sm-3.7.1-py3-none-any.whl
voice-venv/bin/pip install -q ./src/spacy/en_core_web_sm-3.7.1-py3-none-any.whl

echo "3/5 Models for motion, voices and speech checks"
venv/bin/python - <<'PY'
from huggingface_hub import snapshot_download as get
get("FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers", allow_patterns=["model_index.json", "tokenizer/*", "text_encoder/*", "transformer/*", "vae/*"])
get("ResembleAI/chatterbox-nano")
get("Systran/faster-whisper-small.en")
get("hexgrad/Kokoro-82M", allow_patterns=["kokoro-v1_0.pth", "config.json"] + [f"voices/{v}.pt" for v in ("af_sky", "af_heart", "af_aoede", "am_michael", "am_puck", "am_fenrir", "am_santa", "bf_emma")])
get("black-forest-labs/FLUX.2-klein-4B", allow_patterns=["model_index.json", "scheduler/*", "tokenizer/*", "transformer/config.json", "text_encoder/config.json", "vae/config.json"])
get("black-forest-labs/FLUX.2-small-decoder", allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"])
PY

echo "4/5 Models for pictures and cutouts"
fetch https://huggingface.co/leejet/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q8_0.gguf image-model/klein-q8.gguf
fetch https://huggingface.co/unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q8_0.gguf image-model/qwen3-q8.gguf
fetch https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx matte-model/isnet-general-use.onnx

echo "5/5 Stock voices"
ls studio/voice/ref_*.wav > /dev/null 2>&1 || voice-venv/bin/python studio/voice/reference.py
echo "Ready. Try: venv/bin/python flux.py examples/donuts/art.json examples/donuts/art"
