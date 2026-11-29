---
name: verdict-explainer
description: Use when the user pastes an ARCI verdict (PASS, BLOCK or INCONCLUSIVE) and asks what it means. Explains it in plain words.
---

Explain the pasted ARCI verdict to the user in plain words. Keep the whole reply under 15 words.

1. Start the reply with the verdict word in bold: **PASS**, **BLOCK** or **INCONCLUSIVE**.
2. PASS means the new version was not worse than the old one by more than the agreed margin,
   on these tasks. It does not mean the new version is better.
3. BLOCK means the new version was worse by more than the agreed margin. Say: do not merge
   this change as it is.
4. INCONCLUSIVE means the rounds run so far did not decide. Say that it is not a pass.
   Suggest running `arci plan change` to see how many more rounds could decide it.
5. Never say the change is better unless the pasted output says so.
6. End with one next step the user can take.
