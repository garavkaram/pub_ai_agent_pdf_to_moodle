#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent D — Local Image Injector (Stable Diffusion v1.5, CPU-friendly)
#
# Usage example:
#   export HF_HOME=~/.cache/huggingface  # optional, if you changed HF cache
#   python src/agent_image_injector_local.py \
#       --index outputs/topic_pages/index.json \
#       --pagedir outputs/topic_pages \
#       --model-dir models/sd15_cpu_optimized \
#       --device cpu \
#       --steps 20
#
# Note: The script expects you already have a CPU-friendly SD-1.5 model saved at models/sd15_cpu_optimized
# (see previous steps you ran). If you used a different folder, pass --model-dir accordingly.

import argparse
import json
import logging
import re
from pathlib import Path
from typing import List, Dict, Any

from PIL import Image
import io
import os
import time
from datetime import datetime

# diffusers
import torch
from diffusers import StableDiffusionPipeline, EulerDiscreteScheduler

# -------------------------
# Logging
# -------------------------
logger = logging.getLogger("agent-image-injector-local")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logger.addHandler(handler)

# -------------------------
# Constants / Regex
# -------------------------
IMAGE_PLACEHOLDER_RE = re.compile(
    r"<!--\s*IMAGE_PLACEHOLDER:\s*(.*?)\s*-->",
    re.IGNORECASE | re.DOTALL
)

# -------------------------
# Pipeline loader (cached)
# -------------------------
_PIPELINE = None

def load_pipeline(model_dir: str, device: str = "cpu"):
    global _PIPELINE
    if _PIPELINE is not None:
        return _PIPELINE

    logger.info(f"Loading Stable Diffusion pipeline from: {model_dir} (device={device})")
    # Use CPU-safe dtype float32 (you already saved sd15_cpu_optimized in float32)
    pipe = StableDiffusionPipeline.from_pretrained(
        model_dir,
        torch_dtype=torch.float32,
        safety_checker=None,          # skip safety checker for offline POC (you can re-enable later)
        requires_safety_checker=False
    )

    # Prefer Euler scheduler for better CPU performance/compatibility
    try:
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config)
    except Exception:
        # fallback to whatever comes with pipeline
        pass

    if device.startswith("cuda") and torch.cuda.is_available():
        pipe = pipe.to(device)
    else:
        pipe = pipe.to("cpu")

    # Enable memory-efficient attention if available (only if pipeline supports it)
    try:
        pipe.enable_xformers_memory_efficient_attention()
    except Exception:
        # ignore if not available
        pass

    _PIPELINE = pipe
    logger.info("Pipeline loaded.")
    return _PIPELINE

