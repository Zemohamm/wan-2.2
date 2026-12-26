#!/usr/bin/env python3
"""Wan 2.2 (5B, 3-step FastWan version): text-to-video and image-to-video.

Runs on a free Colab or Kaggle GPU, or on a plain CPU with about 15 GB of RAM.

    python wan22.py "A dark hallway. A red dog collar slides under the door."
    python wan22.py "She slowly turns toward the door." --image mia.png --seconds 3
    python wan22.py --batch shots.json --out clips

shots.json is a list like [{"name": "castle", "prompt": "...", "seconds": 3, "seed": 1}].
A batch loads the model once, skips clips that already exist, and so can be resumed.
Output is a silent H.264 MP4 at 24 fps, 720x1280 for the default vertical shape.
"""

import argparse
import ctypes
import gc
import hashlib
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import torch

REPO = "FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers"
FPS = 24
TEXT_TOKENS = 512

# FastWan was distilled for exactly these three noise levels, without guidance.
SIGMAS = (1.0, 0.757, 0.522, 0.0)

# Generated width x height. Both must be multiples of 32.
SIZES = {
    "small": {"vertical": (480, 832), "wide": (832, 480), "square": (640, 640), "portrait": (544, 672)},
    "hd": {"vertical": (704, 1280), "wide": (1280, 704), "square": (960, 960), "portrait": (832, 1056)},
}
# Final width x height after the last resize and crop.
OUTPUT = {"vertical": (720, 1280), "wide": (1280, 720), "square": (1080, 1080), "portrait": (1080, 1350)}

HERE = Path(__file__).resolve().parent
# If a copy of the model is kept next to this script, use it and never go online for it.
if (HERE / "hf" / "hub" / f"models--{REPO.replace('/', '--')}" / "snapshots").is_dir():
    os.environ.setdefault("HF_HOME", str(HERE / "hf"))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
EMBED_CACHE = Path(os.environ.get("WAN22_CACHE", Path.home() / ".cache" / "wan22"))


def log(message):
    print(message, flush=True)


def free_memory():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:
        pass


def pick_device():
    if torch.cuda.is_available():
        native_bf16 = torch.cuda.is_bf16_supported(including_emulation=False)
        return "cuda", torch.bfloat16 if native_bf16 else torch.float16
    return "cpu", torch.bfloat16


def model_folder():
    local = os.environ.get("WAN22_MODEL")
    if local:
        return Path(local)
    from huggingface_hub import snapshot_download

    wanted = ["tokenizer/*", "text_encoder/*", "transformer/*", "vae/*"]
    return Path(snapshot_download(REPO, allow_patterns=wanted))


def embed_path(prompt):
    return EMBED_CACHE / f"{hashlib.sha256(prompt.encode()).hexdigest()[:24]}.pt"


def encode_prompts(folder, prompts, device):
    """The text encoder is the biggest file, so load it once and keep every result."""
    missing = [prompt for prompt in dict.fromkeys(prompts) if not embed_path(prompt).exists()]
    if missing:
        from transformers import AutoTokenizer, UMT5EncoderModel

        tokenizer = AutoTokenizer.from_pretrained(folder / "tokenizer")
        encoder = UMT5EncoderModel.from_pretrained(
            folder / "text_encoder", dtype=torch.bfloat16, device_map={"": device}
        ).eval()
        EMBED_CACHE.mkdir(parents=True, exist_ok=True)
        for prompt in missing:
            tokens = tokenizer(
                prompt, max_length=TEXT_TOKENS, truncation=True, return_tensors="pt"
            ).to(device)
            states = encoder(**tokens).last_hidden_state[0].float().cpu()
            embeds = torch.zeros(1, TEXT_TOKENS, states.shape[-1])
            embeds[0, : states.shape[0]] = states
            torch.save(embeds, embed_path(prompt))
        del encoder
        free_memory()
    return {prompt: torch.load(embed_path(prompt), weights_only=True) for prompt in prompts}


def load_vae(folder, device, dtype):
    from diffusers import AutoencoderKLWan

    return AutoencoderKLWan.from_pretrained(
        folder / "vae", torch_dtype=dtype, device_map={"": device}
    ).eval()


def latent_stats(config):
    mean = torch.tensor(config["latents_mean"]).view(1, -1, 1, 1, 1)
    std = torch.tensor(config["latents_std"]).view(1, -1, 1, 1, 1)
    return mean, std


