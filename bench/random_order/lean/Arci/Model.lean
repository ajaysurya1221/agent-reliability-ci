import Arci.Law
import Arci.Stopping

/-!
Finite campaign laws and the conditioning used on the page.
A law on the sample space carries both the true pairs and their loss indicators.
Conditioning first on H and then on the coin is conditioning the same law twice.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n k : Nat} {B Ω α : Type} [Fintype Ω]

namespace Law
variable (Q : Law Ω) [DecidableEq α]

theorem exists_pos (X : Ω → α) (x : α) (hx : 0 < Q.prob X x) :
    ∃ ω, 0 < Q.weight ω ∧ X ω = x := by
  by_contra h
  apply hx.ne'
  apply sum_eq_zero
  intro ω _
  unfold piece
  split
  · next he => exact le_antisymm (le_of_not_gt fun hw => h ⟨ω, hw, he⟩) (Q.nonneg ω)
  · rfl

theorem given_congr_pos (X : Ω → α) (x : α) (hx : 0 < Q.prob X x)
    {f g : Ω → ℝ} (h : ∀ ω, 0 < Q.weight ω → X ω = x → f ω = g ω) :
    (Q.given X x hx).E f = (Q.given X x hx).E g := by
  apply sum_congr rfl
  intro ω _
  rcases (Q.nonneg ω).eq_or_lt with hz | hw
  · simp [given, piece, ← hz]
  by_cases he : X ω = x
  · rw [h ω hw he]
  · simp [given, piece, he]

/-- Only the image of H needs to be finite. Its codomain can be arbitrary. -/
theorem total_le_image (X : Ω → α) {f g : Ω → ℝ}
    (cond : ∀ x (hx : 0 < Q.prob X x), (Q.given X x hx).E f ≤ (Q.given X x hx).E g) :
    Q.E f ≤ Q.E g := by
  let A := ↥(univ.image X)
  let Y : Ω → A := fun ω => ⟨X ω, mem_image_of_mem X (mem_univ _)⟩
  apply Q.total_le Y
  intro y hy
  have hp (ω : Ω) : Q.piece Y y ω = Q.piece X y.val ω := by
    by_cases h : X ω = y.val
    · have h' : Y ω = y := Subtype.ext h
      simp [piece, h', h]
    · have h' : Y ω ≠ y := fun e => h (congrArg Subtype.val e)
      simp [piece, h', h]
  have he : Q.prob Y y = Q.prob X y.val := sum_congr rfl (fun ω _ => hp ω)
  have hx : 0 < Q.prob X y.val := he ▸ hy
  have hc := cond y.val hx
  simp only [given, E, hp, he] at hc ⊢
  exact hc

end Law

/-- C1. True is the old-first order. -/
def Fair (Q : Law Ω) (R : Ω → Round n) : Prop :=
  ∀ e : Order, Q.prob (fun ω => (R ω).order) e = 1 / 2

/-- C2. For fixed pre-draw information, these are the two laws.
Their marginals on the true pairs are L+ and L-. -/
def inOrder (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R) (e : Order) : Law Ω :=
  Q.given (fun ω => (R ω).order) e (by rw [h e]; norm_num)

/-- C3. Joint point masses of all N true pairs factor, separately in each order. -/
def Within (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R) : Prop :=
  ∀ e, (inOrder Q R h e).Independent (fun ω => (R ω).truth)

def meanDiff (Q : Law Ω) (X : Ω → Results n) : ℝ :=
  (∑ i, Q.E (fun ω => (diff (X ω i) : ℝ))) / n

/-- C4 uses the arithmetic mean of the two expected mean differences.
No loss flag appears here or in the independence requirement. -/
def loss (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R) : ℝ :=
  let a := fun e => meanDiff (inOrder Q R h e) (fun ω => (R ω).truth)
  (-(a true + a false)) / 2

def Null (s : Side) (m : ℚ) (l : ℝ) : Prop :=
  match s with
  | .pass => (m : ℝ) ≤ l
  | .block => l ≤ (m : ℝ)

/-- Second hypothesis of the frame. This concerns the actual rounded
payment on the observable report. Lost pairs may depend on everything. -/
def FairMenu (M : Menu n B) (m : ℚ) : Prop :=
  ∀ s b, M.legal (offset n m s) b = true →
    ∀ {Ω : Type} [Fintype Ω] (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R),
      Within Q R h → Null s m (loss Q R h) →
      Q.E (fun ω => (M.pay (offset n m s) b (R ω).order (seen s (observed (R ω))) : ℝ)) ≤ P

variable {A : Fin k → Type} [∀ t, DecidableEq (A t)]

/-- H fixes the entire earlier observable history on the support of the law.
No nesting of the hidden information is required. -/
def Knows (Q : Law Ω) (R : Ω → Path n k) (H : ∀ t : Fin k, Ω → A t) : Prop :=
  ∀ t ω ω', 0 < Q.weight ω → 0 < Q.weight ω' → H t ω = H t ω' →
    ∀ j : Fin k, j < t → observed (R ω j) = observed (R ω' j)

/-- The common hypotheses of the two directional bounds. -/
structure Draws (Q : Law Ω) (R : Ω → Path n k) (H : ∀ t : Fin k, Ω → A t) : Prop where
  knows : Knows Q R H
  fair : ∀ t x (hx : 0 < Q.prob (H t) x),
    Fair (Q.given (H t) x hx) (fun ω => R ω t)
  within : ∀ t x (hx : 0 < Q.prob (H t) x),
    Within (Q.given (H t) x hx) (fun ω => R ω t) (fair t x hx)

def conditionalLoss {Q : Law Ω} {R : Ω → Path n k} {H : ∀ t, Ω → A t} (h : Draws Q R H)
    (t : Fin k) (x : A t) (hx : 0 < Q.prob (H t) x) : ℝ :=
  loss (Q.given (H t) x hx) (fun ω => R ω t) (h.fair t x hx)

end
end Arci
