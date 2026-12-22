"""End-to-end failure modes: binary payload drift, unexpected wire bytes,
reused setup, delivery replay, session mix-ups, malformed frames, and
confirmation with a missing or invalid receipt. Each role runs in its own
process. The test transfers only public setup, the frame and the receipt.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def cli(command, *args, reject=False):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "zkqx", command, *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    require(result.returncode >= 0 and "Traceback" not in result.stderr,
            f"{command} crashed: {result.stderr}")
    if reject:
        require(result.returncode != 0, f"{command} accepted an invalid exchange")
        if result.stdout.strip():
            require(json.loads(result.stdout).get("status") != "confirmed",
                    f"{command} reported a false confirmation")
        return
    require(result.returncode == 0, f"{command} failed: {result.stderr}")
    if command in ("setup", "verify"):
        return json.loads(result.stdout)


def exercise(mode, root):
    receiver_bytes, receipt_bytes = {"compact": (32, 64), "bound": (64, 96)}[mode]
    seen = set()

    def session(name, message):
        directory = root / name
        directory.mkdir()
        a, b = directory / "sender", directory / "receiver"
        sender = cli("setup", "send", "--state", a, "--mode", mode)["public"]
        receiver = cli("setup", "receive", "--state", b, "--mode", mode)["public"]
        for public, size in ((sender, 32), (receiver, receiver_bytes)):
            raw = bytes.fromhex(public)
            require(len(raw) == size, "setup size drift")
            require(raw[:32] not in seen, "repeated public setup")
            seen.add(raw[:32])
        source, frame, pending = (directory / x for x in ("input", "frame", "pending"))
        source.write_bytes(message)
        seal = ("seal", "--state", a, "--peer", receiver, "--input", source)
        cli(*seal, "--frame", frame, "--pending", pending)
        require(frame.stat().st_size == len(message) + 16, "forward size drift")
        if name == "binary":
            cli(*seal, "--frame", directory / "again", "--pending", directory / "other",
                reject=True)
            require(not (directory / "again").exists(), "reused sender emitted a frame")
        return directory, ("open", "--state", b, "--peer", sender, "--frame", frame)

    def deliver(name, message):
        directory, command = session(name, message)
        output, receipt = directory / "output", directory / "receipt"
        cli(*command, "--output", output, "--receipt", receipt)
        require(output.read_bytes() == message, "payload drift")
        require(receipt.stat().st_size == receipt_bytes, "receipt size drift")
        if name == "binary":
            refuse_frame(directory, command)
        return directory / "pending", receipt

    def refuse_frame(directory, command):
        output, receipt = directory / "rejected", directory / "rejected-receipt"
        cli(*command, "--output", output, "--receipt", receipt, reject=True)
        require(not output.exists() and not receipt.exists(),
                "a rejected frame produced plaintext or a receipt")

    def confirm(pending, receipt, reject=False):
        result = cli("verify", "--pending", pending, "--receipt", receipt, reject=reject)
        if not reject:
            require(result["status"] == "confirmed", "missing confirmation")

    for name, message in (("byte", b"\x00"), ("binary", bytes(range(256)) + b"\xff\x00")):
        pending, receipt = deliver(name, message)
        confirm(pending, receipt)
        confirm(pending, receipt, reject=True)

    # Use fresh pending states so each rejection has a single cause.
    pending, first = deliver("first", b"same payload")
    other, second = deliver("second", b"same payload")
    confirm(pending, second, reject=True)
    confirm(other, first, reject=True)
    pending, receipt = deliver("lost", b"sent")
    receipt.unlink()
    confirm(pending, receipt, reject=True)
    pending, receipt = deliver("short", b"sent")
    receipt.write_bytes(receipt.read_bytes()[:-1])
    confirm(pending, receipt, reject=True)

    for name in ("truncated", "corrupted"):
        directory, command = session(name, b"\x00\xff")
        frame = directory / "frame"
        data = frame.read_bytes()
        frame.write_bytes(data[:1] if name == "truncated" else bytes([data[0] ^ 1]) + data[1:])
        refuse_frame(directory, command)

    return {"mode": mode, "setup_bytes": 32 + receiver_bytes, "receipt_bytes": receipt_bytes,
            "forward_overhead": 16, "binary_roundtrips": 2, "status": "pass"}


if __name__ == "__main__":
    for profile in ("compact", "bound"):
        with tempfile.TemporaryDirectory(prefix="zkqx-check-") as tmp:
            print(json.dumps(exercise(profile, Path(tmp))))
