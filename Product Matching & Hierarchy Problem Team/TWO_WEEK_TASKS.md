# Product Matching and Hierarchy Two Week Task List

This checklist covers the Product Matching & Hierarchy team. The goal is to move from the existing iPhone matching prototype to confirmed product groups that the database, API and website can use.

The proposed dates are **November 16-22, 2026** and **November 23-29, 2026**. The work follows the Week 4 and Week 5 goals in the execution plan; that mapping assumes the recently delivered Week 3 work is the starting point. Iftikhar owns all matching and evaluation tasks below, following the updated ownership decision. Database and backend handoffs require coordination with those teams.

## Professor's comparison assignment

Each of the eight members, including Poyraz, labels **250 comparisons**, for **2,000 total**. Iftikhar owns the matching algorithms, evaluation and consolidation; Poyraz retains his 250-comparison labelling assignment.

See the [assignment PDF](../output/pdf/PriceMatch_Comparison_Assignments.pdf) and [comparison pack instructions](data/manual/comparison_campaign_2026-11-17/README.md). The packs cover eight categories; extend the current iPhone-only evaluator and add category-specific Hybrid rules before evaluating them. Do not feed the new packs into the phone evaluator unchanged.

## Starting point

- The existing prototype compares Beymen and Pozitif iPhones and separates confirmed matches, review cases and unmatched listings.
- The saved run reports **77 confirmed pairs** and **155 review pairs** out of 857 candidate pairs. These are pair counts, not canonical product counts.
- The evaluation is explicitly exploratory. It starts with 100 labelled pairs; six are out of scope and five repeated normalized pairs are counted once. One remaining reference pair is unresolved, leaving 88 scored examples.
- The saved hybrid result has precision 1.00, recall 0.90 and F1 approximately 0.947 on that exploratory sample. These are baseline observations, not independent test results or evidence of perfect matching in production.
- The matcher exports pairs, while the backend needs a mapping from individual listings to canonical products. The new database importer deliberately keeps listings separate until that mapping is available.

## This week - November 16-22

**Goal:** Improve and document the matcher, prepare reliable evaluation data, and deliver a first product-group export.

- [ ] **1. Confirm product identity and hierarchy scope.** Owner: Iftikhar. Record what the professor means by the hierarchy problem and the agreed MVP scope. Document how category, model, storage, colour, condition and bundle status affect a match. Completion check: the team has written examples of a confirmed match, a conflicting variant and an uncertain pair, and has recorded any unresolved hierarchy question.

- [ ] **2. Consolidate the eight comparison packs and finish the development and test sets.** Owner: Iftikhar. Validate the 2,000 returned comparisons, adjudicate uncertain labels, and adapt the evaluator and Hybrid rules to the assigned categories before reporting results. Resolve or explicitly exclude the unresolved reference pair, preserve the out-of-scope and duplicate accounting, and add difficult negative examples where needed. Assign `dev` and `test` partitions, keeping every shared listing or product variant in one partition. Completion check: the evaluator accepts the split without overlap, and label counts and labelling rules are documented. Reserve the test set for the final evaluation next week.

- [ ] **3. Improve matching rules and expose the threshold setting.** Owner: Iftikhar. Use the recorded error cases to improve normalization and attribute checks. Make the similarity threshold configurable and use the same setting in matching and evaluation. Completion check: model, storage and colour conflicts cannot become confirmed matches through name similarity, and missing evidence stays in review.

- [ ] **4. Compare thresholds using development data.** Owner: Iftikhar. Compare the existing methods on the same development examples, record precision, recall, F1 and review counts, and explain the chosen threshold. Completion check: the report identifies remaining false matches and missed matches with examples. Do not select settings from the reserved test results.

- [ ] **5. Agree the backend format and export product groups.** Owner: Iftikhar; coordinate with Yake and Fatima. Reconcile the backend's proposed format with the new `listing_id` database identity. Export one row per listing with its source IDs, canonical ID/name, decision status, method/reason and algorithm version; agree whether a score is required. Completion check: a sample confirmed pair shares one canonical ID, each listing belongs to at most one confirmed group, all group members have compatible variants, and uncertain listings are not merged. Canonical IDs must stay stable across identical reruns and price-only changes.

