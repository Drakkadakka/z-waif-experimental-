#!/usr/bin/env python3
"""
Minimal LoRA training CLI for personal model adapter using the exported JSONL dataset.

Requires: transformers, datasets, peft, accelerate
"""
import argparse
import json
from datasets import load_dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, TrainingArguments, Trainer
from peft import LoraConfig, get_peft_model
from pathlib import Path


def load_jsonl_dataset(path: str):
    return load_dataset('json', data_files={'train': path})


def make_tokenize_fn(tokenizer):
    def _tok(batch):
        texts = []
        for inst, inp, out in zip(batch['instruction'], batch['input'], batch['output']):
            prompt = f"Instruction: {inst}\nInput: {inp}\nAssistant:"
            # Supervised fine-tuning style target (empty output for now)
            texts.append(prompt)
        toks = tokenizer(texts, truncation=True, max_length=1024)
        toks["labels"] = toks["input_ids"].copy()
        return toks
    return _tok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base_model', default='distilgpt2')
    ap.add_argument('--dataset', default='datasets/personal_dataset.jsonl')
    ap.add_argument('--out', default='personal_lora_adapter')
    ap.add_argument('--epochs', type=int, default=1)
    ap.add_argument('--batch', type=int, default=2)
    args = ap.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForCausalLM.from_pretrained(args.base_model)

    lora_cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, bias='none', task_type='CAUSAL_LM')
    model = get_peft_model(model, lora_cfg)

    ds = load_jsonl_dataset(args.dataset)
    tok_fn = make_tokenize_fn(tokenizer)
    ds = ds.map(tok_fn, batched=True, remove_columns=ds['train'].column_names)

    training_args = TrainingArguments(
        output_dir=args.out,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch,
        logging_steps=10,
        save_steps=200,
        save_total_limit=2,
        learning_rate=2e-4,
        fp16=False
    )

    trainer = Trainer(model=model, args=training_args, train_dataset=ds['train'])
    trainer.train()

    Path(args.out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    print(f"Saved LoRA adapter to {args.out}")


if __name__ == '__main__':
    main()


