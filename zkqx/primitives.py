"""minimal typed bindings to installed libsodium and the local qubit codec."""
import ctypes as ct
from ctypes.util import find_library
from pathlib import Path

root = Path(__file__).resolve().parents[1]
library = find_library("sodium")
if not library:
    for candidate in ("/opt/homebrew/opt/libsodium/lib/libsodium.dylib",
                      "/usr/local/lib/libsodium.dylib"):
        if Path(candidate).exists():
            library = candidate
            break
if not library:
    raise RuntimeError("install libsodium with ristretto255 support")
sodium = ct.CDLL(library)
phase = ct.CDLL(str(root / ".build" / "phase.so"))
ptr, length, size = ct.c_void_p, ct.c_ulonglong, ct.c_size_t
buf = ct.create_string_buffer


def bind(lib, name, arguments, result=ct.c_int):
    f = getattr(lib, name)
    f.argtypes, f.restype = arguments, result
    return f


if bind(sodium, "sodium_init", [])() < 0:
    raise RuntimeError("sodium initialization failed")
keypair = bind(sodium, "crypto_kx_keypair", [ptr, ptr])
client = bind(sodium, "crypto_kx_client_session_keys", [ptr]*5)
server = bind(sodium, "crypto_kx_server_session_keys", [ptr]*5)
encrypt = bind(sodium, "crypto_aead_xchacha20poly1305_ietf_encrypt",
               [ptr, ptr, ptr, length, ptr, length, ptr, ptr, ptr])
decrypt = bind(sodium, "crypto_aead_xchacha20poly1305_ietf_decrypt",
               [ptr, ptr, ptr, ptr, length, ptr, length, ptr, ptr])
random_scalar = bind(sodium, "crypto_core_ristretto255_scalar_random", [ptr], None)
reduce_scalar = bind(sodium, "crypto_core_ristretto255_scalar_reduce", [ptr, ptr], None)
sub = bind(sodium, "crypto_core_ristretto255_scalar_sub", [ptr]*3, None)
mul = bind(sodium, "crypto_core_ristretto255_scalar_mul", [ptr]*3, None)
base = bind(sodium, "crypto_scalarmult_ristretto255_base", [ptr]*2)
scale = bind(sodium, "crypto_scalarmult_ristretto255", [ptr]*3)
add = bind(sodium, "crypto_core_ristretto255_add", [ptr]*3)
valid = bind(sodium, "crypto_core_ristretto255_is_valid_point", [ptr])
pack = bind(phase, "phase_encode", [ptr, size])
unpack = bind(phase, "phase_decode", [ptr, size])


def require(condition):
    if not condition:
        raise ValueError("invalid exchange")


def fixed(f, *args):
    out = buf(32)
    rc = f(out, *args)
    require(rc is None or rc == 0)
    return out.raw


def keys():
    pk, sk = buf(32), buf(32)
    require(keypair(pk, sk) == 0)
    return pk.raw, sk.raw


def sessions(sending, pk, sk, peer):
    require(len(pk) == len(sk) == len(peer) == 32)
    rx, tx = buf(32), buf(32)
    f = client if sending else server
    require(f(rx, tx, pk, sk, peer) == 0)
    return (tx.raw, rx.raw) if sending else (rx.raw, tx.raw)


def aead(sending, data, context, key, nonce):
    require(len(nonce) == 24 and len(key) == 32)
    n = len(data) + (16 if sending else -16)
    require(n >= 0)
    out, used = buf(max(n, 1)), length()
    if sending:
        rc = encrypt(out, ct.byref(used), data, len(data), context, len(context), None, nonce, key)
    else:
        rc = decrypt(out, ct.byref(used), None, data, len(data), context, len(context), nonce, key)
    require(rc == 0 and used.value == n)
    return out.raw[:n]


def wire(sending, data):
    frame = buf(data, len(data))
    require((pack if sending else unpack)(frame, len(data)) == 0)
    return frame.raw
