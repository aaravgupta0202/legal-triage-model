"""Turn AutoScientist's best-checkpoint.tgz (a LoRA adapter) into full open weights and publish them.

Run in a Kaggle GPU notebook (needs ~16 GB RAM for a 4B model):
  !pip install -q peft huggingface_hub kagglehub
  !python scripts/merge_and_publish.py --tgz best-checkpoint.tgz --base google/gemma-3-4b-it --out ./tuned
  # later, once results are final:
  !python scripts/merge_and_publish.py --out ./tuned --hf-repo <user>/<name> --kaggle-handle <user>/<name>/transformers/v1

Steps: extract -> merge adapter into base (bf16) -> save safetensors + tokenizer -> copy model card
-> optionally push to Hugging Face and Kaggle Models. Tokens: HF_TOKEN env var; Kaggle via kaggle.json / KAGGLE_* env vars.
"""
import argparse
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_adapter_dir(root: Path) -> Path:
    hits = list(root.rglob("adapter_config.json"))
    if not hits:
        raise SystemExit(f"No adapter_config.json under {root}: is this a full-weights checkpoint? Then skip merging.")
    return hits[0].parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tgz", help="AutoScientist checkpoint archive")
    ap.add_argument("--base", help="base model HF id, e.g. google/gemma-3-4b-it")
    ap.add_argument("--out", default="./tuned")
    ap.add_argument("--hf-repo")
    ap.add_argument("--kaggle-handle", help="owner/model-slug/transformers/variation")
    ap.add_argument("--private", action="store_true", help="push to HF as private (test upload)")
    args = ap.parse_args()
    out = Path(args.out)

    if args.tgz:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        work = Path("./_ckpt")
        shutil.rmtree(work, ignore_errors=True)
        with tarfile.open(args.tgz) as t:
            t.extractall(work, filter="data")
        adir = find_adapter_dir(work)
        print("adapter:", adir)
        try:
            base = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16, device_map="cpu")
        except (ValueError, KeyError):  # multimodal Gemma 3 checkpoints
            from transformers import AutoModelForImageTextToText
            base = AutoModelForImageTextToText.from_pretrained(args.base, torch_dtype=torch.bfloat16, device_map="cpu")
        merged = PeftModel.from_pretrained(base, adir).merge_and_unload()
        out.mkdir(parents=True, exist_ok=True)
        merged.save_pretrained(out, safe_serialization=True, max_shard_size="2GB")
        tok_src = adir if (adir / "tokenizer.json").exists() else args.base
        AutoTokenizer.from_pretrained(tok_src).save_pretrained(out)
        shutil.copytree(adir, out / "adapter", dirs_exist_ok=True)  # also publish the raw LoRA adapter
        card = ROOT / "release" / "MODEL_CARD.md"
        if card.exists():
            shutil.copy(card, out / "README.md")
        print("merged model saved to", out)

    if args.hf_repo:
        from huggingface_hub import HfApi

        api = HfApi()
        api.create_repo(args.hf_repo, private=args.private, exist_ok=True)
        api.upload_folder(folder_path=str(out), repo_id=args.hf_repo, commit_message="Release legal triage model")
        print(f"https://huggingface.co/{args.hf_repo}")

    if args.kaggle_handle:
        import kagglehub

        kagglehub.model_upload(args.kaggle_handle, str(out), license_name="Apache 2.0",
                               version_notes="Legal triage model, merged LoRA")
        print("Kaggle upload done:", args.kaggle_handle, "(set license to match the base model in the Kaggle UI)")


if __name__ == "__main__":
    main()
