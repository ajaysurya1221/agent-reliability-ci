import Arci.Round

/-!
# A margin need not be in lowest terms

ARCI's Python entry point canonicalizes the fraction. Here we show that
multiplying both parts by a common positive integer leaves the entire replay,
including slopes, rounded balances and waits, unchanged.
-/
set_option autoImplicit false

namespace Arci
variable {n c : Nat}

def Plan.rescale (p : Plan) (c : Nat) : Plan := ⟨p.k, c * p.a, c * p.b⟩

private theorem toNat_scale (c : Nat) (x : Int) : ((c : Int) * x).toNat = c * x.toNat := by
  by_cases hx : 0 ≤ x
  · have e : (c : Int) * x = ((c * x.toNat : Nat) : Int) := by
      rw [Int.natCast_mul, Int.toNat_of_nonneg hx]
    rw [e, Int.toNat_natCast]
  · have h := le_of_not_ge hx
    rw [Int.toNat_of_nonpos (Int.mul_nonpos_of_nonneg_of_nonpos (Int.ofNat_nonneg c) h),
      Int.toNat_of_nonpos h, mul_zero]

private theorem attained (hn : 0 < n) (f : Fin n → Int) : ∃ i, f i = imax f := by
  unfold imax
  cases e : (List.ofFn f).max? with
  | none =>
    have h : f ⟨0, hn⟩ ∈ List.ofFn f := List.mem_ofFn.mpr ⟨⟨0, hn⟩, rfl⟩
    rw [List.max?_eq_none_iff.mp e] at h
    contradiction
  | some a => exact List.mem_ofFn.mp (List.max?_mem max_choice e)

private theorem imax_scale (hn : 0 < n) (f : Fin n → Int) (c : Nat) :
    imax (fun i => (c : Int) * f i) = (c : Int) * imax f := by
  obtain ⟨i, hi⟩ := attained hn (fun i => (c : Int) * f i)
  obtain ⟨j, hj⟩ := attained hn f
  apply le_antisymm
  · rw [← hi]
    exact mul_le_mul_of_nonneg_left (le_imax f i) (Int.ofNat_nonneg c)
  · rw [← hj]
    exact le_imax (fun k => (c : Int) * f k) j

private theorem rescale_V (p : Plan) (c t : Nat) (z : Book n) :
    (design (p.rescale c) t z).V (p.rescale c) = c * (design p t z).V p := by
  simp only [Design.V, design, Plan.rescale]
  ring

private theorem rescale_C (p : Plan) (c t : Nat) (z : Book n) (i : Fin n) :
    (design (p.rescale c) t z).C i = (c : Int) * (design p t z).C i := by
  simp only [design, Plan.rescale, Int.natCast_mul, mul_assoc]

private theorem rescale_M (hn : 0 < n) (p : Plan) (s : Side) (c t : Nat) (z : Book n) :
    (design (p.rescale c) t z).M (p.rescale c) s = c * (design p t z).M p s := by
  have hmax :
      imax (fun i => s.sign * (design (p.rescale c) t z).C i) =
        (c : Int) * imax (fun i => s.sign * (design p t z).C i) := by
    simp only [rescale_C, mul_left_comm s.sign (c : Int)]
    exact imax_scale hn (fun i => s.sign * (design p t z).C i) c
  unfold Design.M
  rw [hmax, ← toNat_scale]
  congr 1
  simp only [Plan.rescale, design, Int.natCast_mul]
  ring

private theorem cap_scale (hc : 0 < c) (a b v m : Nat) :
    a * (c * v) / (b * (c * m)) = a * v / (b * m) := by
  rw [Nat.mul_left_comm a, Nat.mul_left_comm b, Nat.mul_div_mul_left _ _ hc]

private theorem rescale_slopes (hn : 0 < n) (hc : 0 < c) (p : Plan) (s : Side)
    (t : Nat) (z : Book n) :
    slopes (p.rescale c) s t z (design (p.rescale c) t z) =
      slopes p s t z (design p t z) := by
  simp only [slopes, rescale_M hn, rescale_V, cap_scale hc]
  rfl

