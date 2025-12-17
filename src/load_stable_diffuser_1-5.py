# load_stable_diffuser_1-5.py
# Om Shree Ganeshay Namah

from diffusers import StableDiffusionPipeline
import torch


model_id = "runwayml/stable-diffusion-v1-5"

print("Downloading stable-diffusion-v1-5...")

pipe = StableDiffusionPipeline.from_pretrained(
    model_id,
    torch_dtype=torch.float16,
).to("cuda" if torch.cuda.is_available() else "cpu")

pipe.save_pretrained("models/stable-diffusion")
print("Saved stable-diffusion")
