from diffusers import DiffusionPipeline
pipe = DiffusionPipeline.from_pretrained(
    "black-forest-labs/FLUX.1-dev",
    torch_dtype="auto"
)
pipe.save_pretrained("../models/flux-dev")
print("FLUX-dev downloaded to models/flux-dev")
