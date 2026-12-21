"""Synthetic-bandit correctness and isolation, never production acceptance."""
from pathlib import Path
import sys
from uuid import UUID

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'experiments'))
import bandit_simulation as sim
import run_bandit_simulation as runner
import linucb_quality as quality
from foodorder.services.linucb_core import DecisionContext
from foodorder.services.linucb_personalization import fit_personalized, ONLINE_SCHEMA_ID


def test_reward_expectation_matches_enumeration_not_sampled_oracle():
    import itertools
    p = .37
    expected = sum(p**sum(bits)*(1-p)**(4-sum(bits))*quality.REWARDS[sum(bits)]
                   for bits in itertools.product([0,1], repeat=4))
    assert sim.expected_reward(p) == pytest.approx(expected)
    assert sim.expected_reward(np.array([0.,.5,1.])) == pytest.approx([-.5,.09375,1.])


def test_environment_reproducibility_arrivals_and_exogenous_drift():
    static = sim.Environment(7, 'feature_stationary')
    drift = sim.Environment(7, 'feature_drift')
    again = sim.Environment(7, 'feature_drift')
    assert drift.table_sha256 == again.table_sha256
    assert np.array_equal(drift.users, static.users)
    assert np.all(drift.users[:250] < 4)
    assert set(drift.users[250:]) == set(range(8))
    assert np.array_equal(drift.ratings[:500], static.ratings[:500])
    assert not drift.changed[:500].any()
    assert np.all(drift.groups[drift.changed] == (drift.users[drift.changed] % 4)^1)
    assert np.array_equal(drift.expected[~drift.changed], static.expected[~drift.changed])
    assert not np.array_equal(drift.expected[drift.changed], static.expected[drift.changed])
    for user in range(4):
        assert np.sum(drift.changed & (drift.users == user)) >= 50
    assert drift.table_sha256 != sim.Environment(8, 'feature_drift').table_sha256


@pytest.mark.parametrize('feature', ['v1','v2','reduced18'])
def test_vectorized_features_match_reused_helpers_with_long_and_empty_history(feature):
    catalog = quality.read_catalog()
    # Cover known/missing fields too, beyond the sparse source CSV.
    first = next(iter(catalog))
    catalog[first] = dict(catalog[first], calories=450, spiciness_level=2, is_vegetarian=False)
    cache = sim.FeatureCache(catalog)
    rng = np.random.default_rng(52)
    for length in [0, 81]:
        actions = rng.integers(len(catalog), size=length).tolist()
        ratings = rng.integers(1,6,size=length).tolist()
        rows = [dict(dish_id=cache.ids[action],rating=rating) for action,rating in zip(actions,ratings)]
        for decay in [.9,1.]:
            fast = cache.matrix(actions, ratings, feature, decay)
            reference = np.array([quality.features(catalog[dish], rows, catalog, feature, decay)
                                  for dish in cache.ids])
            assert fast == pytest.approx(reference, abs=1e-12)


def test_online_window_and_cold_aggregate_match_production_weighted_replay():
    cache = sim.FeatureCache(quality.read_catalog())
    policy = sim.OnlinePolicy('LinUCB_v2', quality.Spec('LinUCB_v2'), cache, 1)
    records = []
    for index in range(145):
        user, action, rating = index % 2, index % len(cache.ids), 1+index % 5
        context = cache.matrix(policy.actions[user], policy.ratings[user], 'v2', .9)[action]
        records.append(dict(user_id=str(UUID(int=user+1)), decision_id=str(index),
            feedback_at=f'{index:05}', decision_at=f'{index:05}',
            context=DecisionContext(str(cache.ids[action]), ONLINE_SCHEMA_ID, tuple(context)),
            reward=quality.REWARDS[rating-1]))
        policy.observe(user, action, rating, context)
    bundle, _ = fit_personalized(records)
    for user in [0,1,99]:
        batch = quality.LinearFit(*policy.design(user),1.,91)
        state = bundle['model'] if user == 99 else bundle['users'][str(UUID(int=user+1))]['model']
        assert batch.a == pytest.approx(np.array(state['a']),abs=1e-11)
        assert batch.b == pytest.approx(np.array(state['b']),abs=1e-11)
    assert len(policy.design(0)[1]) == 64
    assert len(policy.design(99)[1]) == 128


def test_same_reward_table_selected_only_feedback_and_nonnegative_pseudo_regret():
    environment = sim.Environment(0, 'latent_stationary')
    random = sim.simulate_one(environment, 'Random', steps=100)
    popularity = sim.simulate_one(environment, 'Popularity', steps=100)
    assert random['timing']['environment_sha256'] == popularity['timing']['environment_sha256']
    assert random['timing']['observed_rewards'] == popularity['timing']['observed_rewards'] == 100
    assert random['curves'][-1]['cumulative_pseudo_regret'] >= 0
    assert random['curves'][-1]['average_reward'] == pytest.approx(
        random['curves'][-1]['cumulative_reward']/100)
    repeat = sim.simulate_one(environment, 'Random', steps=100)
    assert random['timing']['action_feedback_sha256'] == repeat['timing']['action_feedback_sha256']
    assert random['curves'][-1]['cumulative_reward'] == repeat['curves'][-1]['cumulative_reward']
    # Expected regret is computed with true means, not lucky realized outcomes.
    manual = sim.OnlinePolicy('Random', None, sim.FeatureCache(environment.catalog), 0)
    regret = 0.
    for t in range(100):
        user = int(environment.users[t]); action,_ = manual.choose(user)
        regret += environment.oracle[t]-environment.expected[t,action]
        manual.observe(user,action,int(environment.ratings[t,action]),None)
    assert random['curves'][-1]['cumulative_pseudo_regret'] == pytest.approx(regret)


def test_recovery_censoring_and_seed_level_confidence():
    assert sim.recovery([0.]*60) == dict(recovered=1,restricted_interactions=12,observed=50)
    assert sim.recovery([1.]*60) == dict(recovered=0,restricted_interactions=50,observed=50)
    interval = sim.mean_ci(np.arange(30))
    assert interval['mean'] == 14.5
    assert interval['ci95_low'] < 14.5 < interval['ci95_high']
    with pytest.raises(ValueError,match='30 seed-level'):
        sim.mean_ci(np.arange(1000))


def test_fixed_specifications_and_protocol_tamper_guard(tmp_path):
    specs = sim.specifications()
    assert specs['LinUCB_v2'] == quality.Spec('LinUCB_v2')
    assert specs['Reduced18'].alpha == specs['Hybrid18'].alpha == 0
    protocol = runner.prepare(tmp_path)
    assert protocol['seeds'] == list(range(30))
    assert protocol['checkpoints'] == [50,100,200,500,1000]
    assert protocol['source_hashes'] == runner.check(tmp_path)['source_hashes']
    with pytest.raises(RuntimeError,match='Protocol exists'):
        runner.prepare(tmp_path)
    path = tmp_path/'protocol.json'
    import json
    protocol['source_hashes']['BE/data/dishes.csv'] = 'tampered'
    path.write_text(json.dumps(protocol))
    with pytest.raises(RuntimeError,match='changed'):
        runner.check(tmp_path)
