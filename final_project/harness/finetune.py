r"""Step 6: inspect -> download -> smoke -> train -> export -> existing Ollama harness.

Run from harness/ with the project's venv active. Large files stay in --work-dir.
    python finetune.py inspect --work-dir D:\CMPT983_models
    python finetune.py download --work-dir D:\CMPT983_models
    python finetune.py train --work-dir D:\CMPT983_models --run smoke --smoke
    python finetune.py train --work-dir D:\CMPT983_models --run aml_v1

Training uses the official HF weights; final model evaluation must use Ollama.
No test cases are loaded here. Loss is computed only on assistant completions.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
BASE = "Qwen/Qwen2.5-7B-Instruct"
DEFAULT_DATA = HERE.parent / "training_data" / "train.jsonl"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require_packages():
    packages = ("torch", "transformers", "peft", "accelerate", "bitsandbytes", "safetensors", "huggingface_hub")
    missing = []
    for name in packages:
        try:
            importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
    if missing:
        raise ValueError("Missing packages: " + ", ".join(missing)
                         + ". In the active venv run: python -m pip install -r ../requirements-finetune.txt")


def load_rows(path):
    rows, ids = [], set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        msgs = row["messages"]
        if [m["role"] for m in msgs] != ["system", "user", "assistant"]:
            raise ValueError(f"Line {line_no}: expected system, user, assistant.")
        answer = json.loads(msgs[-1]["content"])
        cid = answer["case_id"]
        if cid in ids or cid.startswith("M"):
            raise ValueError(f"Duplicate or final-test case ID: {cid}")
        ids.add(cid)
        rows.append(row)
    if not rows:
        raise ValueError("Training JSONL is empty.")
    return rows


def tokenize_row(tokenizer, row):
    msgs = row["messages"]
    # Transformers 5 defaults return_dict=True (4.x defaulted to False).
    # Request flat token-ID lists explicitly so len/slicing operate on tokens.
    prefix = tokenizer.apply_chat_template(msgs[:2], tokenize=True, add_generation_prompt=True, return_dict=False)
    full = tokenizer.apply_chat_template(msgs, tokenize=True, add_generation_prompt=False, return_dict=False)
    if not isinstance(prefix, list) or not isinstance(full, list) or not all(isinstance(x, int) for x in prefix + full):
        raise ValueError("Tokenizer did not return flat token-ID lists; verify return_dict=False support.")
    if full[:len(prefix)] != prefix or len(full) <= len(prefix):
        raise ValueError("Chat-template prefix is not aligned with the assistant response; refusing incorrect loss masking.")
    return {"input_ids": full, "completion_length": len(full) - len(prefix),
            "case_id": json.loads(msgs[-1]["content"])["case_id"]}


def inspection(args):
    path = args.work_dir / "inspection.json"
    if not path.is_file():
        raise ValueError("Run finetune.py inspect first.")
    info = load_json(path)
    if info["data_sha256"] != sha(args.data):
        raise ValueError("Training data changed since inspection. Run inspect again before starting a new training run.")
    if info["base_model"] != BASE:
        raise ValueError("Inspection uses a different base model.")
    return info


def inspect_data(args):
    require_packages()
    from huggingface_hub import HfApi
    from transformers import AutoTokenizer
    import torch
    args.work_dir.mkdir(parents=True, exist_ok=True)
    revision = HfApi().model_info(BASE).sha
    tokenizer = AutoTokenizer.from_pretrained(BASE, revision=revision, cache_dir=str(args.work_dir / "hf_cache"))
    rows = load_rows(args.data)
    encoded = [tokenize_row(tokenizer, row) for row in rows]
    lengths = sorted(len(r["input_ids"]) for r in encoded)
    maximum = lengths[-1]
    info = {"base_model": BASE, "base_revision": revision, "data_sha256": sha(args.data),
            "cases": len(rows), "prompt_plus_answer_tokens": {"min": lengths[0], "median": lengths[len(lengths)//2], "max": maximum},
            "recommended_max_length": math.ceil(maximum / 256) * 256,
            "max_answer_tokens": max(r["completion_length"] for r in encoded),
            "longest_cases": sorted(({"case_id": r["case_id"], "tokens": len(r["input_ids"]),
                                      "answer_tokens": r["completion_length"]} for r in encoded), key=lambda r: r["tokens"], reverse=True)[:5],
            "gpu_available": torch.cuda.is_available(),
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "gpu_free_GiB": round(torch.cuda.mem_get_info()[0] / 2**30, 1) if torch.cuda.is_available() else None,
            "work_disk_free_GiB": round(shutil.disk_usage(args.work_dir).free / 2**30, 1),
            "loss_scope": "Assistant completion only; prefix checked exactly; no sample truncation."}
    save_json(args.work_dir / "inspection.json", info)
    print(json.dumps(info, indent=2))
    if maximum > args.max_length:
        print(f"NOTE: maximum {maximum} exceeds --max-length {args.max_length}. Increase it to at least {info['recommended_max_length']} before a smoke test; no truncation is allowed.")


def download_base(args):
    require_packages()
    from huggingface_hub import snapshot_download
    info = inspection(args)
    args.work_dir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(args.work_dir).free < 20 * 2**30:
        raise ValueError("The model download needs roughly 15 GB; select a work drive with at least 20 GiB free.")
    path = snapshot_download(BASE, revision=info["base_revision"], cache_dir=str(args.work_dir / "hf_cache"),
                             allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.jinja", "LICENSE*"])
    save_json(args.work_dir / "base_snapshot.json", {"base_model": BASE, "revision": info["base_revision"], "path": str(Path(path).resolve())})
    print(f"Base weights ready: {path}")


def base_snapshot(args):
    info = inspection(args)
    path = args.work_dir / "base_snapshot.json"
    if not path.is_file():
        raise ValueError("Run finetune.py download before loading model weights.")
    saved = load_json(path)
    if saved["revision"] != info["base_revision"] or not Path(saved["path"]).is_dir():
        raise ValueError("Downloaded model revision/path does not match inspection.")
    return Path(saved["path"])


def completion_loss(model, input_ids, completion_length):
    """Keep only completion logits, avoiding the full prompt x vocabulary tensor.

    Predict completion token j from the previous token. Last C+1 logits provide
    positions [P-1, ..., P+C-1]; the final position is discarded before CE.
    """
    import torch
    # Every micro-batch is one unpadded case. Let Qwen use causal attention
    # directly, without constructing an explicit sequence x sequence mask.
    outputs = model(input_ids=input_ids, use_cache=False,
                    logits_to_keep=completion_length + 1)
    logits = outputs.logits[:, :-1, :].contiguous()
    targets = input_ids[:, -completion_length:].contiguous()
    if logits.shape[1] != targets.shape[1]:
        raise ValueError("Completion-logit alignment failed. Verify the installed Transformers/Qwen implementation.")
    return torch.nn.functional.cross_entropy(logits.float().view(-1, logits.shape[-1]), targets.view(-1))


def enable_chunked_mlp(model, chunk_size=1024):
    """Bound feed-forward activation memory without truncating any tokens.

    Qwen's MLP acts independently on each token. Chunking this computation
    preserves attention across the entire case and leaves adapter keys intact.
    Nested checkpoints avoid keeping all chunks' expanded activations at once
    during the decoder layer's checkpoint recomputation in backward.
    """
    import torch
    from torch.utils.checkpoint import checkpoint
    count = 0
    for module in model.modules():
        if module.__class__.__name__ != "Qwen2MLP":
            continue
        original = module.forward

        def forward(hidden_states, _original=original):
            if hidden_states.shape[1] <= chunk_size or not torch.is_grad_enabled():
                return _original(hidden_states)
            return torch.cat([checkpoint(_original, part, use_reentrant=False)
                              for part in hidden_states.split(chunk_size, dim=1)], dim=1)

        module.forward = forward
        count += 1
    if not count:
        raise ValueError("Expected Qwen2MLP modules for token-wise feed-forward chunking.")


def train(args):
    require_packages()
    import torch
    from torch.nn.attention import SDPBackend, sdpa_kernel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, PeftModel
    info, snapshot = inspection(args), base_snapshot(args)
    if not torch.cuda.is_available():
        raise ValueError("CUDA is unavailable in this Python environment.")
    if args.smoke and args.resume:
        raise ValueError("Smoke tests always start from the base; use a new run name.")
    if args.epochs < 1 or args.rank < 1 or args.accumulation < 1 or args.lr <= 0:
        raise ValueError("Epochs, rank, accumulation and learning rate must be positive.")
    run_dir = args.work_dir / "runs" / args.run
    if not args.run or Path(args.run).name != args.run or args.run in (".", ".."):
        raise ValueError("Use a simple run name, not a path.")
    if run_dir.exists() and any(run_dir.iterdir()) and not args.resume:
        raise ValueError("Run already exists. Use --resume or a new --run name; do not overwrite checkpoints.")
    if args.max_length < info["prompt_plus_answer_tokens"]["max"]:
        raise ValueError(f"--max-length must be >= {info['recommended_max_length']}; do not truncate inputs or answers.")
    if args.quantization == "none" and torch.cuda.get_device_properties(0).total_memory < 20 * 2**30:
        raise ValueError("Plain BF16 LoRA is unlikely to fit this <20 GiB GPU. Use --quantization 4bit or a larger GPU.")
    if not torch.cuda.is_bf16_supported():
        raise ValueError("This script expects BF16-capable CUDA hardware.")
    if torch.cuda.mem_get_info()[0] < 8 * 2**30:
        raise ValueError("Less than 8 GiB of GPU memory is free. Stop resident Ollama models (ollama stop qwen2.5:7b) and other GPU workloads first.")
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True)
    encoded = [tokenize_row(tokenizer, row) for row in load_rows(args.data)]
    for row in encoded:
        if len(row["input_ids"]) > args.max_length:
            raise ValueError(f"Overlength training example: {row['case_id']}")
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    init = {"device_map": {"": 0}, "torch_dtype": torch.bfloat16, "attn_implementation": "sdpa", "local_files_only": True}
    if args.quantization == "4bit":
        init["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    model = AutoModelForCausalLM.from_pretrained(snapshot, **init)
    model.config.use_cache = False
    if args.quantization == "4bit":
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                                gradient_checkpointing_kwargs={"use_reentrant": False})
        # PEFT upcasts all non-quantized weights to FP32. Keep normalization in
        # FP32, but restore the two large frozen vocabulary tables to BF16.
        # This also keeps the residual/checkpoint activations in BF16.
        for layer in (model.get_input_embeddings(), model.get_output_embeddings()):
            if any(p.requires_grad for p in layer.parameters()):
                raise ValueError("Vocabulary tables must be frozen before casting to BF16.")
            layer.to(dtype=torch.bfloat16)
        torch.cuda.empty_cache()
    else:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        model.enable_input_require_grads()
    parameters = {"base_model": BASE, "base_revision": info["base_revision"], "data_sha256": info["data_sha256"],
                  "seed": args.seed, "epochs": 1 if args.smoke else args.epochs, "rank": args.rank,
                  "alpha": args.rank * 2, "dropout": 0.05, "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"],
                  "quantization": args.quantization, "micro_batch_size": 1,
                  "attention_backend": "cudnn (math fallback disabled)",
                  "frozen_vocabulary_dtype": "bfloat16",
                  "mlp_chunk_tokens": 1024,
                  "gradient_accumulation": 1 if args.smoke else args.accumulation, "learning_rate": args.lr,
                  "max_length": args.max_length, "smoke": args.smoke,
                  "loss": "Mean assistant-token cross entropy per case, averaged across each accumulated batch.",
                  "eval_policy": "No final-test data loaded; fixed epochs; evaluate the exported model on development cases through Ollama.",
                  "script_sha256": sha(Path(__file__))}
    if args.resume:
        saved = load_json(run_dir / "run.json")
        if saved["parameters"] != parameters:
            raise ValueError("Resume parameters/data/code differ from the saved run. Start a new run instead.")
        model = PeftModel.from_pretrained(model, run_dir / "adapter", is_trainable=True)
    else:
        model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05,
                                                target_modules=parameters["target_modules"], bias="none", task_type="CAUSAL_LM"))
    enable_chunked_mlp(model, parameters["mlp_chunk_tokens"])
    model.print_trainable_parameters()
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.01)
    if args.smoke:
        order = sorted(range(len(encoded)), key=lambda i: len(encoded[i]["input_ids"]))
        samples = [encoded[order[-1]], encoded[order[0]]]
    else:
        samples = encoded
    accumulation, epochs = parameters["gradient_accumulation"], parameters["epochs"]
    total_steps = math.ceil(len(samples) / accumulation) * epochs
    warmup = max(1, math.ceil(total_steps * 0.05))
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda step: min((step + 1) / warmup, max(0, (total_steps - step) / max(1, total_steps - warmup))))
    start_epoch = start_position = steps = 0
    if args.resume:
        state = torch.load(run_dir / "state.pt", map_location="cpu", weights_only=True)
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        start_epoch, start_position, steps = state["epoch"], state["position"], state["steps"]
        torch.set_rng_state(state["torch_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])
    run_dir.mkdir(parents=True, exist_ok=True)
    versions = {k: importlib.metadata.version(k) for k in ("torch", "transformers", "peft", "accelerate", "bitsandbytes", "huggingface_hub")}
    record = {"parameters": parameters, "packages": versions, "gpu": torch.cuda.get_device_name(0), "status": "running",
              "training_cases": len(samples), "case_ids": [r["case_id"] for r in samples]}
    save_json(run_dir / "run.json", record)

    def checkpoint(epoch, position):
        model.save_pretrained(run_dir / "adapter", safe_serialization=True)
        tokenizer.save_pretrained(run_dir / "adapter")
        torch.save({"optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(), "epoch": epoch,
                    "position": position, "steps": steps, "torch_rng": torch.get_rng_state(),
                    "cuda_rng": torch.cuda.get_rng_state_all()}, run_dir / "state.pt")

    model.train()
    print("Attention: cuDNN SDPA; math fallback disabled. Full cases retained; frozen vocabulary tables: BF16.", flush=True)
    torch.cuda.reset_peak_memory_stats()
    t0 = time.monotonic()
    try:
        for epoch in range(start_epoch, epochs):
            order = list(range(len(samples)))
            if not args.smoke:
                random.Random(args.seed + epoch).shuffle(order)
            for position in range(start_position if epoch == start_epoch else 0, len(order), accumulation):
                group = order[position:position + accumulation]
                optimizer.zero_grad(set_to_none=True)
                losses = []
                for index in group:
                    row = samples[index]
                    ids = torch.tensor([row["input_ids"]], device="cuda", dtype=torch.long)
                    # Windows builds may lack Flash Attention. With GQA the
                    # default SDPA dispatcher can select the quadratic math
                    # kernel, requesting >17 GiB for a single long case.
                    # Keep this context active during checkpoint recomputation
                    # in backward too, and fail rather than silently fall back.
                    with sdpa_kernel(SDPBackend.CUDNN_ATTENTION):
                        with torch.autocast("cuda", dtype=torch.bfloat16):
                            loss = completion_loss(model, ids, row["completion_length"])
                        if not torch.isfinite(loss):
                            raise ValueError(f"Non-finite loss on {row['case_id']}")
                        losses.append(float(loss.detach()))
                        (loss / len(group)).backward()
                    del ids, loss
                norm = torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                if not torch.isfinite(norm):
                    raise ValueError("Non-finite adapter gradient norm.")
                optimizer.step()
                scheduler.step()
                steps += 1
                log = {"step": steps, "total_steps": total_steps, "epoch": epoch + 1,
                       "mean_loss": sum(losses) / len(losses), "learning_rate": scheduler.get_last_lr()[0],
                       "peak_GPU_GiB": torch.cuda.max_memory_allocated() / 2**30,
                       "elapsed_seconds": round(time.monotonic() - t0, 2)}
                with (run_dir / "training_log.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(log) + "\n")
                print(json.dumps(log), flush=True)
                if steps % 10 == 0:
                    checkpoint(epoch, position + len(group))
            checkpoint(epoch + 1, 0)
            start_position = 0
        record.update(status="completed", optimizer_steps=steps, peak_GPU_GiB=torch.cuda.max_memory_allocated()/2**30)
        save_json(run_dir / "run.json", record)
    except BaseException:
        record["status"] = "interrupted_or_failed"
        save_json(run_dir / "run.json", record)
        raise
    print(f"{'Smoke test' if args.smoke else 'Training'} complete: {run_dir / 'adapter'}")


def merge_adapter_on_cpu(snapshot, adapter_dir):
    """Merge real BF16 base weights without PEFT's default automatic dispatch."""
    import torch
    from transformers import AutoModelForCausalLM
    from peft import PeftModel

    model = AutoModelForCausalLM.from_pretrained(
        snapshot, dtype=torch.bfloat16, device_map={"": "cpu"},
        low_cpu_mem_usage=True, local_files_only=True)
    # PEFT otherwise defaults to device_map="auto" and can redistribute a CPU
    # base across GPU/CPU, leaving offloaded (meta) tensors after unloading.
    model = PeftModel.from_pretrained(
        model, adapter_dir, device_map={"": "cpu"},
        low_cpu_mem_usage=False, local_files_only=True)
    model = model.merge_and_unload(safe_merge=True)
    invalid = [name for name, value in model.state_dict().items()
               if value.is_meta or value.device.type != "cpu"]
    if invalid:
        raise ValueError("CPU merge left unmaterialized or non-CPU tensors: " + ", ".join(invalid[:5]))
    return model