- [ ] **6. Package the weekly handoff.** Owner: Iftikhar. Update the team readme with setup, actual commands, input/output descriptions and limitations; correct references to deleted preprocessing files and identify the older Category 12 experiment as separate from the iPhone workflow. Add regression checks for the matching rules changed this week. Completion check: another team member can reproduce the export and development report from the documented inputs.

**Finish this week when:** the revised rules, development report, reserved test set, documented sample export and reproduction instructions are ready for the database/backend handoff. Record any dependency that prevents integration.

## Next week - November 23-29

**Goal:** Use confirmed matches in the integrated prototype and report quality on the reserved test data.

- [ ] **7. Integrate the confirmed mapping with the database and API.** Owner: Iftikhar for the matching handoff; coordinate implementation with Fatima and Yake. Confirm that the backend models support migration 002, then import the agreed mapping while preserving offer IDs, listing IDs and price history. Completion check: a known matched product returns offers from both retailers, a review case stays separate, and importing the same mapping twice does not create duplicates.

- [ ] **8. Run the workflow on a fresh agreed data snapshot.** Owner: Iftikhar; request updated cleaned specifications and dated prices from Umut and Esra. Record input dates and algorithm settings, rerun matching, and check existing versus new listings. Completion check: price-only updates preserve product identity, missing or invalid prices are handled explicitly, and the output retains usable source dates and links. The currently saved price samples are dated November 6 and must not be presented as live prices.

- [ ] **9. Evaluate the frozen matcher on the reserved test set.** Owner: Iftikhar. Freeze the rules and threshold before using the test labels. Report sample sizes, precision, recall, F1, review coverage and representative errors; compare against the baseline on the same test partition. Completion check: the report distinguishes the earlier exploratory results from independent test results and states the remaining limitations.

- [ ] **10. Verify the approved hierarchy and variant behaviour.** Owner: Iftikhar. Implement or complete the hierarchy work agreed in task 1 and check category filtering and product grouping. Completion check: phones and accessories are not grouped together, conflicting variants remain separate, and uncertain cases follow the documented review policy. Keep any unresolved supervisor decision visible as a blocker.

- [ ] **11. Verify the website journey and prepare the weekly demo.** Owner: Iftikhar for matching evidence; coordinate with Yake, Isah and Ayse. Trace selected listings through the mapping, database, API and comparison page. Completion check: one real product shows correctly sorted retailer offers and source links, a conflicting variant remains separate, an uncertain listing is not falsely grouped, and the demo can be repeated from written instructions. Summarize completed work and remaining issues.

**Finish next week when:** the integrated build displays offers for confirmed product groups, preserves uncertain listings separately, survives a repeat import, and has a reproducible demo plus an independent evaluation report.

**Stretch task:** After the integration and evaluation checks pass, consider another supported phone family or retailer pair. Add suitable labels and variant rules before reporting quality for the expanded scope.

## Source references

- [Eight-week execution plan](../Data%20Collection%20%26%20Processing%20Team/PriceMatch-CIMRI%2CAKAK%C3%87E%208-Week%20Execution%20Plan.docx): responsibilities and Week 4-5 goals.
- [Matching run](data/results/matching_run.json), [evaluation metadata](data/results/evaluation_run.json) and [algorithm comparison](data/results/algorithm_comparison.csv): saved prototype results.
- [Matcher](match_products.py), [matching rules](matching_rules.py) and [evaluator](compare_algorithms.py): current behaviour and supported evaluation partitions.
- [Backend integration contract](../Database%20%26%20Backend%20Development%20Team/backend/INTEGRATION.md): proposed per-listing mapping and team handoffs.
- [Week 3 importer](../Database%20%26%20Backend%20Development%20Team/scripts/import_week3.py): current listing import and pending canonical mapping integration.
