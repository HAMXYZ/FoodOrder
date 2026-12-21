"""Three gated phases: prepare -> validate -> test. Serving files are untouched."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sys
import time

from linucb_quality import *


def now():
    return datetime.now(timezone.utc).isoformat()


def load_split(path):
    with Path(path).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def code_hashes():
    return {str(path.relative_to(ROOT)): fingerprint(path) for path in [
        Path(__file__).resolve(), Path(__file__).with_name('linucb_quality.py'),
        ROOT/'BE/src/foodorder/services/linucb_core.py',
        ROOT/'BE/src/foodorder/services/linucb_personalization.py',
        ROOT/'BE/src/foodorder/services/recommendation_model.py']}


def prepare(output, candidates=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if (output/'protocol.json').exists():
        raise RuntimeError('Protocol already frozen; use another output directory for a separate registered run')
    parts = split_rows(read_rows())
    for name, rows in parts.items():
        dump_csv(output/f'{name}.csv', [dict(source_row=row['source_row'], user_id=row['user_id'],
            dish_id=row['dish_id'], rating=row['rating'], rated_at=row['rated_at']) for row in rows])
    protocol = dict(created_utc=now(), train_end=TRAIN_END, validation_end=VALIDATION_END,
        split_counts={key: len(rows) for key, rows in parts.items()},
        split_hashes={name: fingerprint(output/f'{name}.csv') for name in parts},
        source_hashes={name: fingerprint(ROOT/'BE/data'/name) for name in ['dishes.csv','ratings_all.csv','ratings_train.csv','ratings_test.csv']},
        code_hashes=code_hashes(),
        fixed=[asdict(spec) for spec in fixed_specs()],
        search=[asdict(spec) for spec in (search_specs() if candidates is None else candidates)],
        random_seeds=RANDOM_SEEDS, bootstrap_draws=BOOTSTRAPS,
        auxiliary=dict(permutation_seeds=list(range(4000,4020)),learning_fractions=[.25,.5,1.]),
        validation_objective='Macro binary NDCG@5 over users with a positive held-out rating (>=4).',
        tie_break='NDCG, HitRate, fewer dimensions, stronger lambda, larger decay, smaller alpha, smaller blend, canonical spec',
        primary_scope='All unseen catalog items; unlabeled relevance treated as zero only for ranking metrics, never as reward zero.',
        reward='Online RewardPolicy [-.5,-.25,0,.5,1]; conditional observed reward with explicit label coverage only.',
        online_reward=None, cumulative_regret=None,
        unavailable_metrics_reason='No logged impressions/propensities or counterfactual rewards for all candidate actions.',
        cold_users=[str(index) for index in range(1,41) if index % 5 == 0],
        cold_items=[5,10,15,20,25],
        promotion_gate=dict(primary='validation-selected candidate only', minimum_ndcg_delta=.03,
            simultaneous_paired_bootstrap_lower_gt_zero_against=['Random','Popularity','LinUCB_v2'],
            familywise_alpha=.05, functional_personalization_and_cold_start_required=True,
            maximum_core_scoring_latency_ratio_to_v2=2., reject_pure_popularity_or_alpha_zero_as_exploration_gain=True),
        limitations=['This repository dataset and old split have already been inspected in earlier QA; the new temporal test is procedurally isolated, not a fresh external blind dataset.',
                     'Static frozen validation; refit train+validation once for test, never fit on test labels.',
                     'All catalog items are assumed available from the beginning because item availability dates are missing.',
                     'Cold scenarios withhold existing histories/items; no synthetic ratings enter measured metrics.'],
        environment=dict(python=sys.version, numpy=np.__version__, platform=platform.platform(),
                         linear_algebra_threads={key:os.environ.get(key) for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}))
    dump_json(output/'protocol.json', protocol)
    return protocol


def check(output):
    output = Path(output)
    protocol = json.loads((output/'protocol.json').read_text())
    if protocol['code_hashes'] != code_hashes():
        raise RuntimeError('Scoring/selection source changed after registration')
    for name, expected in protocol['split_hashes'].items():
        if fingerprint(output/f'{name}.csv') != expected:
            raise RuntimeError('Frozen split changed')
    for name, expected in protocol['source_hashes'].items():
        if fingerprint(ROOT/'BE/data'/name) != expected:
            raise RuntimeError('Original source data changed')
    return protocol


def cache_key(spec):
    return spec.feature, spec.regularization, spec.decay, spec.pooled


def validate(output):
    output = Path(output)
    protocol = check(output)
    if (output/'test-summary.json').exists() or (output/'selection.json').exists():
        raise RuntimeError('Selection already sealed; validation cannot be retuned after sealing/test')
    train, validation = load_split(output/'train.csv'), load_split(output/'validation.csv')
    catalog, cache = read_catalog(), {}
    trace = []
    candidates = [Spec(**value) for value in protocol['search']]
    for index, spec in enumerate(candidates):
        key = cache_key(spec)
        if key not in cache:
            cache[key] = Cohort(train, catalog, spec)
        rows = evaluate(cache[key], validation, spec)
        trace.append(dict(spec=asdict(spec), metrics=aggregate(rows)))
        if (index+1) % 60 == 0:
            print(f'Validation candidates {index+1}/{len(candidates)}', flush=True)
    chosen = {}
    for family in sorted({spec.family for spec in candidates}):
        chosen[family] = min((result for result in trace if result['spec']['family'] == family), key=selection_key)
    champion = min(chosen.values(), key=selection_key)
    reference_cohort = next(iter(cache.values()))
    random_rows, random_draws = random_reference(reference_cohort, validation)
    fixed = {}
    for value in protocol['fixed']:
        spec = Spec(**value)
        cohort = cache.setdefault(cache_key(spec), None)
        if cohort is None:
            cohort = cache[cache_key(spec)] = Cohort(train, catalog, spec)
        fixed[spec.family] = aggregate(evaluate(cohort, validation, spec))
    dump_csv(output/'validation-search.csv', [dict(**result['spec'], **result['metrics']) for result in trace])
    dump_csv(output/'validation-random-seeds.csv', random_draws)
    dump_json(output/'validation-summary.json', dict(fixed=fixed, Random=aggregate(random_rows),
        Popularity=aggregate(evaluate(reference_cohort, validation, popularity=True)), chosen=chosen))
    selection = dict(sealed_utc=now(), protocol_sha256=fingerprint(output/'protocol.json'),
        search_sha256=fingerprint(output/'validation-search.csv'), chosen=chosen,
        champion=champion, test_read_for_tuning=False)
    dump_json(output/'selection.json', selection)
    return selection


def metric_rows(name, rows, scenario='main'):
    return [dict(model=name, scenario=scenario, **row) for row in rows]


def functional_checks(spec, catalog):
    """Controlled model correctness, not synthetic benchmark performance."""
    user_a, user_b = '9001', '9002'
    # Two real metadata recipes with the same price and distinct ingredients/categories.
    left = next(dish for dish in sorted(catalog) if catalog[dish]['categories']==['com'])
    right = next(dish for dish in sorted(catalog) if catalog[dish]['categories']==['do-uong'])
    controlled = {left:{**catalog[left], 'base_price':50000}, right:{**catalog[right], 'base_price':50000}}
    def row(user, index, dish, rating):
        return dict(user_id=user, dish_id=str(dish), rating=str(rating), rated_at=f'2026-{index//28+1:02}-{index%28+1:02}')
    rows = []
    for index in range(8):
        for user, ratings in [(user_a,(5,1)),(user_b,(1,5))]:
            rows += [row(user,index*2,left,ratings[0]), row(user,index*2+1,right,ratings[1])]
    cohort = Cohort(rows, controlled, spec)
    a,b = cohort.scores(user_a),cohort.scores(user_b)
    opposite = a[left]>a[right] and b[right]>b[left]
    cold = cohort.scores('9999')
    new_catalog = dict(controlled)
    new_catalog[999] = dict(base_price=60000,categories=['salad'],main_ingredient='new ingredient',
                            calories=None,spiciness_level=None,is_vegetarian=None)
    fresh = Cohort(rows,new_catalog,spec).scores(user_a)
    return dict(opposite_preferences=bool(opposite), cold_user_finite=bool(np.isfinite(list(cold.values())).all()),
                new_item_finite=bool(np.isfinite(fresh[999])), fixture_only=True)


def latency(cohort, evaluation_rows, spec, repeats=15):
    users = sorted({row['user_id'] for row in evaluation_rows}, key=int)
    observations = []
    for user in users:
        cohort.components(user)
        model = cohort.models.get(user,cohort.aggregate)
        seen={int(row['dish_id']) for row in cohort.grouped.get(user,[])}
        indexes=[index for index,dish in enumerate(cohort.ids) if dish not in seen]
        x=cohort.candidate_x[user][indexes]
        prior=np.array([cohort.popularity[cohort.ids[index]] for index in indexes])
        for _ in range(3):
            model.score(x)
        for _ in range(repeats):
            start=time.perf_counter_ns()
            mean,uncertainty=model.score(x)
            values=mean+spec.alpha*uncertainty
            values=values+.1*prior if spec.blend is None else (1-spec.blend)*values+spec.blend*prior
            np.argsort(-values,kind='stable')[:K]
            observations.append((time.perf_counter_ns()-start)/1000)
    return dict(core_score_us_p50=float(np.median(observations)),core_score_us_p95=float(np.quantile(observations,.95)),
                fit_cohort_ms=cohort.fit_ms, feature_build_cohort_ms=cohort.feature_build_ms,
                microbenchmark_samples=len(observations), excludes='DB, HTTP, auth, decision logging and JSON serialization; batch NumPy kernel for every variant')


def baseline_latency(cohort, evaluation_rows, name, repeats=15):
    samples=[]
    rng=np.random.default_rng(17)
    for user in sorted({row['user_id'] for row in evaluation_rows},key=int):
        seen={int(row['dish_id']) for row in cohort.grouped.get(user,[])}
        prior=np.array([cohort.popularity[dish] for dish in cohort.ids if dish not in seen])
        for _ in range(repeats):
            start=time.perf_counter_ns()
            values=rng.random(len(prior)) if name=='Random' else prior
            np.argsort(-values,kind='stable')[:K]
            samples.append((time.perf_counter_ns()-start)/1000)
    return dict(model=name,core_score_us_p50=float(np.median(samples)),
                core_score_us_p95=float(np.quantile(samples,.95)),fit_cohort_ms=None,
                feature_build_cohort_ms=None,microbenchmark_samples=len(samples),
                excludes='Precomputed train popularity; DB/HTTP/auth/JSON excluded as for model kernels')


def diagnose(cohort, evaluation_rows, spec):
    labels=defaultdict(dict)
    for row in evaluation_rows:
        labels[row['user_id']][int(row['dish_id'])]=REWARDS[int(row['rating'])-1]
    result=[]
    for user, history in sorted(cohort.grouped.items(),key=lambda item:int(item[0])):
        model=cohort.models.get(user,cohort.aggregate)
        values=model.diagnostics()
        mean,uncertainty=cohort.components(user)
        candidate_x=cohort.candidate_x[user]
        valid={dish:index for index,dish in enumerate(cohort.ids)}
        errors=[(mean[valid[dish]]-reward)**2 for dish,reward in labels[user].items()]
        zero=np.max(np.abs(model.x),axis=0)==0 if len(model.x) else np.ones(spec.dimension,dtype=bool)
        unseen_activation=np.any(np.abs(candidate_x[:,zero])>1e-12,axis=1)
        result.append(dict(model=spec.family,user_id=user,user_history_n=len(history),**values,
            train_rmse=math.sqrt(values['train_sse']/values['n']) if values['n'] else None,
            evaluation_rmse=math.sqrt(float(np.mean(errors))) if errors else None,
            mean_abs_exploitation=float(np.mean(np.abs(mean))),
            mean_exploration=float(spec.alpha*np.mean(uncertainty)),
            candidates_with_untrained_feature_fraction=float(np.mean(unseen_activation))))
    return result


def test(output):
    output=Path(output)
    protocol=check(output)
    if not (output/'selection.json').exists():
        raise RuntimeError('Validation selection must be sealed before opening test')
    if (output/'test-summary.json').exists():
        raise RuntimeError('Test was already opened; do not retune on test')
    selected=json.loads((output/'selection.json').read_text())
    if selected['protocol_sha256']!=fingerprint(output/'protocol.json') or selected['search_sha256']!=fingerprint(output/'validation-search.csv'):
        raise RuntimeError('Sealed selection lineage mismatch')
    train=load_split(output/'train.csv')
    validation=load_split(output/'validation.csv')
    # First metric evaluation of temporal test occurs only after the seal check.
    heldout=load_split(output/'test.csv')
    fitted=train+validation
    specs=[Spec(**value) for value in protocol['fixed']]+[Spec(**value['spec']) for value in selected['chosen'].values()]
    catalog=read_catalog()
    summaries,users,diagnostics,rankings,draws,latencies=[],[],[],[],[],[]
    data_by_name={}
    scenarios={'main':(fitted,heldout),
        'cold_users':([row for row in fitted if row['user_id'] not in protocol['cold_users']],
                      [row for row in heldout if row['user_id'] in protocol['cold_users']]),
        'cold_items':([row for row in fitted if int(row['dish_id']) not in protocol['cold_items']],
                      [row for row in heldout if int(row['dish_id']) in protocol['cold_items']])}
    for scenario,(fit_rows,evaluation_rows) in scenarios.items():
        reference=Cohort(fit_rows,catalog,specs[0])
        random_rows,seed_metrics=random_reference(reference,evaluation_rows)
        popularity_rows=evaluate(reference,evaluation_rows,popularity=True)
        data_by_name[scenario]={'Random':random_rows,'Popularity':popularity_rows}
        for name,rows in [('Random',random_rows),('Popularity',popularity_rows)]:
            summaries.append(dict(scenario=scenario,model=name,**aggregate(rows)))
            users += metric_rows(name,rows,scenario)
            if scenario=='main':latencies.append(baseline_latency(reference,evaluation_rows,name))
        draws += [dict(scenario=scenario,**row) for row in seed_metrics]
        for spec in specs:
            cohort=Cohort(fit_rows,catalog,spec)
            ranking=[]
            rows=evaluate(cohort,evaluation_rows,spec,ranked_output=ranking)
            data_by_name[scenario][spec.family]=rows
            summaries.append(dict(scenario=scenario,model=spec.family,**aggregate(rows)))
            users += metric_rows(spec.family,rows,scenario)
            if scenario=='main':
                diagnostics += diagnose(cohort,evaluation_rows,spec)
                latencies.append(dict(model=spec.family,**latency(cohort,evaluation_rows,spec)))
                rankings += [dict(model=spec.family,**row) for row in ranking]
    champion=Spec(**selected['champion']['spec'])
    primary=data_by_name['main']
    comparisons=[]
    for baseline in ['Random','Popularity','LinUCB_v2']:
        comparisons.append(dict(candidate=champion.family,baseline=baseline,
            **paired_interval(primary[champion.family],primary[baseline],alpha=.05/3)))
    checks={spec.family:functional_checks(spec,catalog) for spec in specs}
    latency_map={row['model']:row['core_score_us_p50'] for row in latencies}
    statistically_better=all(row['lower']>0 and row['delta']>=.03 for row in comparisons)
    nondegenerate=champion.alpha>0 and champion.blend!=1.
    functionality=all(checks[champion.family][key] for key in ['opposite_preferences','cold_user_finite','new_item_finite'])
    fast_enough=latency_map[champion.family] <= 2*latency_map['LinUCB_v2']
    recommendation=dict(candidate=champion.family,replace_v2=bool(statistically_better and nondegenerate and functionality and fast_enough),
        evidence_gate=dict(simultaneous_ci_and_effect=statistically_better,nondegenerate_linucb=nondegenerate,
                           functionality=functionality,core_latency=fast_enough))
    dump_csv(output/'test-metrics.csv',summaries)
    dump_csv(output/'user-metrics.csv',users)
    dump_csv(output/'rankings.csv',rankings)
    dump_csv(output/'diagnostics.csv',diagnostics)
    dump_csv(output/'test-random-seeds.csv',draws)
    dump_csv(output/'latency.csv',latencies)
    dump_csv(output/'paired-confidence.csv',comparisons)
    dump_json(output/'functional-checks.json',checks)
    summary=dict(completed_utc=now(),protocol_sha256=fingerprint(output/'protocol.json'),
        selection_sha256=fingerprint(output/'selection.json'),metrics=summaries,
        recommendation=recommendation,paired_comparisons=comparisons,
        online_reward=None,cumulative_regret=None,
        unavailable_reason=protocol['unavailable_metrics_reason'])
    dump_json(output/'test-summary.json',summary)
    return summary


def auxiliary(output):
    """Predeclared train-only negative control and validation learning curve."""
    output=Path(output)
    protocol=check(output)
    selection=json.loads((output/'selection.json').read_text())
    train,validation=load_split(output/'train.csv'),load_split(output/'validation.csv')
    catalog=read_catalog()
    specs=[Spec('LinUCB_v2'),Spec('Greedy')]+[Spec(**value['spec']) for value in selection['chosen'].values()]
    curve=[]
    for fraction in protocol['auxiliary']['learning_fractions']:
        cutoff=sorted(row['rated_at'] for row in train)[max(0,int(len(train)*fraction)-1)]
        prefix=[row for row in train if row['rated_at']<=cutoff]
        for spec in specs:
            cohort=Cohort(prefix,catalog,spec)
            curve.append(dict(fraction=fraction,train_rows=len(prefix),model=spec.family,
                              **aggregate(evaluate(cohort,validation,spec))))
    dump_csv(output/'validation-learning-curve.csv',curve)
    diagnostic=[]
    for spec in [*fixed_specs(),*[Spec(**value['spec']) for value in selection['chosen'].values()]]:
        diagnostic += diagnose(Cohort(train,catalog,spec),validation,spec)
    dump_csv(output/'validation-diagnostics.csv',diagnostic)
    by_dish=defaultdict(list)
    for index,row in enumerate(train):by_dish[row['dish_id']].append(index)
    permuted=[]
    for seed in protocol['auxiliary']['permutation_seeds']:
        shuffled=[dict(row) for row in train]
        rng=np.random.default_rng(seed)
        for indexes in by_dish.values():
            labels=rng.permutation([train[index]['rating'] for index in indexes])
            for index,label in zip(indexes,labels):shuffled[index]['rating']=str(label)
        spec=Spec('LinUCB_v2')
        cohort=Cohort(shuffled,catalog,spec)
        permuted.append(dict(seed=seed,**aggregate(evaluate(cohort,validation,spec))))
    dump_csv(output/'validation-permutation-control.csv',permuted)
    counts=defaultdict(int)
    for row in train:
        category=catalog[int(row['dish_id'])]['categories'][0]
        counts[(row['user_id'],category)]+=1
    dump_json(output/'data-diagnostics.json',dict(
        train_user_observations={user:sum(row['user_id']==user for row in train) for user in sorted({row['user_id'] for row in train},key=int)},
        user_category_cells=len(counts),single_observation_user_category_cells=sum(count==1 for count in counts.values()),
        singleton_fraction=sum(count==1 for count in counts.values())/len(counts),
        rows_per_feature_91=len(train)/len({row['user_id'] for row in train})/91,
        original_test_used_for_tuning=False,
        negative_control='20 permutations of train ratings within item, preserving item popularity. Validation labels untouched. Diagnostic only, never used to select parameters.'))
    return curve


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','validate','test','auxiliary'])
    parser.add_argument('--output',type=Path,default=ROOT/'qa/evidence/linucb-quality')
    args=parser.parse_args()
    result=globals()[args.phase](args.output)
    if args.phase=='prepare':print(json.dumps(dict(split_counts=result['split_counts'],search_candidates=len(result['search'])),indent=2))
    elif args.phase=='validate':print(json.dumps(result['champion'],indent=2))
    elif args.phase=='test':print(json.dumps(result['recommendation'],indent=2))
    else:print('Auxiliary validation diagnostics saved.')