private theorem rescale_factor (p : Plan) (s : Side) (c t : Nat) (z : Book n)
    (q : Nat) (i : Fin n) (x : Pair) :
    factor (p.rescale c) s (design (p.rescale c) t z) q i x =
      (c : Int) * factor p s (design p t z) q i x := by
  simp only [factor, Design.X, rescale_V, rescale_C, Int.natCast_mul]
  simp only [Plan.rescale, design, Int.natCast_mul]
  ring

private theorem rescale_grow (hc : 0 < c) (p : Plan) (s : Side) (t : Nat) (z : Book n)
    (q m : Nat) (xs : Results n) :
    grow (p.rescale c) s (design (p.rescale c) t z) q m xs =
      grow p s (design p t z) q m xs := by
  simp only [grow, nprod_eq, rescale_V, rescale_factor, toNat_scale, Finset.prod_mul_distrib,
    Finset.prod_const, Finset.card_univ, Fintype.card_fin, Nat.mul_pow]
  rw [Nat.mul_left_comm m, Nat.mul_div_mul_left _ _ (Nat.pow_pos hc)]

private theorem rescale_update (hn : 0 < n) (hc : 0 < c) (p : Plan) (s : Side)
    (t : Nat) (z : Book n) (r : Observed n) :
    update (p.rescale c) s t z r = update p s t z r := by
  simp only [update, rescale_slopes hn hc, settle, rescale_grow hc]

private theorem rescale_hold (hc : 0 < c) (p : Plan) (s : Side) (t : Nat) (z : Book n) :
    hold (p.rescale c) s t z = hold p s t z := by
  have hpos := Int.ofNat_pos.mpr hc
  have hl : lead (p.rescale c) s t z = (c : Int) * lead p s t z := by
    simp only [lead, Plan.rescale, Int.natCast_mul]
    ring
  have hle : (c : Int) * lead p s t z ≤ 0 ↔ lead p s t z ≤ 0 := by
    simpa only [mul_zero] using
      (mul_le_mul_iff_of_pos_left hpos (b := lead p s t z) (c := (0 : Int)))
  have hspread : ((c : Int) * lead p s t z) ^ 2 * ((t : Int) - 3) <
        10 * apart p t z * ((c : Int) * p.b) ^ 2 ↔
        lead p s t z ^ 2 * ((t : Int) - 3) < 10 * apart p t z * (p.b : Int) ^ 2 := by
    rw [mul_pow, mul_pow, mul_assoc, mul_left_comm (10 * apart p t z),
      mul_lt_mul_iff_of_pos_left (pow_pos hpos 2)]
  have hapart : apart (p.rescale c) t z = apart p t z := rfl
  have hb : ((p.rescale c).b : Int) = (c : Int) * p.b := Int.natCast_mul _ _
  simp only [hold, hl, hle, hapart, hb, hspread]

theorem rescale_advance (hn : 0 < n) (hc : 0 < c) (p : Plan) (st : State n) (r : Observed n) :
    advance (p.rescale c) st r = advance p st r := by
  simp only [advance, rescale_update hn hc, readBook, rescale_hold hc]
  rfl

theorem rescale_run (hn : 0 < n) (hc : 0 < c) (p : Plan) (xs : Path n p.k) :
    run (p.rescale c) xs = run p xs := by
  have h (t : Nat) : replay (p.rescale c) (stream xs) t = replay p (stream xs) t := by
    induction t with
    | zero => rfl
    | succ t ih => rw [replay, replay, ih, rescale_advance hn hc]
  exact h p.k

theorem same_margin {k a b u v : Nat} (hn : 0 < n) (hb : 0 < b) (hv : 0 < v)
    (equal : a * v = u * b) (xs : Path n k) :
    run ⟨k, a, b⟩ xs = run ⟨k, u, v⟩ xs := by
  calc
    _ = run ⟨k, v * a, v * b⟩ xs := (rescale_run hn hv ⟨k, a, b⟩ xs).symm
    _ = run ⟨k, b * u, b * v⟩ xs := by
      rw [Nat.mul_comm v a, equal, Nat.mul_comm u b, Nat.mul_comm v b]
    _ = _ := rescale_run hn hb ⟨k, u, v⟩ xs

end Arci
