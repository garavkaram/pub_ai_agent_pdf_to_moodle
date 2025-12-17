from diffusers import DiffusionPipeline
import torch

print("Downloading FLUX.1-schnell...")

pipe = DiffusionPipeline.from_pretrained(
    "black-forest-labs/FLUX.1-schnell",
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
)

pipe.save_pretrained("models/flux-schnell")

print("Saved to models/flux-schnell")