def encode_image(folder, path, width, height, device):
    """Turn the start picture into the first latent frame."""
    import numpy as np
    from PIL import Image, ImageOps

    picture = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    picture = ImageOps.fit(picture, (width, height), Image.LANCZOS)
    pixels = torch.from_numpy(np.array(picture)).float() / 127.5 - 1.0
    pixels = pixels.permute(2, 0, 1)[None, :, None]

    vae = load_vae(folder, device, torch.float32)
    latent = vae.encode(pixels.to(device)).latent_dist.mode().float().cpu()
    mean, std = latent_stats(vae.config)
    del vae
    free_memory()
    return (latent - mean) / std


def load_transformer(folder, device, dtype):
    from diffusers import WanTransformer3DModel

    return WanTransformer3DModel.from_pretrained(
        folder / "transformer", torch_dtype=dtype, device_map={"": device}
    ).eval()


def denoise(model, embeds, first_frame, shape, seed, device, dtype):
    embeds = embeds.to(device, dtype)
    generator = torch.Generator("cpu").manual_seed(seed)
    latents = torch.randn(shape, generator=generator)

    keep = torch.ones(1, 1, *shape[2:])
    if first_frame is not None:
        keep[:, :, 0] = 0

    steps = len(SIGMAS) - 1
    for index in range(steps):
        started = time.time()
        sigma, next_sigma = SIGMAS[index], SIGMAS[index + 1]
        if first_frame is not None:
            latents = keep * latents + (1 - keep) * first_frame
            # The start picture is already clean, so its tokens get timestep 0.
            timestep = (keep[0, 0, :, ::2, ::2] * sigma * 1000).flatten()[None]
        else:
            timestep = torch.tensor([sigma * 1000])

        velocity = model(
            hidden_states=latents.to(device, dtype),
            timestep=timestep.to(device),
            encoder_hidden_states=embeds,
            return_dict=False,
        )[0].float().cpu()
        latents = latents - sigma * velocity
        if next_sigma > 0:
            noise = torch.randn(shape, generator=generator)
            latents = (1 - next_sigma) * latents + next_sigma * noise
        log(f"      step {index + 1} of {steps}: {time.time() - started:.0f}s")

    if first_frame is not None:
        latents = keep * latents + (1 - keep) * first_frame
    return latents


def tiny_decoder_folder():
    for folder in (HERE / "src" / "taehv", HERE / "taehv"):
        if (folder / "taehv.py").exists():
            return folder
    target = HERE / "taehv"
    subprocess.run(
        ["git", "clone", "--depth", "1", "https://github.com/madebyollin/taehv.git", str(target)],
        check=True,
    )
    return target


def decode(folder, latents, decoder, device, dtype):
    """Return frames as uint8, shaped frames x height x width x 3."""
    if decoder == "fast":
        source = tiny_decoder_folder()
        sys.path.insert(0, str(source))
        from taehv import TAEHV

        model = TAEHV(str(source / "taew2_2_super.pth")).to(device, dtype).eval()
        video = model.decode_video(
            latents.transpose(1, 2).to(device, dtype), parallel=False, show_progress_bar=False
        )[0]
        video = video.float().cpu().permute(0, 2, 3, 1)
    else:
        vae = load_vae(folder, device, dtype)
        if device == "cuda":
            vae.enable_tiling()
        mean, std = latent_stats(vae.config)
        video = vae.decode((latents * std + mean).to(device, dtype), return_dict=False)[0]
        video = (video[0].float().cpu().permute(1, 2, 3, 0) + 1) / 2
        del vae
    free_memory()
    return (video.clamp(0, 1) * 255).round().byte()


def write_mp4(frames, shape_name, path):
    _, height, width, _ = frames.shape
    out_width, out_height = OUTPUT[shape_name]
    resize = (
        f"scale={out_width}:{out_height}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={out_width}:{out_height}"
    )
    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
        "-vf", resize, "-c:v", "libx264", "-crf", "16", "-preset", "slow",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4", str(path) + ".part",
    ]
    subprocess.run(command, input=frames.contiguous().numpy().tobytes(), check=True)
    # A half-written clip must never look finished to a resumed batch.
    os.replace(str(path) + ".part", path)


def parse_args():
    parser = argparse.ArgumentParser(description="Make video clips with Wan 2.2.")
    parser.add_argument("prompt", nargs="?", help="what happens in the shot")
    parser.add_argument("--batch", help="JSON list of shots, instead of one prompt")
    parser.add_argument("--image", help="start picture to animate, for consistent characters")
    parser.add_argument("--shape", choices=list(OUTPUT), default="vertical")
    parser.add_argument("--size", choices=list(SIZES), default=None, help="default: hd on a GPU, small on a CPU")
    parser.add_argument("--seconds", type=float, default=3.0, help="up to 5")
    parser.add_argument("--seed", type=int, default=None, help="reuse a seed to repeat a clip")
    parser.add_argument("--decoder", choices=["full", "fast"], default=None, help="default: full on a GPU, fast on a CPU")
    parser.add_argument("--out", default=None, help="output .mp4 path, or the folder for a batch")
    args = parser.parse_args()
    if bool(args.prompt) == bool(args.batch):
        parser.error("give either one prompt or --batch")
    if args.batch and not Path(args.batch).is_file():
        parser.error(f"no such file: {args.batch}")
    return args, parser


