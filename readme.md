<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/mark-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/mark.svg">
  <img alt="zkqx" src="assets/mark.svg" width="112">
</picture>

# zkqx

**two isolated processes agreed on all 65,536 clock ticks. they exchanged zero application bytes during the run.**

the m1 and ubuntu processes each started with the same 32-byte seed. on the second run, the m1 changed **32,729** of its private choices. the ubuntu trace stayed identical, bit for bit. comparing the two records after each run recovered **all 65,536 choices**. the clock is shared. each new choice stays local until the records meet.

zkqx also gives the sender a way to verify receipt. the file exchange carries the encrypted message forward and a 64-byte or 96-byte proof back.

[clock results](evidence/clock.json) · [local receipt results](evidence/receipt.json) · [lean model](proofs/lean/boundary.lean)

## run

```sh
git clone https://git.colony.technology/zkqx.git
cd zkqx
sh tools/local-clock.sh
make check
make verify
```

the clock demo uses node 20 or later and the bundled [qbit](https://git.colony.technology/qbit) wasm. the file experiment also needs python 3.9 or later, a c11 compiler, make and libsodium with ristretto255. `make verify` adds lean 4.35.0. no package downloads occur inside the experiments.

## a private clock

the pair shares an initial condition. each side uses shake256 to expand the same seed into a schedule of half turns. each process owns one 4,096-byte register with $10^{30}$ logical sites in one 64 kib wasm page. the module has zero imports. there is no wall-clock synchronization. tick 100 means the hundredth transition on each machine.

after initialization, a chooses a local random bit at each logical tick from a fresh private bit string. a sets its offset from the base phase to that bit. b advances the base clock alone. both processes reverse the circuit, check every state byte and commit to their output before comparison. the host stores the test traces, input and comparison snapshots outside the register.

| observation | first run | repeated run |
|---|---:|---:|
| shared schedule ticks | 65,536 | 65,536 |
| local b parity used to guess a’s fresh choice | 32,798 | 32,885 |
| choices recovered by later comparison | 65,536 | 65,536 |
| application bytes between running roles | 0 | 0 |

the experiment isolated two software processes on managed classical computers. the macos sandbox blocked networking. the ubuntu namespace exposed loopback alone and recorded zero packets. a separate management connection provisioned the hosts and collected the sealed traces afterward. the quantum calculation below runs on the state model.

### repeat on two machines

install the same checkout on each host. before separation, generate 32 fresh random bytes once and place identical copies in `.build/seed` on both. keep the file private. use a new output directory each time. the linux invocation requires bubblewrap, a merged /usr and /usr/bin/node. the macos invocation requires sandbox-exec.

```sh
# machine a
sh tools/isolate.sh a .build/a
# machine b
sh tools/isolate.sh b .build/b
```

after both runs have finished, collect both output directories on a comparison host. `node tools/compare.mjs .build/a .build/b` checks the commitments and compares the records. it reads 8,192 bytes per trace plus 8,192 bytes of ground truth from a. the commitments detect changes relative to the recorded values. authenticate their origin separately if that matters to the experiment.

### the quantum control

the silicon clock above uses two local simulators. a separate exact calculation considers the entangled state family from qbit. let $r,s$ label the two branches on each side and $p,q$ be local quarter turns.

$$
c_{rs}=i^{pr+qs+2rs}/2.
$$

adding two to $p$ changes the sign of the second row. the receiver can measure only its own reduced state. for every choice of $p,q$, summing over the unobserved row gives

$$
\rho_b(s,t)=\sum_r c_{rs}\overline{c_{rt}}=\tfrac12 [s=t].
$$

[boundary.lean](proofs/lean/boundary.lean) computes both partial traces using exact integer pairs. it checks the sign change, proves the receiver state is invariant under every sender phase, and shows why a missing reply leaves a dropped message indistinguishable from a lost receipt in this model. the parity counts above measure two runs. the partial trace proves the invariant for every phase in this state family.

## receipt control

this second experiment supplies an explicit channel through files. all test commands run on one computer in separate processes. the clock experiment above never sees these files. the proof controls are experimental and unaudited. use synthetic data.

| mode | public setup | forward frame | reply | one byte including setup |
|---|---:|---:|---:|---:|
| compact | 64 | n + 16 | 64 | 145 |
| bound | 96 | n + 16 | 96 | 209 |

the table gives the measured application bytes for each format. for a plaintext of n bytes, the first exchange takes n + 144 bytes in compact mode or n + 208 bytes in bound mode. the totals include raw setup bytes. a hex display uses two characters per byte. transport framing, software installation and trusted key delivery are separate costs.

```sh
make
d=$(mktemp -d)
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

authenticate both setup records out of band. use fresh keys for every frame, including retries. state files contain private keys. never copy or restore them. keep the pending statement on the sender. the cli consumes one-shot files and refuses overwrites. unlinking files does not guarantee secure deletion. the output and input are plaintext. use a private temporary directory for local trials and remove the test data when finished.

### what a receipt proves

1. the peers generate fresh [libsodium key exchange](https://libsodium.gitbook.io/doc/key_exchange) keys. the associated data binds both ordered public setups, mode and protocol version. one direction supplies the [xchacha20-poly1305](https://libsodium.gitbook.io/doc/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction) key. the nonce derives from the unique setup. the other direction supplies a separate witness key.
2. the native parity codec transports one wire bit per ciphertext bit. each side advances the same public schedule. a additionally toggles for each set ciphertext bit and sends its current parity. b combines that sample with its updated parity and the previous parity difference. encryption supplies confidentiality. the public codec is reversible framing.
3. both sides derive a scalar $w$ from the recovered plaintext and the exact session and frame using keyed blake2b and [ristretto255](https://libsodium.gitbook.io/doc/advanced/point-arithmetic/ristretto) reduction. the sender keeps $wG$ as its expected statement. the receiver authenticates and decrypts before producing a proof. the cli writes the result before releasing the reply.
4. compact mode proves knowledge of the discrete log of $wG$. bound mode also proves knowledge of a separate receiver setup secret $x$ for $xG$. the [schnorr construction](https://www.rfc-editor.org/rfc/rfc8235.html) uses one fiat–shamir challenge over the ordered statement, frame context and fresh commitments. each scalar occupies 32 bytes. the verifier reconstructs commitments from the challenge and responses.

the sender can also produce a compact receipt. the bound form adds proof of receiver key possession under authenticated setup. the proof establishes knowledge of the stated scalars for this session. the reference program enforces the link between decryption and the witness.

the designated verifier can check the receipt locally. the receipt gives a third party no transferable evidence of delivery. hardware identity, durable storage, availability and human attention each require separate evidence. lean checks byte counts and state transitions. independent security review remains pending. use synthetic data.

## sources and mark

the vendored qbit sources and wasm match commit `329028ec896c70eb1674e97bb59c9975f12b9aaa` (canonical rename from `8e954f205bd9f68542c24d9dc7cb5c46ba5e770d`). [phase.c](native/phase.c) uses its single-register abi. [check.py](tools/check.py) exercises both receipt sizes, fresh and repeated sessions, binary recovery, absent replies and rejected inputs.

the mark draws the truth table of `recover`. the top disk is the wire sample, the lower left is the updated local parity and the lower right is the previous difference. the ink covers the three single inputs and the triple intersection. each pair of circles meets at right angles. the centers form an equilateral triangle of side $\sqrt{2}r$. the width fixes $r=377/(2+\sqrt{2})$.
