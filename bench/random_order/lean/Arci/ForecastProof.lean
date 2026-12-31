import Arci.TotalPay

/-! Forecast menus. The two legality tests are exactly the two endpoints
of the bound obtained by splitting the gap between the orders. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem gap_split (r : ℤ) (t : Order → ℤ) (T : Order → Trial n Ω)
    (hk : 0 < gap r t)
    (hc : (T true).M + (T false).M + 2 * ((r : ℝ) / S) ≤ 0) :
    let L := (units (gap r t) : ℝ)
    ∃ z : ℝ, 0 ≤ z ∧ z ≤ L ∧ (z = 0 ∨ z ≤ (t true : ℝ) - (T true).M) ∧
      (L - z = 0 ∨ L - z ≤ (t false : ℝ) - (T false).M) := by
  intro L
  have hL : 0 < L := units_pos hk
  have he : L = 2 * ((r : ℝ) / S) + t true + t false := by
    unfold L gap
    push_cast
    field_simp [S_real.ne']
    ring
  refine ⟨min L (max 0 ((t true : ℝ) - (T true).M)), le_min hL.le (le_max_left _ _),
    min_le_left _ _, ?_, ?_⟩
  · rcases le_total 0 ((t true : ℝ) - (T true).M) with h | h
    · right; rw [max_eq_right h]; exact min_le_right _ _
    · left; rw [max_eq_left h, min_eq_right hL.le]
  · rcases le_total L (max 0 ((t true : ℝ) - (T true).M)) with h | h
    · left; rw [min_eq_left h, sub_self]
    · right; rw [min_eq_right h]
      linarith only [hc, he, le_max_right (0 : ℝ) ((t true : ℝ) - (T true).M)]

theorem forecastPay_le (f : Forecast n) {k : ℤ} (hk : 0 < k) (u : ℕ) (xs : Signs n) :
    forecastPay k f u xs ≤ u := by
  cases f with
  | list a => exact listPay_le a _ _ _ (list_cap a hk).1
  | total g b => exact totalPay_le g b u xs

theorem forecastPay_mean (f : Forecast n) (ok : f.valid = true) (T : Trial n Ω)
    {k : ℤ} (hk : 0 < k) (u : ℕ) {z : ℝ} (hz : 0 ≤ z) (hzL : z ≤ units k)
    (hzM : z = 0 ∨ z ≤ (f.target : ℝ) - T.M) :
    T.Q.E (fun ω => (forecastPay k f u (T.Y ω) : ℝ)) ≤
      u * chord (units k) (ceiling k f) z := by
  cases f with
  | list a => exact listPay_mean a ok T hk u hz hzL hzM
  | total g b =>
    simp only [Forecast.valid, decide_eq_true_eq] at ok
    exact totalPay_mean g ok.1 T hk u hzL hzM

theorem chord_pair {u v x y : ℕ} {L z : ℝ} (hL : 0 < L) (hz : 0 ≤ z) (hzL : z ≤ L)
    (hp : P * u + y * v ≤ 2 * P * P) (hm : x * u + P * v ≤ 2 * P * P) :
    u * chord L x z + v * chord L y (L - z) ≤ 2 * (P : ℝ) := by
  have hp' : (P : ℝ) * u + y * (v : ℝ) ≤ 2 * P * (P : ℝ) := by exact_mod_cast hp
  have hm' : (x : ℝ) * u + P * (v : ℝ) ≤ 2 * P * (P : ℝ) := by exact_mod_cast hm
  apply le_of_mul_le_mul_right _ (mul_pos P_real hL)
  calc
    _ = ((P : ℝ) * u + y * (v : ℝ)) * (L - z) + ((x : ℝ) * u + P * (v : ℝ)) * z := by
      have hx := rate_scale hL x
      have hy := rate_scale hL y
      unfold chord
      rw [add_mul, mul_assoc, mul_assoc (v : ℝ), sub_mul, sub_mul, mul_right_comm (rate L x),
        mul_right_comm (rate L y), hx, hy]
      ring
    _ ≤ _ := (add_le_add (mul_le_mul_of_nonneg_right hp' (sub_nonneg.mpr hzL))
      (mul_le_mul_of_nonneg_right hm' hz)).trans_eq (by ring)

theorem forecasts_bounded (n : ℕ) (m : ℚ) : Bounded (forecasts n) m := by
  intro s b ok e xs
  let r := offset n m s
  change b.legal r = true at ok
  simp only [OrderBet.legal, Bool.and_eq_true, decide_eq_true_eq] at ok
  obtain ⟨⟨⟨_, hk⟩, _⟩, hp, hm⟩ := ok
  refine (forecastPay_le (b.pred e) hk (b.u e) xs).trans ?_
  apply Nat.le_of_mul_le_mul_left _ P_pos
  rw [Nat.mul_comm P (2 * P)]
  cases e
  · exact (Nat.le_add_left _ _).trans hm
  · exact (Nat.le_add_right _ _).trans hp

theorem forecasts_paired (n : ℕ) (r : ℤ) : Paired (forecasts n) r := by
  intro b ok Ω _ T hc
  change b.legal r = true at ok
  simp only [OrderBet.legal, Bool.and_eq_true, decide_eq_true_eq] at ok
  obtain ⟨⟨⟨⟨hf, hg⟩, hk⟩, _⟩, hp, hm⟩ := ok
  let L := (units (b.gap r) : ℝ)
  have hL : 0 < L := units_pos hk
  obtain ⟨z, hz, hzL, h1, h2⟩ := gap_split r (fun e => (b.pred e).target) T hk hc
  have hpos : 0 ≤ L - z := sub_nonneg.mpr hzL
  have hle : L - z ≤ L := sub_le_self _ hz
  exact (add_le_add (forecastPay_mean _ hf (T true) hk (b.u true) hz hzL h1)
    (forecastPay_mean _ hg (T false) hk (b.u false) hpos hle h2)).trans
    (chord_pair hL hz hzL hp hm)

theorem forecasts_fair {n : ℕ} (hn : 1 ≤ n) (m : ℚ) : FairMenu (forecasts n) m :=
  fair_of_paired hn (fun _ => forecasts_paired n _)

/-- Full error limits for the smaller rule allowing any two list/total forecasts. -/
theorem random_order_forecasts {p : Plan} (v : p.Valid n) {A : Fin p.k → Type}
    [∀ t, DecidableEq (A t)] (choose : Strategy n (OrderBet n)) (Q : Law Ω)
    (R : Ω → Path n p.k) (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p (forecasts n) choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p (forecasts n) choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  frame (forecasts_bounded n p.m) (forecasts_fair v.cases p.m) choose h

end
end Arci
