"""US9.4: in-memory fixtures and actual Dish rows in disposable SQLite only."""

import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import UUID

from sqlalchemy import event, text, update, delete
from sqlalchemy.dialects.mysql.mariadb import MariaDBDialect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import models
from linucb import LinUCBError
from linucb_candidates import (AvailableDishRecommendationService, CandidateReadError,
                               SQLAlchemyDishSource, available_dishes_query, eligible_candidates)
from linucb_cold_start import LinUCBRecommendationService
from linucb_features import DishFeatures, FeatureEncoder
from linucb_service import LinUCBRanker


def dish(identifier='a', **changes):
    data = dict(dish_id=identifier, category_id=1, base_price=50000, calories=500,
                spiciness_level=0, is_vegetarian=False, is_available=True)
    return DishFeatures(**(data | changes))


def ids(batch):
    return [decision.arm_id for decision in batch.recommendations]


class CandidatePolicy(unittest.TestCase):
    def eligible(self, candidates):
        return eligible_candidates(candidates, FeatureEncoder())

    def test_all_available_are_candidates_independent_of_score(self):
        candidates = [dish('z'), dish('a', base_price=0), dish('b', calories=0)]
        self.assertEqual([d.dish_id for d in self.eligible(candidates)], ['a', 'b', 'z'])

    def test_false_unknown_and_non_dish_are_not_candidates(self):
        self.assertEqual(self.eligible([dish(is_available=False), dish('b', is_available=None),
                                       None, {'dish_id': 'fake', 'is_available': True}]), ())
        for invalid in ('true', 'false', 1, 0, 2):
            with self.subTest(invalid=invalid), self.assertRaises(LinUCBError):
                dish(is_available=invalid)

    def test_invalid_features_or_missing_price_fail_closed(self):
        for invalid in ({'base_price': -1}, {'base_price': None}, {'base_price': '10'},
                        {'base_price': float('nan')}, {'calories': float('inf')},
                        {'spiciness_level': 4}, {'category_id': 0}, {'is_vegetarian': 'true'}):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.eligible([dish(**invalid), dish('valid')]), (dish('valid'),))

    def test_missing_optional_metadata_uses_unchanged_encoder(self):
        candidate = dish(category_id=None, calories=None, spiciness_level=None, is_vegetarian=None)
        self.assertEqual(self.eligible([candidate]), (candidate,))
        self.assertEqual(len(FeatureEncoder().encode(candidate).values), 28)

    def test_identical_duplicates_are_deduplicated(self):
        self.assertEqual(self.eligible([dish(), dish(), dish('b')]), (dish(), dish('b')))

    def test_conflicting_duplicates_exclude_entire_id_in_any_order(self):
        for other in (dish(is_available=False), dish(base_price=999), dish(is_available=None)):
            for values in ([dish(), other, dish()], [other, dish(), other]):
                self.assertEqual(self.eligible(values + [dish('b')]), (dish('b'),))

    def test_mariadb_query_uses_exact_one_and_raw_boolean_casts(self):
        sql = str(available_dishes_query().compile(dialect=MariaDBDialect(),
                                                  compile_kwargs={'literal_binds': True}))
        self.assertIn('dishes.is_available = true', sql)
        self.assertNotIn('IS true', sql)
        self.assertIn('CAST(dishes.is_available AS SIGNED INTEGER)', sql)
        self.assertIn('CAST(dishes.is_vegetarian AS SIGNED INTEGER)', sql)