def export(args):
    require_packages()
    from transformers import AutoTokenizer
    run_dir = args.work_dir / "runs" / args.run
    run = load_json(run_dir / "run.json")
    if run["status"] != "completed" or run["parameters"]["smoke"]:
        raise ValueError("Export requires a completed FULL training run, not the smoke-test adapter.")
    snapshot = base_snapshot(args)
    if run["parameters"]["base_revision"] != inspection(args)["base_revision"]:
        raise ValueError("Base revision differs from the trained adapter.")
    merged = run_dir / "merged"
    f16, q4 = run_dir / "aml-f16.gguf", run_dir / "aml-Q4_K_M.gguf"
    converter = args.llama_cpp / "convert_hf_to_gguf.py"
    if not converter.is_file() or not args.quantizer.is_file():
        raise ValueError("Provide a llama.cpp checkout and an existing llama-quantize executable.")
    if q4.exists() or merged.exists():
        raise ValueError("Export artifacts already exist; inspect them before rerunning export.")
    if shutil.disk_usage(run_dir).free < 40 * 2**30:
        raise ValueError("Export needs space for merged weights and F16/Q4 GGUF files; select a work drive with >=40 GiB free.")
    # Reload the ORIGINAL non-quantized base for merging; never merge into the
    # NF4 training object and silently use that as the evaluation model.
    print("Merging the original BF16 base and AML adapter on CPU (no automatic offload).", flush=True)
    model = merge_adapter_on_cpu(snapshot, run_dir / "adapter")
    model.save_pretrained(merged, safe_serialization=True, max_shard_size="2GB")
    AutoTokenizer.from_pretrained(snapshot, local_files_only=True).save_pretrained(merged)
    del model
    subprocess.run([sys.executable, str(converter), str(merged), "--outfile", str(f16), "--outtype", "f16"], check=True)
    subprocess.run([str(args.quantizer), str(f16), str(q4), "Q4_K_M"], check=True)
    # Reuse the baseline's template/system/stop settings, changing only FROM.
    result = subprocess.run([args.ollama, "show", "qwen2.5:7b", "--modelfile"], check=True, capture_output=True, text=True, encoding="utf-8")
    lines = result.stdout.splitlines()
    from_lines = [i for i, line in enumerate(lines) if line.startswith("FROM ")]
    if len(from_lines) != 1:
        raise ValueError("Could not identify exactly one FROM in baseline Modelfile.")
    lines[from_lines[0]] = 'FROM "' + q4.resolve().as_posix() + '"'
    # Pin the AML model's inference context without changing the baseline tag.
    lines = [line for line in lines if line.strip().split()[:2] != ["PARAMETER", "num_ctx"]]
    lines.append("PARAMETER num_ctx 16384")
    modelfile = run_dir / "Modelfile"
    modelfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run([args.ollama, "create", "qwen2.5-7b-aml", "-f", str(modelfile)], check=True)
    save_json(run_dir / "export.json", {"model": "qwen2.5-7b-aml", "quantization": "Q4_K_M", "context_length": 16384,
                                       "gguf_sha256": sha(q4), "baseline_modelfile_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
                                       "strategy": "Merge LoRA into original BF16 base, convert, quantize, import into Ollama with baseline template."})
    print("Ollama model ready. First run development cases, then freeze settings before the final test.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn in (("inspect", inspect_data), ("download", download_base), ("train", train), ("export", export)):
        p = sub.add_parser(name)
        p.add_argument("--work-dir", required=True, type=Path)
        p.add_argument("--data", type=Path, default=DEFAULT_DATA)
        p.set_defaults(fn=fn)
        if name in ("inspect", "train"):
            p.add_argument("--max-length", type=int, default=8192)
        if name in ("train", "export"):
            p.add_argument("--run", required=True)
        if name == "train":
            p.add_argument("--smoke", action="store_true")
            p.add_argument("--resume", action="store_true")
            p.add_argument("--quantization", choices=("4bit", "none"), default="4bit")
            p.add_argument("--epochs", type=int, default=2)
            p.add_argument("--rank", type=int, default=8)
            p.add_argument("--accumulation", type=int, default=8)
            p.add_argument("--lr", type=float, default=0.0001)
            p.add_argument("--seed", type=int, default=983)
        if name == "export":
            p.add_argument("--llama-cpp", required=True, type=Path)
            p.add_argument("--quantizer", required=True, type=Path)
            p.add_argument("--ollama", default="ollama")
    args = parser.parse_args()
    args.work_dir = args.work_dir.resolve()
    args.data = args.data.resolve()
    # cache_dir alone does not relocate the separate Xet download cache.
    # Set process-local cache locations before importing any HF modules.
    os.environ["HF_HOME"] = str(args.work_dir / "hf_home")
    os.environ["HF_HUB_CACHE"] = str(args.work_dir / "hf_cache")
    os.environ["HF_XET_CACHE"] = str(args.work_dir / "hf_xet")
    try:
        args.fn(args)
    except (ValueError, FileNotFoundError, ImportError) as e:
        parser.exit(1, f"ERROR: {e}\n")


if __name__ == "__main__":
    main()
