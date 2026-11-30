# Product Matching — Week 4 and 5 Report

**Team 2, Product Matching.** Matching algorithm: Iftikhar. Matching evaluation: Poyraz.
**Date:** 29 November 2026, updated 30 November 2026
**Branch:** `iftikhar/week4-5-matching` (not yet pushed or merged)

This report covers the work done on 29 and 30 November 2026 for the Week 4 and Week 5 tasks, including the supervised machine-learning model. Every number below comes from a script in this folder that anyone can rerun; the command is given each time.

**30 November update:** the supermarket set (250 Migros–Çağrı pairs) was added as a fifth category, "food", and the model was retrained (version `ml-week5-v3`). The summary table in section 1 and the new section 1.1 are the current results. Sections 3.4–3.6 describe the 29 November version (`v2`, without food); they are kept because they document the error analysis and the before-and-after step. Those results are saved in `data/results/ml/v2_without_food/`.

---

## 1. Summary

| Item | Status |
|---|---|
| Supervised ML model (Logistic Regression and Random Forest) | **Done**: trained, tested on held-out pairs, saved |
| Category-aware conflict checks (models, sizes, variants, codes) | **Done**, inside the model |
| Configurable threshold, same setting in matching and evaluation | **Done** (`--threshold`) |
| Matcher runs on a new data snapshot | **Done** (`--data`, `--output`) |
| Decision method and reason stored with each decision | **Done** (`decision_method`, `reason`, `ml_probability`) |
| Uncertain pairs kept unconfirmed | **Done**: "review" pairs are never confirmed, not even by the model |
| Documentation of invocation and outputs | **Done** (`readme`) |
| Iftikhar's 250 cosmetics comparisons | **Pairs prepared; labelling still to do** |
| Threshold sweep and performance update (Poyraz's tasks) | Partly covered by the results below; to agree with Poyraz |
| Database and website integration | Fatima's database uses this folder's Week 3 matcher output (49 canonical iPhone groups, 155 pending reviews). A repeatable import of new matching runs is still to agree with her |
| Supermarket (food) set | **Added 30 November**: 250 Migros–Çağrı pairs, now part of training and testing |

**Current result (v3, 30 November)** on 283 held-out test pairs (99 true matches), where no listing appears in both training and test. Command: `python train_model.py`.

| Method | Correct matches | Wrong matches | Missed | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| **Random Forest + conflict check (saved model)** | 92 | 7 | 7 | 0.929 | 0.929 | **0.929** |
| Logistic Regression | 90 | 6 | 9 | 0.938 | 0.909 | 0.923 |
| Rules, best per category | 80 | 3 | 19 | 0.964 | 0.808 | 0.879 |
| TF-IDF cleaned | 76 | 43 | 23 | 0.639 | 0.768 | 0.697 |
| RapidFuzz cleaned | 77 | 55 | 22 | 0.583 | 0.778 | 0.667 |
| Exact name | 48 | 0 | 51 | 1.000 | 0.485 | 0.653 |

What this shows:
- **Both ML models and the rules are far ahead of name similarity alone:** F1 0.88–0.93, against 0.65–0.70.
- **The ML model finds 12 more true matches than the rules** (92 against 80) at the cost of 4 more wrong matches (7 against 3). Recall rises from 0.81 to 0.93; precision falls from 0.96 to 0.93.
- **The difference is clearer than on 29 November:** 0.05 F1, about 12 pairs on 99 test matches. Most of it comes from food and cosmetics.

### 1.1 Results per category (v3 test set)

| Category | Test pairs (matches) | Rules F1 | ML F1 (saved model) | Best name-only F1 | Main remaining errors |
|---|---|---|---|---|---|
| Phones | 28 (10) | 0.947 | **1.000** | 1.000 (TF-IDF) | None in this test set |
| Food | 75 (54) | 0.931 | **0.991** | 0.857 (TF-IDF) | One: "150 G" vs "150 ml" of the same yoghurt cereal |
| Dorms | 43 (18) | 0.941 | 0.941 | 0.000 | Two rooms the labeller judged equivalent though their room types differ |
| Cosmetics | 75 (17) | 0.571 | **0.686** | 0.619 (RapidFuzz) | Variant words not in the lists (Sensitive vs Extra Sensitive, Mach3 vs Fusion5, Siyahlar vs Renkliler); stores describing one product differently |
| Cars | 62 (0) | — | — | — | No matching car pairs in the test set; no score possible |

- **Food is the cleanest win.** Name similarity alone matches different sizes of the same product ("Kangal Sucuk 500 G" against "200 gr" scores 0.976). The size check removes all of those; rules alone miss 7 true matches that the model finds.
- **Cosmetics remains the hardest category,** because product names carry the shade, scent or strength as ordinary words.

Live example for the demo:

```
python train_model.py --predict "Namet Isıl İşlem Görmüş Kangal Sucuk 500 G" "Namet Isıl İşlem Görmüş Kangal Sucuk 200 gr" --category food
```
Result: probability 0.073, **not the same (size conflict)**, although the names score 0.976 in RapidFuzz.

**What changed in v3 besides the new data:**
- **Food uses the cosmetics rules as its rule baseline.** Food has no rule of its own yet, so the packaged-goods rule (same brand, size and numbers, similar names) stands in for it.
- **Each category now has its own random seed for the train/test split,** so adding a category no longer reshuffles the others. This is why the cosmetics, dorm and phone test pairs differ from the 29 November run.

---

## 2. The manual comparison data

Command: `python train_model.py` (prints the label counts first)

| File | Category | Pairs | same | not same | unsure / unlabelled |
|---|---|---|---|---|---|
| `phone_pairs_manual.csv` (Iftikhar) | Phones | 94 in scope | 34 | 59 | 1 |
| `cosmetics/` (Yake) | Cosmetics | 250 | 57 | 193 | 0 |
| `dorms/` (Umut) | Dorms | 250 | 76 | 174 | 0 |
| `cars/` (Esra) | Cars | 250 | 2 | 203 | 45 |
| `food/` (supermarket) | Food | 250 | 180 | 70 | 0 |
| `cosmetics_2/` (Iftikhar) | Cosmetics | 250 | — | — | 250 not labelled yet |

- 1,048 labelled pairs are used (798 before the food set). "comparable" counts as not the same, and "unsure" is left out.
- **Cars has only 2 matching pairs**, so the model learns almost nothing about car matches, and no car score can be reported.
- **Food:** `food/food_pairs_manual.csv` is the supermarket workbook (`food/migros_cagri_comparison_250.xlsx`) in the shared column format. Its 70 non-matches are almost all the same product in a different size (500 g vs 200 g, 5 L vs 3 L).
- The assignment lists eight people with 250 comparisons each. Five sets are in the repository: cosmetics, dorms, cars, food and the cosmetics set prepared for Iftikhar. The clothing sets (Fatima, Isah) and the bikes set (Ayse) are not.

### Iftikhar's 250 cosmetics pairs (new)

File: `data/manual/cosmetics_2/cosmetics_pairs_to_label.xlsx`

- **Source:** Gratis, Watsons and Rossmann price files of 29 November 2026 from the class scraping repository.
- **How the pairs were chosen:** with Yake's own candidate script (`data/manual/cosmetics/build_candidates.py`), run unchanged except for a new random seed and a larger pool of 500 candidates.
- **No overlap with Yake:** 128 candidates that share a product with Yake's 250 pairs were removed, and one repeated pair was replaced.
- **Same mix as Yake's set:** Gratis–Watsons 100, Gratis–Rossmann 75, Watsons–Rossmann 75; 40 % with similarity of at least 90, 40 % between 72 and 90, 20 % below 72.
- **The similarity score is hidden in the sheet** so it does not influence the judgement.
- **Kept apart from training:** `train_model.py` never trains on this set. Once it is labelled, the script scores every method on it as an "independent test", the cleanest evidence available, because nothing was designed with it.

---

## 3. The machine-learning model

Script: `train_model.py`

### 3.1 What the model learns from

Each pair of listings is turned into 22 numbers ("features"). All of them are computed from the two listings only; prices, the manual reason and the label are never inputs.

| Group | Features | What it captures |
|---|---|---|
| Name similarity | `token_sort`, `token_set`, `partial` (RapidFuzz), `tfidf_cosine`, `word_overlap`, `length_ratio`, `same_first_word`, `number_overlap` | How alike the two names are |
| Critical attributes (1 agree, −1 conflict, 0 unknown) | `model_code`, `size`, `variant_words`, `other_numbers`, `occupancy`, `room_type`, `year`, `version` | Whether the things that decide identity agree |
| Conflict flag | `critical_conflict` | 1 when any check for this category conflicts |
| Category | `is_phones`, `is_cosmetics`, `is_dorms`, `is_cars` | Lets the model weigh evidence differently per category |

The model learns **how much each piece of evidence should count**. The most important feature in the Random Forest is `critical_conflict` (importance 0.24), followed by TF-IDF similarity (0.10) and token-set similarity (0.09). Full list: `data/results/ml/ml_feature_importance.csv`.

### 3.2 Category-aware conflict checks

Which checks count as a hard conflict depends on the category:

| Category | Checks |
|---|---|
| Phones | Model code; storage; variant words (Pro, Max, Plus, Mini, Air, Duo, Ultra, Fold, Flip) |
| Cosmetics | Package size (same unit only); variant groups (EDT/EDP/EDC; shampoo/conditioner/mask/serum…; men/women/children); other numbers such as shade 402 vs 404 (SPF excluded) |
| Dorms | Occupancy; room type |
| Cars | Year; version |

This is the Week 4 task "reject conflicting models, capacities and sizes" and "weight identifiers and critical attributes strongly".

### 3.3 Training and testing without leakage

1. **Split.** Pairs that share a listing, directly or through other pairs, are kept on one side. No listing appears in both training and test. Dorm rooms are compared with each other so often that they form one connected group, so for dorms single rooms are assigned to a side instead, and 107 dorm pairs that would join a training room with a test room are left out.
   - v3 (30 November): training 656 pairs, test 283 pairs (99 matches), 109 dorm pairs left out.
   - v2 (29 November): training 486 pairs, test 205 pairs (45 matches), 107 dorm pairs left out.
2. **Tuning on training only.** Model settings use 5-fold group cross-validation inside the training part. The decision threshold is the cut-off with the best F1 on out-of-fold training predictions.
   - v3: Logistic Regression C = 1, threshold 0.70. Random Forest max depth 12, threshold 0.50.
   - v2: Logistic Regression C = 1, threshold 0.65. Random Forest max depth 6, threshold 0.45.
3. **Choosing the saved model on training only.** The Random Forest has the higher cross-validated F1 on training in both versions (v3: 0.805 against 0.784; v2: 0.656 against 0.632), so it is the saved model. In v2 this held **even though Logistic Regression scored higher on the test set**: switching to the test winner would make the test result no longer independent.
4. **Testing.** Every method, ML and rules alike, is scored on the same test pairs.

### 3.4 Results per category (v2, 29 November, without food; test set, F1)

| Method | Phones (28 pairs) | Cosmetics (75) | Dorms (40) | Cars (62) |
|---|---|---|---|---|
| Logistic Regression | 1.000 | 0.700 | 0.971 | no matches in test |
| Random Forest | 1.000 | 0.667 | 0.971 | no matches in test |
| Rules, best per category | 0.947 | 0.645 | 0.971 | no matches in test |
| TF-IDF cleaned | 1.000 | 0.605 | 0.000 | — |

- **Cosmetics** is where ML helps most: recall rises from 0.588 (rules) to 0.824 (Logistic Regression) and 0.882 (Random Forest), with precision falling from 0.714 to 0.609 and 0.536.
- **Dorms:** names alone (TF-IDF, RapidFuzz) find nothing, because the university names and fee text dominate the names; occupancy and room type are what matter.
- **Phones:** 28 test pairs, so a single error moves F1 by about 0.05.

Full table: `data/results/ml/ml_comparison.csv`. Every test pair with each method's decision: `data/results/ml/ml_test_predictions.csv`.

### 3.5 Error analysis: before and after the conflict checks

Version 1 used only name-similarity features. Its errors were almost all variant conflicts, such as shade 402 vs 404, EDT vs EDP, "Sensitive" vs "Extra Sensitive", iPhone 17 Pro Max vs 17 Pro, and iPhone 16 vs 16 Plus. Version 2 adds the conflict checks of section 3.2.

| Same 205 test pairs | Wrong matches | Missed | Precision | Recall | F1 |
|---|---|---|---|---|---|
| Logistic Regression v1 | 14 | 4 | 0.745 | 0.911 | 0.820 |
| **Logistic Regression v2** | **9** | 4 | **0.820** | 0.911 | **0.863** |
| Random Forest v1 | 14 | 4 | 0.745 | 0.911 | 0.820 |
| Random Forest v2 | 13 | 3 | 0.764 | 0.933 | 0.840 |

**Read this carefully:** the version 2 checks were designed after looking at version 1's test errors. The improvement on this test set is therefore **not independent evidence**. The checks were then tuned only on training data (the vocabulary was narrowed after it blocked 12 of 89 true training matches; it now blocks 3), and the independent check is the new 250 cosmetics pairs once they are labelled. Version 1 results are kept in `data/results/ml/v1_before_conflict_checks/`.

Two bugs were found and fixed while building version 2:
- Storage sizes such as "256GB" were being read as manufacturer codes, so every pair of phones with the same storage looked as if it had matching codes.
- The cosmetics size check compared counts with weights ("8 adet" against "22.4 g"); sizes now only conflict when they are in the same unit.

### 3.6 Remaining errors (version 2, saved model)

File: `data/results/ml/ml_errors.csv` (18 errors out of 205 test pairs)

| Type | Count | Examples | Cause |
|---|---|---|---|
| Wrong match, cosmetics | 13 | Rebul Mandarine vs Ice cologne; Tampax Super+ vs Regular; Peros Siyahlar vs Renkliler; Palmolive Vanilya vs Böğürtlen | The variant is a scent, colour or strength word that is not in the conflict lists |
| Wrong match, phones | 1 | iPhone 17e 256GB Beyaz vs Siyah | Colour words are not a phone conflict check yet |
| Missed match, cosmetics | 3 | "Sebamed Sun Care … Güneş Losyonu" vs "Sebamed Sun Lotion"; "Gliss Şampuan Deep Repair" vs "Gliss Şampuan Serum Deep Repair" | Shops describe the same product with very different words |
| Missed match, dorms | 1 | Bilkent double room vs Özyeğin 2-person suite | The supplied room types differ although the labeller judged them equivalent |

**Proposed next improvements:** add colour as a phone conflict check, add a scent and colour vocabulary for cosmetics, and label more cosmetics pairs. The new 250 will show whether these errors are typical.

### 3.7 Live demo of the model

```
python train_model.py --predict "Golden Rose Keratin Glitter Oje No: 402" "Golden Rose Keratin Glitter Oje No: 404" --category cosmetics
```
Result (v3 model): probability 0.044, **not the same (other numbers conflict)**, although the names score 0.974 in RapidFuzz.

```
python train_model.py --predict "iPhone 17 Pro Max 256GB Abis Akıllı Cep Telefonu MFYP4TU/A" "iPhone 17 Pro 256GB Abis MG8J4TU/A" --category phones
```
Result (v3 model): probability 0.047, **not the same (model code conflict)**.

```
python train_model.py --predict "iPhone 16 128 GB Pembe Akıllı Cep Telefonu MYEA3TU/A" "iPhone 16 128GB Pembe MYEA3TU/A" --category phones
```
Result (v3 model): probability 1.000, **same**.

---

## 4. Matcher changes (Week 4 and 5 tasks)

Scripts: `match_products.py`, `matching_rules.py`, `compare_algorithms.py`

| Task | What changed |
|---|---|
| Configurable threshold | `--threshold` on `match_products.py` and `compare_algorithms.py`; both default to 0.80 and record the value used in their run file |
| Support new data | `--data` points the matcher at any folder with `clean/` and `prices/`; `--output` writes results elsewhere, so a new snapshot does not overwrite the saved results |
| Store method and reason | Every confirmed and review pair has `decision_method`, `reason` and `ml_probability` |
| Keep uncertain pairs unconfirmed | Unchanged rule: "review" is never confirmed. The model's probability is shown as evidence only |
| Reusable module | `train_model.load_model()` and `train_model.score_pair()` let other scripts, such as a backend job, score a pair with the saved model |

**Run on the current data** (`python match_products.py`): 857 candidate pairs, 77 confirmed, 155 review, 625 different. This is the same as before the changes, as expected, since the rules themselves did not change.

**Threshold 0.90** (`python match_products.py --threshold 0.9 --output <folder>`): 57 confirmed, 175 review. Twenty pairs move from confirmed to review.

**What the model adds to the review queue:**
- The model rates 23 of the 155 review pairs as likely matches (probability at least 0.45).
- Those with the highest probability are review cases only because the data team's cleaned files are missing storage or colour (for example "iPhone 17 256GB Sis Mavisi"), or because the two shops' colour fields disagree although the model code is identical (for example "Uçuk Altın Rengi" vs "Altın").
- This lets a human check the most likely matches first, and it is evidence for the data team about which fields need fixing.

---

## 5. Version control

All work is on the local branch `iftikhar/week4-5-matching`, based on the latest GitHub `main`:

| Commit | Content |
|---|---|
| `519e560` | Category rules and exploratory evaluation for cars, cosmetics and dorms (previously only on the laptop) |
| `992bf32` | Supervised matching model, its results and the 250 cosmetics pairs to label |
| `8861bd9` | Threshold, data-folder and model-probability options for the matcher |
| last commit | This report and the updated `readme` |

**Note:** the laptop's `main` has four Week 3 commits (`ef4341d`, `3639e4c`, `f27c913`, `ddb5e68`) whose content is already on GitHub `main` through other commits, so the two histories differ although the files agree. This branch contains both histories, so its pull request will list those commits too; that is expected and changes no files.

Nothing has been pushed. To share the work:

```
git push -u origin iftikhar/week4-5-matching
```

Then open a pull request on GitHub.

---

## 6. Limitations

- **Small test set:** 99 matching test pairs (v3). A difference of 0.01 F1 is about one pair, so small differences are not meaningful.
- **No car matches:** cars has 2 matching pairs in total.
- **Dorm pairs left out:** 107 of 250 dorm pairs are left out of both training and test to prevent leakage.
- **Version 2 test results are not independent**, because its checks were designed after reading version 1's test errors (see 3.5). The independent check is the new cosmetics set.
- **The live matcher still covers iPhones only** (Beymen and Pozitif). The model scores any pair, but candidate generation for the other categories across full shop catalogues is not built.
- **Prices are samples dated 6 November 2026**, not live prices.
- **Low cross-validation scores:** F1 on training is 0.63–0.66, against about 0.85 on test, because some training folds contain almost only car or dorm pairs. The test result is the one to report; the gap should be mentioned if asked.

---

## 7. Plan for the next two days (1–2 December 2026)

**Goal:** move from "matching works on labelled test pairs" to "matching runs on every category in the database, on a schedule, with measured accuracy wherever a 250-pair set exists".

The class scraping repository holds 23,035 daily CSV files across the 13 categories (local copy, 7 November). Most files repeat the same products on different days. Matching therefore runs on each shop's latest file, roughly 200,000–300,000 unique listings, and older files only add price history to already-matched listings. With blocking (only comparing products of the same brand, size or sub-category), this takes minutes, not hours.

The 13 categories need three kinds of matching. This is also the answer to the "hierarchy" half of the team's task:

| Type | Categories (COICOP) | Method | Output status |
|---|---|---|---|
| Same product with an identifier | Electronics (08, parts of 05 and 09) | Model code, then storage and colour checks | matched / review |
| Same product, name only | Food (01), Alcohol and Tobacco (02), Health (06), Personal Care (13) | Brand and size blocking, then the ML model, then conflict checks | matched / review |
| Comparable, never identical | Clothing (03), Housing (04), Transport (07), Education (10), Restaurants, hotels and dorms (11), Insurance and banking (12) | Group by sub-category and key attributes (garment type, rent type, car model/year/trim, programme, room occupancy/type, fee type) | comparable |

**Day 1 (1 December): one matcher for every category**
1. Push the branch, open the pull request and post an update to the team.
2. Build `match_catalog.py`, one pipeline for all categories: load the latest file per shop, clean names, block, score with the saved model, apply the category's conflict checks, and decide matched, review or different.
3. Group matches into products, never putting two listings of the same shop into one group.
4. Write one row per listing, in the form the database's canonical tables use: shop, listing ID, product group ID, status, method, reason, probability, algorithm version. Group IDs must stay the same when the matcher is rerun on unchanged data.
5. Run it on electronics, food, alcohol and tobacco, health and personal care.

**Day 2 (2 December): comparable groups, measurements, handover**
1. Add comparable groups for clothing, housing, transport, education, dorms and hotels, and insurance and banking.
2. Score every category that has a 250-pair set (phones, two cosmetics sets, food, dorms, cars) and report precision, recall and F1 per category.
3. Agree with Fatima on a repeatable import, and run matching after her twice-daily ingestion on server 119 so new data is matched automatically.
4. Update this report and rehearse the demo.

**Realistic in two days:** every category processed, a per-listing mapping ready for the database, measured accuracy for every category with a 250-pair set, uncertain pairs held for review, and scheduled runs.
**Not realistic in two days:** high recall in every category. Categories without a labelled set (housing, education, clothing, insurance) will have groups but no measured accuracy, and the report will say so.

**Open items owned by others**
- **Iftikhar:** label the 250 cosmetics pairs in `cosmetics_2/`. `python train_model.py` then reports an independent test.
- **Poyraz:** threshold comparison on the same test pairs (`--threshold` and `ml_test_predictions.csv` make this direct).
- **Data team:** fill the missing storage and colour in Pozitif's cleaned iPhone rows.
- **Supervisor decision:** whether specification agreement (same car model/year/trim, same room occupancy/type) counts as a match or as "comparable".