class RecommendationFiltering(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ranker = LinUCBRanker()
        self.recommender = LinUCBRecommendationService(self.ranker)
        self.source = AsyncMock()
        self.source.read.return_value = (dish(), dish('b'))
        self.service = AvailableDishRecommendationService(self.source, self.recommender)

    async def test_available_ranking_matches_core_scores_contexts_and_top_k(self):
        values = (dish('a'), dish('b', base_price=100000, calories=800,
                                 spiciness_level=3, is_vegetarian=True))
        self.source.read.return_value = values
        for top_k in (None, 0, 1, 2, 99):
            with self.subTest(top_k=top_k):
                actual = await self.service.recommend(history=[], top_k=top_k)
                self.assertEqual(actual, self.recommender.recommend(values, history=[], top_k=top_k))
        self.assertEqual(ids(await self.service.recommend(history=[])), ['b', 'a'])

    async def test_highest_score_unavailable_is_excluded(self):
        high = dish('high', base_price=100000, calories=800, spiciness_level=3, is_vegetarian=True)
        scores = self.recommender.recommend([dish(), high], history=[]).recommendations
        self.assertEqual([s.arm_id for s in scores], ['high', 'a'])
        self.assertAlmostEqual(scores[0].score, math.sqrt(4.89))
        self.assertAlmostEqual(scores[1].score, math.sqrt(2.3125))
        self.source.read.return_value = (dish(), replace(high, is_available=False))
        self.assertEqual(ids(await self.service.recommend(history=[], top_k=1)), ['a'])

    async def test_empty_and_all_unavailable_are_valid_empty_results(self):
        for values in ((), (dish(is_available=False), dish('b', is_available=None))):
            self.source.read.return_value = values
            result = await self.service.recommend(history=[])
            self.assertEqual(result.recommendations, ())
            self.assertTrue(result.user_cold_start)

    async def test_duplicates_and_ties_are_deterministic(self):
        self.source.read.return_value = (dish('z'), dish('b'), dish('a'), dish('b'))
        first = await self.service.recommend(history=[], top_k=2)
        self.source.read.return_value = tuple(reversed(self.source.read.return_value))
        self.assertEqual(first, await self.service.recommend(history=[], top_k=2))
        self.assertEqual(ids(first), ['a', 'b'])

    async def test_final_read_removes_deleted_or_unavailable_and_refills_top_k(self):
        self.source.read.side_effect = [(dish('a'), dish('b'), dish('c')),
                                       (dish('b', is_available=False), dish('c'), dish('d'))]
        self.assertEqual(ids(await self.service.recommend(history=[], top_k=2)), ['c', 'd'])

    async def test_final_read_reranks_updated_features_with_same_history(self):
        final = (dish('a'), dish('b', base_price=100000, calories=800, spiciness_level=3, is_vegetarian=True))
        self.source.read.side_effect = [(dish('a'), dish('b')), final]
        actual = await self.service.recommend(history=iter([dish('history')]), top_k=1)
        self.assertEqual(actual, self.recommender.recommend(final, history=[dish('history')], top_k=1))

    async def test_all_removed_during_serving_returns_empty(self):
        self.source.read.side_effect = [(dish(),), ()]
        self.assertEqual(ids(await self.service.recommend(history=[])), [])

    async def test_read_failures_never_become_empty_or_stale_success(self):
        for responses in ([CandidateReadError('unavailable')], [(dish(),), CandidateReadError('unavailable')]):
            self.source.read.side_effect = responses
            with self.assertRaises(CandidateReadError):
                await self.service.recommend(history=[])

    async def test_invalid_request_or_history_fails_before_database_read(self):
        for top_k in (-1, True, 1.5, '2'):
            with self.assertRaises(LinUCBError):
                await self.service.recommend(history=[], top_k=top_k)
        for history in (None, [None], [dish(base_price=-1)]):
            with self.assertRaises(LinUCBError):
                await self.service.recommend(history=history)
        self.source.read.assert_not_awaited()

    async def test_no_client_candidate_argument(self):
        with self.assertRaises(TypeError):
            await self.service.recommend(history=[], candidates=[dish('invented')])

    async def test_serving_preserves_checkpoint_state_context_and_cold_start(self):
        with tempfile.TemporaryDirectory(prefix='us94-checkpoint-') as directory:
            path = Path(directory) / 'checkpoint.json'
            self.ranker.save(path)
            before_file = path.read_bytes()
            loaded = LinUCBRanker.load(path, expected_schema=self.ranker.schema, expected_purpose='serving')
            before_state = loaded.model.to_state()
            service = AvailableDishRecommendationService(self.source, LinUCBRecommendationService(loaded))
            first = await service.recommend(history=[])
            warm = await service.recommend(history=[dish('history')])
            again = await service.recommend(history=[])
            self.assertEqual(first, again)
            self.assertTrue(first.user_cold_start)
            self.assertFalse(warm.user_cold_start)
            self.assertEqual(len(first.recommendations[0].context.values), 28)
            self.assertEqual(loaded.model.to_state(), before_state)
            self.assertEqual(path.read_bytes(), before_file)


class DatabaseCandidates(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='foodorder-us94-')
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{Path(self.directory.name) / "test.db"}')
        async with self.engine.begin() as connection:
            await connection.run_sync(models.Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.a, self.b, self.c = [UUID(int=i) for i in (1, 2, 3)]
        async with self.sessions.begin() as session:
            category = models.Category(name='US9.4 fixture')
            for identifier, available, price in ((self.a, True, 50000), (self.b, True, 100000), (self.c, False, 200000)):
                session.add(models.Dish(id=identifier, category=category, name='Fixture', description='Isolated',
                                       base_price=price, calories=500, spiciness_level=0,
                                       is_vegetarian=False, is_available=available))
        self.source = SQLAlchemyDishSource(self.sessions)
        self.service = AvailableDishRecommendationService(self.source)
        self.statements = []

        @event.listens_for(self.engine.sync_engine, 'before_cursor_execute')
        def capture(_connection, _cursor, statement, *_):
            self.statements.append(statement)

    async def asyncTearDown(self):
        await self.engine.dispose()
        self.directory.cleanup()

    async def test_real_model_rows_are_source_and_missing_id_not_returned(self):
        self.assertEqual({d.dish_id for d in await self.source.read()}, {str(self.a), str(self.b)})
        result = await self.service.recommend(history=[], top_k=99)
        self.assertEqual(ids(result), [str(self.b), str(self.a)])
        self.assertNotIn(str(UUID(int=999)), ids(result))

    async def test_changes_between_requests_include_reenabled_dishes(self):
        self.assertEqual(ids(await self.service.recommend(history=[])), [str(self.b), str(self.a)])
        async with self.sessions.begin() as session:
            await session.execute(update(models.Dish).where(models.Dish.id == self.b).values(is_available=False))
            await session.execute(update(models.Dish).where(models.Dish.id == self.c).values(is_available=True))
        self.assertEqual(ids(await self.service.recommend(history=[])), [str(self.c), str(self.a)])

    async def test_delete_between_requests_cannot_be_returned_from_cache(self):
        await self.service.recommend(history=[])
        async with self.sessions.begin() as session:
            await session.execute(delete(models.Dish).where(models.Dish.id == self.b))
        self.assertEqual(ids(await self.service.recommend(history=[])), [str(self.a)])

    async def test_fresh_transaction_before_response_detects_concurrent_change(self):
        real_read = self.source.read
        calls = 0

        async def changing_read():
            nonlocal calls
            snapshot = await real_read()
            calls += 1
            if calls == 1:
                async with self.sessions.begin() as session:
                    await session.execute(update(models.Dish).where(models.Dish.id == self.b).values(is_available=False))
            return snapshot

        with patch.object(self.source, 'read', side_effect=changing_read):
            self.assertEqual(ids(await self.service.recommend(history=[], top_k=1)), [str(self.a)])
        self.assertEqual(calls, 2)

    async def test_invalid_raw_boolean_is_not_truthy_available(self):
        for value in (2, -1, 'true', 'false'):
            async with self.sessions.begin() as session:
                await session.execute(text('UPDATE dishes SET is_available=:value WHERE id=:id'),
                                      {'value': value, 'id': str(self.b)})
            self.assertEqual(ids(await self.service.recommend(history=[])), [str(self.a)])

    async def test_corrupt_features_excluded_while_valid_rows_still_rank(self):
        for column, value in (('base_price', -1), ('spiciness_level', 9), ('is_vegetarian', 2)):
            async with self.sessions.begin() as session:
                # Column names are static test literals, never request data.
                await session.execute(text(f'UPDATE dishes SET {column}=:value WHERE id=:id'),
                                      {'value': value, 'id': str(self.b)})
            self.assertEqual(ids(await self.service.recommend(history=[])), [str(self.a)])
            async with self.sessions.begin() as session:
                await session.execute(update(models.Dish).where(models.Dish.id == self.b).values(
                    base_price=100000, spiciness_level=0, is_vegetarian=False))

    async def test_unknown_raw_state_and_bad_id_are_excluded_by_reader(self):
        valid = dict(dish_id=str(self.a), category_id=1, base_price=50000, calories=500,
                     spiciness_level=0, vegetarian=0, available=1)
        from unittest.mock import MagicMock
        result = MagicMock()
        result.mappings.return_value.all.return_value = [valid] + [valid | {'available': v} for v in (None, True, 2, '1')] + [valid | {'dish_id': 'broken'}]
        with patch.object(AsyncSession, 'execute', new=AsyncMock(return_value=result)):
            self.assertEqual([d.dish_id for d in await self.source.read()], [str(self.a)])

    async def test_database_exception_is_safe_error_not_empty_success(self):
        with patch.object(AsyncSession, 'execute', new=AsyncMock(side_effect=SQLAlchemyError('private connection detail'))):
            with self.assertRaises(CandidateReadError) as caught:
                await self.service.recommend(history=[])
        self.assertNotIn('private', str(caught.exception))

    async def test_serving_only_selects_no_interaction_reward_or_model_writes(self):
        before = self.service._recommender._ranker.model.to_state()
        for history in ([], [dish('history')]):
            await self.service.recommend(history=history)
        self.assertEqual(len(self.statements), 4)
        self.assertTrue(all(sql.lstrip().upper().startswith('SELECT ') for sql in self.statements))
        self.assertTrue(all('user_interactions' not in sql for sql in self.statements))
        self.assertEqual(before, self.service._recommender._ranker.model.to_state())