# -------------------------
# Image generation
# -------------------------
def generate_image_and_save(
    prompt: str,
    out_path: Path,
    model_dir: str,
    device: str = "cpu",
    steps: int = 20,
    guidance: float = 6.5,
    width: int = 768,
    height: int = 768,
) -> Dict[str, Any]:
    """
    Generate an image for `prompt` and save PNG to out_path.
    Returns metadata dict: {path, prompt, width, height, duration_sec, timestamp}
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.exists() and out_path.stat().st_size > 1000:
        logger.info(f"Skipping generation — file already exists: {out_path.name}")
        return {
            "image_file": out_path.name,
            "path": str(out_path),
            "prompt": prompt,
            "status": "skipped",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

    pipe = load_pipeline(model_dir, device=device)

    logger.info(f"Generating image for prompt: {prompt!r} (steps={steps} guidance={guidance})")
    t0 = time.time()
    # CPU-friendly: keep steps moderate (10-30). For higher quality increase steps.
    try:
        result = pipe(
            prompt,
            num_inference_steps=steps,
            guidance_scale=guidance,
            height=height,
            width=width
        )
    except RuntimeError as e:
        # sometimes CPU memory errors; re-raise with helpful message
        logger.exception("RuntimeError during generation. Try reducing --steps or use a smaller model.")
        raise

    image = result.images[0]
    image.save(out_path, format="PNG")
    duration = time.time() - t0
    logger.info(f"Saved image: {out_path} (took {duration:.1f}s)")

    return {
        "image_file": out_path.name,
        "path": str(out_path),
        "prompt": prompt,
        "status": "generated",
        "duration_sec": round(duration, 2),
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

# -------------------------
# HTML processing
# -------------------------
def process_html_file(
    filepath: Path,
    images_dir: Path,
    model_dir: str,
    device: str,
    steps: int,
    guidance: float,
    width: int,
    height: int,
) -> Dict[str, Any]:
    """
    Read HTML file, find placeholders, generate images, replace placeholders, save HTML.
    Returns metadata for manifest.
    """
    html = filepath.read_text(encoding="utf8")
    placeholders = IMAGE_PLACEHOLDER_RE.findall(html)
    logger.info(f"{filepath.name}: found {len(placeholders)} placeholders")

    replacements = []
    for i, desc in enumerate(placeholders, start=1):
        # create safe filename
        safe = re.sub(r"[^\w\d\-]+", "_", desc.strip().lower())[:80].strip("_")
        img_filename = f"{filepath.stem}_{i}_{safe}.png"
        img_rel = Path("images") / img_filename
        img_path = images_dir / img_filename

        # generate image (or skip if exists)
        try:
            meta = generate_image_and_save(
                prompt=desc,
                out_path=img_path,
                model_dir=model_dir,
                device=device,
                steps=steps,
                guidance=guidance,
                width=width,
                height=height,
            )
        except Exception as e:
            logger.exception(f"Failed to generate image for placeholder: {desc!r}")
            # insert a fallback placeholder visible to teacher
            fallback_html = (
                f'<figure><div style="width:100%;max-width:600px;height:240px;display:flex;'
                f'align-items:center;justify-content:center;border:1px dashed #ccc;color:#666">'
                f'Image placeholder: {desc}</div><figcaption>{desc}</figcaption></figure>'
            )
            html = html.replace(f"<!-- IMAGE_PLACEHOLDER: {desc} -->", fallback_html)
            replacements.append({"placeholder": desc, "status": "failed", "error": str(e)})
            continue

        # embed as relative image tag (Moodle will accept relative paths when uploading files)
        # embed_html = (
            # f'<figure>\n  <img src="{img_rel.as_posix()}" alt="{desc}" '
            # f'style="width:100%;max-width:800px;border-radius:6px;">\n  '
            # f'<figcaption>{desc}</figcaption>\n</figure>'
        # )
        embed_html = f"""
        <div style="
            width: 100%;
            display: flex;
            justify-content: center;
            margin: 1.5rem 0;
        ">
          <div style="
              max-width: 360px;
              background: #fafafa;
              padding: 12px;
              border-radius: 12px;
              box-shadow: 0 4px 10px rgba(0,0,0,0.08);
              text-align: center;
          ">
            <img src="{img_rel.as_posix()}" alt="{desc}" style="
                width: 100%;
                border-radius: 10px;
                display: block;
                margin: 0 auto 8px auto;
            "/>
            <div style="
                font-size: 0.9rem;
                color: #444;
                font-style: italic;
            ">
              {desc}
            </div>
          </div>
        </div>
        """
        
        html = html.replace(f"<!-- IMAGE_PLACEHOLDER: {desc} -->", embed_html)

        replacements.append({
            "placeholder": desc,
            "image_file": img_filename,
            "image_path": str(img_path),
            "meta": meta
        })

    # Save updated HTML
#    filepath.write_text(html, encoding="utf8")
# Save updated HTML to a new file (do not overwrite the original)
    new_file = filepath.with_name(f"{filepath.stem}_with_images{filepath.suffix}")
    new_file.write_text(html, encoding="utf8")
    logger.info(f"Updated HTML saved: {new_file.name}")

    return {
        "file": filepath.name,
        "output_file": new_file.name,
        "placeholders_found": len(placeholders),
        "replacements": replacements,
    }

# -------------------------
# CLI / Main
# -------------------------
def main():
    parser = argparse.ArgumentParser(description="Agent D: Local image injector using Stable Diffusion v1.5")
    parser.add_argument("--index", required=True, help="Path to index.json produced by narrativization agent")
    parser.add_argument("--pagedir", required=True, help="Directory with topic HTML pages (the agent will write images into pagedir/images/)")
    parser.add_argument("--model-dir", default="models/sd15_cpu_optimized", help="Local model dir (SD-1.5 cpu optimized)")
    parser.add_argument("--device", default="cpu", help="Device: 'cpu' or 'cuda' (if CUDA available use 'cuda')")
    parser.add_argument("--steps", default=20, type=int, help="Inference steps (10-30 recommended for CPU)")
    parser.add_argument("--guidance", default=6.5, type=float, help="Guidance scale")
    parser.add_argument("--width", default=256, type=int, help="Image width")
    parser.add_argument("--height", default=256, type=int, help="Image height")
    parser.add_argument("--manifest", default="image_manifest.json", help="Manifest filename to write inside pagedir")
    args = parser.parse_args()

    pagedir = Path(args.pagedir)
    if not pagedir.exists():
        logger.error(f"Pagedir not found: {pagedir}")
        raise SystemExit(1)

    index_path = Path(args.index)
    if not index_path.exists():
        logger.error(f"Index file not found: {index_path}")
        raise SystemExit(1)

    index_data = json.loads(index_path.read_text(encoding="utf8"))
    images_dir = pagedir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    # Load pipeline lazily; the first generation call will load it.
    logger.info("Agent D (local) starting image injection.")
    manifest_entries = []

    for entry in index_data:
        file = entry.get("file")
        if not file:
            continue
        filepath = pagedir / file
        if not filepath.exists():
            logger.warning(f"HTML page missing, skipping: {filepath}")
            continue

        logger.info(f"Processing page: {file}")
        try:
            meta = process_html_file(
                filepath=filepath,
                images_dir=images_dir,
                model_dir=args.model_dir,
                device=args.device,
                steps=args.steps,
                guidance=args.guidance,
                width=args.width,
                height=args.height,
            )
        except Exception as e:
            logger.exception(f"Failed processing {file}: {e}")
            continue

        manifest_entries.append(meta)

    # write manifest into pagedir
    manifest_path = pagedir / args.manifest
    manifest_path.write_text(json.dumps(manifest_entries, indent=2, ensure_ascii=False), encoding="utf8")
    logger.info(f"Image manifest written → {manifest_path}")

    logger.info("Agent D finished.")

if __name__ == "__main__":
    main()
