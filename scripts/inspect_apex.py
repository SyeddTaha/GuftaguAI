from transformers import AutoConfig

model_id = "Oriserve/Whisper-Hindi2Hinglish-Apex"
print(f"Inspecting config for: {model_id}")
config = AutoConfig.from_pretrained(model_id)
print("Config class:", config.__class__)
print("Config keys:")
for k,v in config.to_dict().items():
    print(f"  {k}: {type(v).__name__}")
