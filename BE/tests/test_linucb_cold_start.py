"""US9.3 fixtures live only in memory/temp files, never in a customer database."""
import ast
import math
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch

import numpy as np

from linucb import LinUCBError, SharedLinUCB, save_checkpoint
from linucb_cold_start import LinUCBRecommendationService
from linucb_features import DishFeatures, FeatureSchema
from linucb_service import LinUCBRanker


def dish(identifier='dish-a', **changes):
    data = dict(dish_id=identifier, category_id=1, base_price=50000,
                calories=500, spiciness_level=0, is_vegetarian=False, is_available=True)
    return DishFeatures(**(data | changes))


def learned_serving_fixture(path, ranker):
    """Explicit synthetic checkpoint fixture; not a production training workflow."""
    x = np.array(ranker.encoder.encode(dish()).values)
    state = ranker.model.to_state()
    state.update(a=(np.eye(28) + np.outer(x, x)).tolist(),
                 b=(0.75 * x).tolist(), revision=1)
    save_checkpoint(path, {'bundle_version': 1, 'features': ranker.schema.to_dict(), 'model': state})
    return LinUCBRanker.load(path, expected_schema=ranker.schema, expected_purpose='serving')


class ColdStart(unittest.TestCase):
    def setUp(self):
        self.ranker = LinUCBRanker()
        self.service = LinUCBRecommendationService(self.ranker)
        self.a = dish()
        self.b = dish('dish-b', category_id=5, base_price=100000, calories=800,
                      spiciness_level=3, is_vegetarian=True)
        self.c = dish('dish-c', category_id=2)

    def values(self, result, index=0):
        return dict(zip(self.service.schema.names, result.recommendations[index].context.values))

    def test_new_user_has_explicit_empty_profile_and_default_28_schema(self):
        result = self.service.recommend_new_user([self.a])
        self.assertTrue(result.user_cold_start)
        self.assertTrue(result.model_cold_start)
        self.assertEqual(result.history_profile.observation_count, 0)
        self.assertEqual(result.history_profile.category_frequencies, (0,) * 7)
        self.assertEqual(result.history_profile.numeric_means, (None,) * 4)
        self.assertEqual(result.schema_id, FeatureSchema().fingerprint)
        self.assertEqual(len(result.recommendations[0].context.values), 28)
        features = self.values(result)
        self.assertEqual(features['history_present'], 0)
        self.assertTrue(all(value == 0 for key, value in features.items()
                            if key.startswith(('affinity:', 'similarity:'))))

    def test_default_constructor_initializes_the_existing_shared_model(self):
        service = LinUCBRecommendationService()
        self.assertEqual(service.recommend_new_user([self.a, self.b]),
                         self.service.recommend([self.a, self.b], history=[]))
        self.assertEqual(service.schema.dimension, 28)

    def test_prior_scores_match_closed_form_and_sort_descending(self):
        result = self.service.recommend_new_user([self.c, self.a, self.b])
        self.assertEqual([s.arm_id for s in result.recommendations], ['dish-b', 'dish-a', 'dish-c'])
        expected = {'dish-a': math.sqrt(2.3125), 'dish-c': math.sqrt(2.3125), 'dish-b': math.sqrt(4.89)}
        for score in result.recommendations:
            self.assertEqual(score.exploitation, 0)
            self.assertEqual(score.model_revision, 0)
            self.assertAlmostEqual(score.score, expected[score.arm_id], places=14)
            self.assertAlmostEqual(score.score, math.sqrt(sum(x*x for x in score.context.values)))
            self.assertTrue(all(math.isfinite(x) for x in (score.score, score.uncertainty,
                                                           score.exploitation, score.exploration)))

    def test_injected_alpha_regularization_are_used_without_override(self):
        ranker = LinUCBRanker(alpha=0.5, regularization=4)
        result = LinUCBRecommendationService(ranker).recommend_new_user([self.a])
        self.assertAlmostEqual(result.recommendations[0].score, 0.25 * math.sqrt(2.3125))
        self.assertEqual(ranker.model.alpha, 0.5)
        self.assertEqual(ranker.model.regularization, 4)

    def test_ties_use_id_and_are_independent_of_input_order(self):
        dishes = [dish('z'), dish('a'), dish('m')]
        forward = self.service.recommend_new_user(dishes)
        self.assertEqual(forward, self.service.recommend_new_user(reversed(dishes)))
        self.assertEqual([s.arm_id for s in forward.recommendations], ['a', 'm', 'z'])
        self.assertEqual(forward, self.service.recommend_new_user(dishes))

    def test_zero_alpha_still_uses_ucb_then_deterministic_ties(self):
        service = LinUCBRecommendationService(LinUCBRanker(alpha=0))
        result = service.recommend_new_user([self.b, self.a])
        self.assertEqual([s.arm_id for s in result.recommendations], ['dish-a', 'dish-b'])
        self.assertEqual([s.score for s in result.recommendations], [0, 0])

    def test_missing_features_use_existing_flags_and_unknown_category(self):
        missing = dish('missing', category_id=None, base_price=None, calories=None,
                       spiciness_level=None, is_vegetarian=None)
        result = self.service.recommend_new_user([missing])
        features = self.values(result)
        self.assertEqual(len(features), 28)
        self.assertEqual(features['category:unknown'], 1)
        for name in ('price', 'calories', 'spiciness', 'vegetarian'):
            self.assertEqual(features[f'dish:{name}'], 0)
            self.assertEqual(features[f'missing:{name}'], 1)
            self.assertEqual(features[f'similarity:{name}'], 0)
        self.assertAlmostEqual(result.recommendations[0].score, math.sqrt(6))

    def test_unknown_category_and_feature_clipping_keep_schema(self):
        candidate = dish(category_id=999, base_price=400000, calories=2000)
        result = self.service.recommend_new_user([candidate])
        features = self.values(result)
        self.assertEqual(features['category:unknown'], 1)
        self.assertEqual(features['dish:price'], 1)
        self.assertEqual(features['dish:calories'], 1)
        self.assertEqual(result.schema_id, self.service.schema.fingerprint)

    def test_same_candidates_get_distinct_dish_contexts(self):
        result = self.service.recommend_new_user([self.a, self.b])
        vectors = {s.arm_id: s.context.values for s in result.recommendations}
        self.assertNotEqual(vectors[self.a.dish_id], vectors[self.b.dish_id])
        self.assertEqual(len(vectors[self.a.dish_id]), 28)

    def test_real_observations_rebuild_profile_and_context_without_learning(self):
        cold = self.service.recommend([self.a], history=[])
        warm = self.service.recommend([self.a], history=[self.a])
        features = self.values(warm)
        self.assertFalse(warm.user_cold_start)
        self.assertTrue(warm.model_cold_start) # History is context, not a model update.
        self.assertEqual(features['history_present'], 1)
        self.assertEqual(features['affinity:1'], 1)
        for name in ('price', 'calories', 'spiciness', 'vegetarian'):
            self.assertEqual(features[f'similarity:{name}'], 1)
        self.assertNotEqual(cold.recommendations[0].context, warm.recommendations[0].context)
        self.assertEqual(self.ranker.model.revision, 0)
        np.testing.assert_array_equal(self.ranker.model.a, np.eye(28))
        np.testing.assert_array_equal(self.ranker.model.b, np.zeros(28))

    def test_two_histories_are_request_local_not_cached_across_users(self):
        a = self.service.recommend([self.a], history=[self.a])
        b = self.service.recommend([self.a], history=[self.b])
        cold = self.service.recommend_new_user([self.a])
        self.assertNotEqual(a.history_profile, b.history_profile)
        self.assertNotEqual(a.recommendations[0].context, b.recommendations[0].context)
        self.assertTrue(cold.user_cold_start)
        self.assertEqual(cold.history_profile.observation_count, 0)

    def test_more_history_changes_means_using_only_observed_values(self):
        partial = dish('old', calories=None, is_available=False)
        first = self.service.recommend([self.b], history=[partial])
        second = self.service.recommend([self.b], history=[partial, self.b])
        self.assertEqual(first.history_profile.numeric_means[1], None)
        self.assertEqual(second.history_profile.numeric_means[1], 0.8)
        self.assertEqual(second.history_profile.observation_count, 2)
        self.assertEqual(second.history_profile.category_frequencies[0], 0.5)
        self.assertEqual(second.history_profile.category_frequencies[4], 0.5)
        self.assertNotEqual(first.recommendations[0].context, second.recommendations[0].context)

    def test_empty_candidates_top_zero_and_limits(self):
        self.assertEqual(self.service.recommend_new_user([]).recommendations, ())
        result = self.service.recommend([], history=[self.a])
        self.assertFalse(result.user_cold_start)
        self.assertEqual(result.model_revision, 0)
        for k, expected in ((0, 0), (1, 1), (10, 2)):
            self.assertEqual(len(self.service.recommend_new_user([self.a, self.b], top_k=k).recommendations), expected)
        for k in (-1, True, 1.5, '1'):
            with self.subTest(k=k), self.assertRaises(LinUCBError):
                self.service.recommend_new_user([], top_k=k)

    def test_availability_guard_has_no_random_or_sample_fill(self):
        result = self.service.recommend_new_user([self.a, replace(self.b, is_available=False),
                                                   replace(self.c, is_available=None)], top_k=6)
        self.assertEqual([s.arm_id for s in result.recommendations], ['dish-a'])
        self.assertEqual(self.service.recommend_new_user([replace(self.a, is_available=False)]).recommendations, ())

    def test_duplicate_and_malformed_candidates_are_errors(self):
        for candidates in ([self.a, self.a], [{}], [None], None):
            with self.subTest(candidates=candidates), self.assertRaises(LinUCBError):
                self.service.recommend_new_user(candidates)
        for changes in ({'base_price': math.nan}, {'calories': math.inf}, {'category_id': -1},
                        {'base_price': -1}, {'is_vegetarian': 'true'}):
            with self.subTest(changes=changes), self.assertRaises(LinUCBError):
                self.service.recommend_new_user([replace(self.a, **changes)])

    def test_missing_or_failed_history_is_never_treated_as_known_empty(self):
        with self.assertRaises(TypeError):
            self.service.recommend([self.a]) # Explicit history is required.
        for history in (None, [{}], [replace(self.a, calories=math.inf)]):
            with self.assertRaises(LinUCBError):
                self.service.recommend([self.a], history=history)
        def unavailable_reader():
            yield self.a
            raise RuntimeError('fixture history unavailable')
        with self.assertRaisesRegex(RuntimeError, 'history unavailable'):
            self.service.recommend([self.a], history=unavailable_reader())
        self.assertEqual(self.ranker.model.revision, 0)

    def test_one_pass_iterables_and_immutable_snapshots(self):
        history = [self.a]
        result = self.service.recommend((d for d in [self.b, self.a]), history=iter(history))
        history.append(self.b)
        self.assertEqual(result.history_profile.observation_count, 1)
        with self.assertRaises(FrozenInstanceError):
            result.model_revision = 3
        with self.assertRaises(FrozenInstanceError):
            result.recommendations[0].context.values = ()
        self.assertIsInstance(result.recommendations, tuple)

    def test_no_simulation_model_or_invalid_ranker_is_accepted(self):
        for value in (LinUCBRanker(purpose='simulation'), {}, 0, 'checkpoint.json'):
            with self.subTest(value=type(value)), self.assertRaises(LinUCBError):
                LinUCBRecommendationService(value)

    def test_injected_schema_is_not_silently_replaced_by_default(self):
        schema = FeatureSchema(category_ids=(9, 8), price_cap=100000)
        ranker = LinUCBRanker(schema)
        result = LinUCBRecommendationService(ranker).recommend_new_user([self.a])
        self.assertEqual(result.schema_id, schema.fingerprint)
        self.assertEqual(len(result.recommendations[0].context.values), schema.dimension)
        self.assertNotEqual(result.schema_id, FeatureSchema().fingerprint)

    def test_new_user_does_not_reset_a_previously_updated_serving_checkpoint(self):
        with tempfile.TemporaryDirectory(prefix='foodorder-us93-') as directory:
            path = Path(directory) / 'fixture.json'
            ranker = learned_serving_fixture(path, self.ranker)
            service = LinUCBRecommendationService(ranker)
            before = ranker.model.to_state()
            result = service.recommend_new_user([self.a])
            self.assertTrue(result.user_cold_start)
            self.assertFalse(result.model_cold_start)
            score = result.recommendations[0]
            x = np.array(score.context.values)
            a, b = np.array(before['a']), np.array(before['b'])
            expected = float(x @ np.linalg.solve(a, b)) + math.sqrt(float(x @ np.linalg.solve(a, x)))
            self.assertAlmostEqual(score.score, expected)
            self.assertGreater(score.exploitation, 0)
            self.assertEqual(ranker.model.to_state(), before)
            warm = service.recommend([self.a], history=[self.a])
            self.assertFalse(warm.user_cold_start)
            self.assertFalse(warm.model_cold_start)

    def test_serving_never_updates_state_or_writes_checkpoint(self):
        with tempfile.TemporaryDirectory(prefix='foodorder-us93-') as directory:
            path = Path(directory) / 'fixture.json'
            ranker = learned_serving_fixture(path, self.ranker)
            service = LinUCBRecommendationService(ranker)
            content, modified = path.read_bytes(), path.stat().st_mtime_ns
            state = ranker.model.to_state()
            with patch.object(SharedLinUCB, 'update', side_effect=AssertionError('No learning')), \
                 patch.object(LinUCBRanker, 'save', side_effect=AssertionError('No save')), \
                 patch('builtins.open', side_effect=AssertionError('No file IO')), \
                 patch('linucb.save_checkpoint', side_effect=AssertionError('No checkpoint write')), \
                 patch('linucb_service.save_checkpoint', side_effect=AssertionError('No bundle write')):
                for _ in range(4):
                    service.recommend_new_user([self.b, self.a])
                    service.recommend([self.b, self.a], history=[self.a])
            self.assertEqual(state, ranker.model.to_state())
            self.assertEqual(content, path.read_bytes())
            self.assertEqual(modified, path.stat().st_mtime_ns)

    def test_concurrent_serving_is_repeatable_and_does_not_learn(self):
        before = self.ranker.model.to_state()
        def work(i):
            return self.service.recommend([self.a, self.b], history=[] if i % 2 else [self.a])
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(work, range(20)))
        for i, result in enumerate(results):
            self.assertEqual(result, results[i % 2])
        self.assertEqual(before, self.ranker.model.to_state())

    def test_service_has_no_database_event_reward_or_io_dependencies(self):
        tree = ast.parse((Path(__file__).parents[1] / 'linucb_cold_start.py').read_text())
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.add((node.module or '').split('.')[0])
        self.assertEqual(imports, {'dataclasses', 'typing', 'linucb', 'linucb_features', 'linucb_service'})
        with patch.object(self.ranker, 'rank', wraps=self.ranker.rank) as rank:
            result = self.service.recommend_new_user([self.a, self.b])
        rank.assert_called_once()
        self.assertEqual(result.recommendations, tuple(self.ranker.rank([self.a, self.b])))
