# phase_3_generate_image.py
# Om Shree Ganeshay Namah

from diffusers import StableDiffusionPipeline
import torch

pipe = StableDiffusionPipeline.from_pretrained(
    "models/sd15_cpu_optimized",
    torch_dtype=torch.float32
).to("cpu")

prompt = "Mini and her father selling vegetables in a colorful children’s storybook style"

image = pipe(prompt, num_inference_steps=10, guidance_scale=6.5).images[0]

image.save("mini_story.png")
print("Saved mini_story.png")
