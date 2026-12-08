"""Day 4 diagnostic: is the adder failure the model or the prompt format?

One sample per prompt style. This is a probe, not a controlled experiment; the
full baseline in ``docs/lab1_baseline.md`` is the measurement.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from baseline import HFGenerator, extract_code  # noqa: E402
from srl.tasks.loader import get  # noqa: E402

MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
task = get("rtl-001-adder", ROOT / "tasks")

prompts = {
    "official": task.prompt(),
    "minimal": (
        "Write a synthesizable SystemVerilog module named adder4 with "
        "input [3:0] a, input [3:0] b, input cin, output [3:0] sum, output cout, "
        "and assign {cout, sum} = a + b + cin. Return only the module."
    ),
    "completion": (
        "Complete this Verilog module. Return only the completed module.\n\n"
        "module adder4(\n"
        "  input  [3:0] a,\n"
        "  input  [3:0] b,\n"
        "  input        cin,\n"
        "  output [3:0] sum,\n"
        "  output       cout\n"
        ");\n"
    ),
}

gen = HFGenerator(MODEL)
for name, prompt in prompts.items():
    raw = gen.sample(prompt, temperature=0.2, top_p=0.95, max_new_tokens=256, seed=1)
    code = extract_code(raw)
    print(f"\n########## {name} ##########")
    print(code)
