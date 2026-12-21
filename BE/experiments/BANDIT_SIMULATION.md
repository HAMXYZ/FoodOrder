# Long-horizon contextual bandit simulation — synthetic evidence only

This extends the existing offline quality experiment without changing serving
code, configuration, model bundles, schemas or the original CSV data. It reads
25 existing dish **metadata** rows and the previously sealed parameter choices;
it never reads real rating rows or opens the application database. All users,
preferences, interactions and rewards generated here are **synthetic**.

## Frozen design

There is no parameter search. The main study is five environments × 30 seeds ×
seven policies × 1,000 **total system interactions** = 1,050,000 chosen actions.
Checkpoints are 50, 100, 200, 500 and 1,000; learning curves are recorded every
10 interactions. This is not 1,000 interactions per individual user. Four initial
users have about 156 observations each; four newcomers have about 94 each.

Each seed has four preference groups forming two opposite pairs. Four initial
users cover the four groups; four additional users (again covering all groups)
join at interaction 251. A balanced, randomized cycle selects the next user.
In drift environments, the four initial users switch to their opposite groups
at interaction 501. Newcomers remain stationary controls. Policies are not told
group membership, the preference switch or the data-generating coefficients.

Five prespecified environments prevent interpreting one favorable simulator as
general evidence:

| Environment | Utility before the probability link | Purpose |
|---|---|---|
| Shared, stationary | `1.4 * global_quality + .1 * group_feature_utility` | A setting where global Popularity is plausible |
| Feature, stationary | `.6 * global_quality + 1.2 * group_feature_utility` | Preferences associated with observable food metadata |
| Latent, stationary | `.6 * global_quality + 1.2 * group_item_utility` | Group/item preferences not fully represented by model features |
| Feature, drift | Same feature mechanism; opposite groups after 501 | Adaptation with observable food properties |
| Latent, drift | Same latent mechanism; opposite groups after 501 | Adaptation under misspecification |

Global quality, category/ingredient/price coefficients and latent item utilities
are drawn independently of the policy. Utilities are standardized across items;
opposite group utilities are negations. No environment is defined by a tested
algorithm's complete context vector or fitted parameters. Latent preferences
are deliberately hidden from every policy, not supplied to a favored baseline.

The link is `p = .08 + .84 * sigmoid(utility)`. A potential rating is
`1 + Binomial(4, p)`, mapped with the existing RewardPolicy
`[-.5, -.25, 0, .5, 1]`. One uniform table per seed supplies potential feedback
for every time/item pair. All algorithms see exactly the same user schedule,
catalog and potential feedback table. Stationary/drift pairs share the same
stream before the switch. Each policy observes **only its chosen item's** label;
counterfactuals and expected rewards are accessible only to evaluation code.

All algorithms start empty, recommend one item per interaction, allow repeated
food purchases, and learn immediately after selected-action feedback. Unlike
the previous holdout ranking protocol, already tried dishes remain eligible.
Each policy's Popularity estimate uses only its own chosen-action observations,
a Bayesian smoothing count of five and an initial global mean of three stars.
There is no common omniscient baseline or shared observational warm start.

## Fixed policies and exact model updates

- V1: pooled 57 dimensions, alpha=.25, lambda=1, no forgetting.
- V2: private 91 dimensions, alpha=.25, lambda=1, decay=.9, last64 feedback
  contexts per user. Aggregate weighted private designs serve users with no own
  feedback, as in V2 serving. Once observed, a user uses its own model.
- Reduced18: previous selection, alpha=0, lambda=.1, decay=.9.
- Hybrid18: previous selection, alpha=0, lambda=.1, decay=1, Popularity beta=.1.
- Random: uniform item selection, independent policy RNG.
- Popularity: highest current smoothed global item rating.
- Greedy91: matched V2 with alpha=0; other V2 settings unchanged.

Reduced18 and Hybrid18 retain **Greedy behavior**, not exploratory LinUCB.
Hybrid is the existing score blend, not the formal shared/disjoint Hybrid LinUCB
architecture. Fixed V1/V2/Greedy/Reduced policies keep the existing additive .1
Popularity prior; Hybrid uses its existing convex blend instead. Ties are broken
randomly with policy-specific reproducible RNGs, without consuming environment
randomness. No choices are retuned after inspecting simulation results.

The experiment reuses `Spec`, `LinearFit`, reward mapping and catalog helpers.
Vectorized feature generation is parity-tested against the earlier feature
implementation, including histories longer than64 and missing/known numeric
fields. Private training replays the *stored decision-time* x vectors:

```
A = lambda * I + sum(gamma**age * x * x.T)
b = sum(gamma**age * reward * x)
theta = solve(A, b)
score = x @ theta + alpha * sqrt(x.T @ inverse(A) @ x)
```

