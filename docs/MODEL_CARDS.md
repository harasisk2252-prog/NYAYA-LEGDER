# Model cards

No predictive, matching, extraction, or generative model is shipped in this checkpoint. Therefore no model performance or accuracy claim is made.

Before a model is introduced, add one card per version with:

- Intended decision-support use and explicit non-use cases.
- Training and evaluation data provenance, synthetic/real split, and tenant/privacy handling.
- Target definition, feature availability timestamp, and leakage checks.
- Baseline models, time-based or organization-held-out splits, metrics, calibration, uncertainty, subgroup errors, and confidence intervals.
- Human review/abstention thresholds and rollback procedure.
- Known failure modes, drift indicators, version and reproducibility details.

The evaluation plan is recorded in [RESEARCH.md](RESEARCH.md).
