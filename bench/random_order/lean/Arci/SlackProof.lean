import Arci.Misses

/-! The two order payments for kind 3. All ceilings and floors are the
ones from the executable rule. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : ℕ} {k : ℤ} {Ω : Type} [Fintype Ω]

theorem slackPrice_max (n : ℕ) (k : ℤ) : slackPrice n k ≤ 2*P := by
  apply Nat.div_le_of_le_mul
  rw [Nat.mul_comm _ (2*P)]
  exact Nat.mul_le_mul_left _ (Nat.le_add_right _ _)

theorem slackPrice_total (n : ℕ) (k : ℤ) :
    (slackPrice n k:ℝ) * (1+2^(allowance n k) * decay n (3*(units k:ℝ)/4)) ≤ 2*P := by
  have hx : (P:ℝ) * 2^allowance n k * decay n (3*(units k:ℝ)/4) ≤ slackCeiling n k := by
    rw [slackCeiling]
    apply le_trans _ (le_up _)
    rw [Rat.cast_mul,Rat.cast_mul,Rat.cast_natCast,Rat.cast_natCast,Nat.cast_pow,Nat.cast_ofNat,
      cast_decay,Rat.cast_div,Rat.cast_mul,Rat.cast_ofNat,Rat.cast_ofNat]
  have h : (slackPrice n k:ℝ) * (P+(slackCeiling n k:ℝ)) ≤ 2*P*(P:ℝ) := by
    exact_mod_cast Nat.div_mul_le_self (2*P*P) (P+slackCeiling n k)
  apply le_of_mul_le_mul_right _ P_real
  rw [mul_assoc]
  apply le_trans _ h
  apply mul_le_mul_of_nonneg_left _ (Nat.cast_nonneg _)
  linarith only [hx]

theorem divide_le (u v m : ℕ) :
    ((u / 2^(m-v):ℕ):ℝ) ≤ (u:ℝ) * 2^v * (1/2)^m := by
  apply (div_money _ (show 0 < 2^(m-v) by positivity)).trans
  rw [Nat.cast_pow,Nat.cast_ofNat,div_pow,one_pow,← mul_div_assoc,mul_one]
  apply (div_le_div_iff₀ (by positivity) (by positivity)).mpr
  rw [mul_assoc,← pow_add]
  exact mul_le_mul_of_nonneg_left (pow_le_pow_right₀ (by norm_num) (by omega)) (Nat.cast_nonneg _)

theorem SlackBet.max_price (b : SlackBet n) (r : ℤ) (e : Order) (xs : Signs n) :
    b.pay r e xs ≤ slackPrice n (b.gap r) := Nat.div_le_self _ _

theorem SlackBet.order_facts (b : SlackBet n) {r : ℤ} (ok : b.legal r) (e : Order) :
    separate (b.lists e).need (b.lists e).free ∧ 0 < b.gap r := by
  simp only [legal,Bool.and_eq_true,decide_eq_true_eq] at ok
  cases e
  · exact ⟨ok.1.2,ok.2⟩
  exact ⟨ok.1.1,ok.2⟩

theorem SlackBet.pay_seen (b : SlackBet n) {r : ℤ} (ok : b.legal r) (e : Order)
    {xs ys : Signs n} (h : Hides ys xs) :
    (b.pay r e ys:ℝ) ≤ (slackPrice n (b.gap r):ℝ) * 2^allowance n (b.gap r) *
      (1/2)^(misses (b.lists e) xs) := by
  apply (divide_le _ _ _).trans
  exact mul_le_mul_of_nonneg_left (pow_le_pow_of_le_one (by norm_num) (by norm_num)
    ((b.lists e).misses_hidden (b.order_facts ok e).1 h)) (by positivity)

theorem SlackBet.order_mean (b : SlackBet n) {r : ℤ} (hn : 0 < n) (ok : b.legal r)
    (e : Order) (T : Trial n Ω) {z : ℝ} (hz : z = 0 ∨ z ≤ ((b.lists e).target:ℝ)-T.M) :
    T.Q.E (fun ω => (b.pay r e (T.Y ω):ℝ)) ≤ (slackPrice n (b.gap r):ℝ) ∧
    T.Q.E (fun ω => (b.pay r e (T.Y ω):ℝ)) ≤
      (slackPrice n (b.gap r):ℝ) * 2^allowance n (b.gap r) * decay n z := by
  constructor
  · exact T.Q.E_le_const fun _ => Nat.cast_le.mpr (b.max_price _ _ _)
  apply (T.Q.E_mono (fun ω => b.pay_seen ok e (T.hidden ω))).trans
  rw [Law.E_smul]
  exact mul_le_mul_of_nonneg_left
    ((b.lists e).misses_mean hn (b.order_facts ok e).1 T hz) (by positivity)

theorem slack_sum {L z u p q m : ℝ} (hn : 0 < n) (hu : 0 ≤ u) (hm : 0 ≤ m)
    (hv : m*decay n (L/4) ≤ 1)
    (hp : p ≤ u ∧ p ≤ u*m*decay n z)
    (hq : q ≤ u ∧ q ≤ u*m*decay n (L-z)) :
    p+q ≤ u*(1+m*decay n (3*L/4)) := by
  by_cases h : z ≤ L/4
  · have hh := mul_le_mul_of_nonneg_left (decay_anti n (by linarith : 3*L/4 ≤ L-z))
      (mul_nonneg hu hm)
    linarith only [hp.1,hq.2,hh]
  by_cases h' : 3*L/4 ≤ z
  · have hh := mul_le_mul_of_nonneg_left (decay_anti n h') (mul_nonneg hu hm)
    linarith only [hq.1,hp.2,hh]
  have hh := mul_le_mul_of_nonneg_left (decay_middle hn (le_of_not_ge h) (le_of_not_ge h'))
    (mul_nonneg hu hm)
  linarith only [hp.2,hq.2,hh,mul_le_mul_of_nonneg_left hv hu]

theorem slack_bounded (n : ℕ) (m : ℚ) : Bounded (slack n) m := by
  intro s b _ e xs
  exact (b.max_price _ _ _).trans (slackPrice_max _ _)

theorem slack_paired (hn : 1 ≤ n) {r : ℤ} (hr : (r:ℝ)/S < n) : Paired (slack n) r := by
  intro b ok Ω _ T hc
  change b.legal r = true at ok
  have hk := (b.order_facts ok true).2
  obtain ⟨z,_,_,hz,hw⟩ := gap_split r (fun e => (b.lists e).target) T hk hc
  have hv := (allowance_iff hn hk (b.gap_lt hr) (allowance n (b.gap r))).mp le_rfl
  exact (slack_sum hn (Nat.cast_nonneg _) (by positivity) hv
    (b.order_mean hn ok true (T true) hz) (b.order_mean hn ok false (T false) hw)).trans
    (slackPrice_total _ _)

theorem slack_fair {p : Plan} (v : p.Valid n) : FairMenu (slack n) p.m :=
  fair_of_paired v.cases (fun s => slack_paired v.cases (offset_lt v s))

end
end Arci