The 64-event window and decays are per user's feedback count, not wall time.
Historical vectors are not rewritten using future profiles. History affinities
are feedback-dependent as in the existing feature helpers. New tests compare
the online window and cold aggregate to production `fit_personalized` A/b.

## Metrics, confidence and limits

- Cumulative/average reward use actual sampled chosen-action rewards.
- Cumulative **pseudo-regret** sums `best expected reward - chosen expected
  reward`. Expected rewards are calculated analytically from the known rating
  generator. The oracle knows the current user/group and preference switch.
  This dynamic oracle is intentionally stronger than a fixed best item. It is
  not realized regret against lucky sampled outcomes, and it cannot be obtained
  for the real-user CSV dataset from the previous experiment.
- Adaptation uses user-local post-change opportunities, not global steps:
  normalized expected gap = `(best_mean - chosen_mean)/(best_mean - worst_mean)`.
  Report first10 and local41–50, plus first recovery meeting three consecutive
  rolling10 windows with gap<=.2. Recovery is right-censored at50 local
  interactions. Report recovery fraction and **restricted** time, retaining
  unrecovered users at50 instead of dropping them. This is an operational
  threshold; recovery need not be monotonic or permanent.
- New-user cold start compares first20 against local51–70, and plots rolling10
  normalized gap. Source users/items are not represented as real new accounts.
- Processing measures choose+observe wall time, including features and exact
  ridge fitting, excluding environment generation, evaluation, DB/network,
  serialization and persistence. Four concurrent workers can introduce CPU
  contention. This is neither HTTP latency nor a production load test.
- All 95% intervals are **pointwise Student-t mean intervals with df29** over
  30 independent seeds. Users are first averaged within a seed; individual
  actions/users are never treated as independent replicates. Paired differences
  compare the same seeds. These are descriptive intervals, not simultaneous
  across-policy superiority tests. Seeds sharing generator assumptions cannot
  establish real-user effectiveness. Fixed-group fixtures and bounded synthetic
  probabilities are simplifying assumptions, not measured behavior.
  Raw t intervals are not clipped to a metric's physical range; a fraction's
  approximate interval can extend beyond [0,1]. A constant observed fraction
  gives a degenerate interval, not a guarantee of zero population uncertainty.

The post-hoc Popularity coverage diagnostic replays the **same** policy, without
changing its initialization or parameters, and verifies all 150 original
chosen-action/feedback hashes. It is an explanation of an observed baseline
limitation, not another policy search. Pure Greedy Popularity with no initial
observations can lock into a few dishes. Its weak result here must not be
generalized to a Popularity service backed by broad historical data. A balanced
shared warm start would be a separate study, not silently added to this result.

## Reproduction and artifacts

Use the same optional plotting environment as the previous study:

```bash
BE/.venv/bin/pip install -r BE/experiments/requirements.txt
BE/.venv/bin/python -m pytest BE/tests/test_bandit_simulation.py BE/tests/test_linucb_quality_experiments.py -q
BE/.venv/bin/python BE/experiments/run_bandit_simulation.py prepare --output qa/evidence/bandit-simulation
BE/.venv/bin/python BE/experiments/run_bandit_simulation.py run --workers 4 --output qa/evidence/bandit-simulation
BE/.venv/bin/python BE/experiments/audit_bandit_simulation.py --output qa/evidence/bandit-simulation
BE/.venv/bin/python BE/experiments/plot_bandit_simulation.py --output qa/evidence/bandit-simulation
```

The published run is sealed. Use a **different output directory** to repeat;
prepare/run refuse overwriting. `run` also requires a pre-run
`protected-files-before.json` mapping existing relative paths to SHA256. Copy
that inventory from the published directory if the existing source is unchanged,
or create and retain a fresh inventory before starting another study. Hash
checks reject changes to registered simulation code, catalog and earlier
configurations. No simulation CSV is written into production training data.

`protocol.json` registers source hashes, seeds, generators, policies and metrics
before execution. `run.json` records completion, runtime, reward-table parity,
existing-source audit and CSV hashes. `environment-audit.json` records each
scenario/seed table hash and user exposures. CSV files retain per-seed checkpoints,
curves, per-user windows, censored recovery, timing, paired differences and
seed-level confidence summaries. Six figures are exported as both PNG and SVG;
`figure-manifest.json` hashes them. No production replacement is proposed from
simulation alone, regardless of which curve is higher.

The first nine points of rolling-10 local curves use all observations available
so far (minimum one). Greedy prototypes reuse the same ridge/scoring kernel,
including uncertainty computation with its coefficient set to zero. Their
timings describe this implementation, not an optimized Greedy complexity bound.
