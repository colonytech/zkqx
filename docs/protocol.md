# zkqx/1

[zkqx](../readme.md) · [reference implementation](../zkqx/receipt.py) · [command line](../zkqx/__main__.py) · [lean](../proofs/lean/boundary.lean)

one exchange carries one message. the sender keeps a statement about the message it sealed. the receiver reconstructs that statement from the exact frame and the plaintext it recovers. only the proof travels back.

## public records

choose the mode before setup. authenticate the two public records out of band. the order is always sender first, receiver second. the cli accepts public records as hex. all sizes below count raw bytes.

| record | compact | bound |
|---|---|---|
| sender setup | 32-byte exchange key | 32-byte exchange key |
| receiver setup | 32-byte exchange key | 32-byte exchange key followed by a 32-byte receipt point |
| frame | encoded ciphertext and 16-byte tag | encoded ciphertext and 16-byte tag |
| reply | challenge, recovery response | challenge, recovery response, receiver response |

each reply field occupies 32 bytes. the transport preserves frame boundaries. use fresh keys for every frame, including retries.

## phase

the encoder and decoder each initialize one 4,096-byte qbit register per frame. the native schedule toggles on the first, third, fifth and seventh bit of each octet. read the most significant bit first. retain the parity difference across octets.

let $t_i$ be the scheduled turn and $c_i$ the next bit of the authenticated ciphertext, including its tag. initialize $a_0=b_0=d_0=0$.

| operation | state after tick $i$ |
|---|---|
| advance sender | $a_i = a_{i-1} \oplus t_i \oplus c_i$ |
| transmit | $w_i = a_i$ |
| advance receiver | $b_i = b_{i-1} \oplus t_i$ |
| compare | $d_i = w_i \oplus b_i$ |
| recover | $c_i = d_i \oplus d_{i-1}$ |

the scheduled turn occurs twice in the difference. the change in that difference gives the encrypted bit, matching the [three-input mark](primitive.md).

### one octet

| value | bits | hex |
|---|---|---|
| scheduled turns | `10101010` | `aa` |
| codec input | `10110010` | `b2` |
| transmitted parity | `00010000` | `10` |
| receiver parity | `11001100` | `cc` |
| difference | `11011100` | `dc` |
| previous difference | `01101110` | `6e` |
| recovered input | `10110010` | `b2` |

this vector starts at a fresh frame boundary. it exercises the codec alone. authenticated encryption supplies confidentiality and integrity.

## receipt

1. the peers generate fresh [libsodium key exchange](https://libsodium.gitbook.io/doc/key_exchange) keys. the associated data binds both ordered public setups, mode and protocol version. one direction supplies the [xchacha20-poly1305](https://libsodium.gitbook.io/doc/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction) key. the nonce derives from the unique setup. the other direction supplies a separate witness key.
2. the native parity codec transports one wire bit per ciphertext bit. each side advances the same public schedule. the sender also toggles for each set ciphertext bit and sends its current parity. the receiver combines that sample with its updated parity and the previous parity difference. encryption supplies confidentiality. the public codec is reversible framing.
3. both sides derive a scalar $w$ from the recovered plaintext and the exact session and frame using keyed blake2b and [ristretto255](https://libsodium.gitbook.io/doc/advanced/point-arithmetic/ristretto) reduction. the sender keeps $wG$ as its expected statement. the receiver authenticates and decrypts before producing a proof. the cli writes the result before releasing the reply.
4. compact mode proves knowledge of the discrete log of $wG$. bound mode also proves knowledge of a separate receiver setup secret $x$ for $xG$. the [schnorr construction](https://www.rfc-editor.org/rfc/rfc8235.html) uses one fiat–shamir challenge over the ordered statement, frame context and fresh commitments. each scalar occupies 32 bytes. the verifier reconstructs commitments from the challenge and responses.

the sender stores the 64-byte frame context and the expected points in the pending record. compact stores one point. bound stores two. the verifier checks the returned proof against this record without requesting a copy of the message.

## acceptance

| event | observable result |
|---|---|
| sender seals the input | `sealed` and a local pending record |
| receiver authenticates and writes the output, then writes the reply | `recovered` |
| sender verifies the reply | `confirmed` |
| an input is missing or a check fails | `unconfirmed` and a nonzero exit status |

a missing reply leaves two possibilities open. the frame may have been lost, or the receiver may have recovered it and the reply was lost. retry with a fresh setup. keep state files local. the cli consumes each state or pending record on use and refuses to overwrite existing output files.

compact demonstrates knowledge of the recovery scalar, which the sender can also derive. bound also checks possession of the receiver secret under authenticated setup. the reference implementation binds witness generation to recovery. storage, human attention and hardware identity require separate evidence.

## run the exchange

run these commands from the repository root in a private working directory. the two roles use separate state files on one machine. the example passes the public setup records directly between commands. use synthetic data during evaluation.

```sh
make
mkdir -p .build
d=$(mktemp -d .build/exchange.XXXXXXXX) || exit 1
a=$(python3 -m zkqx setup send --state "$d/a" --mode bound)
b=$(python3 -m zkqx setup receive --state "$d/b" --mode bound)
pub() { python3 -c 'import json,sys; print(json.load(sys.stdin)["public"])'; }
printf x > "$d/input"
python3 -m zkqx seal --state "$d/a" --peer "$(echo "$b" | pub)" --input "$d/input" --frame "$d/frame" --pending "$d/pending"
python3 -m zkqx open --state "$d/b" --peer "$(echo "$a" | pub)" --frame "$d/frame" --output "$d/output" --receipt "$d/receipt"
python3 -m zkqx verify --pending "$d/pending" --receipt "$d/receipt"
cmp "$d/input" "$d/output"
wc -c "$d/frame" "$d/receipt"
```

for the one-byte input, expect a 17-byte frame, a 96-byte receipt and `confirmed`. the two public records add 96 bytes. the total is 209 application bytes. compact takes 145. transport headers and authentication of the setup records are separate.

the input and output contain plaintext. state files contain private keys. keep the directory private and discard it after use. file removal alone does not guarantee secure erasure.

## implementation

the vendored qbit sources and wasm match commit `329028ec896c70eb1674e97bb59c9975f12b9aaa` (canonical rename from `8e954f205bd9f68542c24d9dc7cb5c46ba5e770d`). [phase.c](../native/phase.c) uses its single-register abi. [check.py](../tools/check.py) exercises both receipt sizes, fresh and repeated sessions, binary recovery, absent replies and rejected inputs.

the [clock experiment](clock.md) uses a seed-derived schedule and sealed traces to test isolated execution. the exchange uses an explicit frame and a reply. the [lean model](../proofs/lean/boundary.lean) covers state transitions and byte counts. independent review of the cryptographic implementation remains open.
