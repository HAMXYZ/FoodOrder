"""Freeze and execute the declared synthetic long-horizon study, without tuning."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sys
import time

import bandit_simulation as sim
from bandit_simulation import ROOT, fingerprint, dump_json, dump_csv, np

DEFAULT_OUTPUT = ROOT/'qa/evidence/bandit-simulation'


def now():
    return datetime.now(timezone.utc).isoformat()


def source_hashes():
    paths = [Path(__file__).resolve(), Path(sim.__file__),
             ROOT/'BE/experiments/linucb_quality.py',
             ROOT/'BE/src/foodorder/services/recommendation_model.py',
             ROOT/'BE/src/foodorder/services/linucb_personalization.py',
             ROOT/'BE/src/foodorder/config/catalog.py',
             ROOT/'BE/data/dishes.csv',
             ROOT/'qa/evidence/linucb-quality/selection.json']
    return {str(path.relative_to(ROOT)): fingerprint(path) for path in paths}


def prepare(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if (output/'protocol.json').exists():
        raise RuntimeError('Protocol exists; use a new directory for a separate run')
    protocol = dict(created_utc=now(), study='SYNTHETIC simulation; not real-user evidence',
        source_hashes=source_hashes(), seeds=list(sim.SEEDS), scenarios=list(sim.SCENARIOS),
        horizon=sim.TOTAL, checkpoints=list(sim.HORIZONS), curve_every=10,
        policies=list(sim.POLICIES),
        specs={name: asdict(spec) for name, spec in sim.specifications().items()},
        parameters='Frozen earlier selections; NO new search, validation or tuning.',
        environment=dict(catalog='25 existing CSV dish metadata rows; no real rating rows read',
            users='4 initial + 4 new at interaction 251, balanced randomized cycles',
            groups='4 synthetic preference groups, two opposite pairs; user_id % 4',
            shared='logit = 1.4*global item quality + .1*group feature utility',
            feature='logit = .6*global quality + 1.2*group feature utility',
            latent='logit = .6*global quality + 1.2*group latent item utility',
            link='p=.08+.84*sigmoid(logit); rating=1+Binomial(4,p)',
            reward=list(sim.REWARDS),
            drift='At 501, initial users 0..3 switch to opposite groups; new users remain stable',
            fairness='Identical schedule, catalog, expected rewards and potential rating table for every policy within seed/scenario',
            observation='Only chosen action feedback; immediate updates; all dishes repeatable; top1',
            initialization='All seven policies start with zero interactions; no CSV rating warm start',
            policy_access='No group IDs, latent coefficients, expected rewards, counterfactuals or drift notifications'),
        metrics=dict(cumulative_reward='sum of realized chosen-action RewardPolicy rewards',
            average_reward='cumulative realized reward / all system interactions',
            cumulative_pseudo_regret='sum(max_a E[r_t(a)] - E[r_t(chosen)]); dynamic known-mean oracle',
            adaptation='Per changed user: first10 versus local41..50 normalized expected gap; 3 rolling10 windows <=.2 marks recovery, right censored at50 local post-change interactions',
            cold_start='Per newly arriving user: first20 versus local51..70; rolling10 normalized gap',
            normalized_gap='(oracle_mean - chosen_mean)/(oracle_mean - worst_mean)',
            processing='Choose + observe wall time including features and exact ridge fit; excluding environment, DB, HTTP, metrics and persistence',
            confidence='Two-sided pointwise Student-t 95%, df29, across 30 independent seed-level results; paired differences use same seeds; no across-policy simultaneous win claims'),
        limitations=['Synthetic mechanism/utility choices are assumptions, not measured user behavior.',
            '1000 is total system interactions, not 1000 per user. Initial users have about156 and newcomers94.',
            'Only one fixed configuration per policy; reduced18 and hybrid inherit alpha=0 and are Greedy behaviors.',
            'Feature and latent utilities are standardized, opposite group pairs balanced; no generator equals a tested model feature linear equation.',
            'Latent item-group utility is intentionally not exposed in features; it tests misspecification, not fair realizability of a linear model.',
            'No real application database, delayed worker updates, inventory, session UI, top-k slate reward or purchase funnel.',
            '95% intervals quantify Monte Carlo variability under these five generators, not external validity.',
            'Recovery threshold is a declared operational criterion, not a guarantee or clinical change-point estimator.'],
        environment_versions=dict(python=sys.version, numpy=np.__version__, platform=platform.platform()))
    # NumPy has no configuration side effect on the serving process.
    import os
    protocol['environment_versions']['blas_threads'] = {
        key:os.environ.get(key) for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS')}
    dump_json(output/'protocol.json', protocol)
    return protocol


def check(output):
    protocol = json.loads((Path(output)/'protocol.json').read_text())
    if protocol['source_hashes'] != source_hashes():
        raise RuntimeError('Registered code, catalog or sealed configurations changed')
    return protocol


def run_case(scenario, seed):
    environment = sim.Environment(seed, scenario)
    cache = sim.FeatureCache(environment.catalog)
    specs = sim.specifications()
    order = np.random.default_rng(np.random.SeedSequence([seed, 7229])).permutation(sim.POLICIES)
    records = []
    for name in order:
        records.append(sim.simulate_one(environment, str(name), specs.get(name), cache))
    exposure_counts = {str(user):int(np.sum(environment.users == user)) for user in range(8)}
    after_change = {str(user):int(np.sum((environment.users == user) & environment.changed)) for user in range(4)}
    oracle = []
    for horizon in sim.HORIZONS:
        oracle.append(dict(scenario=scenario, seed=seed, interaction=horizon,
            oracle_cumulative_expected_reward=float(environment.oracle[:horizon].sum()),
            uniform_cumulative_expected_reward=float(environment.expected[:horizon].mean(axis=1).sum())))
    return dict(scenario=scenario, seed=seed, records=records, oracle=oracle,
        environment=dict(scenario=scenario, seed=seed, table_sha256=environment.table_sha256,
            exposure_counts=exposure_counts, changed_user_opportunities=after_change,
            min_expected_reward=float(environment.expected.min()),
            max_expected_reward=float(environment.expected.max())))


def summarize(rows, keys, metrics, output):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[key] for key in keys)].append(row)
    summary = []
    for values, samples in sorted(grouped.items()):
        if len({row['seed'] for row in samples}) != 30 or len(samples) != 30:
            raise RuntimeError('CI samples must be exactly 30 independent seeds')
        for metric in metrics:
            summary.append(dict(zip(keys, values), metric=metric,
                **sim.mean_ci([row[metric] for row in samples])))
    dump_csv(output, summary)
    return summary


def collapse_users(rows, keys, metrics):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[key] for key in keys)].append(row)
    return [dict(zip(keys, values), users=len(samples),
                 **{metric:float(np.mean([row[metric] for row in samples])) for metric in metrics})
            for values, samples in sorted(grouped.items())]


def execute(output, workers=4):
    output = Path(output)
    protocol = check(output)
    if (output/'run.json').exists():
        raise RuntimeError('Run already started; do not overwrite known results')
    start = time.perf_counter()
    dump_json(output/'run.json', dict(started_utc=now(), status='running', workers=workers,
        protocol_sha256=fingerprint(output/'protocol.json')))
    results = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(run_case, scenario, seed):(scenario, seed)
                for scenario in protocol['scenarios'] for seed in protocol['seeds']}
        for future in as_completed(jobs):
            results.append(future.result())
            if len(results) % 5 == 0:
                print(f'Completed {len(results)}/{len(jobs)} scenario/seed runs; '
                      f'{time.perf_counter()-start:.1f}s', flush=True)
    results.sort(key=lambda row:(row['scenario'], row['seed']))
    all_records = [record for result in results for record in result['records']]
    curves = [row for record in all_records for row in record['curves']]
    phases = [row for record in all_records for row in record['phases']]
    adaptation = [row for record in all_records for row in record['adaptation']]
    local_curves = [row for record in all_records for row in record['local_curves']]
    timing = [record['timing'] for record in all_records]
    for result in results:
        hashes = {record['timing']['environment_sha256'] for record in result['records']}
        if hashes != {result['environment']['table_sha256']}:
            raise RuntimeError('Policies did not share the environment')
    dump_csv(output/'seed-curves.csv', curves)
    checkpoints = [row for row in curves if row['interaction'] in sim.HORIZONS]
    dump_csv(output/'seed-checkpoints.csv', checkpoints)
    dump_csv(output/'user-windows.csv', phases)
    dump_csv(output/'user-adaptation.csv', adaptation)
    dump_csv(output/'seed-local-curves.csv', local_curves)
    dump_csv(output/'timing.csv', timing)
    dump_csv(output/'oracle-reference.csv', [row for result in results for row in result['oracle']])
    dump_json(output/'environment-audit.json', [row['environment'] for row in results])
    metrics = ['cumulative_reward','average_reward','cumulative_expected_reward',
               'cumulative_pseudo_regret','average_pseudo_regret','cumulative_processing_ms']
    summarize(curves, ['scenario','policy','interaction'], metrics, output/'curve-summary.csv')
    summarize(checkpoints, ['scenario','policy','interaction'], metrics, output/'checkpoint-summary.csv')
    phase_keys = ['scenario','seed','policy','cohort','window']
    phase_metrics = ['average_reward','average_expected_reward','average_pseudo_regret','normalized_gap']
    phase_seed = collapse_users(phases, phase_keys, phase_metrics)
    dump_csv(output/'seed-windows.csv', phase_seed)
    summarize(phase_seed, ['scenario','policy','cohort','window'], phase_metrics, output/'window-summary.csv')
    adapt_seed = collapse_users(adaptation, ['scenario','seed','policy'],
                                ['recovered','restricted_interactions'])
    dump_csv(output/'seed-adaptation.csv', adapt_seed)
    summarize(adapt_seed, ['scenario','policy'], ['recovered','restricted_interactions'],
              output/'adaptation-summary.csv')
    summarize(local_curves, ['scenario','policy','cohort','local_interaction'],
              ['rolling10_normalized_gap'], output/'local-curve-summary.csv')
    summarize(timing, ['scenario','policy'],
              ['choose_mean_us','update_mean_us','processing_mean_us','processing_p50_us','processing_p95_us'],
              output/'timing-summary.csv')
    # Descriptive paired intervals. No picking/tuning/promoting a test winner.
    paired = []
    for scenario in sim.SCENARIOS:
        for horizon in sim.HORIZONS:
            rows = [row for row in checkpoints if row['scenario'] == scenario and row['interaction'] == horizon]
            indexed = {(row['policy'],row['seed']):row for row in rows}
            for baseline in [name for name in sim.POLICIES if name != 'LinUCB_v2']:
                for metric in ['average_reward','cumulative_pseudo_regret']:
                    differences = [indexed[('LinUCB_v2', seed)][metric]-indexed[(baseline,seed)][metric]
                                   for seed in sim.SEEDS]
                    paired.append(dict(scenario=scenario,interaction=horizon,
                        comparison=f'LinUCB_v2 minus {baseline}',metric=metric,**sim.mean_ci(differences)))
    dump_csv(output/'paired-differences.csv', paired)
    protected = json.loads((output/'protected-files-before.json').read_text())
    changed = [path for path,value in protected.items() if fingerprint(ROOT/path) != value]
    if changed:
        raise RuntimeError('Existing protected source changed: '+str(changed))
    check(output)
    dump_json(output/'run.json', dict(started_utc=json.loads((output/'run.json').read_text())['started_utc'],
        finished_utc=now(), status='complete', workers=workers,
        protocol_sha256=fingerprint(output/'protocol.json'), elapsed_seconds=time.perf_counter()-start,
        scenario_seed_runs=len(results), policy_episodes=len(timing),
        chosen_action_interactions=sum(row['observed_rewards'] for row in timing),
        protected_existing_files=len(protected), changed_existing_files=changed,
        all_policies_share_reward_tables=True, serving_changed=False,
        artifact_sha256={str(path.relative_to(output)):fingerprint(path)
                         for path in sorted(output.glob('*.csv'))}))
    print(json.dumps(dict(status='complete', seconds=round(time.perf_counter()-start, 2),
        scenario_seeds=len(results), policy_episodes=len(timing)), indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare','run'])
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--workers', type=int, default=4)
    arguments = parser.parse_args()
    if arguments.phase == 'prepare':
        result = prepare(arguments.output)
        print(f"Frozen {len(result['scenarios'])} scenarios, 30 seeds, seven policies, no tuning")
    else:
        execute(arguments.output, arguments.workers)
