import Arci.Plain

/-! The signed protection adjustment is the floor of a convex combination,
including when the unprotected amount is below P/4. -/
set_option autoImplicit false
namespace Arci
noncomputable section

def blend (t a b : ℝ) : ℝ := t*a + (1-t)*b
def beta (q : ℕ) : ℝ := (2/3 : ℝ)^q

theorem beta_nonneg (q : ℕ) : 0 ≤ beta q := pow_nonneg (by norm_num) q
theorem beta_le (q : ℕ) : beta q ≤ 1 := pow_le_one₀ (by norm_num) (by norm_num)
theorem beta_anti : Antitone beta :=
  fun _ _ h => pow_le_pow_of_le_one (by norm_num) (by norm_num) h

theorem blend_nonneg {t a b : ℝ} (ht : 0 ≤ t) (ht' : t ≤ 1) (ha : 0 ≤ a) (hb : 0 ≤ b) :
    0 ≤ blend t a b :=
  add_nonneg (mul_nonneg ht ha) (mul_nonneg (sub_nonneg.mpr ht') hb)

theorem blend_le {t a b u : ℝ} (ht : 0 ≤ t) (ht' : t ≤ 1) (ha : a ≤ u) (hb : b ≤ u) :
    blend t a b ≤ u :=
  (add_le_add (mul_le_mul_of_nonneg_left ha ht)
    (mul_le_mul_of_nonneg_left hb (sub_nonneg.mpr ht'))).trans_eq (by ring)

theorem blend_pair {s t a b x y c : ℝ}
    (hs : 0 ≤ s) (hs' : s ≤ 1) (ht : 0 ≤ t) (ht' : t ≤ 1)
    (hxy : x+y ≤ c) (hxb : x+b ≤ c) (hay : a+y ≤ c) (hab : a+b ≤ c) :
    blend s x a + blend t y b ≤ c := by
  have h₁ := blend_le ht ht' hxy hxb
  have h₂ := blend_le ht ht' hay hab
  apply le_trans _ (blend_le hs hs' h₁ h₂)
  unfold blend
  exact le_of_eq (by ring)

theorem ediv_floor (a : ℤ) {b : ℤ} (hb : 0 < b) :
    ⌊(a:ℝ)/b⌋ = a/b := by
  rw [Int.floor_eq_iff,le_div_iff₀ (by exact_mod_cast hb : (0:ℝ) < b),
    div_lt_iff₀ (by exact_mod_cast hb : (0:ℝ) < b)]
  constructor
  · exact_mod_cast Int.ediv_mul_le a hb.ne'
  · exact_mod_cast (Int.ediv_lt_iff_lt_mul hb).mp (show a/b < a/b+1 by omega)

theorem protect_floor (paid q : ℕ) :
    (protect paid q : ℤ) = ⌊blend (beta q) paid (↑(P/4:ℕ))⌋ := by
  let a : ℤ := (P/4:ℕ)
  have hn := blend_nonneg (beta_nonneg q) (beta_le q)
    (Nat.cast_nonneg paid : (0:ℝ) ≤ paid) (Nat.cast_nonneg (P/4))
  have he : blend (beta q) paid (↑(P/4:ℕ)) =
      (a:ℝ) + ((((paid:ℤ)-a)*(2^q:ℕ):ℤ):ℝ) / (↑(↑(3^q:ℕ):ℤ):ℝ) := by
    unfold blend beta
    push_cast
    rw [div_pow,show (a:ℝ) = ↑(P/4:ℕ) from Int.cast_natCast _]
    ring
  have hf : ⌊blend (beta q) paid (↑(P/4:ℕ))⌋ =
      a + ((paid:ℤ)-a)*(2^q:ℕ)/(3^q:ℕ) := by
    rw [he,Int.floor_intCast_add,ediv_floor _ (by positivity)]
  change ((a + ((paid:ℤ)-a)*(2^q:ℕ)/(3^q:ℕ)).toNat:ℤ) = _
  rw [← hf,Int.toNat_of_nonneg (Int.floor_nonneg.mpr hn)]

variable {n : ℕ} {W : Order → Mask n} {e : Order}

theorem protection_le (W : Order → Mask n) (e : Order) : protection W e ≤ P := by
  unfold protection
  split
  · exact Nat.div_le_self _ _
  exact Nat.zero_le _

theorem protection_cost (W : Order → Mask n) (e : Order) : (protection W e:ℝ) ≤ P := by
  exact_mod_cast protection_le W e

def covered (paid q : ℕ) := if q = 0 then paid else protect paid q

theorem covered_le (W : Order → Mask n) (e : Order) (paid : ℕ) (xs : Signs n) :
    let q := hits (marked W e) xs .tie
    (covered paid q:ℝ) ≤ blend (beta q) paid (protection W e) := by
  dsimp only
  let q := hits (marked W e) xs .tie
  by_cases h : q = 0
  · simp only [covered,show hits (marked W e) xs .tie = 0 from h,if_true,blend,beta,pow_zero,
      one_mul,sub_self,zero_mul,add_zero,le_refl]
  have hp : 0 < count (marked W e) := (Nat.pos_of_ne_zero h).trans_le (hits_le _ _ _)
  rw [covered,if_neg h,protection,if_pos hp,← Int.cast_natCast,protect_floor]
  exact Int.floor_le _

theorem covered_max (W : Order → Mask n) (e : Order) {paid : ℕ} (hp : paid ≤ 2*P)
    (xs : Signs n) : covered paid (hits (marked W e) xs .tie) ≤ 2*P := by
  have ha : (protection W e:ℝ) ≤ 2*P := by
    linarith only [protection_cost W e, P_real]
  have hh := (covered_le W e paid xs).trans
    (blend_le (beta_nonneg _) (beta_le _) (by exact_mod_cast hp) ha)
  exact_mod_cast hh

end
end Arci
