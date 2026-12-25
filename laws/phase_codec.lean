import glean.speak
open glean

/-! closed-world differential phase-toggle stream codec for zkqx.
    written once and forward: phase_frame encodes plain[0..len-1] into wire[0..len-1]
    matching native/phase.c phase_encode, and compiler-generated phase_frame_back
    recovers plain[0..len-1] matching phase_decode bit-for-bit with zero erasure. -/

world zkqx_phase closed where
  registers
    plain[i < 64] : u8
    wire[i < 64]  : u8
    phase[k < 1]  : u32
  fns
    zk_sched(sh) = ((1 << sh) & 170) != 0 ? 1 : 0

/-- reversible differential phase codec over len octets (0 <= len <= 64) -/
law phase_frame(len) of zkqx_phase {
  each i < len {
    each k < 8 {
      let sh = 7 - k
      when zk_sched(sh) == 1 { phase[0] ^= 1 }
      phase[0] ^= (plain[i] >> sh) & 1
      wire[i] ^= phase[0] << sh
    }
  }
  each i < len {
    each k < 8 {
      let sh = 7 - k
      let prev_w = k > 0 ? ((wire[i] >> (sh + 1)) & 1) : (i > 0 ? (wire[i - 1] & 1) : 0)
      plain[i] ^= (((wire[i] >> sh) & 1) ^ prev_w ^ zk_sched(sh)) << sh
    }
  }
  when len > 0 { phase[0] ^= wire[len - 1] & 1 }
}

def main : IO Unit := speak "" zkqx_phase [phase_frame.c]
