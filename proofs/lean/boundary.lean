import Init

/- a public schedule advances two separate parity registers. the wire
   carries one sample of a per ciphertext bit. the quantum control
   below models an ideal linked pair separately. the receipt system
   supplies its own cryptographic assumptions. -/
set_option maxHeartbeats 4000000
namespace zkqx

def sender (a tick c : Bool) : Bool := xor (xor a tick) c

def receiver (b tick : Bool) : Bool := xor b tick

def recover (w b_next prev : Bool) : Bool := xor (xor w b_next) prev

theorem bit_recovery : ∀ a b tick c : Bool,
    recover (sender a tick c) (receiver b tick) (xor a b) = c := by decide

theorem bit_reencode : ∀ a b tick w : Bool,
    sender a tick (recover w (receiver b tick) (xor a b)) = w := by decide

def encode (tick : Nat → Bool) (i : Nat) (a : Bool) : List Bool → List Bool
  | [] => []
  | c :: tail =>
    let w := sender a (tick i) c
    w :: encode tick (i+1) w tail

def decode (tick : Nat → Bool) (i : Nat) (b prev : Bool) : List Bool → List Bool
  | [] => []
  | w :: tail =>
    let b_next := receiver b (tick i)
    recover w b_next prev :: decode tick (i+1) b_next (xor w b_next) tail

theorem stream_recovery (tick : Nat → Bool) (i : Nat) (a b : Bool) (cs : List Bool) :
    decode tick i b (xor a b) (encode tick i a cs) = cs := by
  induction cs generalizing i a b with
  | nil => rfl
  | cons c cs ih =>
    simp only [encode, decode, bit_recovery, ih]

theorem stream_reencode (tick : Nat → Bool) (i : Nat) (a b : Bool) (ws : List Bool) :
    encode tick i a (decode tick i b (xor a b) ws) = ws := by
  induction ws generalizing i a b with
  | nil => rfl
  | cons w ws ih =>
    simp only [decode, encode, bit_reencode, ih]

theorem initial_recovery (tick : Nat → Bool) (cs : List Bool) :
    decode tick 0 false false (encode tick 0 false cs) = cs :=
  stream_recovery tick 0 false false cs

theorem one_bit_per_bit (tick : Nat → Bool) (i : Nat) (a : Bool) (cs : List Bool) :
    (encode tick i a cs).length = cs.length := by
  induction cs generalizing i a with
  | nil => rfl
  | cons c cs ih => simp only [encode, List.length_cons, ih]

-- Advance both endpoints but withhold every wire sample. Only the
-- receiver's local parity trace remains observable at b.
def isolated (tick : Nat → Bool) (i : Nat) (a b : Bool) : List Bool → List Bool
  | [] => []
  | c :: tail =>
    let b_next := receiver b (tick i)
    b_next :: isolated tick (i+1) (sender a (tick i) c) b_next tail

