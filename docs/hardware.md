# Hardware reality check: RTX 2080 Ti (11 GB)

The 2080 Ti is a Turing TU102 card: 11 GB GDDR6, compute capability **7.5**, FP16 tensor
cores, **no BF16**, no TF32. It is excellent for environment development and small-model
experiments. It is not a training card for 7B GRPO.

## What fits

| Workload | Fits? | Notes |
|---|---|---|
| EDA tools (iverilog, Verilator, Yosys, sby, OpenSTA) | Yes | CPU-bound; GPU irrelevant |
| 1.5B inference, FP16 | Yes | ~3 GB weights + KV cache |
| 7B inference, 4-bit | Yes, tight | ~4.5 GB + 2–4k context; use GPTQ/AWQ or GGUF |
| 13B inference, 4-bit | Borderline | short context only |
| LoRA/QLoRA 1.5B, 2k seq | Yes | batch 1 + grad accumulation + checkpointing |
| QLoRA 3B, 1k seq | Borderline | reduce batch, sequence, or use cloud |
| GRPO 1.5B, group 4–8 | Borderline | generation dominates; use short completions |
| GRPO 7B | No | rent an A100/H100 |

## Software settings that matter on sm_75

- Use **FP16**, not BF16: `fp16=True`, `bf16=False`, and a GradScaler for custom loops.
- **FlashAttention-2 requires Ampere+.** Use `attn_implementation="sdpa"` (memory-efficient
  kernel) or xformers. Do not chase FlashAttention benchmarks on this card.
- `bitsandbytes` 4-bit works on Turing. Paged optimizers help.
- vLLM runs on sm_75 but not every kernel (FP8, Marlin) is available. If a quantized model
  fails, fall back to HF `generate` or `llama.cpp` for local inference.
- Keep sequences short. In code RL, completion length and group size dominate memory.

## Sensible split

| Local (2080 Ti) | Cloud (A100 40 GB / H100) |
|---|---|
| Task development | GRPO / PPO training runs |
| Verifier and reward debugging | Large-scale rollout generation |
| 1.5B smoke tests | 7B+ evaluation |
| Trace inspection | Throughput benchmarks |

Rent by the hour (RunPod, Lambda, Vast). Budget 10–20 h for Lab 6: roughly **$30–80**.
Spot/interruptible instances are fine if you checkpoint.

## Rules of thumb

1. If a step needs more than ~30 minutes of GPU, move it to cloud.
2. Never debug a reward function on a rented GPU. Debug it locally on 20 samples.
3. Measure **cost per solved task**, not tokens per second. That is the number the team
   will care about.
4. A used 3090 (24 GB) is the cheapest meaningful upgrade if you decide to go deeper.
   It is not required for this plan.
