from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch

def main():
    model_id = "Oriserve/Whisper-Hindi2Hinglish-Apex"
    print(f"Loading tokenizer and model from: {model_id}")
    try:
        tok = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
        print("Model loaded successfully.")
    except Exception as e:
        print("Error loading model:", repr(e))
        return

    # Simple generation test
    try:
        device = torch.device('cpu')
        model.to(device)
        input_text = "yeh ek test hai"
        print("Input:", input_text)
        inputs = tok(input_text, return_tensors='pt')
        for k,v in inputs.items():
            inputs[k] = v.to(device)
        out = model.generate(**inputs, max_length=64)
        decoded = tok.decode(out[0], skip_special_tokens=True)
        print("Output:", decoded)
    except Exception as e:
        print("Error during generation:", repr(e))

if __name__ == '__main__':
    main()
