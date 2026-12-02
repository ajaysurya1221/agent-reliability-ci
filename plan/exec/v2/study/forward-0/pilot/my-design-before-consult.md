# Forward 0: the orchestrator's own design, written before asking the consultant (2 Dec 2026)

- Setting: 12 tasks, margin 1/10, level 1/40 per direction, independent pairs with fixed per-task rates
  (the stakes 1 scenario set, identical and mixed tasks).
- Planning guess (what every method is told before the run): "no real change", with a guessed share of
  untied pairs: 3%, 14% or 30%. Each method plans from the guess only.
- Rivals: (1) fixed Tango score test with the number of rounds planned for 80% and for 90% power to PASS
  under the guess; (2) a group-sequential Tango test with 4 equally spaced looks and O'Brien-Fleming
  boundaries, maximum size planned for 90% power; (3) ARCI with its cap set to rival (1)'s 90% size, and
  ARCI with a cap of twice that.
- A rival qualifies only if its measured wrong-PASS and wrong-BLOCK rates at the boundary scenarios are
  each not clearly above 2.5% (lower 95% bound at most 2.5%); a calibrated variant with a smaller nominal
  level is added for any rival that fails.
- Truths: for each guess, the truth equals the guess, or is noisier, or has a real loss inside the margin
  (5 points), at the margin (10), just beyond (12.5), far beyond (20, 62.5).
- Measures: right answers, wrong decisions, no decision, mean rounds (a method that does not decide pays
  its full size).
- Win rule, fixed first: over a stated mix of truths, ARCI's mean rounds at least 10% below every
  qualifying rival's, with a right-answer rate within 2 points. Loss: a qualifying rival has fewer mean
  rounds at equal or better right-answer rate.
- My prediction: against fixed tests ARCI saves rounds on clear cases (breaks, clean copies) and loses
  right answers near the margin; against the group-sequential test ARCI does not win (a few-look test
  keeps most of the early stopping at a smaller price). Overall: no win by the rule above.
