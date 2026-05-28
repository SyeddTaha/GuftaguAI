from transformers import AutoTokenizer, WhisperForConditionalGeneration
import torch

model_id = "Oriserve/Whisper-Hindi2Hinglish-Apex"
print('Attempting WhisperForConditionalGeneration load for', model_id)
try:
    tok = AutoTokenizer.from_pretrained(model_id)
    model = WhisperForConditionalGeneration.from_pretrained(model_id)
    print('Loaded WhisperForConditionalGeneration and tokenizer')
except Exception as e:
    print('Error loading as WhisperForConditionalGeneration:', repr(e))
    raise

# Try a minimal generation by providing input_ids from tokenizer
try:
    device = torch.device('cpu')
    model.to(device)
    text = 'yeh ek test hai'
    inputs = tok(text, return_tensors='pt')
    for k,v in inputs.items():
        inputs[k] = v.to(device)
    outs = model.generate(**inputs, max_length=64)
    print('Generated:', tok.decode(outs[0], skip_special_tokens=True))
except Exception as e:
    print('Generation error:', repr(e))
