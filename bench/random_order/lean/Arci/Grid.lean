import Arci.Offer
import Arci.Shape

/-!
The two rounded endpoints enclose a real function at every integer argument.
The search needs only a one-sided invariant, with no convergence hypothesis.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def Holds (b : Bounds) (z : ℝ) : Prop := (b.low : ℝ) ≤ P*z ∧ P*z ≤ (b.high : ℝ)

theorem enclose_holds (line : ℕ) (x : ℚ) (z : ℝ)
    (he : (x : ℝ) = P*z) (hz : 0 ≤ z) : Holds (enclose line x) z := by
  have hx := he.symm ▸ mul_nonneg P_real.le hz
  exact ⟨(down_le hx).trans_eq he, he.symm.trans_le (le_up _)⟩

structure Grid (here : ℤ → Bounds) (F : ℝ → ℝ) : Prop where
  shape : Shape F
  holds : ∀ z, Holds (here z) ((F ((z:ℝ)/S)))

variable {here there : ℤ → Bounds} {F G : ℝ → ℝ}

theorem Grid.zero (h : Grid here F) : Holds (here 0) (F 0) := by
  simpa only [Int.cast_zero, zero_div] using h.holds 0

theorem Grid.shift (h : Grid here F) (x : ℤ) :
    Grid (fun z => here (z+x)) (fun u => F (u + (x:ℝ)/S)) :=
  ⟨h.shape.translate _, fun z => by simpa only [Int.cast_add, add_div] using h.holds (z+x)⟩

theorem Grid.ordered (h : Grid here F) (z : ℤ) : (here z).low ≤ (here z).high := by
  exact_mod_cast (h.holds z).1.trans (h.holds z).2

theorem Grid.offer_max (h : Grid here F) (there : ℤ → Bounds) (raw : ℕ) :
    offer here there raw ≤ 2 * P := by
  have hline (v : ℕ) (hv : v ≤ (here 0).low) :
      2 * P * v / ((here 0).high + (there 0).high) ≤ 2*P := by
    have hv' := hv.trans (h.ordered 0)
    apply Nat.div_le_of_le_mul
    rw [mul_comm _ (2 * P)]
    exact Nat.mul_le_mul_left _ (by omega)
  unfold offer
  split
  · exact Nat.zero_le _
  dsimp only
  split
  · omega
  split
  · next hv => exact hline _ hv
  exact min_le_of_right_le (max_le (hline _ le_rfl) (Nat.sub_le _ _))

private theorem step_size {raw high : ℕ} (hp : 0 < (raw-high)*S/P) :
    (((raw-high)*S/P : ℕ) : ℝ) / S ≤ (raw : ℝ)/P - (high : ℝ)/P := by
  have hle : high ≤ raw := by
    by_contra h
    simp [Nat.sub_eq_zero_of_le (le_of_not_ge h)] at hp
  apply (div_le_iff₀ S_real).mpr
  apply (div_money _ (by decide : 0 < P)).trans
  rw [Nat.cast_mul, Nat.cast_sub hle]
  exact le_of_eq (by ring)

theorem Grid.search_ok (h : Grid here F) (raw fuel z : ℕ)
    (hs : F ((z:ℝ)/S) ≤ (raw:ℝ)/P) :
    F ((search here raw fuel z:ℝ)/S) ≤ (raw:ℝ)/P := by
  induction fuel generalizing z with
  | zero => exact hs
  | succ fuel ih =>
    rw [search]
    split
    · exact hs
    · next hp =>
      apply ih
      rw [Nat.cast_add, add_div]
      have hx := step_size (Nat.pos_of_ne_zero hp)
      have ht := (h.holds z).2
      rw [Int.cast_natCast, mul_comm] at ht
      have hh := (le_div_iff₀ P_real).mpr ht
      apply (h.shape.lip (le_add_of_nonneg_right
        (div_nonneg (Nat.cast_nonneg _) S_real.le))).trans
      linarith only [hx,hh]

theorem Grid.baselines (h : Grid here F) (k : Grid there G) :
    (((here 0).low + (there 0).low : ℕ) : ℝ) ≤ P*(F 0 + G 0) ∧
    P*(F 0 + G 0) ≤ (((here 0).high + (there 0).high : ℕ) : ℝ) := by
  rw [Nat.cast_add, Nat.cast_add, mul_add]
  exact ⟨add_le_add h.zero.1 k.zero.1, add_le_add h.zero.2 k.zero.2⟩

theorem Grid.baseline_positive (h : Grid here F) (k : Grid there G)
    (hl : 0 < (here 0).low + (there 0).low) : 0 < F 0 + G 0 := by
  have hh := (show (0:ℝ) < ↑((here 0).low + (there 0).low : ℕ) by exact_mod_cast hl).trans_le
    (h.baselines k).1
  exact pos_of_mul_pos_right hh P_real.le

