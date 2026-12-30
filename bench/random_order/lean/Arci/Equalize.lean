import Arci.Curve

/-!
A finite proof of equalization. If the list is not constant, take a chance
below the target and one above. Give the first exactly the target and give
the second the rest. Then one fewer chance needs to be adjusted.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def toss : List ℝ → (ℕ → ℝ) → ℝ
  | [], f => f 0
  | t :: l, f => (1-t) * toss l f + t * toss l (nextRow f)

def Chances (l : List ℝ) : Prop := ∀ t ∈ l, 0 ≤ t ∧ t ≤ 1

variable {l l' : List ℝ} {t : ℝ} {f : ℕ → ℝ}

theorem toss_perm (h : l.Perm l') (f : ℕ → ℝ) : toss l f = toss l' f := by
  induction h generalizing f with
  | nil => rfl
  | cons t h ih => rw [toss, toss, ih, ih]
  | swap => simp only [toss]; ring
  | trans _ _ ih ih' => rw [ih, ih']

theorem toss_replicate (n : ℕ) (t : ℝ) (f : ℕ → ℝ) :
    toss (List.replicate n t) f = bin n t f := by
  induction n generalizing f with
  | zero => rfl
  | succ n ih => rw [List.replicate_succ, toss, ih, ih, bin]

theorem toss_convex (h : Chances l) (hf : RowConvex f) :
    0 ≤ toss l f - 2 * toss l (nextRow f) + toss l (nextRow (nextRow f)) := by
  induction l generalizing f with
  | nil =>
    have h0 := hf 0
    simp only [toss, nextRow, diffRow] at h0 ⊢
    linarith only [h0]
  | cons x l ih =>
    obtain ⟨⟨hx,hu⟩,hl⟩ := List.forall_mem_cons.mp h
    simp only [toss]
    linarith only [mul_nonneg (sub_nonneg.mpr hu) (ih hl hf), mul_nonneg hx (ih hl hf.next)]

theorem pair_to_target {x y : ℝ} (h : Chances l) (hf : RowConvex f)
    (hx : x ≤ t) (hy : t ≤ y) :
    toss (x :: y :: l) f ≤ toss (t :: (x+y-t) :: l) f := by
  have h₁ := mul_nonneg (sub_nonneg.mpr hx) (sub_nonneg.mpr hy)
  simp only [toss]
  linarith only [mul_nonneg h₁ (toss_convex h hf)]

theorem perm_pair {x y : ℝ} (hx : x ∈ l) (hy : y ∈ l) (h : x ≠ y) :
    ∃ r, l.Perm (x :: y :: r) := by
  classical
  have hy' : y ∈ l.erase x := (List.mem_erase_of_ne h.symm).mpr hy
  exact ⟨_, (List.perm_cons_erase hx).trans ((List.perm_cons_erase hy').cons x)⟩

theorem list_upper (l : List ℝ) (t : ℝ) (h : ∀ x ∈ l, x ≤ t) :
    l.sum ≤ (l.length : ℝ) * t := by
  induction l with
  | nil => simp
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    simp only [List.sum_cons, List.length_cons, Nat.cast_add, Nat.cast_one]
    linarith only [hx, ih hl]

theorem list_lower (l : List ℝ) (t : ℝ) (h : ∀ x ∈ l, t ≤ x) :
    (l.length : ℝ) * t ≤ l.sum := by
  induction l with
  | nil => simp
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    simp only [List.sum_cons, List.length_cons, Nat.cast_add, Nat.cast_one]
    linarith only [hx, ih hl]

private theorem above_target {x : ℝ} (hx : x ∈ l) (hlt : x < t)
    (hs : l.sum = (l.length : ℝ) * t) : ∃ y ∈ l, t < y := by
  classical
  by_contra hn
  have h := list_upper (l.erase x) t (fun y hy => le_of_not_gt fun h =>
    hn ⟨y, List.mem_of_mem_erase hy, h⟩)
  have hp := List.perm_cons_erase hx
  rw [hp.sum_eq, hp.length_eq, List.sum_cons, List.length_cons, Nat.cast_add, Nat.cast_one] at hs
  linarith only [h, hs, hlt]

private theorem below_target {y : ℝ} (hy : y ∈ l) (hlt : t < y)
    (hs : l.sum = (l.length : ℝ) * t) : ∃ x ∈ l, x < t := by
  classical
  by_contra hn
  have h := list_lower (l.erase y) t (fun x hx => le_of_not_gt fun h =>
    hn ⟨x, List.mem_of_mem_erase hx, h⟩)
  have hp := List.perm_cons_erase hy
  rw [hp.sum_eq, hp.length_eq, List.sum_cons, List.length_cons, Nat.cast_add, Nat.cast_one] at hs
  linarith only [h, hs, hlt]

private theorem straddle (hs : l.sum = (l.length : ℝ) * t)
    (h : ¬∀ x ∈ l, x = t) : ∃ x y r, l.Perm (x :: y :: r) ∧ x < t ∧ t < y := by
  have hl : ∃ x ∈ l, x < t := by
    by_contra hn
    refine h fun x hx => le_antisymm (le_of_not_gt fun hgt => ?_)
      (le_of_not_gt fun hlt => hn ⟨x,hx,hlt⟩)
    exact hn (below_target hx hgt hs)
  obtain ⟨x,hx,hlt⟩ := hl
  obtain ⟨y,hy,hgt⟩ := above_target hx hlt hs
  obtain ⟨r,hp⟩ := perm_pair hx hy (hlt.trans hgt).ne
  exact ⟨x,y,r,hp,hlt,hgt⟩

theorem equalize (ht : 0 ≤ t) (hu : t ≤ 1) (n : ℕ) (hl : l.length = n)
    (hc : Chances l) (hs : l.sum = (n : ℝ) * t) (hf : RowConvex f) :
    toss l f ≤ bin n t f := by
  induction n generalizing f l with
  | zero => simp only [List.length_eq_zero_iff.mp hl, toss, bin, le_refl]
  | succ n ih =>
    by_cases h : ∀ x ∈ l, x = t
    · exact le_of_eq ((congrArg (fun q => toss q f) ((List.eq_replicate_of_mem h).trans
        (by rw [hl]))).trans (toss_replicate (n+1) t f))
    obtain ⟨x,y,r,hp,hx,hy⟩ := straddle (by rw [hl]; exact hs) h
    have h' : Chances (x :: y :: r) := fun z hz => hc z (hp.mem_iff.mpr hz)
    obtain ⟨⟨hx₀,_⟩,h''⟩ := List.forall_mem_cons.mp h'
    obtain ⟨⟨_,hy₁⟩,hr⟩ := List.forall_mem_cons.mp h''
    have hq : Chances ((x+y-t) :: r) :=
      List.forall_mem_cons.mpr ⟨⟨by linarith,by linarith⟩,hr⟩
    have hn : ((x+y-t) :: r).length = n := by
      rw [hp.length_eq, List.length_cons] at hl
      exact Nat.succ.inj hl
    have hsum : ((x+y-t) :: r).sum = (n : ℝ) * t := by
      rw [hp.sum_eq, List.sum_cons, List.sum_cons, Nat.cast_succ] at hs
      rw [List.sum_cons]
      linarith only [hs]
    rw [toss_perm hp f]
    apply (pair_to_target hr hf hx.le hy.le).trans
    rw [toss, bin]
    exact add_le_add (mul_le_mul_of_nonneg_left (ih hn hq hsum hf) (sub_nonneg.mpr hu))
      (mul_le_mul_of_nonneg_left (ih hn hq hsum hf.next) ht)

end
end Arci
