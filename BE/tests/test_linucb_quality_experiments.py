"""Checks the isolated experiment math, production parity, and leakage guards."""
from pathlib import Path
import sys
import uuid

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'experiments'))
import linucb_quality as quality
import run_quality as runner
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB
from foodorder.services.linucb_personalization import (
    ONLINE_SCHEMA_ID, fit_personalized, PreferenceProfile,
)


def test_batch_fit_and_uncertainty_match_production_core():
    rng=np.random.default_rng(17)
    x=rng.uniform(0,1,(8,91)); y=rng.uniform(-.5,1,8); weights=.9**np.arange(7,-1,-1)
    batch=quality.LinearFit(x,y,weights,10.,91)
    serving=SharedLinUCB(91,'parity',regularization=10.,purpose='learner')
    for values,reward,weight in zip(x,y,weights):
        serving.update(DecisionContext('food','parity',tuple(values)),float(reward),weight=float(weight))
    candidates=rng.uniform(0,1,(5,91))
    mean,uncertainty=batch.score(candidates)
    assert serving.a==pytest.approx(batch.a)
    assert serving.b==pytest.approx(batch.b)
    for index,values in enumerate(candidates):
        score=serving.score(DecisionContext('food','parity',tuple(values)))
        assert score.exploitation==pytest.approx(mean[index])
        assert score.uncertainty==pytest.approx(uncertainty[index])
    assert 0 <= batch.diagnostics()['effective_df'] <= len(x)


def test_v2_feature_history_and_profile_match_serving_publication():
    catalog=quality.read_catalog()
    rows=quality.split_rows(quality.read_rows())['train']
    user=next(iter(sorted({row['user_id'] for row in rows},key=int)))
    history=[row for row in rows if row['user_id']==user]
    owner=str(uuid.uuid4()); records=[]
    for index,row in enumerate(history):
        own_profile=quality.preferences(history[:index],catalog,.9)
        if records:
            bundle,_=fit_personalized(records)
            assert own_profile.payload()==bundle['users'][owner]['preferences']
        else:
            assert own_profile==PreferenceProfile()
        values=quality.features(catalog[int(row['dish_id'])],history[:index],catalog,'v2',.9)
        records.append(dict(user_id=owner,decision_id=str(index),feedback_at=f'{index:05}',
            decision_at=f'{index:05}',context=DecisionContext(row['dish_id'],ONLINE_SCHEMA_ID,tuple(values)),
            reward=quality.REWARDS[int(row['rating'])-1]))
    bundle,_=fit_personalized(records)
    cohort=quality.Cohort(history,catalog,quality.Spec('parity'))
    assert cohort.models[user].a==pytest.approx(np.array(bundle['users'][owner]['model']['a']))
    assert cohort.models[user].b==pytest.approx(np.array(bundle['users'][owner]['model']['b']))


def test_time_splits_disjoint_and_training_excludes_future_evaluation_labels():
    parts=quality.split_rows(quality.read_rows())
    assert max(row['rated_at'] for row in parts['train']) < min(row['rated_at'] for row in parts['validation'])
    assert max(row['rated_at'] for row in parts['validation']) < min(row['rated_at'] for row in parts['test'])
    sets=[{row['source_row'] for row in parts[name]} for name in ['train','validation','test']]
    assert not sets[0]&sets[1] and not sets[0]&sets[2] and not sets[1]&sets[2]
    catalog=quality.read_catalog(); spec=quality.Spec('parity')
    first=quality.Cohort(parts['train'],catalog,spec)
    user=parts['test'][0]['user_id']; before=first.scores(user)
    for row in parts['test']:row['rating']='5' if row['rating']!='5' else '1'
    second=quality.Cohort(parts['train'],catalog,spec)
    assert second.scores(user)==before


def test_missing_reward_is_never_fabricated_as_zero():
    row=quality.user_metrics([1,2,3,4,5],{6:5,7:1})
    aggregate=quality.aggregate([dict(user_id='1',n_train=2,**row)])
    assert aggregate['observed_reward_conditional_at5'] is None
    assert aggregate['reward_label_coverage_at5']==0
    assert aggregate['online_reward'] is None and aggregate['cumulative_regret'] is None


def test_validation_cannot_open_test_and_seals_selection(tmp_path,monkeypatch):
    runner.prepare(tmp_path,candidates=[quality.Spec('Reduced18_tuned','reduced18',alpha=.1)])
    original=runner.load_split
    def guarded(path):
        assert Path(path).name!='test.csv','Tuning read test labels'
        return original(path)
    monkeypatch.setattr(runner,'load_split',guarded)
    selected=runner.validate(tmp_path)
    assert selected['test_read_for_tuning'] is False
    with pytest.raises(RuntimeError,match='already sealed'):
        runner.validate(tmp_path)


def test_test_phase_refuses_unsealed_or_tampered_split(tmp_path):
    runner.prepare(tmp_path,candidates=[quality.Spec('Reduced18_tuned','reduced18')])
    with pytest.raises(RuntimeError,match='sealed'):
        runner.test(tmp_path)
    path=tmp_path/'test.csv'
    path.write_text(path.read_text()+'\n')
    with pytest.raises(RuntimeError,match='split changed'):
        runner.check(tmp_path)


def test_reduced_features_finite_for_cold_user_and_unknown_item():
    catalog=quality.read_catalog()
    unknown=dict(base_price=100000,categories=['unseen'],main_ingredient='new',
                 calories=None,spiciness_level=None,is_vegetarian=None)
    x=quality.features(unknown,[],catalog,'reduced18',.9)
    assert x.shape==(18,) and np.isfinite(x).all()
    assert ((x>=0)&(x<=1)).all()
    assert x[-4:].sum()==0
