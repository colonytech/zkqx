"""check the lean codec, quantum control and application byte counts."""
import os
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parents[1]
binary = os.environ.get("LEAN_BIN", "lean")
version = subprocess.check_output([binary, "--version"], cwd=root, text=True)
if "version 4.35.0," not in version:
    raise SystemExit("use lean 4.35.0")
required = {
    "bit_recovery", "bit_reencode", "stream_recovery", "stream_reencode",
    "initial_recovery", "one_bit_per_bit", "same_isolated_view",
    "no_local_decoder", "receiver_partial_trace", "sender_partial_trace",
    "private_clock_hidden", "joint_half_turn", "no_confirmation_without_reply",
    "receipt_64", "receipt_96",
}
result = subprocess.run(
    [binary, "-DwarningAsError=true", "proofs/lean/boundary.lean"],
    cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
)
log = result.stdout
if result.returncode or "sorryAx" in log:
    raise SystemExit(log or "lean compilation failed")
for report in re.findall(r"depends on axioms: \[(.*?)\]", log):
    if set(report.split(", ")) - {"propext", "Classical.choice", "Quot.sound"}:
        raise SystemExit("unexpected axioms in " + report)
checked = set(re.findall(
    r"^'zkqx\.([a-z0-9_]+)' (?:depends on axioms|does not depend on any axioms)",
    log, re.MULTILINE,
))
if required - checked:
    raise SystemExit("missing declarations " + ", ".join(sorted(required - checked)))
print(f"checked {len(checked)} lean declarations for the codec, quantum control and byte counts")
