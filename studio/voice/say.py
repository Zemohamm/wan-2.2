"""Natural narration with Chatterbox Nano (MIT), using a stock synthetic reference voice.

    python say.py lines.json out_folder [--voice af_sky] [--takes 3]

lines.json is a list of phrases. Every phrase gets several takes, so the best one can be picked by check.py.
"""
import argparse, json, os, time
from pathlib import Path
import torch, soundfile as sf
from huggingface_hub import snapshot_download
from chatterbox.tts_turbo import ChatterboxTurboTTS
p = argparse.ArgumentParser(); p.add_argument("lines"); p.add_argument("out"); p.add_argument("--voice", default="af_sky")
p.add_argument("--takes", type=int, default=3); p.add_argument("--seed", type=int, default=100); p.add_argument("--temperature", type=float, default=0.8)
p.add_argument("--only", type=int, nargs="*"); p.add_argument("--threads", type=int, default=4)
a = p.parse_args(); torch.set_num_threads(a.threads); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
folder = snapshot_download("ResembleAI/chatterbox-nano", local_files_only=True)
model = ChatterboxTurboTTS.from_local(folder, "cpu", nano=True)
model.prepare_conditionals(str(Path(__file__).parent / f"ref_{a.voice}.wav"))
for i, text in enumerate(json.loads(Path(a.lines).read_text())):
    if a.only and i not in a.only: continue
    for take in range(a.takes):
        torch.manual_seed(a.seed + 97 * i + take); t = time.time()
        wav = model.generate(text, temperature=a.temperature)
        sf.write(out / f"{i:02d}_{take}.wav", wav.squeeze().numpy(), model.sr)
        print(f"{i:02d}_{take}  {wav.shape[-1]/model.sr:5.2f}s audio in {time.time()-t:4.1f}s  {text[:60]}", flush=True)
