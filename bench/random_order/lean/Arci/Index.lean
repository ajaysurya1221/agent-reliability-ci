import Arci.Cut

/-! The two ends of the second search and their precise order on the real axis. -/
set_option autoImplicit false
namespace Arci
noncomputable section

def firstIndex (d o : ℕ) (x : ℤ) := (-x - (d*o*S:ℕ)).toNat
def lastIndex (n : ℕ) (x : ℤ) := min (-x).toNat (n*S)
def nearIndex (n a b d o : ℕ) (x : ℤ) :=
  splitIndex n o (d*o*S) (h n a b) (slope n a b) x

def gapAt (x : ℤ) (k : ℕ) : ℝ := point k - (x:ℝ)/S

def splitOK (n a b d o : ℕ) (x : ℤ) (k : ℕ) : Prop :=
  (room d o-gapAt x k) * deriv n a b (point k) ≤ o*curve n a b (point k)

theorem gap_anti (x : ℤ) : Antitone (gapAt x) :=
  fun _ _ h => sub_le_sub_right (point_anti h) _

theorem gap_eq (x : ℤ) (k : ℕ) : gapAt x k = ((-x-k:ℤ):ℝ)/S := by
  simp only [gapAt,point,Int.cast_sub,Int.cast_neg,Int.cast_natCast]
  ring

theorem room_gap (d o : ℕ) (x : ℤ) (k : ℕ) :
    room d o-gapAt x k = ((((d*o*S:ℕ):ℤ)+x+k:ℤ):ℝ)/S := by
  rw [gap_eq]
  push_cast
  have he : (d:ℝ) * o * S / S = room d o := mul_div_cancel_right₀ _ S_real.ne'
  rw [add_div,add_div,he]
  ring

variable {n a b d o k : ℕ} {x : ℤ}

theorem first_gap (hk : firstIndex d o x ≤ k) : gapAt x k ≤ room d o := by
  apply sub_nonneg.mp
  rw [room_gap]
  unfold firstIndex at hk
  exact div_nonneg (by exact_mod_cast (show (0:ℤ) ≤ (d*o*S:ℕ)+x+k by omega)) S_real.le

theorem last_gap (hx : x ≤ 0) (hk : k ≤ lastIndex n x) : 0 ≤ gapAt x k := by
  rw [gap_eq]
  unfold lastIndex at hk
  exact div_nonneg (by exact_mod_cast (show (0:ℤ) ≤ -x-k by omega)) S_real.le

theorem last_lt (hk : k < lastIndex n x) : k < n*S := hk.trans_le (min_le_right _ _)

theorem split_cast (a b d o : ℕ) (x : ℤ) (hk : k < n*S) :
    (((((d*o*S:ℕ):ℤ)+x+k:ℤ):ℚ) * slope n a b k ≤
      ((o*S:ℕ):ℚ) * h n a b (-(k:ℤ))) ↔ splitOK n a b d o x k := by
  rw [← Rat.cast_le (K := ℝ), Rat.cast_mul, Rat.cast_mul, Rat.cast_intCast,
    Rat.cast_natCast, slope_cast a b hk, axis_cast, Nat.cast_mul o S, splitOK, room_gap,
    div_mul_eq_mul_div, div_le_iff₀ S_real]
  rw [mul_right_comm (o:ℝ) (S:ℝ)]

theorem Omitted.first_ok (v : Omitted n a b d o) (hx : x ≤ 0) :
    splitOK n a b d o x (firstIndex d o x) := by
  by_cases h : -x ≤ ((d*o*S:ℕ):ℤ)
  · have he : firstIndex d o x = 0 := by unfold firstIndex; omega
    rw [he, splitOK, point_zero]
    have hm := last_gap (n := n) hx (Nat.zero_le _)
    have hh := mul_le_mul_of_nonneg_right (sub_le_self (room d o) hm)
      (deriv_bounds v.hn a b 0).1
    apply hh.trans
    unfold room
    linarith only [mul_le_mul_of_nonneg_left (v.right le_rfl (Nat.cast_nonneg n)) v.os.le]
  rw [splitOK,room_gap,show ((d*o*S:ℕ):ℤ)+x+firstIndex d o x = 0 by unfold firstIndex; omega,
    Int.cast_zero,zero_div,zero_mul]
  exact mul_nonneg v.os.le ((curve_shape v.hn a v.hb).nonneg _)


