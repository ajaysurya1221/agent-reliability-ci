import Arci.Equalize

/-!
A case of signed mean x that only wins or ties (x ≥ 0), or only loses
or ties (x ≤ 0). Independent cases act as commuting averages of shifts.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def stepMean (x w g v : ℝ) : ℝ :=
  if 0 ≤ x then (1-x) * g + x * w else (1+x) * g - x * v

def walk : List ℝ → ℤ → ℤ → ℝ
  | [], a, b => payoff a b
  | x :: l, a, b => stepMean x (walk l (a-1) b) (walk l a b) (walk l a (b-1))

def Signed (l : List ℝ) : Prop := ∀ x ∈ l, -1 ≤ x ∧ x ≤ 1

variable {l l' : List ℝ} {x y : ℝ}

theorem step_pos (hx : 0 ≤ x) (w g v : ℝ) :
    stepMean x w g v = (1-x)*g + x*w := if_pos hx

theorem step_neg (hx : x ≤ 0) (w g v : ℝ) :
    stepMean x w g v = (1+x)*g - x*v := by
  rcases hx.eq_or_lt with h | h
  · simp [h, stepMean]
  exact if_neg (not_le.mpr h)

theorem step_mono (hx : -1 ≤ x ∧ x ≤ 1) {w g v w' g' v' : ℝ}
    (hw : w ≤ w') (hg : g ≤ g') (hv : v ≤ v') :
    stepMean x w g v ≤ stepMean x w' g' v' := by
  rcases le_total 0 x with h | h
  · rw [step_pos h, step_pos h]
    exact add_le_add (mul_le_mul_of_nonneg_left hg (sub_nonneg.mpr hx.2))
      (mul_le_mul_of_nonneg_left hw h)
  rw [step_neg h, step_neg h]
  exact sub_le_sub (mul_le_mul_of_nonneg_left hg (by linarith only [hx.1]))
    (mul_le_mul_of_nonpos_left hv h)

theorem walk_perm (h : l.Perm l') (a b : ℤ) : walk l a b = walk l' a b := by
  induction h generalizing a b with
  | nil => rfl
  | cons t h ih => simp only [walk, ih]
  | swap => simp only [walk, stepMean]; split_ifs <;> ring
  | trans _ _ ih ih' => rw [ih, ih']

theorem walk_super (h : Signed l) (a b : ℤ) :
    walk l (a-1) b + walk l a (b-1) ≤ 2 * walk l a b := by
  induction l generalizing a b with
  | nil => exact payoff_super _ _
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    have ht := step_mono hx (ih hl (a-1) b) (ih hl a b) (ih hl a (b-1))
    simp only [walk, stepMean] at ht ⊢
    split_ifs at ht ⊢ <;> linarith only [ht]

theorem walk_diag (h : Signed l) (a b : ℤ) : walk l (a-1) (b-1) ≤ walk l a b := by
  induction l generalizing a b with
  | nil => exact payoff_diag _ _
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    exact step_mono hx (ih hl _ _) (ih hl _ _) (ih hl _ _)

/-- Move the smaller of the win and loss probabilities onto ties. -/
theorem squeeze_case {p q w g v : ℝ} (hp : 0 ≤ p) (hq : 0 ≤ q) (hg : w + v ≤ 2*g) :
    p*w + q*v + (1-p-q)*g ≤ stepMean (p-q) w g v := by
  unfold stepMean
  split
  · linarith only [mul_le_mul_of_nonneg_left hg hq]
  · linarith only [mul_le_mul_of_nonneg_left hg hp]

/-- Opposite signed means can be combined into one case, with one tie left over. -/
theorem walk_combine (h : Signed l) (hx : 0 ≤ x) (hx' : x ≤ 1)
    (hy : -1 ≤ y) (hy' : y ≤ 0) (a b : ℤ) :
    walk (x :: y :: l) a b ≤ walk ((x+y) :: l) a b := by
  have hd := mul_le_mul_of_nonneg_left (walk_diag h a b) (mul_nonneg hx (neg_nonneg.mpr hy'))
  simp only [walk, step_pos hx, step_neg hy']
  rcases le_total 0 (x+y) with ht | ht
  · rw [step_pos ht]
    have hs := mul_le_mul_of_nonneg_left (walk_super h a b)
      (mul_nonneg (neg_nonneg.mpr hy') (sub_nonneg.mpr hx'))
    linarith only [hd, hs]
  rw [step_neg ht]
  have hs := mul_le_mul_of_nonneg_left (walk_super h a b)
    (mul_nonneg hx (show 0 ≤ 1+y by linarith))
  linarith only [hd, hs]

theorem walk_pad (l : List ℝ) (k : ℕ) (a b : ℤ) :
    walk (List.replicate k 0 ++ l) a b = walk l a b := by
  induction k with
  | zero => simp
  | succ k ih => simp [List.replicate_succ, walk, stepMean, ih]

theorem walk_up (h : ∀ x ∈ l, 0 ≤ x) (a b : ℤ) :
    walk l a b = toss l (fun j => payoff (a-j) b) := by
  induction l generalizing a with
  | nil => simp [walk,toss]
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    have e : nextRow (fun j => payoff (a-j) b) = fun j : ℕ => payoff (a-1-j) b := by
      ext j
      rw [nextRow, show a - ↑(j+1 : ℕ) = a-1-j by omega]
    rw [walk, step_pos hx, toss, e, ih hl, ih hl]

def invert (l : List ℝ) : List ℝ := l.map (fun x => -x)

theorem walk_down (h : ∀ x ∈ l, x ≤ 0) (a b : ℤ) :
    walk l a b = toss (invert l) (fun j => payoff a (b-j)) := by
  induction l generalizing b with
  | nil => simp [walk,toss,invert]
  | cons x l ih =>
    obtain ⟨hx,hl⟩ := List.forall_mem_cons.mp h
    have e : nextRow (fun j => payoff a (b-j)) = fun j : ℕ => payoff a (b-1-j) := by
      ext j
      rw [nextRow, show b - ↑(j+1 : ℕ) = b-1-j by omega]
    rw [walk, step_neg hx, show invert (x::l) = (-x)::invert l by rfl,
      toss, e, ih hl, ih hl]
    ring

theorem invert_sum (l : List ℝ) : (invert l).sum = -l.sum := by
  induction l with
  | nil => simp [invert]
  | cons x l ih => rw [show invert (x::l) = (-x)::invert l by rfl, List.sum_cons, ih,
                        List.sum_cons]; ring


theorem signed_sum (hl : Signed l) {n : ℕ} (hlen : l.length ≤ n) :
    -(n : ℝ) ≤ l.sum ∧ l.sum ≤ n := by
  have hh : (l.length : ℝ) ≤ n := by exact_mod_cast hlen
  constructor
  · linarith only [hh, list_lower l (-1) (fun t ht => (hl t ht).1)]
  · linarith only [hh, list_upper l 1 (fun t ht => (hl t ht).2)]

private theorem walk_one_side (hl : Signed l) (one : (∀ x ∈ l, 0 ≤ x) ∨ (∀ x ∈ l, x ≤ 0))
    {n b : ℕ} (hn : 0 < n) (hlen : l.length = n) (a : ℕ) (hb : 0 < b) :
    walk l a b ≤ curve n a b l.sum := by
  obtain ⟨hs,hs'⟩ := signed_sum hl hlen.le
  have hn' : (0 : ℝ) < n := by exact_mod_cast hn
  rcases one with h | h
  · have hx : 0 ≤ l.sum := by simpa using list_lower l 0 h
    obtain ⟨ht,hu⟩ := prob_scale hn hx hs'
    rw [walk_up h, ← curve_wins hn a hb hx hs']
    exact equalize ht hu n hlen (fun t ht => ⟨h t ht, (hl t ht).2⟩)
      (mul_div_cancel₀ _ hn'.ne').symm (wins_convex a hb)
  · have hx : l.sum ≤ 0 := by simpa using list_upper l 0 h
    have hxn : -l.sum ≤ n := by linarith
    obtain ⟨ht,hu⟩ := prob_scale hn (neg_nonneg.mpr hx) hxn
    rw [walk_down h, curve_neg _ _ _ hx, wing, min_eq_left hxn, funext (losses_eq a b)]
    have hc : Chances (invert l) := by
      intro t ht
      obtain ⟨u,hu,rfl⟩ := List.mem_map.mp ht
      exact ⟨neg_nonneg.mpr (h u hu), neg_le.mpr (hl u hu).1⟩
    exact equalize ht hu n (by simp [invert,hlen]) hc
      (by rw [invert_sum, mul_div_cancel₀ _ hn'.ne']) (losses_convex a b)

private theorem walk_padded (hl : Signed l) (one : (∀ x ∈ l, 0 ≤ x) ∨ (∀ x ∈ l, x ≤ 0))
    {n b : ℕ} (hn : 0 < n) (hlen : l.length ≤ n) (a : ℕ) (hb : 0 < b) :
    walk l a b ≤ curve n a b l.sum := by
  let r := List.replicate (n-l.length) (0 : ℝ) ++ l
  have hr (t : ℝ) (ht : t ∈ r) : t = 0 ∨ t ∈ l :=
    (List.mem_append.mp ht).imp (fun h => (List.mem_replicate.mp h).2) id
  have hlen' : r.length = n := by simp [r, Nat.sub_add_cancel hlen]
  have hl' : Signed r := by
    intro t ht
    rcases hr t ht with h | h
    · simp [h]
    exact hl t h
  have ho : (∀ x ∈ r, 0 ≤ x) ∨ (∀ x ∈ r, x ≤ 0) := by
    rcases one with h | h
    · exact Or.inl fun x hx => (hr x hx).elim (fun e => e.ge) (h x)
    exact Or.inr fun x hx => (hr x hx).elim (fun e => e.le) (h x)
  simpa [r, walk_pad, List.sum_replicate] using walk_one_side hl' ho hn hlen' a hb

theorem walk_bound (hl : Signed l) {n b : ℕ} (hn : 0 < n) (hlen : l.length ≤ n)
    (a : ℕ) (hb : 0 < b) : walk l a b ≤ curve n a b l.sum := by
  suffices ∀ k, l.length ≤ k → walk l a b ≤ curve n a b l.sum from this _ hlen
  intro k hk
  induction k generalizing l with
  | zero =>
    have he : l = [] := List.length_eq_zero_iff.mp (by omega)
    simp [he, walk]
  | succ k ih =>
    by_cases hw : ∃ x ∈ l, 0 < x
    · by_cases hv : ∃ y ∈ l, y < 0
      · obtain ⟨x,hx,hx'⟩ := hw
        obtain ⟨y,hy,hy'⟩ := hv
        obtain ⟨r,hp⟩ := perm_pair hx hy (hy'.trans hx').ne'
        have hr : Signed r := fun t ht => hl t (hp.mem_iff.mpr (by simp [ht]))
        have hx1 := (hl x hx).2
        have hy1 := (hl y hy).1
        have hnew : Signed ((x+y) :: r) :=
          List.forall_mem_cons.mpr ⟨⟨by linarith,by linarith⟩,hr⟩
        have hsize := hp.length_eq
        simp only [List.length_cons] at hsize
        have hg : ((x+y)::r).length ≤ k := by simp only [List.length_cons]; omega
        have he : l.sum = ((x+y) :: r).sum := by rw [hp.sum_eq]; simp [add_assoc]
        rw [walk_perm hp, he]
        exact (walk_combine hr hx'.le hx1 hy1 hy'.le _ _).trans
          (ih hnew (by simp only [List.length_cons]; omega) hg)
      exact walk_padded hl (Or.inl fun _ ht => le_of_not_gt fun h => hv ⟨_,ht,h⟩) hn hlen a hb
    exact walk_padded hl (Or.inr fun _ ht => le_of_not_gt fun h => hw ⟨_,ht,h⟩) hn hlen a hb

end
end Arci