theorem same_isolated_view (tick : Nat → Bool) (i : Nat) (a a' b : Bool)
    (xs ys : List Bool) (h : xs.length = ys.length) :
    isolated tick i a b xs = isolated tick i a' b ys := by
  induction xs generalizing i a a' b ys with
  | nil =>
    cases ys with
    | nil => rfl
    | cons y ys => simp at h
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      have eq : xs.length = ys.length := Nat.succ.inj h
      simp only [isolated]
      exact congrArg (List.cons (receiver b (tick i)))
        (ih (i+1) (sender a (tick i) x) (sender a' (tick i) y)
          (receiver b (tick i)) ys eq)

theorem no_local_decoder (tick : Nat → Bool) (read : List Bool → Bool) :
    ¬ (∀ c : Bool, read (isolated tick 0 false false [c]) = c) := by
  intro h
  have impossible : false = true := (h false).symm.trans (h true)
  cases impossible

-- quantum control. each gaussian integer represents twice the joint
-- amplitude. the rows select a's branch and the columns select b's.
abbrev phase := Fin 4
abbrev gaussian := Int × Int

def amplitude2 (p q : phase) (r s : Bool) : gaussian :=
  let k : phase := (if r then p else 0) + (if s then q else 0) +
                   (if r && s then 2 else 0)
  if k = 0 then (1,0) else if k = 1 then (0,1) else
    if k = 2 then (-1,0) else (0,-1)

def conjugate_product (x y : gaussian) : gaussian :=
  (x.1 * y.1 + x.2 * y.2, x.2 * y.1 - x.1 * y.2)

def add_complex (x y : gaussian) : gaussian := (x.1 + y.1, x.2 + y.2)

-- sum over the unobserved branch. the resulting matrices carry a
-- factor of four because each amplitude above carries a factor of two.
def receiver_density4 (p q : phase) (s t : Bool) : gaussian :=
  add_complex
    (conjugate_product (amplitude2 p q false s) (amplitude2 p q false t))
    (conjugate_product (amplitude2 p q true s) (amplitude2 p q true t))

def sender_density4 (p q : phase) (r u : Bool) : gaussian :=
  add_complex
    (conjugate_product (amplitude2 p q r false) (amplitude2 p q u false))
    (conjugate_product (amplitude2 p q r true) (amplitude2 p q u true))

theorem receiver_partial_trace : ∀ (p q : phase) (s t : Bool),
    receiver_density4 p q s t = if s = t then (2,0) else (0,0) := by
  decide +kernel

theorem sender_partial_trace : ∀ (p q : phase) (r u : Bool),
    sender_density4 p q r u = if r = u then (2,0) else (0,0) := by
  decide +kernel

theorem private_clock_hidden (p p' q : phase) :
    receiver_density4 p q = receiver_density4 p' q := by
  funext s t
  rw [receiver_partial_trace, receiver_partial_trace]

-- a half turn changes the relative sign between the two rows even
-- though the receiver's entire reduced state stays fixed.
theorem joint_half_turn : ∀ (p q : phase) (s : Bool),
    amplitude2 (p+2) q false s = amplitude2 p q false s ∧
    amplitude2 (p+2) q true s =
      (-(amplitude2 p q true s).1, -(amplitude2 p q true s).2) ∧
    amplitude2 (p+2) q true s ≠ amplitude2 p q true s := by
  decide +kernel

-- compare a dropped packet and an accepted packet with a lost receipt.
-- grant the sender its full local density matrix and outbound frame.
-- the receiver may select a different private phase in each world.
theorem no_confirmation_without_reply (outbound : List Bool) (p q0 q1 : phase)
    (read : List Bool → (Bool → Bool → gaussian) → Option (List Bool) → Bool) :
    ¬ (∀ delivered : Bool,
       read outbound (sender_density4 p (if delivered then q1 else q0)) none = delivered) := by
  intro h
  have same : sender_density4 p q0 = sender_density4 p q1 := by
    funext r u
    rw [sender_partial_trace, sender_partial_trace]
  have lost : read outbound (sender_density4 p q0) none = false := h false
  have arrived : read outbound (sender_density4 p q1) none = true := h true
  rw [same] at lost
  have impossible : false = true := lost.symm.trans arrived
  cases impossible

-- counts cover one application exchange and exclude transport headers.
def compact_setup : Nat := 32 + 32
def bound_setup : Nat := 32 + 64
def forward (n : Nat) : Nat := n + 16
def exchange (n receipt : Nat) : Nat := forward n + receipt
def total (n receipt setup : Nat) : Nat := exchange n receipt + setup

theorem receipt_64 (n : Nat) :
    exchange n 64 = n + 80 ∧ total n 64 compact_setup = n + 144 := by
  constructor <;> rfl

theorem receipt_96 (n : Nat) :
    exchange n 96 = n + 112 ∧ total n 96 bound_setup = n + 208 := by
  constructor <;> rfl

#print axioms bit_recovery
#print axioms bit_reencode
#print axioms stream_recovery
#print axioms stream_reencode
#print axioms initial_recovery
#print axioms one_bit_per_bit
#print axioms same_isolated_view
#print axioms no_local_decoder
#print axioms receiver_partial_trace
#print axioms sender_partial_trace
#print axioms private_clock_hidden
#print axioms joint_half_turn
#print axioms no_confirmation_without_reply
#print axioms receipt_64
#print axioms receipt_96
end zkqx
