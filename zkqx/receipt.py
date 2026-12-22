"""One-frame, designated-verifier experiment. See readme.md for the statement."""
from hashlib import blake2b, sha512
from hmac import compare_digest

from . import primitives as s
from .primitives import require, fixed

domain = b'zkqx/1/'
zero = bytes(32)


def point(p):
    require(len(p) == 32 and p != zero and s.valid(p) == 1)
    return p


def scalar(x):
    require(len(x) == 32 and x != zero)
    require(compare_digest(fixed(s.reduce_scalar, x + zero), x))
    return x


def setup(role, mode):
    require(role in ('send', 'receive') and mode in ('compact', 'bound'))
    public, secret = s.keys()
    if role == 'receive' and mode == 'bound':
        private = fixed(s.random_scalar)
        public += fixed(s.base, private)
        secret += private
    return public, secret


def derive(role, mode, public, secret, peer):
    sending = role == 'send'
    a, b = (public, peer) if sending else (peer, public)
    require(mode in ('bound', 'compact'))
    require(len(a) == 32 and len(b) == (64 if mode == 'bound' else 32))
    require(a != b[:32] and len(secret) == len(public))
    if mode == 'bound':
        point(b[32:])
    associated = domain + mode.encode() + b'/' + a + b
    key, witness_key = s.sessions(sending, public[:32], secret[:32], peer[:32])
    # each endpoint permits exactly one frame under freshly generated keys
    nonce = blake2b(domain + b'nonce/' + associated, digest_size=24).digest()
    return associated, key, nonce, witness_key, b[32:]


def statement(associated, witness_key, wire, message, receiver_point):
    # include the exact transmitted bytes and the recovered cleartext.
    # neither the witness nor its point needs to travel with the proof.
    context = sha512(domain + b'frame/' + associated + wire).digest()
    wide = blake2b(domain + b'recovered/' + context + message,
                   digest_size=64, key=witness_key).digest()
    w = scalar(fixed(s.reduce_scalar, wide))
    points = [fixed(s.base, w)]
    if receiver_point:
        points.append(point(receiver_point))
    return context, points, w


def challenge(context, points, commitments):
    # fixed-length, ordered fields and a domain unique to this group and version
    transcript = domain + b'ristretto255/schnorr/' + bytes([len(points)]) + context
    transcript += b''.join(points) + b''.join(commitments)
    return fixed(s.reduce_scalar, sha512(transcript).digest())


def prove(context, points, witnesses):
    # simultaneous Schnorr proofs with one Fiat-Shamir challenge
    require(len(witnesses) == len(points))
    for x, y in zip(witnesses, points):
        require(compare_digest(fixed(s.base, scalar(x)), point(y)))
    while True:
        randomizers = [fixed(s.random_scalar) for _ in points]
        c = challenge(context, points, [fixed(s.base, r) for r in randomizers])
        responses = [fixed(s.sub, r, fixed(s.mul, c, x))
                     for r, x in zip(randomizers, witnesses)]
        if c != zero and all(z != zero for z in responses):
            return c + b''.join(responses)


def verify(pending, proof):
    require(len(pending) in (96, 128))
    context = pending[:64]
    points = [point(pending[i:i+32]) for i in range(64, len(pending), 32)]
    require(len(proof) == 32*(1+len(points)))
    c = scalar(proof[:32])
    commitments = []
    for i, y in enumerate(points, 1):
        z = scalar(proof[i*32:i*32+32])
        commitments.append(point(fixed(s.add, fixed(s.base, z), fixed(s.scale, c, y))))
    require(compare_digest(c, challenge(context, points, commitments)))


def seal(mode, public, secret, peer, message):
    ad, key, nonce, wk, y = derive('send', mode, public, secret, peer)
    wire = s.wire(True, s.aead(True, message, ad, key, nonce))
    context, points, _ = statement(ad, wk, wire, message, y)
    return wire, context + b''.join(points)


def open_frame(mode, public, secret, peer, wire):
    require(len(wire) >= 16)
    ad, key, nonce, wk, y = derive('receive', mode, public, secret, peer)
    clear = s.aead(False, s.wire(False, wire), ad, key, nonce)
    context, points, w = statement(ad, wk, wire, clear, y)
    witnesses = [w] + ([secret[32:]] if y else [])
    return clear, prove(context, points, witnesses)
