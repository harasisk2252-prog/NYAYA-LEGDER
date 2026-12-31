# Research notes and evaluation plan

This is an engineering hypothesis, not a claim of originality or measured superiority. The product hypothesis is that deterministic accounting constraints plus probabilistic entity resolution and traceable source evidence can reduce costly false payment matches while keeping the human review queue manageable.

## Starting references

- Li et al., [Deep Entity Matching with Pre-Trained Language Models (Ditto)](https://arxiv.org/abs/2004.00584), 2020. The paper casts entity matching as sequence-pair classification and describes domain-term highlighting and hard-example data augmentation. NYAYA will first compare rules and tabular features; a transformer matcher is justified only after labeled financial matching data and cost-sensitive evaluation exist.
- Huang et al., [LayoutLMv3: Pre-training for Document AI with Unified Text and Image Masking](https://arxiv.org/abs/2204.08387), 2022. This supports treating visual layout and text jointly for document understanding. NYAYA starts with deterministic text/CSV parsing and human verification; using a model requires a held-out field-level evaluation set.
- Lim et al., [Temporal Fusion Transformers for Interpretable Multi-horizon Time Series Forecasting](https://doi.org/10.1016/j.ijforecast.2021.03.012), 2021. The work targets mixed static, known-future, and historically observed inputs across horizons. NYAYA will establish simple historical and regression baselines before considering a TFT-style approach.

## Planned matching benchmark

Compare (A) deterministic rules, (B) feature-based probabilistic matching, and (C) hybrid matching constrained by invoice amount, customer identity, date windows, and allocation conservation. Split by time and organization to avoid record leakage. Include exact references, missing references, split payments, duplicate rows, reversals, conflicting claims, and malformed inputs.

Report precision, recall, false-positive rate, false-match financial cost, human-review workload, processing time, throughput, and malformed-input reliability. Thresholds must reflect the financial cost of an incorrect allocation. Candidate labels and provenance must remain available for replay and audit.

## Planned forecast evaluation

Define due-date-based targets before feature construction. Use time-based training/validation/test windows and only features known at prediction time. Compare historical average, rule-based, logistic and gradient-boosted baselines. Report precision/recall for overdue classification, MAE for delay, calibration, subgroup errors, confidence ranges, and drift signals. No performance claims are made until this protocol has run on a reproducible synthetic dataset and, where legally authorized, a separately governed real dataset.

## Limitations

No models, benchmark datasets, synthetic large-scale generator, or performance measurements have been implemented in v0.1. Published benchmark results are not evidence of NYAYA Ledger performance.
