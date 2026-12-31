import Arci.Rule

/-! Deterministic parts of steps 10 and 11. These statements also cover
paths of probability zero and strategies which deliberately fail a check. -/
set_option autoImplicit false
namespace Arci

variable {n k : Nat} {B : Type} {M : Menu n B} {p : Plan}

/-- First hypothesis of the frame. Nonnegativity is in the return type. -/
def Bounded (M : Menu n B) (m : Rat) : Prop :=
  ∀ s b, M.legal (offset n m s) b = true →
    ∀ e xs, M.pay (offset n m s) b e xs ≤ 2 * P

theorem P_pos : 0 < P := by decide
theorem S_pos : 0 < S := by decide

theorem errorLimit_ceil (n k a : Nat) : errorLimit n k ≤ a ↔ n * k ≤ 100 * a := by
  unfold errorLimit
  omega

theorem mix_le {t u v : Nat} (ht : t ≤ P) (hu : u ≤ 2 * P) (hv : v ≤ 2 * P) :
    mix t u v ≤ 2 * P := by
  apply Nat.div_le_of_le_mul
  have h := Nat.add_le_add (Nat.mul_le_mul_left (P - t) hu) (Nat.mul_le_mul_left t hv)
  rwa [← Nat.add_mul, Nat.sub_add_cancel ht] at h

theorem reserve_le {c u : Nat} (hc : c ≤ P) (hu : u ≤ 2 * P) :
    reserve c u ≤ 2 * P := by
  have h : (P - c) * u / P ≤ (P - c) * 2 := by
    apply Nat.div_le_of_le_mul
    rw [Nat.mul_comm P, Nat.mul_assoc]
    exact Nat.mul_le_mul_left _ hu
  unfold reserve
  omega

theorem factor_le (bd : Bounded M p.m) (s : Side) (c : Choice B)
    (h : checked M (offset n p.m s) c = true) (e : Order) (xs : Signs n) :
    factor M (offset n p.m s) c e xs ≤ 2 * P := by
  cases c with
  | keep => simp only [factor]; omega
  | bet cash share b second =>
    simp only [checked, Bool.and_eq_true, decide_eq_true_eq] at h
    obtain ⟨⟨⟨_, hc, _, ht⟩, hb⟩, hs⟩ := h
    apply reserve_le (Int.toNat_le.mpr hc)
    cases second with
    | none => exact bd s b hb e xs
    | some v => exact mix_le (Int.toNat_le.mpr ht) (bd s b hb e xs) (bd s v hs e xs)

theorem grow_le (w : Nat) {f : Nat} (hf : f ≤ 2 * P) : grow w f ≤ w * 2 := by
  apply Nat.div_le_of_le_mul
  rw [Nat.mul_comm P, Nat.mul_assoc]
  exact Nat.mul_le_mul_left w hf

theorem checked_side {c : Side → Choice B} (h : ready p M c = true) (s : Side) :
    checked M (offset n p.m s) (c s) = true := by
  cases s
  · exact (Bool.and_eq_true_iff.mp h).1
  · exact (Bool.and_eq_true_iff.mp h).2

theorem bad_choice {c : Side → Choice B} {st : State n} (a : Observed n)
    (active : st.verdict = .running) (bad : ready p M c = false) :
    settle p M c st a = { st with verdict := .error, round := st.round + 1 } := by
  simp [settle, active, bad]

theorem settle_locked (p : Plan) (M : Menu n B) (c : Side → Choice B)
    (st : State n) (a : Observed n) (done : st.verdict ≠ .running) :
    settle p M c st a = st := by
  simp [settle, done]

theorem judge_claim {t lost : Nat} {w : Side → Nat} {s : Side}
    (h : judge n k t lost w = s.claim) : threshold ≤ w s := by
  cases s <;> simp only [judge, Side.claim] at h <;> split at h <;> simp_all
  all_goals split at h <;> simp_all
  all_goals split at h <;> simp_all

theorem replay_congr (p : Plan) (M : Menu n B) (choose : Strategy n B)
    {xs ys : Nat → Observed n} {t : Nat} (same : ∀ j < t, xs j = ys j) :
    replay p M choose xs t = replay p M choose ys t := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [replay, replay, same t (Nat.lt_succ_self t),
      ih fun j hj => same j (Nat.lt_succ_of_lt hj)]

