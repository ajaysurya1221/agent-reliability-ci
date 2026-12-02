# Forward 2 independent recount

All 225 registered values matched. The nine plans agreed on R, K, cutoff and marked status (36 values). Across the ten margin truths, all 90 PASS counts and all 90 BLOCK counts matched. All nine plan classifications also matched. There were no differences to explain.

The registered recount took 9.09 seconds of wall time, measured from the start of planning through the save of `recount.json`. Each planning truth used two blocks of 10,000 streams. Each audit truth used twenty. The comparison first read the reference after the independent numbers had been saved.

For classification, the recount evaluated both inclusive binomial tails at 0.025. By monotonicity, the upper-tail probability below 0.05/180 is equivalent to a lower confidence bound above 0.025. The lower-tail probability at or below 0.05/180 is equivalent to an upper confidence bound at or below 0.025. The comparison covers the resulting classifications. Individual confidence-bound values were outside the requested fields.

No ambiguities remained for the registered comparison fields.
