"""Post-run integrity + deterministic Popularity coverage diagnostic.

No policy, generator, metric or configuration changes. Replays only the already
measured Popularity policy and verifies its chosen-action/feedback hash exactly.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

import bandit_simulation as sim
import run_bandit_simulation as runner


def read(path):
    with Path(path).open(newline='') as stream:
        return list(csv.DictReader(stream))


def audit(output):
    output=Path(output); runner.check(output)
    run=json.loads((output/'run.json').read_text())
    assert run['status']=='complete'
    for name,expected in run['artifact_sha256'].items():
        assert sim.fingerprint(output/name)==expected,name
    protected=json.loads((output/'protected-files-before.json').read_text())
    assert all(sim.fingerprint(sim.ROOT/name)==expected for name,expected in protected.items())
    timings=read(output/'timing.csv')
    assert len(timings)==5*30*7
    indexed={(row['scenario'],int(row['seed']),row['policy']):row for row in timings}
    environments=json.loads((output/'environment-audit.json').read_text())
    for environment in environments:
        for policy in sim.POLICIES:
            row=indexed[(environment['scenario'],environment['seed'],policy)]
            assert row['environment_sha256']==environment['table_sha256']
            assert int(row['observed_rewards'])==sim.TOTAL
    # This post-hoc diagnostic explains the reported baseline, never tunes it.
    coverage=[]
    for scenario in sim.SCENARIOS:
        for seed in sim.SEEDS:
            environment=sim.Environment(seed,scenario)
            policy=sim.OnlinePolicy('Popularity',None,sim.FeatureCache(environment.catalog),seed)
            chosen=Counter(); digest=hashlib.sha256()
            for t in range(sim.TOTAL):
                user=int(environment.users[t]); action,context=policy.choose(user)
                rating=int(environment.ratings[t,action])
                policy.observe(user,action,rating,context)
                digest.update(sim.np.array([user,action,rating],dtype=sim.np.int64).tobytes())
                chosen[action]+=1
                if t+1 in sim.HORIZONS:
                    coverage.append(dict(scenario=scenario,seed=seed,interaction=t+1,
                        distinct_items=len(chosen),dominant_item_fraction=max(chosen.values())/(t+1)))
            assert digest.hexdigest()==indexed[(scenario,seed,'Popularity')]['action_feedback_sha256']
    sim.dump_csv(output/'popularity-coverage.csv',coverage)
    runner.summarize(coverage,['scenario','interaction'],['distinct_items','dominant_item_fraction'],
                     output/'popularity-coverage-summary.csv')
    checkpoints=read(output/'seed-checkpoints.csv')
    assert len(checkpoints)==5*30*7*5
    assert all(int(row['interaction']) in sim.HORIZONS for row in checkpoints)
    assert all(float(row['cumulative_pseudo_regret'])>=0 for row in checkpoints)
    assert all(abs(float(row['cumulative_reward'])/int(row['interaction'])-
                   float(row['average_reward']))<1e-12 for row in checkpoints)
    adaptation=read(output/'user-adaptation.csv')
    assert len(adaptation)==2*30*7*4
    assert all(int(row['observed'])==50 for row in adaptation)
    assert all(12<=int(row['restricted_interactions'])<=50 for row in adaptation)
    assert all(int(row['recovered'])==1 or int(row['restricted_interactions'])==50 for row in adaptation)
    sim.dump_json(output/'integrity-audit.json',dict(
        source_of_diagnostic='Post-hoc deterministic replay; does not add a tuned policy or alter the study',
        measured_artifacts_verified=len(run['artifact_sha256']),
        protected_existing_files_verified=len(protected),
        original_chosen_action_interactions=run['chosen_action_interactions'],
        popularity_replays_matching_original_hash=5*30,
        adaptation_users_with_complete_50_opportunities=len(adaptation),
        files={name:sim.fingerprint(output/name) for name in
               ['popularity-coverage.csv','popularity-coverage-summary.csv']},
        audit_source_sha256=sim.fingerprint(Path(__file__))))
    print('Verified frozen results, all 1,050 episodes and 71 existing files; '
          '150 Popularity replays match exactly; measured results unchanged')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=runner.DEFAULT_OUTPUT)
    audit(parser.parse_args().output)
