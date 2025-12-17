# load_stable_diffuser_1-5_cpu.py
# Om Shree Ganeshay Namah

import torch
from diffusers import StableDiffusionPipeline, EulerDiscreteScheduler

MODEL_ID = "runwayml/stable-diffusion-v1-5"

print("Loading SD 1.5 (CPU mode, optimized)...")

# Force CPU-compatible dtype
pipe = StableDiffusionPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.float32,
    safety_checker=None,        # remove 1.2GB component
    requires_safety_checker=False,
)

pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config)

# Move to CPU
pipe = pipe.to("cpu")

pipe.save_pretrained("models/sd15_cpu_optimized")

print("✔ SD 1.5 loaded & saved in 'models/sd15_cpu_optimized'")
