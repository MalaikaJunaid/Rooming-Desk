# Defending the matcher

## Keep the evidence

Consider “Dr. Álí Khan” and “Khan Ali”. Keep both raw values. For comparison only, case-fold Unicode, decompose accents, replace punctuation boundaries with spaces and remove leading titles. Token sorting rewards the same words in another order. Direct comparison still rewards the original sequence. Initials survive. Reference punctuation and leading zeros stay meaningful. A missing reference supplies no boost. IDs local to a hotel never enter the shared-ID rule.

A baseline uses an exact normalized name plus arrival only where that key occurs once on each side. A repeated key gives no proposal. It is easy to audit and misses spelling variants.

## Rank pairs

Compute all valid pairs once. RapidFuzz returns ratios out of 100. Divide by 100. Character TF-IDF considers two- through four-character pieces inside padded words. Less common pieces receive greater weight in the event. L2-normalized vector dot products give cosine similarity. It can connect Sara with Sarah. Different scripts or short initials can share too little information. This is a lexical representation and uses no neural inference.

- Name N = 0.45 × token-sort + 0.25 × direct + 0.30 × cosine.
- Arrival A and stay S score 1 for equal, 0.5 one apart, 0 otherwise. Room R scores 1 for equal known categories and 0 for conflicting known categories.
- Base = (0.70N + 0.15A + 0.10S + 0.05R) / available weight. An unknown category omits the term and reduces the denominator to 0.95.
- A verified equal and unique external reference yields 0.65 + 0.35 × base. Reused or numeric references require caution. A verified disagreement blocks automatic proposals. Manual overrides need a reason. Local IDs never override evidence.

For Sara, token and direct ratios are both 0.9474 and character cosine is about 0.7794. N is 0.897. Arrival is 1, stay is 0.5 and room is 1. Base is 0.8779. ID 00042 raises the ranking to 0.9573. The UI rounds to 96/100. A four-night request beginning 12 Jan ends 16 Jan. The response ends 15 Jan. The signed change for one room is 3 − 4 = −1. One issue covers the related checkout and duration changes.

## Solve the assignment

A hotel operations team cannot safely use the same reservation for two people. Every agency row has its own no-match choice. SciPy minimizes total cost on a rectangular matrix. Use 1 minus the score for eligible real edges, 0.28 for the row's private dummy and 2 for forbidden edges. A score of exactly 0.72 goes to the dummy.

| Cost | H1 | H2 | A1 dummy | A2 dummy |
|---|---:|---:|---:|---:|
| A1 | 0.04 | 0.06 | 0.28 | 2 |
| A2 | 0.05 | 2 | 2 | 0.28 |

Greedy A1→H1 leaves A2 unmatched for total cost 0.32. Global A1→H2 and A2→H1 costs 0.11. The non-top choice needs review. The unit test uses the corresponding similarity matrix.

Compute the agency and hotel margins against the best other eligible candidate or 0.72 before allocation. Strong suggestions need 0.92, both gaps at least 0.08, mutual top rank, supporting evidence and no warning. Duplicate maxima are withheld on the contested side. For Sam Ali both agency rows score 1 against the same hotel record, making the hotel-side margin zero. A row-order tie-break would invent certainty. Open Choose a hotel record to inspect candidates while both rows remain open. Stable input order resolves residual solver ties without granting confidence.

## Reconcile and learn

Keep confirmed links locked. Reject an edge and solve only with unclaimed rows and available edges. Undo restores the previous decisions and appends a UTC audit event. A request for correction stays outstanding until the reviewer records evidence of resolution. Review actions never mutate the source. Private reviews record authenticated accounts. The local database and imported audit entries can be edited by someone with filesystem access.

The 300 × 300 cap allows 90,000 real comparisons. At 50,000 per side there would be 2.5 billion. A single dense float64 score matrix would take about 20 GB before other evidence or dummy columns. Retrieve candidates using trusted IDs, overlapping date windows and name indexes. Measure candidate recall first. Solve independent connected components separately and route huge collision groups to review.