def plan_shots(args, parser, device):
    """Turn the command line or the batch file into a checked list of shots."""
    if args.batch:
        raw = json.loads(Path(args.batch).read_text())
        folder = Path(args.out or "clips")
    else:
        raw = [{"prompt": args.prompt}]
    shots = []
    for item in raw:
        shot = {
            "image": args.image, "shape": args.shape, "seconds": args.seconds, "seed": args.seed,
            "size": args.size or ("hd" if device == "cuda" else "small"), **item,
        }
        shot["prompt"] = " ".join(shot["prompt"].split())
        if shot["seed"] is None:
            shot["seed"] = random.randrange(2**31)
        if args.batch:
            shot["out"] = folder / f"{shot['name']}_s{shot['seed']}.mp4"
        else:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            shot["out"] = Path(args.out or f"wan22_{stamp}_{shot['seed']}.mp4")
        if not 0.2 <= shot["seconds"] <= 5.1:
            parser.error("seconds must be between 0.2 and 5")
        if shot["image"] and not Path(shot["image"]).is_file():
            parser.error(f"no such picture: {shot['image']}")
        shot["width"], shot["height"] = SIZES[shot["size"]][shot["shape"]]
        shot["latent_frames"] = max(1, round(shot["seconds"] * FPS / 4)) + 1
        shots.append(shot)
    if args.batch:
        todo = [shot for shot in shots if not shot["out"].exists()]
        log(f"{len(todo)} of {len(shots)} clips to make")
        return todo
    return shots


def finish(shot, latents, folder, decoder, device, dtype):
    started = time.time()
    frames = decode(folder, latents, decoder, device, dtype)
    write_mp4(frames, shot["shape"], shot["out"])
    shot["drawing_seconds"] = round(time.time() - started, 1)
    record = {
        "model": REPO, "fps": FPS, "decoder": decoder, "device": device, "frames": len(frames),
        **{key: value for key, value in shot.items() if key not in ("out", "latent_frames")},
    }
    shot["out"].with_suffix(".json").write_text(json.dumps(record, indent=2))
    log(f"Saved {shot['out']}  (motion {shot['motion_seconds']:.0f}s, drawing {shot['drawing_seconds']:.0f}s)")


@torch.inference_mode()
def main():
    args, parser = parse_args()
    device, dtype = pick_device()
    decoder = args.decoder or ("full" if device == "cuda" else "fast")
    shots = plan_shots(args, parser, device)
    if not shots:
        return
    began = time.time()
    for shot in shots:
        shot["out"].parent.mkdir(parents=True, exist_ok=True)

    folder = model_folder()
    log("Reading the prompts")
    embeds = encode_prompts(folder, [shot["prompt"] for shot in shots], device)
    pictures = {}
    for shot in shots:
        if shot["image"]:
            log(f"Reading the start picture {shot['image']}")
            pictures[id(shot)] = encode_image(
                folder, shot["image"], shot["width"], shot["height"], device
            )

    log("Loading the video model")
    model = load_transformer(folder, device, dtype)
    waiting = []
    for number, shot in enumerate(shots, 1):
        started = time.time()
        log(f"[{number}/{len(shots)}] {shot['out'].stem}: {shot['width']}x{shot['height']}, "
            f"{(shot['latent_frames'] - 1) * 4 + 1} frames, seed {shot['seed']}")
        size = (1, 48, shot["latent_frames"], shot["height"] // 16, shot["width"] // 16)
        latents = denoise(
            model, embeds[shot["prompt"]], pictures.get(id(shot)), size, shot["seed"], device, dtype
        )
        shot["motion_seconds"] = round(time.time() - started, 1)
        # The full decoder and the video model do not fit in 15 GB of RAM together.
        if decoder == "fast":
            finish(shot, latents, folder, decoder, device, dtype)
        else:
            waiting.append((shot, latents))
    del model
    free_memory()
    for shot, latents in waiting:
        finish(shot, latents, folder, decoder, device, dtype)
    log(f"All done in {(time.time() - began) / 60:.1f} min")


if __name__ == "__main__":
    main()