theorem stream_index (xs : Path n k) (t : Fin k) : stream xs t.val = observed (xs t) := by
  simp [stream, t.isLt]

structure Invariant (s : Side) (st : State n) (t : Nat) : Prop where
  time : st.round ≤ t
  upper : st.balance s ≤ 2 ^ st.round * P
  hit : st.verdict = s.claim → threshold ≤ st.balance s

theorem replay_invariant (bd : Bounded M p.m) (choose : Strategy n B)
    (xs : Nat → Observed n) (s : Side) (t : Nat) : Invariant s (replay p M choose xs t) t := by
  induction t with
  | zero =>
    constructor
    · exact Nat.le_refl 0
    · simp [replay, initial]
    · cases s <;> simp [replay, initial, Side.claim]
  | succ t ih =>
    let st := replay p M choose xs t
    let c := choose st.history
    change Invariant s (settle p M c st (xs t)) (t + 1)
    have ht : st.round ≤ t := ih.time
    have hu : st.balance s ≤ 2 ^ st.round * P := ih.upper
    have hd : st.balance s * 2 ≤ 2 ^ (st.round + 1) * P := by
      rw [Nat.pow_succ, Nat.mul_right_comm]
      exact Nat.mul_le_mul_right _ hu
    by_cases active : st.verdict = .running
    · by_cases ok : ready p M c = true
      · rw [settle, if_pos active, if_pos ok]
        refine ⟨Nat.succ_le_succ ht, ?_, fun h => judge_claim h⟩
        exact Nat.le_trans (grow_le _ (factor_le bd s _ (checked_side ok s) _ _)) hd
      · rw [bad_choice _ active (Bool.eq_false_iff.mpr ok)]
        refine ⟨Nat.succ_le_succ ht, Nat.le_trans (show st.balance s ≤ st.balance s * 2 by omega) hd, ?_⟩
        cases s <;> simp [Side.claim]
    · rw [settle_locked _ _ _ _ _ active]
      exact ⟨Nat.le_succ_of_le ht, hu, ih.hit⟩

/-- The recorded round of the first PASS or BLOCK is at least 6.
This also applies to every intermediate replay, before round K. -/
theorem frame_not_before_round_six (bd : Bounded M p.m) (choose : Strategy n B)
    (xs : Nat → Observed n) (s : Side) (t : Nat)
    (win : (replay p M choose xs t).verdict = s.claim) :
    6 ≤ (replay p M choose xs t).round ∧ 6 ≤ t := by
  have h := replay_invariant bd choose xs s t
  suffices 6 ≤ (replay p M choose xs t).round from ⟨this, Nat.le_trans this h.time⟩
  apply Nat.le_of_not_gt
  intro early
  have hpow := Nat.pow_le_pow_right (by decide : 0 < 2) (Nat.le_of_lt_succ early)
  exact (by decide : ¬ threshold ≤ 2 ^ 5 * P)
    (Nat.le_trans (h.hit win) (Nat.le_trans h.upper (Nat.mul_le_mul_right _ hpow)))


def Sign.value : Sign → Int
  | .win => 1
  | .tie => 0
  | .loss => -1

def Side.sign : Side → Int
  | .pass => 1
  | .block => -1

def truth (s : Side) (r : Round n) : Signs n := fun i => grade s (r.truth i)

/-- The report is pointwise obtained by replacing arbitrary signs by losses.
This is stronger than just decreasing the sum of signs. -/
def Hides (report actual : Signs n) : Prop :=
  ∀ i, report i = .loss ∨ report i = actual i

theorem grade_value (s : Side) (a : Pair) : (grade s a).value = s.sign * diff a := by
  obtain ⟨x, y⟩ := a
  cases x <;> cases y <;> cases s <;> decide

theorem seen_hides (s : Side) (r : Round n) : Hides (seen s (observed r)) (truth s r) := by
  intro i
  cases e : r.lost i <;> simp [seen, observed, truth, e]

theorem Hides.le {report actual : Signs n} (h : Hides report actual) (i : Fin n) :
    (report i).value ≤ (actual i).value := by
  rcases h i with e | e
  · rw [e]; cases actual i <;> decide
  · rw [e]; exact Int.le_refl _

end Arci
