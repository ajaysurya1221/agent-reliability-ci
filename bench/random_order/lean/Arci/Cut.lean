import Arci.Straight

/-!
The halving algorithm, with the right endpoint excluded. We prove that
the initial left endpoints satisfy the respective inequalities, including
the fallback endpoints allowed by the page.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

structure Last (q : ℕ → Prop) (lo hi r : ℕ) : Prop where
  low : lo ≤ r
  high : r < hi
  valid : q r
  maximal : ∀ k, lo ≤ k → k < hi → q k → k ≤ r

theorem Last.page {q : ℕ → Prop} {lo hi r : ℕ} (h : Last q lo hi r) :
    Last (fun k => k = lo ∨ q k) lo hi r :=
  ⟨h.low,h.high,Or.inr h.valid,fun k hl hr hq =>
    hq.elim (fun e => e.symm ▸ h.low) (h.maximal k hl hr)⟩

theorem bisect_spec (test : ℕ → Bool) (q : ℕ → Prop) (lo hi : ℕ)
    (hlt : lo < hi) (hlo : q lo)
    (he : ∀ k, lo ≤ k → k < hi → (test k = true ↔ q k))
    (hm : ∀ j k, lo ≤ j → j ≤ k → k < hi → q k → q j) :
    Last q lo hi (bisect test lo hi) := by
  induction lo,hi using bisect.induct test with
  | case1 lo hi h mid ht ih =>
    have hl : lo < mid := by unfold mid; omega
    have hr : mid < hi := by unfold mid; omega
    have hv := ih hr ((he _ hl.le hr).mp ht)
      (fun k hk => he k (hl.le.trans hk)) (fun j k hj => hm j k (hl.le.trans hj))
    rw [bisect, if_pos h, if_pos ht]
    refine ⟨hl.le.trans hv.low,hv.high,hv.valid,fun k _ hkh hk => ?_⟩
    rcases le_total k mid with h' | h'
    · exact h'.trans hv.low
    exact hv.maximal k h' hkh hk
  | case2 lo hi h mid ht ih =>
    have hl : lo < mid := by unfold mid; omega
    have hr : mid < hi := by unfold mid; omega
    have hv := ih hl hlo (fun k hk hk' => he k hk (hk'.trans hr))
      (fun j k hj hjk hk => hm j k hj hjk (hk.trans hr))
    rw [bisect, if_pos h, if_neg ht]
    refine ⟨hv.low,hv.high.trans hr,hv.valid,fun k hkl hkh hk => hv.maximal k hkl ?_ hk⟩
    exact lt_of_not_ge fun hkm => ht ((he _ hl.le hr).mpr (hm _ _ hl.le hkm hkh hk))
  | case3 lo hi h =>
    rw [bisect, if_neg h]
    exact ⟨le_rfl,hlt,hlo,fun k _ hk _ => by omega⟩

def point (k : ℕ) : ℝ := -((k:ℝ)/S)

theorem point_nonpos (k : ℕ) : point k ≤ 0 :=
  neg_nonpos.mpr (div_nonneg (Nat.cast_nonneg _) S_real.le)

theorem point_anti : Antitone point :=
  fun _ _ h => neg_le_neg (div_le_div_of_nonneg_right (Nat.cast_le.mpr h) S_real.le)

theorem point_lt {k n : ℕ} (h : k < n*S) : -(n:ℝ) < point k := by
  unfold point
  exact neg_lt_neg ((div_lt_iff₀ S_real).mpr (by exact_mod_cast h))

@[simp] theorem point_zero : point 0 = 0 := by simp [point]
@[simp] theorem point_end (n : ℕ) : point (n*S) = -(n:ℝ) := by
  rw [point, Nat.cast_mul, mul_div_cancel_right₀ _ S_real.ne']

theorem axis_cast (n a b k : ℕ) : (h n a b (-(k:ℤ)) : ℝ) = curve n a b (point k) := by
  rw [cast_h, Int.cast_neg, Int.cast_natCast, neg_div]; rfl

theorem slope_cast {n k : ℕ} (a b : ℕ) (hk : k < n*S) :
    (slope n a b k : ℝ) = deriv n a b (point k) := by
  rw [cast_slope,(neg_formula _ _ (point_lt hk).le (point_nonpos k)).2,point,neg_neg]

def cutOK (n a b d k : ℕ) : Prop :=
  d * deriv n a b (point k) ≤ curve n a b (point k)

def cutAt (n a b d : ℕ) := cut n d (h n a b) (slope n a b)

variable {n a b d o : ℕ}

theorem Omitted.cut_spec (v : Omitted n a b d o) :
    Last (cutOK n a b d) 0 (n*S) (cutAt n a b d) := by
  apply bisect_spec
  · exact Nat.mul_pos v.hn S_pos
  · rw [cutOK,point_zero]
    exact v.right le_rfl (Nat.cast_nonneg n)
  · intro k _ hk
    rw [decide_eq_true_eq,cutOK,← slope_cast a b hk,← axis_cast,← Rat.cast_natCast (α := ℝ) d,
      ← Rat.cast_mul,Rat.cast_le]
  · intro j k _ hj hk hv
    unfold cutOK at *
    exact rate_right (o := 1) v.hn v.hb (point_lt hk) (point_anti hj) (point_nonpos _)
      (Nat.cast_nonneg d) le_rfl (by simpa using hv) |>.trans_eq (by simp)

theorem Omitted.line_three (v : Omitted n a b d o) (x : ℤ)
    (h : -(cutAt n a b d:ℤ) ≤ x) :
    envelope n a b d o (x/S) = curve n a b (x/S) := by
  apply v.above_cut (point_lt v.cut_spec.high) v.cut_spec.valid
  rw [point,← neg_div]
  exact div_le_div_of_nonneg_right (by exact_mod_cast h) S_real.le

end
end Arci
