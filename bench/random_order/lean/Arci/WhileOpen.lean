import Arci.Balance
import Arci.Trace

/-!
# Stopped campaigns

A positive-mass label that can occur in a live round fixes the played
history. Only such a label needs a fair draw, independence and the
appropriate half of the loss condition. No hypotheses on hypothetical
rounds or hidden information after stopping enter the argument.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n : ℕ} {B Ω : Type} [Fintype Ω] {M : Menu n B} {p : Plan}
variable {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
variable {Q : Law Ω} {R : Ω → Path n p.k} {H : ∀ t : Fin p.k, Ω → A t}

/-- Even a stopped state's saved history is a prefix of the reports. -/
theorem history_prefix (p : Plan) (M : Menu n B) (choose : Strategy n B)
    (rs : ℕ → Observed n) (t : ℕ) :
    let xs := (replay p M choose rs t).history
    xs = (List.range xs.length).map rs := by
  induction t with
  | zero => rfl
  | succ t ih =>
    simp only [replay, advance, settle]
    split
    · next hr =>
      split
      · simp [strategy_input p M choose rs t hr, List.range_succ]
      · exact ih
    · exact ih

/-- A history matching a live one fixes the whole state, including the
fact that play has not stopped. This also handles refusals of a choice. -/
theorem live_history (p : Plan) (M : Menu n B) (choose : Strategy n B)
    {rs us : ℕ → Observed n} {t : ℕ} (run : (replay p M choose rs t).verdict = .running)
    (same : (replay p M choose us t).history = (replay p M choose rs t).history) :
    replay p M choose us t = replay p M choose rs t := by
  have h := history_prefix p M choose us t
  dsimp only at h
  rw [same, strategy_input p M choose rs t run, List.length_map, List.length_range] at h
  exact replay_congr p M choose fun j hj => List.map_inj_left.mp h.symm j (List.mem_range.mpr hj)

/-- Each positive-mass live sample fixes a class with a common history.
C1–C4 are needed only in such classes. Empty and fully stopped classes are free. -/
def WhileOpen (p : Plan) (M : Menu n B) (choose : Strategy n B) (s : Side)
    (Q : Law Ω) (R : Ω → Path n p.k) {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
    (H : ∀ t : Fin p.k, Ω → A t) : Prop :=
  ∀ t x (hx : 0 < Q.prob (H t) x) (w : Ω), 0 < Q.weight w → H t w = x →
    (replay p M choose (stream (R w)) t.val).verdict = .running →
    (∀ u, 0 < Q.weight u → H t u = x →
      (replay p M choose (stream (R u)) t.val).history =
      (replay p M choose (stream (R w)) t.val).history) ∧
    (let L := Q.given (H t) x hx
     let r := fun ω => R ω t
     ∃ h : Fair L r, Within L r h ∧ Null s p.m (loss L r h))

theorem Draws.while_open (M : Menu n B) (choose : Strategy n B) (s : Side)
    (h : Draws Q R H)
    (wrong : ∀ t x (hx : 0 < Q.prob (H t) x), Null s p.m (conditionalLoss h t x hx)) :
    WhileOpen p M choose s Q R H := by
  intro t x hx w hw he _
  refine ⟨?_, h.fair t x hx, h.within t x hx, wrong t x hx⟩
  intro u hu he'
  apply congrArg State.history
  apply replay_congr
  intro j hj
  have hk := Nat.lt_trans hj t.isLt
  simpa [stream, hk] using h.knows t u w hu hw (he'.trans he.symm) ⟨j, hk⟩ hj

theorem open_step (fm : FairMenu M p.m) (choose : Strategy n B) (s : Side)
    (h : WhileOpen p M choose s Q R H)
    (t : Fin p.k) (x : A t) (hx : 0 < Q.prob (H t) x) :
    (Q.given (H t) x hx).E
      (fun ω => ((replay p M choose (stream (R ω)) (t.val + 1)).balance s : ℝ)) ≤
    (Q.given (H t) x hx).E
      (fun ω => ((replay p M choose (stream (R ω)) t.val).balance s : ℝ)) := by
  by_cases live : ∃ w, 0 < Q.weight w ∧ H t w = x ∧
      (replay p M choose (stream (R w)) t.val).verdict = .running
  case neg =>
    apply le_of_eq
    apply Q.given_congr_pos
    intro w hw he
    have stop : (replay p M choose (stream (R w)) t.val).verdict ≠ .running :=
      fun run => live ⟨w, hw, he, run⟩
    rw [replay, advance, settle_locked _ _ _ _ _ stop]
  obtain ⟨w,hw,he,hr⟩ := live
  obtain ⟨same, fair, within, wrong⟩ := h t x hx w hw he hr
  let L := Q.given (H t) x hx
  let st := replay p M choose (stream (R w)) t.val
  have prior (ω : Ω) (hw' : 0 < Q.weight ω) (he' : H t ω = x) :
      replay p M choose (stream (R ω)) t.val = st :=
    live_history p M choose hr (same ω hw' he')
  have after : L.E (fun ω => ((replay p M choose (stream (R ω)) (t.val + 1)).balance s : ℝ)) =
      L.E (fun ω => ((advance p M choose st (observed (R ω t))).balance s : ℝ)) := by
    apply Q.given_congr_pos (H t) x hx
    intro ω hw' he'
    rw [replay, prior ω hw' he', stream_index]
  have before : L.E (fun ω => ((replay p M choose (stream (R ω)) t.val).balance s : ℝ)) =
      (st.balance s : ℝ) := by
    rw [← L.E_const (st.balance s : ℝ)]
    apply Q.given_congr_pos (H t) x hx
    intro ω hw' he'
    rw [prior ω hw' he']
  change L.E _ ≤ L.E _
  rw [after, before]
  exact advance_mean fm choose s st L (fun ω => R ω t) fair within wrong

theorem open_balance_mean (fm : FairMenu M p.m) (choose : Strategy n B) (s : Side)
    (h : WhileOpen p M choose s Q R H) :
    ∀ t ≤ p.k, Q.E (fun ω => ((replay p M choose (stream (R ω)) t).balance s : ℝ)) ≤ P := by
  intro t
  induction t with
  | zero => intro _; simp [replay, initial]
  | succ t ih =>
    intro ht
    exact (Q.total_le_image (H ⟨t, ht⟩) (open_step fm choose s h ⟨t, ht⟩)).trans
      (ih (Nat.le_of_succ_le ht))

theorem frame_while_open (bd : Bounded M p.m) (fm : FairMenu M p.m)
    (choose : Strategy n B) (s : Side) (h : WhileOpen p M choose s Q R H) :
    Q.prob (fun ω => (run p M choose (R ω)).verdict) s.claim ≤ (1 : ℝ) / 40 := by
  have hpos : (0 : ℝ) < threshold := by exact_mod_cast (show 0 < threshold by decide)
  apply le_of_mul_le_mul_right _ hpos
  calc
    _ ≤ Q.E (fun ω => ((run p M choose (R ω)).balance s : ℝ)) := by
      apply Q.event_le _ _ _ _ (fun ω => Nat.cast_nonneg _)
      intro ω win
      exact_mod_cast (replay_invariant bd choose (stream (R ω)) s p.k).hit win
    _ ≤ P := open_balance_mean fm choose s h p.k le_rfl
    _ = _ := by simp only [threshold, Nat.cast_mul, Nat.cast_ofNat]; ring

end
end Arci
