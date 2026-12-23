# zkqx / pair clock

[protocol](protocol.md) · [recorded runs](../evidence/clock.json) · [lean model](../proofs/lean/boundary.lean)

the m1 and ubuntu processes advanced through 65,536 local ticks with zero application bytes between them. the two machines sealed their traces independently. comparing the traces afterward recovered all 65,536 choices. the processes start with the same 32-byte seed, then the sender chooses one private bit at each tick.

on the second run the sender changed 32,729 choices. the receiver reproduced its first trace bit for bit. the schedule advances locally at both ends. the comparison step needs both records.

## run locally

from the repository root with node 20 or later, run `sh tools/local-clock.sh`. the script uses the bundled qbit wasm.

## a private clock

the pair shares an initial condition. each side uses shake256 to expand the same seed into a schedule of half turns. each process owns one 4,096-byte register with $10^{30}$ logical sites in one 64 kib wasm page. the module has zero imports. there is no wall-clock synchronization. tick 100 means the hundredth transition on each machine.

after initialization, a chooses a local random bit at each logical tick from a fresh private bit string. a sets its offset from the base phase to that bit. b advances the base clock alone. both processes reverse the circuit, check every state byte and commit to their output before comparison. the host stores the test traces, input and comparison snapshots outside the register.

| observation | first run | repeated run |
|---|---:|---:|
| shared schedule ticks | 65,536 | 65,536 |
| local b parity used to guess a’s fresh choice | 32,798 | 32,885 |
| choices recovered by later comparison | 65,536 | 65,536 |
| application bytes between running roles | 0 | 0 |

the experiment isolated two software processes on managed classical computers. the macos sandbox blocked networking. the ubuntu namespace exposed loopback alone and recorded zero packets. a separate management connection provisioned the hosts and collected the sealed traces afterward. the separate quantum calculation below uses the qbit state model.

### repeat on two machines

install the same checkout on each host. before separation, generate 32 fresh random bytes once and place identical copies in `.build/seed` on both. keep the file private. use a new output directory each time. the linux invocation requires bubblewrap, a merged /usr and /usr/bin/node. the macos invocation requires sandbox-exec.

```sh
# machine a
sh tools/isolate.sh a .build/a
# machine b
sh tools/isolate.sh b .build/b
```

after both runs have finished, collect both output directories on a comparison host. `node tools/compare.mjs .build/a .build/b` checks the commitments and compares the records. it reads 8,192 bytes per trace plus 8,192 bytes of ground truth from a. the commitments detect changes relative to the recorded values. authenticate the source of each commitment before relying on it.

### the quantum control

the clock uses two local simulators. a separate exact calculation considers the entangled state family from qbit. let $r,s$ label the two branches on each side and $p,q$ be local quarter turns.

$$
c_{rs}=i^{pr+qs+2rs}/2.
$$

adding two to $p$ changes the sign of the second row. the receiver can measure only its own reduced state. for every choice of $p,q$, summing over the unobserved row gives

$$
\rho_b(s,t)=\sum_r c_{rs}\overline{c_{rt}}=\tfrac12 [s=t].
$$

[boundary.lean](../proofs/lean/boundary.lean) computes both partial traces using exact integer pairs. it checks the sign change, proves the receiver state is invariant under every sender phase, and shows why a missing reply leaves a dropped message indistinguishable from a lost receipt in this model. the parity counts above measure two runs. the partial trace proves the invariant for every phase in this state family.
