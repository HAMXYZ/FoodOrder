# LinUCB quality experiments — isolated from serving

This directory evaluates the existing CSV dataset without opening the application database, changing model defaults, migrating, or deploying. Serving V2 remains 91-dimensional with alpha=.25, lambda=1 and decay=.9.

Install optional plotting dependencies in a development environment:

```bash
BE/.venv/bin/pip install -r BE/experiments/requirements.txt
```

Run in order, using a new output directory for a new registered run:

```bash
BE/.venv/bin/python BE/experiments/run_quality.py prepare --output qa/evidence/linucb-quality
BE/.venv/bin/python BE/experiments/run_quality.py validate --output qa/evidence/linucb-quality
BE/.venv/bin/python BE/experiments/run_quality.py test --output qa/evidence/linucb-quality
BE/.venv/bin/python BE/experiments/run_quality.py auxiliary --output qa/evidence/linucb-quality
BE/.venv/bin/python BE/experiments/audit_quality.py --output qa/evidence/linucb-quality
BE/.venv/bin/python BE/experiments/plot_quality.py --output qa/evidence/linucb-quality
BE/.venv/bin/python -m pytest BE/tests/test_linucb_quality_experiments.py -q
```

The published directory already contains sealed results: prepare/validate/test refuse accidental overwrite or retuning after test. Use a different `--output` to reproduce from scratch. Copy `protected-files-before.json` into a new output directory if repeating the provenance audit; it records the pre-experiment existing source files. Do not describe a repeated known-data run as fresh confirmatory evidence.

## Protocol

- Original CSV files are unchanged. `ratings_all.csv` is reassigned globally by date: 285 FIT rows through 2026-06-10; 96 validation rows through 2026-08-03; 93 temporal test rows afterward. Same-day records never cross a boundary.
- This is **not a new external blind dataset**. Earlier QA already inspected the original dataset/test. Ninety of the old 108 holdout rows are now earlier FIT/validation observations, and 18 remain in temporal test; `legacy-split-overlap.csv` makes that explicit. Only the **new temporal test** is excluded from tuning.
- Feature construction is causal within FIT history. Validation is frozen: its labels never update FIT models. After selecting parameters, refit FIT+validation once and evaluate temporal test without learning from its labels.
- All policies rank the same unseen catalog candidates, with binary relevance rating>=4 and k=5. This measures novel-item ranking; serving can also recommend previously purchased dishes. Catalog birth/availability dates are absent, so every catalog item is assumed available throughout.
- Reward mapping equals online RewardPolicy: [-.5,-.25,0,.5,1]. Popularity is a train-only Bayesian mean with smoothing count 5. No fake interactions/impressions or rewards are generated for missing labels.
- Fixed controls: pooled V1/57, per-user V2/91, matched Greedy/91, catalog-only/35, V2 without decay, Random over 50 seeds, Popularity.
- Grid: alpha=[0,.1,.25,.5,1], lambda=[.1,1,10,100], decay=[.8,.9,1]. Tuned families: reduced/18, regularized V2/91, reduced/18 blended with Popularity using beta=[0,.1,.25,.5,1]. Total 420 candidate configurations. V2 already has ridge regularization; the regularization family tunes its strength.
- Reduced 18: bias, normalized price, 11 ingredient indicators plus unknown, scalar category affinity, positive affinity, negative affinity, history indicator. The reduction rule is fixed before validation.
- Hybrid score means `(1-beta)*(mean+alpha*uncertainty)+beta*popularity`. It is a ranking blend, not a claim to implement the separate formal shared/disjoint Hybrid LinUCB architecture. Fixed V1/V2 use the existing additive .1 popularity prior.
- Select each family and one overall candidate using validation macro NDCG@5 over positive-label users; deterministic tie rules are saved in protocol. The full search and sealed selection are retained. Alpha=0 is reported as Greedy behavior.
- Test contains 38 users, 20 with positive labels. Bootstrap pairs users; promotion comparison uses alpha=.05/3 across the selected candidate versus Random, Popularity and fixed V2. Plot intervals are marginal 95%, distinct from these adjusted paired intervals.
- Retain V2 unless the predeclared practical-effect, confidence, functional and latency gates pass. The observed candidate does not pass. No serving configuration is changed even if an experimental gate passes: this work only proposes replacements.

## Metrics and diagnostic limits

`test-metrics.csv` contains Hit Rate, NDCG, Recall, Precision, conditional observed reward and label coverage. NDCG/HitRate primary denominators include users with a held-out positive item; a separate HitRate includes all users. Missing labels count as zero relevance only for these sparse-label ranking metrics; missing reward remains unknown.

True online reward and cumulative regret are **not identifiable** without impressions, logging propensities and counterfactual rewards. Their fields are null, not zero. Conditional observed reward is selection-biased and uses a different label subset for each policy; it is not an online policy-value estimate.

Cold-user and cold-item analyses mask histories/ratings for predefined existing source IDs. Parameters are reused from ordinary validation, which previously included these IDs. They are sensitivity checks, not nested user-/item-disjoint confirmation on genuinely newly arriving users/foods. No artificial ratings enter their performance metrics. Controlled synthetic metadata/history fixtures test finite scores and opposite-preference behavior only; their results are not included in ranking accuracy.

Auxiliary diagnostics use only FIT/validation: learning curves, per-user rank/effective degrees of freedom/RMSE and 20 train-label permutations within item preserving item popularity. These controls are diagnostic, never additional parameter selection after test.

`audit_quality.py` also corrects an ambiguous auxiliary metadata key from the frozen runner: `original_test_used_for_tuning=False` must not imply that the old split's rows stayed excluded. It records that correction explicitly, exports old/new role overlaps and leaves every model score, selection, metric CSV and test result unchanged. The finalized metadata says `new_temporal_test_used_for_tuning=False` and `original_split_roles_reassigned=True`.

## Timing and verification

Every model uses the same NumPy batch normal-equation/Cholesky kernel. Tests compare A/b, mean and uncertainty to serving `SharedLinUCB`, and V2 profiles/states to `fit_personalized`. This batch kernel is used only by experiments.

Latency is repeated warm core scoring/ranking in microseconds per user. It excludes database, HTTP, authentication, feature construction, serialization and decision logging. CSV separately records FIT and feature construction time per cohort. It cannot establish production frontend/API latency. Thread settings and versions are recorded in protocol.

Existing source hashes are checked in `scope-and-provenance-audit.json`; the former 135 backend and 8 E2E results are reused because serving files are unchanged. Seven new experiment tests cover mathematical parity, causal features, time split isolation, missing rewards, test-access gates and cold features.
