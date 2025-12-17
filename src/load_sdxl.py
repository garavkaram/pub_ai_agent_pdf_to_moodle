from diffusers import DiffusionPipeline
import torch

print("Downloading SDXL...")

pipe = DiffusionPipeline.from_pretrained(
    "stabilityai/stable-diffusion-xl-base-1.0",
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
)

pipe.save_pretrained("models/sdxl-base")
print("Saved sdxl-base")

refiner = DiffusionPipeline.from_pretrained(
    "stabilityai/stable-diffusion-xl-refiner-1.0",
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
)

refiner.save_pretrained("models/sdxl-refiner")
print("Saved sdxl-refiner")
