import Arci.Ratio

/-! Control of the positive half and an auxiliary convex continuation at zero. -/
set_option autoImplicit false
namespace Arci
noncomputable section

/-- Exactly the two regimes needed when at least one case is not free
and not counted. n is the padded size. -/
structure Omitted (n a b d o : ℕ) : Prop where
  hb : 0 < b
  bn : b ≤ n
  mode : d = 1 ∨ (d = 2 ∧ a + 2 ≤ b)
  ho : 0 < o

def room (d o : ℕ) : ℝ := (d : ℝ) * o

variable {n a b d o : ℕ} {x y : ℝ}

theorem Omitted.hn (v : Omitted n a b d o) : 0 < n := v.hb.trans_le v.bn
theorem Omitted.hd (v : Omitted n a b d o) : 0 < d := by have h := v.mode; omega
theorem Omitted.depth (v : Omitted n a b d o) : (d:ℝ) ≤ b := by
  have h := v.mode
  have hb := v.hb
  exact_mod_cast (show d ≤ b by omega)

theorem room_pos (hd : 0 < d) (ho : 0 < o) : 0 < room d o :=
  mul_pos (by exact_mod_cast hd) (by exact_mod_cast ho)

theorem Omitted.hr (v : Omitted n a b d o) : 0 < room d o := room_pos v.hd v.ho

theorem Omitted.os (v : Omitted n a b d o) : (0:ℝ) < o := by exact_mod_cast v.ho

theorem wins_slope (a : ℕ) (hb : 0 < b) (j : ℕ) :
    diffRow (wins a b) j = 1 - dropAt b a j := by
  simp only [diffRow, wins_eq a hb, Nat.cast_add, Nat.cast_one, dropAt]
  ring

theorem wins_slope_le (a b j : ℕ) : diffRow (wins a b) j ≤ wins a b j := by
  rw [diffRow, wins, wins, show (a:ℤ) - ↑(j+1 : ℕ) = (a:ℤ) - j - 1 by omega]
  linarith only [payoff_super ((a:ℤ)-j) b, payoff_nonneg ((a:ℤ)-j) ((b:ℤ)-1)]

theorem deriv_le_curve (hn : 0 < n) (a : ℕ) (hb : 0 < b)
    (hx : 0 ≤ x) (hx' : x ≤ n) : deriv n a b x ≤ curve n a b x := by
  obtain ⟨ht,hu⟩ := prob_scale hn hx hx'
  have he : deriv n a b x = bin (n-1) (x/n) (diffRow (wins a b)) := by
    rw [deriv_pos n a hb hx, decline, if_pos hx', funext (wins_slope a hb),
      bin_sub, bin_const]
  rw [he, ← curve_wins hn a hb hx hx']
  apply (bin_mono ht hu (g := wins a b) (fun j _ => wins_slope_le a b j)).trans
  have h := bin_nonneg (n := n-1) ht hu (f := diffRow (wins a b))
    (by intro j; rw [wins_slope a hb]; exact sub_nonneg.mpr (drop_le _ _ _))
  rw [bin_diff] at h
  have eq : bin n (x/n) (wins a b) = (1-x/n)*bin (n-1) (x/n) (wins a b) +
      (x/n)*bin (n-1) (x/n) (nextRow (wins a b)) := by
    cases n with
    | zero => omega
    | succ k => rfl
  rw [eq]
  linarith only [mul_nonneg ht h]

theorem Omitted.right (v : Omitted n a b d o) (hx : 0 ≤ x) (hx' : x ≤ n) :
    d * deriv n a b x ≤ curve n a b x := by
  rcases v.mode with hd | ⟨hd,hgap⟩
  · rw [hd,Nat.cast_one,one_mul]
    exact deriv_le_curve v.hn a v.hb hx hx'
  have hm := (curve_shape v.hn a v.hb).mono hx
  rw [curve_zero] at hm
  have h := (cell_lower a b).trans hm
  have hg : (a:ℝ)+2 ≤ b := by exact_mod_cast hgap
  rw [hd,Nat.cast_ofNat]
  linarith only [hg, h, (deriv_bounds v.hn a b x).2]

/-- Agree with h through zero, then follow its supporting line at zero. -/
def extCurve (n a b : ℕ) (x : ℝ) : ℝ :=
  if x ≤ 0 then curve n a b x else curve n a b 0 + deriv n a b 0 * x

def extSlope (n a b : ℕ) (x : ℝ) : ℝ := deriv n a b (min x 0)

theorem ext_neg (n a b : ℕ) (hx : x ≤ 0) : extCurve n a b x = curve n a b x :=
  if_pos hx

theorem ext_pos (n a b : ℕ) (hx : 0 ≤ x) :
    extCurve n a b x = curve n a b 0 + deriv n a b 0 * x := by
  rcases hx.eq_or_lt with h | h
  · simp [← h,extCurve]
  exact if_neg (not_le.mpr h)

theorem ext_touch (hn : 0 < n) (a : ℕ) (hb : 0 < b) (x : ℝ) :
    Touch (extCurve n a b) x (extSlope n a b x) := by
  apply join_support
  · intro u hu w hw
    rw [ext_neg _ _ _ hu, ext_neg _ _ _ hw, extSlope,min_eq_left hu]
    exact curve_touch hn a hb u w
  · intro u hu w hw
    rw [ext_pos _ _ _ hu, ext_pos _ _ _ hw, extSlope,min_eq_right hu]
    exact le_of_eq (by ring)

theorem ext_shape (hn : 0 < n) (a : ℕ) (hb : 0 < b) : Shape (extCurve n a b) where
  nonneg x := by
    rcases le_total x 0 with h | h
    · rw [ext_neg _ _ _ h]; exact (curve_shape hn a hb).nonneg _
    rw [ext_pos _ _ _ h]
    exact add_nonneg ((curve_shape hn a hb).nonneg _) (mul_nonneg (deriv_bounds hn a b 0).1 h)
  support x := ⟨extSlope n a b x, (deriv_bounds hn _ _ _).1, (deriv_bounds hn _ _ _).2,
    ext_touch hn _ hb _⟩

theorem ext_le (hn : 0 < n) (a : ℕ) (hb : 0 < b) (x : ℝ) :
    extCurve n a b x ≤ curve n a b x := by
  rcases le_total x 0 with h | h
  · rw [ext_neg _ _ _ h]
  rw [ext_pos _ _ _ h]
  simpa only [sub_zero] using curve_touch hn a hb 0 x

theorem Omitted.ext_right (v : Omitted n a b d o) (hx : 0 ≤ x) :
    d * extSlope n a b x ≤ extCurve n a b x := by
  rw [extSlope, min_eq_right hx, ext_pos _ _ _ hx]
  exact (v.right le_rfl (Nat.cast_nonneg n)).trans (le_add_of_nonneg_right
    (mul_nonneg (deriv_bounds v.hn a b 0).1 hx))

end
end Arci