theorem Omitted.split_spec (v : Omitted n a b d o)
    (hx : -((n*S:ℕ):ℤ) - (d*o*S:ℕ) < x) (hx' : x < 0) :
    Last (splitOK n a b d o x) (firstIndex d o x) (lastIndex n x)
      (nearIndex n a b d o x) := by
  apply bisect_spec
  · have h₁ := Nat.mul_pos (Nat.mul_pos v.hd v.ho) S_pos
    have h₂ := Nat.mul_pos v.hn S_pos
    unfold firstIndex lastIndex
    omega
  · exact v.first_ok hx'.le
  · intro k _ hk
    rw [decide_eq_true_eq]
    exact split_cast _ _ _ _ _ (last_lt hk)
  · intro j k hj hjk hk h
    have hgap := first_gap (hj.trans hjk)
    exact rate_right v.hn v.hb (point_lt (last_lt hk)) (point_anti hjk) (point_nonpos j)
      (sub_nonneg.mpr hgap) (sub_le_sub_left (gap_anti x hjk) _) h

theorem Omitted.next_fails (v : Omitted n a b d o)
    (hx : -((n*S:ℕ):ℤ) - (d*o*S:ℕ) < x) (hc : x < -(cutAt n a b d:ℤ))
    (hk : k = nearIndex n a b d o x + 1) :
    point k ≤ -(n:ℝ) ∨ o * curve n a b (point k) ≤
      (room d o-gapAt x k)*deriv n a b (point k) := by
  have hi := v.split_spec hx (show x < 0 by omega)
  have h1 := hi.low
  have h2 := hi.high
  have hlo : firstIndex d o x ≤ k := by omega
  have hhi : k ≤ lastIndex n x := by omega
  rcases lt_or_eq_of_le hhi with h | h
  · right
    apply le_of_not_gt
    intro h'
    have hm := hi.maximal k hlo h h'.le
    omega
  by_cases he : k = n*S
  · exact Or.inl (by rw [he,point_end])
  right
  unfold lastIndex at h
  have hkx : (k:ℤ) = -x := by omega
  have hk' : k < n*S := by omega
  have hgap : gapAt x k = 0 := by rw [gap_eq,hkx]; simp
  rw [hgap,sub_zero]
  have hnot : ¬cutOK n a b d k := fun hq => by
    have hh := v.cut_spec.maximal k (Nat.zero_le _) hk' hq
    omega
  rw [cutOK] at hnot
  unfold room
  linarith only [mul_le_mul_of_nonneg_left (le_of_not_ge hnot) v.os.le]

theorem Omitted.neighbors (v : Omitted n a b d o)
    (hx : -((n*S:ℕ):ℤ) - (d*o*S:ℕ) < x) (hc : x < -(cutAt n a b d:ℤ)) :
    let i := nearIndex n a b d o x
    let j := i+1
    curve n a b (point j) * remaining (room d o) (gapAt x i) ^ o ≤
        envelope n a b d o (x/S) ∧
    envelope n a b d o (x/S) ≤ curve n a b (point i) * remaining (room d o) (gapAt x j) ^ o := by
  have hx0 : x < 0 := by omega
  have hi := v.split_spec hx hx0
  let i := nearIndex n a b d o x
  have he (k : ℕ) : (x:ℝ)/S + gapAt x k = point k := by rw [gapAt,add_sub_cancel]
  have hnear := v.interval (last_gap hx0.le (show i+1 ≤ lastIndex n x from hi.high))
    (gap_anti x (Nat.le_succ i)) (first_gap hi.low) (y := x/S)
    (by rw [he]; exact point_lt (last_lt hi.high)) (by rw [he]; exact point_nonpos _)
    (by rw [he]; exact hi.valid) (by rw [he]; exact v.next_fails hx hc rfl)
  simpa only [he] using hnear

end
end Arci
