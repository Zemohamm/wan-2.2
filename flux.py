#!/usr/bin/env python3
"""FLUX.2 klein 4B (Apache 2.0): pictures from text, and edits of existing pictures, on a plain CPU.

    python flux.py jobs.json out_folder

jobs.json is a list like [{"name": "before", "prompt": "...", "w": 768, "h": 1344, "seed": 1, "refs": ["a.png"]}].
Finished pictures are skipped, so a batch can be resumed. refs are read from out_folder first, then as paths.
"""
import ctypes, gc, hashlib, json, os, sys, time
from pathlib import Path

os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent / "hf")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
import numpy as np, torch
from PIL import Image

HERE = Path(__file__).resolve().parent
WEIGHTS, CACHE = HERE / "image-model", HERE / "image-model" / "prompts"
REPO, VAE = "black-forest-labs/FLUX.2-klein-4B", "black-forest-labs/FLUX.2-small-decoder"
LAYERS = (9, 18, 27)
torch.set_num_threads(int(os.environ.get("THREADS", 4)))


def local(repo):
    """Folder of a repository that is already downloaded."""
    return str(sorted(Path(os.environ["HF_HOME"]).glob(f"hub/models--{repo.replace('/', '--')}/snapshots/*"))[-1])


def free():
    gc.collect(); ctypes.CDLL("libc.so.6").malloc_trim(0)


def text_encoder(config_dir):
    """Qwen3-4B, read tensor by tensor from the 8-bit file so memory stays low."""
    from accelerate import init_empty_weights
    from gguf import GGUFReader, dequantize
    from transformers import AutoConfig, Qwen3ForCausalLM
    config = AutoConfig.from_pretrained(config_dir)
    config.num_hidden_layers = max(LAYERS) + 1
    if getattr(config, "layer_types", None):
        config.layer_types = config.layer_types[: config.num_hidden_layers]
    with init_empty_weights():
        model = Qwen3ForCausalLM(config)
    names = {"attn_q.": "self_attn.q_proj.", "attn_k.": "self_attn.k_proj.", "attn_v.": "self_attn.v_proj.", "attn_output.": "self_attn.o_proj.", "attn_q_norm.": "self_attn.q_norm.",
             "attn_k_norm.": "self_attn.k_norm.", "ffn_gate.": "mlp.gate_proj.", "ffn_up.": "mlp.up_proj.", "ffn_down.": "mlp.down_proj.", "attn_norm.": "input_layernorm.", "ffn_norm.": "post_attention_layernorm."}
    state = {}
    for part in GGUFReader(WEIGHTS / "qwen3-q8.gguf").tensors:
        name = part.name
        if name.startswith("blk."):
            _, n, rest = name.split(".", 2)
            if int(n) >= config.num_hidden_layers:
                continue
            for a, b in names.items():
                if rest.startswith(a):
                    name = f"model.layers.{n}." + b + rest[len(a):]
        else:
            name = {"token_embd.weight": "model.embed_tokens.weight", "output_norm.weight": "model.norm.weight", "output.weight": "lm_head.weight"}.get(name)
            if name is None:
                continue
        state[name] = torch.from_numpy(np.array(dequantize(part.data, part.tensor_type), dtype=np.float32)).to(torch.bfloat16)
    if "lm_head.weight" not in state:
        state["lm_head.weight"] = state["model.embed_tokens.weight"]
    missing = model.load_state_dict(state, strict=False, assign=True)
    assert not missing.missing_keys, missing.missing_keys[:5]
    model.model.rotary_emb = type(model.model.rotary_emb)(config=config)
    return model.eval()


def small(picture, megapixels):
    """A smaller reference picture is quicker to read and still keeps the character."""
    k = min(1, (megapixels * 1e6 / (picture.width * picture.height)) ** 0.5)
    return picture.resize((round(picture.width * k / 16) * 16, round(picture.height * k / 16) * 16), Image.LANCZOS)


def key(prompt):
    return CACHE / (hashlib.sha256(prompt.encode()).hexdigest()[:20] + ".pt")


@torch.inference_mode()
def main():
    from diffusers import AutoencoderKLFlux2, Flux2KleinPipeline, Flux2Transformer2DModel, FlowMatchEulerDiscreteScheduler
    from gguf import GGUFReader, dequantize
    from transformers import AutoTokenizer
    jobs, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in jobs if not (out / f"{j['name']}.png").exists()]
    if not jobs:
        return print("Nothing left to draw.")
    home, began = local(REPO), time.time()
    scheduler = FlowMatchEulerDiscreteScheduler.from_pretrained(home, subfolder="scheduler")
    tokenizer = AutoTokenizer.from_pretrained(home, subfolder="tokenizer")
    new = [j["prompt"] for j in jobs if not key(j["prompt"]).exists()]
    if new:
        encoder = text_encoder(f"{home}/text_encoder")
        writer = Flux2KleinPipeline(scheduler=scheduler, vae=None, text_encoder=encoder, tokenizer=tokenizer, transformer=None, is_distilled=True)
        for prompt in dict.fromkeys(new):
            embeds = writer.encode_prompt(prompt=prompt, device="cpu", num_images_per_prompt=1, max_sequence_length=512, text_encoder_out_layers=LAYERS)[0]
            torch.save(embeds.to(torch.bfloat16), key(prompt))
        del encoder, writer; free()
        print(f"read {len(new)} prompts in {time.time() - began:.0f}s", flush=True)
    began = time.time()
    weights = {}
    for part in GGUFReader(WEIGHTS / "klein-q8.gguf").tensors:
        weights[part.name] = torch.from_numpy(np.array(dequantize(part.data, part.tensor_type), dtype=np.float32)).to(torch.bfloat16)
    model = Flux2Transformer2DModel.from_single_file(weights, config=home, subfolder="transformer", torch_dtype=torch.bfloat16).eval()
    del weights; free()
    vae = AutoencoderKLFlux2.from_pretrained(local(VAE), torch_dtype=torch.bfloat16)
    pipe = Flux2KleinPipeline(scheduler=scheduler, vae=vae, text_encoder=None, tokenizer=tokenizer, transformer=model, is_distilled=True)
    pipe.set_progress_bar_config(disable=True)
    print(f"model ready in {time.time() - began:.0f}s", flush=True)
    for job in jobs:
        began = time.time()
        refs = [small(Image.open(out / r if (out / r).exists() else r).convert("RGB"), job.get("ref_mp", 0.5)) for r in job.get("refs", [])]
        lap = []
        def tick(pipe, step, when, kw):
            lap.append(time.time()); return kw
        embeds = torch.load(key(job["prompt"]))
        result = pipe(prompt_embeds=embeds, image=refs or None, height=job.get("h", 1344), width=job.get("w", 768), num_inference_steps=job.get("steps", 4), guidance_scale=1.0,
                      generator=torch.Generator().manual_seed(job.get("seed", 1)), callback_on_step_end=tick, output_type="pil")
        (out / f"{job['name']}.png").parent.mkdir(parents=True, exist_ok=True)
        result.images[0].save(out / f"{job['name']}.png")
        print(f"{job['name']}: {time.time() - began:.0f}s  (each step {np.mean(np.diff(lap)) if len(lap) > 1 else 0:.1f}s)", flush=True)
        free()


if __name__ == "__main__":
    main()
