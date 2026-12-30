# Engineering interview practice

**How would you describe this product in 30 seconds?** A coordinator imports the agency’s rooming list and hotel confirmations. The desk proposes one-to-one links and surfaces missing rooms, shorter stays and price differences. A reviewer verifies identity, requests corrections and compares the next return. It runs locally and can optionally talk to a compatible hotel endpoint. The next field test should measure both time and mistakes.

**1. Why separate identity and discrepancy?** A stay can belong to the correct guest while its departure is wrong. Confirming identity locks the pair. Issue disposition remains open until an explicit decision.

**2. Why avoid greedy matching?** Two guests can compete for the same room. The solver minimizes the total assignment cost under one-to-one constraints and allows an unmatched outcome. Explain the two-row matrix in engineering.md.

**3. Is 92 a probability?** It is a heuristic eligibility threshold. It also requires clear margins on both sides and no risk flags. Measure precision and review workload before changing it.

**4. Where can a false positive occur?** A reused or incorrectly entered booking reference can overwhelm name evidence. Duplicates, weak names and incompatible initials require review. A false proposal and a false human confirmation have different consequences.

**5. How do Arabic variants work?** Normalize Unicode, remove marks and compare canonical token variants with a discount. A spelling dictionary has limited coverage. Require independent stay evidence and human review.

**6. Why include TF-IDF?** Local character fragments help with spelling variation and do not need a hosted model. Test its contribution by removing the cosine term while keeping all other controls fixed.

**7. How do you prevent leakage?** Keep event, booking and identity codes disjoint across splits. Exclude adjudication keys from features. Fit the classifier on train and calibrate on validation. Reserve test events for a frozen comparison.

**8. How is the customer protected from duplicate sends?** The operator checks the exact payload. A fresh GET guards against a stale reservation. The same change reuses a fingerprint and a persistent receipt. A remote server must also honor idempotency after uncertain failures.

**9. How do you verify an export?** Reopen the generated XLSX. Count every source ID exactly once in primary buckets. Check signs, currencies, dates, leading zeroes, text safety, audit and outstanding issues.

**10. What can checkpoints prove?** They restore context and a structurally checked decision history. They are editable local files. They do not authenticate reviewers or prove that a hotel made a change.

**11. How would this scale?** Partition by property and generate sparse candidate sets before solving connected components. Measure how many true candidates blocking loses. Never silently discard ambiguous rows.

**12. What business outcome matters?** The number of wrong arrivals and missed disputes, alongside minutes required per comparable event. Run a counterbalanced study and report failures and completion rate with time saved.

**Practice exercise.** Walk through an approved, de-identified stay with a changed departure. Explain why the identity evidence held, why the financial difference stayed provisional, which action contacted the hotel, and what allowed the discrepancy to close. Be precise about what you tested locally and what still needs external validation.

## Questions about the Integration Hub

**13. Why use POST for a read?** Mews defines read operations with a POST body containing authorization and filters. The client fixes the demo host and checks each operation against a four-entry list. A method name alone cannot establish whether a call changes records.

**14. What does a failed refresh do?** The adapter builds and validates a snapshot before it can enter the review. Incomplete pages, access errors or an empty eligible refresh leave the original review intact. The operator chooses when to promote a successful comparison. Stored checkpoints retain scope, so resuming a practice review keeps outbound actions blocked.

**15. How do you know a correction was made?** Compare a verified pair against the same property's next return using a unique stable local ID. If Maya's identity remained unconfirmed before saving, a changed checkout alone cannot close the issue on resume. The parameterized checkpoint test covers both outcomes. A changed field indicates what the system returned. It cannot identify who made the edit.

**16. Why did only 14 stays qualify out of 217?** The request returned more than future guest stays. The observed property had other resources, cancelled bookings and a tentative booking in the window. Explain the exclusions before discussing assignment. The ratio is unrelated to matcher precision.

**17. What did live testing uncover?** The shared demo can rate-limit a refresh. The UI preserves the active review, respects the provider's delay, and can complete after a bounded retry. A live browser run recorded one retry. Tests inject a transport and a delay function to exercise this path without consuming shared quota.

**18. What would you change before hotel deployment?** Agree on booking scope, occupancy and account-holder semantics. Test role boundaries with the customer, isolate tenants, protect backups, agree deletion rules and set monitoring thresholds. Validate against authorized ground truth. Keep all writes disabled until an approved contract and reversal process exist.

## Defending the team workflow

**How do two reviewers avoid losing work?** Each editor loads a database version. An update must match the event ID and that version. A competing write increments the version first. The stale editor gets a conflict and must reopen the saved review. The decision, activity record and associated review metric commit together.

**Could a coordinator pretend to be a supervisor?** The server resolves the session digest to the account and checks permissions before dispatch. Client role labels cannot grant correction submission or metrics access. The machine owner can still edit SQLite directly.

**Why can a 95% match require action?** The score ranks likely identities. Maya’s departure differs by one night. Confirming the link leaves the checkout issue open.

**What can the model benchmark establish?** It measures recovery of transliterations under constructed conditions. A reservation trial also needs verified absences, repeat guests and independent adjudication. A pilot needs paired timing and errors.

**How would you demonstrate ownership?** Trace a correction from ui/events.js through ui/team.py and ui/views.py to rooming/review.py and the conditional database update. Run tests/test_team.py. Change an assumed permission in a disposable branch, predict which test will fail and verify the result.
