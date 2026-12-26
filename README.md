# Legal clause classification + NER (deterministic, extractive)

Run in this order (from this folder; put the CSV at data/all_reshaped_clauses.csv):

| Step | File | What it does |
|---|---|---|
| 0 | baseline_tfidf.py | TF-IDF + LogReg comparison point (no torch) |
| 1 | step01_prepare_clauses.py | clean CSV, split cells into passages, weak labels, split by contract |
| 2 | step02_ocr_noise.py | OCR noise simulator that keeps spans aligned |
| 3 | step03_train_tokenizer.py | WordPiece sub-word tokenizer |
| 4 | step04_build_ner_silver.py | silver DATE/MONEY/ORG spans |
| 5 | step05_models.py | BiLSTM-CRF (NER) + BiLSTM-attention (classifier) |
| 6 | step06_train_ner.py | train NER (clean + noisy) |
| 7 | step07_train_classifier.py | train classifier, precision-based thresholds, noise sweep |
| 8 | step08_infer_postprocess.py | inference, offset mapping to original text, JSON |
| 9 | step09_evaluate.py | NER vs noise, zero-hallucination check |

Install: pip install -r requirements.txt
Quick check without torch: python step08_infer_postprocess.py --selftest

Known data limits: Indemnification / Force Majeure are very rare in this CSV, and NER labels are silver.
Add data/extra_clauses.csv (columns text,label) and hand-correct NER spans before trusting the numbers.
