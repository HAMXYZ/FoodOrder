"""US9.1 authenticated API + real LinUCB against disposable SQLite, no dev DB."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from jose import jwt
from sqlalchemy import event, delete, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import main
import models
import recommendations as rec
from linucb import SharedLinUCB
from linucb_candidates import AvailableDishRecommendationService
from linucb_service import LinUCBRanker
from test_development import request


class RecommendationAPI(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='foodorder-us91-')
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{Path(self.directory.name) / "test.db"}')
        async with self.engine.begin() as connection:
            await connection.run_sync(models.Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False, autoflush=False)
        self.users = [uuid4() for _ in range(3)]
        self.a, self.b, self.c = [UUID(int=i) for i in (1, 2, 3)]
        async with self.sessions.begin() as db:
            db.add_all([models.User(id=id_, full_name='Fixture', email=f'{i}@example.test',
                                   password_hash='unused', role=models.UserRole.CUSTOMER if i < 2 else models.UserRole.ADMIN,
                                   status=models.UserStatus.ACTIVE) for i, id_ in enumerate(self.users)])
            category = models.Category(id=1, name='Cơm')
            for id_, price, available in [(self.a, 50000, True), (self.b, 100000, True), (self.c, 200000, False)]:
                db.add(models.Dish(id=id_, category=category, name=f'Món {id_.int}', description='Fixture',
                                   base_price=price, calories=500, spiciness_level=0,
                                   is_vegetarian=False, is_available=available))
        async def get_db():
            async with self.sessions() as db:
                yield db
        main.app.dependency_overrides[main.get_db] = get_db
        main.app.dependency_overrides[main.recommendation_sessions] = lambda: self.sessions
        self.ranker = LinUCBRanker()
        self.ranker_patch = patch.object(main, 'get_serving_ranker', return_value=self.ranker)
        self.ranker_patch.start()
        self.sql = []
        @event.listens_for(self.engine.sync_engine, 'before_cursor_execute')
        def capture(_connection, _cursor, statement, *_):
            self.sql.append(statement)

    async def asyncTearDown(self):
        self.ranker_patch.stop()
        main.app.dependency_overrides.clear()
        rec.load_serving_ranker.cache_clear()
        await self.engine.dispose()
        self.directory.cleanup()

    async def get(self, user=0, query='', token=None, missing=False):
        headers = [] if missing else [(b'authorization', ('Bearer ' + (token or main.create_access_token(str(self.users[user])))).encode())]
        status, headers, body = await request('GET', '/api/recommendations' + query, headers)
        return status, headers, json.loads(body)

    async def interaction(self, user=0, dish=None, when=None, kind='view'):
        identifier = uuid4()
        async with self.sessions.begin() as db:
            db.add(models.UserInteraction(event_id=identifier, user_id=self.users[user], dish_id=dish or self.a,
                                          event_type=kind, created_at=when or datetime.now(timezone.utc)))
        return identifier

    async def test_authenticated_real_ranking_minimal_response_and_no_cache(self):
        status, headers, data = await self.get()
        self.assertEqual(status, 200)
        self.assertIn(b'no-store', headers[b'cache-control'])
        self.assertEqual([d['id'] for d in data['items']], [str(self.b), str(self.a)])
        self.assertEqual(set(data), {'items','algorithm','model_state','model_revision','cold_start','history_source'})
        self.assertEqual(data['algorithm'], 'shared_linucb')
        self.assertEqual(data['model_state'], 'initial')
        self.assertEqual(data['model_revision'], 0)
        self.assertTrue(data['cold_start'])
        self.assertEqual(self.ranker.schema.dimension, 28)
        self.assertNotIn('context', json.dumps(data))

    async def test_missing_invalid_expired_jwt_rejected(self):
        self.assertEqual((await self.get(missing=True))[0], 401)
        self.assertEqual((await self.get(token='invalid'))[0], 401)
        expired = jwt.encode({'sub': str(self.users[0]), 'exp': datetime.now(timezone.utc)-timedelta(seconds=1)}, main.SECRET_KEY, algorithm=main.ALGORITHM)
        self.assertEqual((await self.get(token=expired))[0], 401)

    async def test_admin_inactive_and_unknown_user_denied(self):
        self.assertEqual((await self.get(user=2))[0], 403)
        self.assertEqual((await self.get(token=main.create_access_token(str(uuid4()))))[0], 401)
        async with self.sessions.begin() as db:
            await db.execute(update(models.User).where(models.User.id == self.users[0]).values(status=models.UserStatus.INACTIVE))
        self.assertEqual((await self.get())[0], 403)

    async def test_client_cannot_supply_user_history_or_candidate_flags(self):
        for query in (f'?user_id={self.users[1]}', '?history=[]', '?is_available=true', '?top_k=1&top_k=2'):
            self.assertEqual((await self.get(query=query))[0], 422)

    async def test_top_k_limits_and_empty_candidates(self):
        for query in ('?top_k=0','?top_k=21','?top_k=-1','?top_k=1.5','?top_k=abc'):
            self.assertEqual((await self.get(query=query))[0], 422)
        self.assertEqual(len((await self.get(query='?top_k=1'))[2]['items']), 1)
        self.assertEqual(len((await self.get(query='?top_k=20'))[2]['items']), 2)
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).values(is_available=False))
        status, _, data = await self.get()
        self.assertEqual(status, 200)
        self.assertEqual(data['items'], [])

    async def test_history_is_owner_scoped_and_changes_context_not_model(self):
        await self.interaction(user=0, dish=self.a)
        await self.interaction(user=1, dish=self.b, kind='add_to_cart')
        h0 = await rec.read_history(self.sessions, self.users[0], datetime.now(timezone.utc))
        h1 = await rec.read_history(self.sessions, self.users[1], datetime.now(timezone.utc))
        self.assertEqual([d.dish_id for d in h0.dishes], [str(self.a)])
        self.assertEqual([d.dish_id for d in h1.dishes], [str(self.b)])
        before = self.ranker.model.to_state()
        first, second = (await self.get(user=0))[2], (await self.get(user=1))[2]
        self.assertFalse(first['cold_start']); self.assertFalse(second['cold_start'])
        self.assertEqual(first['items'][0]['id'], str(self.a))
        self.assertEqual(second['items'][0]['id'], str(self.b))
        self.assertEqual(before, self.ranker.model.to_state())

    async def test_history_cutoff_time_id_order_types_and_current_attributes(self):
        cutoff = datetime(2026, 1, 2, tzinfo=timezone.utc)
        first = await self.interaction(when=cutoff-timedelta(seconds=1))
        second = await self.interaction(dish=self.b, when=cutoff, kind='add_to_cart')
        third = await self.interaction(dish=self.c, when=cutoff) # unavailable may be history
        await self.interaction(when=cutoff+timedelta(seconds=1))
        await self.interaction(when=cutoff, kind='rating') # unverified kind excluded
        await self.interaction(user=1, when=cutoff)
        snapshot = await rec.read_history(self.sessions, self.users[0], cutoff)
        self.assertEqual(snapshot.cutoff, cutoff)
        self.assertEqual(snapshot.event_ids, (first, second, third))
        self.assertEqual(len(set(snapshot.event_ids)), 3)
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).where(models.Dish.id == self.a).values(base_price=12345))
        changed = await rec.read_history(self.sessions, self.users[0], cutoff)
        self.assertEqual(float(changed.dishes[0].base_price), 12345)

    async def test_history_recent_limit_still_returns_chronological_order(self):
        cutoff = datetime.now(timezone.utc)
        event_ids = [await self.interaction(when=cutoff+timedelta(seconds=i-3)) for i in range(3)]
        with patch.object(rec, 'HISTORY_LIMIT', 2):
            snapshot = await rec.read_history(self.sessions, self.users[0], cutoff)
        self.assertEqual(snapshot.event_ids, tuple(event_ids[-2:]))

    async def test_unavailable_and_deleted_not_returned_no_duplicates(self):
        await self.interaction(dish=self.a)
        await self.interaction(dish=self.a, kind='add_to_cart')
        data = (await self.get())[2]
        self.assertEqual(len({d['id'] for d in data['items']}), len(data['items']))
        self.assertNotIn(str(self.c), [d['id'] for d in data['items']])
        async with self.sessions.begin() as db:
            await db.execute(delete(models.Dish).where(models.Dish.id == self.b))
        self.assertEqual([d['id'] for d in (await self.get())[2]['items']], [str(self.a)])

    async def test_ties_stable_and_status_change_between_calls(self):
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).where(models.Dish.id == self.b).values(base_price=50000))
        self.assertEqual([d['id'] for d in (await self.get())[2]['items']], [str(self.a), str(self.b)])
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).where(models.Dish.id == self.a).values(is_available=False))
        self.assertEqual([d['id'] for d in (await self.get())[2]['items']], [str(self.b)])

    async def test_last_presentation_read_cannot_resurrect_newly_unavailable(self):
        original = AvailableDishRecommendationService.recommend
        async def change(service, **kwargs):
            batch = await original(service, **kwargs)
            async with self.sessions.begin() as db:
                await db.execute(update(models.Dish).where(models.Dish.id == self.b).values(is_available=False))
            return batch
        with patch.object(AvailableDishRecommendationService, 'recommend', new=change):
            self.assertEqual([d['id'] for d in (await self.get())[2]['items']], [str(self.a)])

    async def test_history_and_catalog_failure_return_safe_503(self):
        for target in ('read_history', 'SQLAlchemyDishSource.read'):
            with patch('recommendations.'+target, new=AsyncMock(side_effect=SQLAlchemyError('private fixture detail'))):
                status, _, data = await self.get()
                self.assertEqual(status, 503)
                self.assertNotIn('private', json.dumps(data))
                self.assertNotIn('items', data)

    async def test_auth_database_failure_safe_503(self):
        with patch.object(main, 'get_current_user', new=AsyncMock(side_effect=SQLAlchemyError('secret'))):
            self.assertEqual((await self.get())[0], 503)

    async def test_serving_no_dml_events_or_model_update(self):
        await self.interaction()
        self.sql.clear()
        before = self.ranker.model.to_state()
        with patch.object(self.ranker.model, 'update', side_effect=AssertionError('No training')):
            self.assertEqual((await self.get())[0], 200)
        self.assertTrue(self.sql)
        self.assertTrue(all(statement.lstrip().upper().startswith('SELECT') for statement in self.sql))
        self.assertEqual(self.ranker.model.to_state(), before)

    async def test_invalid_checkpoint_is_503_without_prior_fallback(self):
        self.ranker_patch.stop()
        with patch.dict(os.environ, {'FOODORDER_LINUCB_CHECKPOINT': str(Path(self.directory.name)/'missing.json')}):
            status, _, data = await self.get()
        self.assertEqual(status, 503)
        self.assertNotIn('items', data)
        self.assertNotIn(self.directory.name, json.dumps(data))

    async def test_checkpoint_serving_unchanged_and_transparent_metadata(self):
        state = self.ranker.model.to_state()
        state['revision'] = 1 # Explicit synthetic artifact, not a real trained model.
        state['b'][8] = 1.0
        self.ranker._model = SharedLinUCB.from_state(state, expected_dimension=28,
            expected_schema_id=self.ranker.schema.fingerprint, expected_purpose='serving')
        path = Path(self.directory.name)/'model.json'
        self.ranker.save(path)
        original_bytes = path.read_bytes()
        self.ranker_patch.stop()
        with patch.dict(os.environ, {'FOODORDER_LINUCB_CHECKPOINT': str(path)}):
            status, _, data = await self.get()
            loaded = rec.get_serving_ranker()
            self.assertIs(loaded, rec.get_serving_ranker())
        self.assertEqual(status, 200)
        self.assertEqual(data['model_state'], 'checkpoint')
        self.assertEqual(data['model_revision'], 1)
        self.assertEqual(loaded.model.to_state(), state)
        self.assertEqual(path.read_bytes(), original_bytes)
