#!/usr/bin/env python3
"""Generate a one-shot baseline and report pass@k with bootstrap CIs.

The pipeline is deliberately model-agnostic:

    task prompt -> N samples -> extract fenced RTL -> save .sv -> score -> pass@k

The Hugging Face generator is imported lazily, so ``--dry-run`` exercises the
whole pipeline without torch or a model download. A dry run uses the reference
for even samples and the mutant for odd samples; it proves the plumbing, not
the model.

Examples:
    # prove the pipeline (no GPU, no model)
    python scripts/baseline.py --dry-run --n 4 --out runs/dry

    # first real condition
    python scripts/baseline.py \\
        --model Qwen/Qwen2.5-Coder-1.5B-Instruct \\
        --n 20 --temperature 0.2 --out runs/qwen1.5b-t0.2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srl.eval.bootstrap import bootstrap_mean_ci  # noqa: E402
from srl.eval.harness import score_task, summarize  # noqa: E402
from srl.runners.sim import tool_versions  # noqa: E402
from srl.tasks.loader import discover, get  # noqa: E402

CODE_BLOCK = re.compile(r"```(?:systemverilog|verilog|sv)?[ \t]*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    """Return the first fenced code block, or the whole text if there is none."""
    match = CODE_BLOCK.search(text)
    if match:
        return match.group(1).strip() + "\n"
    return text.strip() + "\n"


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _stub(top: str) -> str:
    return f"module {top} (\n  // dry-run stub: the pipeline is under test, not the model\n);\nendmodule\n"


def _dry_run_source(task, index: int) -> str:
    if index % 2 == 0 and task.reference_path is not None:
        return task.reference_path.read_text(encoding="utf-8")
    mutants = sorted((ROOT / "mutants" / task.id).glob("*.sv")) if task.kind == "rtl" else []
    if index % 2 == 1 and mutants:
        return mutants[0].read_text(encoding="utf-8")
    return _stub(task.top_module)


class HFGenerator:
    """Small wrapper around a causal LM; imports torch only when constructed."""

    def __init__(
        self,
        model_name: str,
        *,
        cache_dir: str | None = None,
        quantize: bool = False,
    ) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir)
        kwargs: dict = {"device_map": "auto", "cache_dir": cache_dir}
        if quantize:
            from transformers import BitsAndBytesConfig

            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_quant_type="nf4",
            )
        else:
            kwargs["torch_dtype"] = torch.float16
        self.model = AutoModelForCausalLM.from_pretrained(model_name, **kwargs)
        self.model.eval()

    def sample(
        self,
        prompt: str,
        *,
        temperature: float,
        top_p: float,
        max_new_tokens: int,
        seed: int,
    ) -> str:
        torch = self.torch
        if getattr(self.tokenizer, "chat_template", None):
            text = self.tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
            )
        else:
            text = prompt

        inputs = self.tokenizer(text, return_tensors="pt").to(self.model.device)
        prompt_len = inputs["input_ids"].shape[1]
        torch.manual_seed(seed)
        with torch.no_grad():
            output = self.model.generate(
                **inputs,
                do_sample=temperature > 0,
                temperature=max(temperature, 1e-5),
                top_p=top_p,
                max_new_tokens=max_new_tokens,
                num_return_sequences=1,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        return self.tokenizer.decode(output[0][prompt_len:], skip_special_tokens=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="Hugging Face model id (not needed with --dry-run)")
    parser.add_argument("--n", type=int, default=20, help="samples per task (default: 20)")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--max-new-tokens", type=int, default=768)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--k", default="1,5", help="comma-separated pass@k values")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--tasks", help="comma-separated task ids (default: all RTL tasks)")
    parser.add_argument("--cache-dir", help="Hugging Face cache directory")
    parser.add_argument("--quantize", action="store_true", help="load the model in 4-bit (for 7B on 11 GB)")
    parser.add_argument("--dry-run", action="store_true", help="use reference/mutant sources instead of a model")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.dry_run and not args.model:
        return int(bool(sys.stderr.write("--model is required unless --dry-run is set\n")) or 1)

    ks = tuple(int(part) for part in args.k.split(",") if part.strip())
    tasks = [task for task in discover(ROOT / "tasks") if task.kind == "rtl"]
    if args.tasks:
        wanted = {part.strip() for part in args.tasks.split(",") if part.strip()}
        tasks = [task for task in tasks if task.id in wanted]
    if not tasks:
        sys.stderr.write("no RTL tasks selected\n")
        return 1

    out = args.out
    (out / "samples").mkdir(parents=True, exist_ok=True)

    generator = None
    if not args.dry_run:
        print(f"loading {args.model} ...", flush=True)
        generator = HFGenerator(args.model, cache_dir=args.cache_dir, quantize=args.quantize)

    samples: list[dict] = []
    started = time.perf_counter()
    for task_index, task in enumerate(tasks):
        prompt = task.prompt()
        phash = prompt_hash(prompt)
        for index in range(args.n):
            if args.dry_run:
                raw = _dry_run_source(task, index)
            else:
                assert generator is not None
                raw = generator.sample(
                    prompt,
                    temperature=args.temperature,
                    top_p=args.top_p,
                    max_new_tokens=args.max_new_tokens,
                    seed=args.seed + task_index * 10_000 + index,
                )
            code = extract_code(raw)

            task_dir = out / "samples" / task.id
            task_dir.mkdir(parents=True, exist_ok=True)
            sv_path = task_dir / f"{index:02d}.sv"
            sv_path.write_text(code, encoding="utf-8")
            (task_dir / f"{index:02d}.raw.txt").write_text(raw, encoding="utf-8")

            samples.append(
                {
                    "task_id": task.id,
                    "rtl": str(sv_path),
                    "index": index,
                    "prompt_sha256": phash,
                    "model": "dry-run" if args.dry_run else args.model,
                    "temperature": args.temperature,
                }
            )
        print(f"[{task_index + 1}/{len(tasks)}] {task.id}: {args.n} samples", flush=True)

    samples_path = out / "samples.jsonl"
    samples_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in samples),
        encoding="utf-8",
    )

    scores = []
    for task in tasks:
        candidates = [Path(row["rtl"]) for row in samples if row["task_id"] == task.id]
        scores.append(score_task(get(task.id, ROOT / "tasks"), candidates))

    summary = summarize(scores, ks)
    ci95 = {
        f"pass@{k}": list(bootstrap_mean_ci([score.pass_at(k) for score in scores], seed=args.seed))
        for k in ks
    }
    report = {
        "schema": "srl-baseline-v1",
        "model": "dry-run" if args.dry_run else args.model,
        "temperature": args.temperature,
        "top_p": args.top_p,
        "n": args.n,
        "k": list(ks),
        "seed": args.seed,
        "max_new_tokens": args.max_new_tokens,
        "tools": tool_versions(),
        "summary": summary,
        "ci95": ci95,
        "tasks": [
            {
                "task_id": score.task_id,
                "n": score.n,
                "c": score.c,
                **{f"pass@{k}": score.pass_at(k) for k in ks},
            }
            for score in scores
        ],
        "wall_clock_s": round(time.perf_counter() - started, 3),
    }
    report_path = out / "report.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    print(json.dumps({"summary": summary, "ci95": ci95}, indent=2, sort_keys=True))
    print(f"wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
