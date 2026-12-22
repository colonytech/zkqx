"""File control. Each state and pending file is for a single attempt."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys

from . import receipt as protocol
from .primitives import require


def write(path, data):
    # require a new file in a private working directory
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def save(path, kind, mode, data):
    write(path, b'zkqx/1/' + kind.encode() + b'/' + mode.encode() + b'\n' + data)


def consume(path, kind):
    # unlink before using a one-shot state. concurrent consumers fail closed.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        st = os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not st.st_mode & 0o077)
        require(st.st_uid == os.getuid() and st.st_size <= 256)
        header, data = f.read().split(b'\n', 1)
        prefix = b'zkqx/1/' + kind.encode() + b'/'
        require(header in (prefix+b'compact', prefix+b'bound'))
        mode = header[len(prefix):].decode()
        n = 128 if mode == 'bound' else 96
        if kind != 'pending':
            n = 128 if mode == 'bound' and kind == 'receive' else 64
        require(len(data) == n and os.path.samestat(st, os.lstat(path)))
        path.unlink()
        return mode, data


def parse():
    cli = argparse.ArgumentParser(prog='zkqx', description=__doc__)
    commands = cli.add_subparsers(dest='op', required=True)
    gen = commands.add_parser('setup')
    gen.add_argument('role', choices=['send','receive'])
    gen.add_argument('--mode', choices=['compact','bound'], default='bound')
    gen.add_argument('--state', required=True, type=Path)
    for cmd, names in [('seal', ['state','input','frame','pending']),
                       ('open', ['state','frame','output','receipt']),
                       ('verify', ['pending','receipt'])]:
        sub = commands.add_parser(cmd)
        for name in names:
            sub.add_argument('--'+name, required=True, type=Path)
        if cmd != 'verify':
            sub.add_argument('--peer', required=True, help='authenticated peer setup in hex')
    return cli.parse_args()


def main():
    a = parse()
    if a.op == 'setup':
        public, secret = protocol.setup(a.role, a.mode)
        save(a.state, a.role, a.mode, public+secret)
        return dict(status='prepared', mode=a.mode, public=public.hex(), setup_bytes=len(public))
    if a.op == 'verify':
        proof = a.receipt.read_bytes()
        mode, pending = consume(a.pending, 'pending')
        protocol.verify(pending, proof)
        return dict(status='confirmed', mode=mode, receipt_bytes=len(proof))
    peer = bytes.fromhex(a.peer)
    sending = a.op == 'seal'
    data = (a.input if sending else a.frame).read_bytes()
    mode, local = consume(a.state, 'send' if sending else 'receive')
    n = len(local)//2
    params = (mode, local[:n], local[n:], peer, data)
    if sending:
        wire, pending = protocol.seal(*params)
        save(a.pending, 'pending', mode, pending)
        write(a.frame, wire)
        return dict(status='sealed', mode=mode, frame_bytes=len(wire))
    clear, proof = protocol.open_frame(*params)
    write(a.output, clear)
    write(a.receipt, proof)
    return dict(status='recovered', mode=mode, receipt_bytes=len(proof))


if __name__ == '__main__':
    try:
        print(json.dumps(main()))
    except (ValueError, OSError, RuntimeError):
        print(json.dumps(dict(status='unconfirmed')), file=sys.stderr)
        sys.exit(1)