theorem Grid.line (h : Grid here F) (k : Grid there G) (x : ℕ) :
    ((2*P*x / ((here 0).high + (there 0).high) : ℕ) : ℝ) * (F 0 + G 0) ≤
      2*P*((x:ℝ)/P) := by
  let u := (here 0).high + (there 0).high
  have hh : ((2*P*x / u : ℕ) : ℝ) * u ≤ 2 * P * (x:ℝ) := by
    exact_mod_cast Nat.div_mul_le_self (2*P*x) u
  have ht := mul_le_mul_of_nonneg_left (h.baselines k).2 (Nat.cast_nonneg (2*P*x/u) :
    (0:ℝ) ≤ ↑(2*P*x/u : ℕ))
  apply le_of_mul_le_mul_right _ P_real
  rw [mul_assoc (2*(P:ℝ)), div_mul_cancel₀ _ P_real.ne']
  exact (le_of_eq (by ring : ((2*P*x/u : ℕ):ℝ) * (F 0 + G 0) * P =
    ((2*P*x/u : ℕ):ℝ) * (P * (F 0 + G 0)))).trans (ht.trans hh)


theorem Grid.reflected (h : Grid here F) (k : Grid there G)
    (hl : 0 < (here 0).low + (there 0).low) (z : ℕ) :
    let low := (here 0).low + (there 0).low
    let top := (there (-(z:ℤ))).high
    ((2*P - up (((2*P*top:ℕ):ℚ)/low) : ℕ) : ℝ) * (F 0 + G 0) ≤
      2*P*(F 0 + G 0 - G (-((z:ℝ)/S))) := by
  let low := (here 0).low + (there 0).low
  let top := (there (-(z:ℤ))).high
  let c := up (((2*P*top:ℕ):ℚ)/low)
  change ((2*P-c:ℕ):ℝ) * _ ≤ _
  by_cases hc : c ≤ 2*P
  · have h₁ : 2 * (P:ℝ) * top ≤ (c:ℝ) * low := by
      apply (div_le_iff₀ (by exact_mod_cast hl : (0:ℝ) < low)).mp
      have hu := le_up (((2*P*top:ℕ):ℚ)/low)
      rw [Rat.cast_div, Rat.cast_natCast, Rat.cast_natCast, Nat.cast_mul, Nat.cast_mul,
        Nat.cast_ofNat] at hu
      exact hu
    have h₂ := mul_le_mul_of_nonneg_left (h.baselines k).1 (Nat.cast_nonneg c : (0:ℝ) ≤ c)
    have ht : P * G (-((z:ℝ)/S)) ≤ (top:ℝ) := by
      simpa only [Int.cast_neg, Int.cast_natCast, neg_div] using (k.holds (-(z:ℤ))).2
    have h₃ := mul_le_mul_of_nonneg_left ht (show 0 ≤ 2 * (P:ℝ) by positivity)
    have hn := h₃.trans (h₁.trans h₂)
    rw [Nat.cast_sub hc, Nat.cast_mul, Nat.cast_ofNat]
    apply le_of_mul_le_mul_right _ P_real
    linarith only [hn]
  rw [Nat.sub_eq_zero_of_le (le_of_not_ge hc), Nat.cast_zero, zero_mul]
  have hle := k.shape.mono (neg_nonpos.mpr (div_nonneg (Nat.cast_nonneg z) S_real.le))
  exact mul_nonneg (by positivity) (by linarith only [hle,h.shape.nonneg 0])

theorem Grid.direct (h : Grid here F) (k : Grid there G)
    (hl : 0 < (here 0).low + (there 0).low) (x : ℕ) :
    (offer here there x:ℝ) * (F 0 + G 0) ≤ 2*P*((x:ℝ)/P) := by
  apply le_trans _ (h.line k x)
  apply mul_le_mul_of_nonneg_right _ (h.baseline_positive k hl).le
  apply Nat.cast_le.mpr
  unfold offer
  split
  · exact Nat.zero_le _
  dsimp only
  rw [if_neg hl.ne']
  split
  · exact le_rfl
  exact min_le_left _ _

/-- For each amount there is either a baseline bound or a valid reflected
point. No assertion is made that the search actually solves an equation. -/
theorem Grid.alternative (h : Grid here F) (k : Grid there G)
    (hl : 0 < (here 0).low + (there 0).low) (x : ℕ) :
    (offer here there x:ℝ) * (F 0 + G 0) ≤ 2*P*F 0 ∨
    ∃ w : ℝ, F w ≤ (x:ℝ)/P ∧
      (offer here there x:ℝ) * (F 0 + G 0) ≤ 2*P*(F 0 + G 0 - G (-w)) := by
  have lo : ((here 0).low:ℝ)/P ≤ F 0 :=
    (div_le_iff₀ P_real).mpr (by rw [mul_comm]; exact h.zero.1)
  by_cases hx : (x:ℝ)/P ≤ F 0
  · exact Or.inl ((h.direct k hl x).trans (mul_le_mul_of_nonneg_left hx (by positivity)))
  have hx' : (here 0).low < x :=
    Nat.cast_lt.mp (lt_of_not_ge fun he => hx ((div_le_div_of_nonneg_right he P_real.le).trans lo))
  let z := search here x 10 0
  let top := (there (-(z : ℤ))).high
  let c := 2*P - up (((2*P*top:ℕ):ℚ) / ((here 0).low + (there 0).low : ℕ))
  let line := 2*P*(here 0).low / ((here 0).high + (there 0).high)
  have cap : offer here there x ≤ max line c := by
    rw [offer, if_neg (show x ≠ 0 by omega)]
    dsimp only
    rw [if_neg hl.ne', if_neg (not_le.mpr hx')]
    exact min_le_right _ _
  rcases le_total c line with hcl | hcl
  · rw [max_eq_left hcl] at cap
    exact Or.inl ((mul_le_mul_of_nonneg_right (Nat.cast_le.mpr cap)
      (h.baseline_positive k hl).le).trans ((h.line k _).trans
        (mul_le_mul_of_nonneg_left lo (by positivity))))
  rw [max_eq_right hcl] at cap
  exact Or.inr ⟨(z:ℝ)/S, h.search_ok x 10 0 (by simpa using (le_of_not_ge hx)),
    (mul_le_mul_of_nonneg_right (Nat.cast_le.mpr cap)
      (h.baseline_positive k hl).le).trans (h.reflected k hl z)⟩

end
end Arci
