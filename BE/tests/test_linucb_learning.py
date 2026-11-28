"""US9.5 persisted sources, transactions, replay and concurrency in temp SQLite."""
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import numpy as np
from sqlalchemy import insert, select, update, func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects.mysql.mariadb import MariaDBDialect

import main, models
from linucb import LinUCBError, SharedLinUCB, DecisionContext
from linucb_features import DishFeatures
from linucb_cold_start import LinUCBRecommendationService
from linucb_service import LinUCBRanker
from linucb_learning import (RewardPolicy, LearningError, LearningDisabled, InvalidFeedback,
    LearningStorageError, log_decisions, bind_feedback, run_learning_cycle, load_published,
    export_generation, serving_from_bundle)
from linucb_learning_store import metadata, config, generations, decisions, bindings
from migrate_linucb_learning import migrate
from rating_feedback import feedback_metadata, record_verified_rating
from purchases import record_completed_order_purchase
from rating_fixtures import source_metadata, reviews, PersistedReviewAdapter
from test_development import request


class PolicyTests(unittest.TestCase):
    def test_conservative_versioned_policy(self):
        policy = RewardPolicy()
        self.assertEqual(policy.view, 0)
        self.assertLess(policy.add_to_cart, policy.purchase)
        self.assertEqual(policy.rating_rewards, (-.5,-.25,0,.5,1))
        self.assertEqual(policy.payload()['version'], 'conservative-v1')

    def test_policy_rejects_nonfinite_unbounded_and_invalid_versions(self):
        for kwargs in ({'view':.5}, {'purchase':float('nan')}, {'add_to_cart':float('inf')},
                       {'view':True}, {'rating_rewards':(1,2,3,4,5)}, {'version':''},
                       {'purchase_window':0}, {'rating_rewards':(1,0,0,0,0)}):
            with self.subTest(kwargs=kwargs), self.assertRaises((LearningError,LinUCBError)):
                RewardPolicy(**kwargs)

    def test_purpose_separates_learning_from_serving(self):
        ranker=LinUCBRanker()
        context=ranker.encoder.encode(DishFeatures('a',1,50000,500,0,False,True))
        with self.assertRaises(LinUCBError): ranker.model.update(context,.15)
        learner=SharedLinUCB(28,ranker.schema.fingerprint,purpose='learner')
        learner.update(context,.15)
        np.testing.assert_allclose(learner.a,np.eye(28)+np.outer(context.values,context.values))
        np.testing.assert_allclose(learner.b,.15*np.array(context.values))

    def test_mariadb_schema_has_transactional_tables_json_and_unique_sources(self):
        sql='\n'.join(str(CreateTable(t).compile(dialect=MariaDBDialect())) for t in metadata.sorted_tables)
        self.assertIn('ENGINE=InnoDB',sql)
        self.assertIn('JSON',sql)
        self.assertIn('PRIMARY KEY (source_key)',sql)
        self.assertIn('FOREIGN KEY(decision_id)',sql)
        self.assertNotIn('DROP',sql)
        self.assertNotIn('AUTO_INCREMENT',sql)


class LearningPipeline(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='foodorder-us95-')
        self.engine=create_async_engine(f'sqlite+aiosqlite:///{Path(self.temp.name)/"test.db"}',connect_args={'timeout':5})
        async with self.engine.begin() as connection:
            await connection.run_sync(models.Base.metadata.create_all)
            await migrate(connection)
            await connection.run_sync(feedback_metadata.create_all)
            await connection.run_sync(source_metadata.create_all)
        self.sessions=async_sessionmaker(self.engine,expire_on_commit=False,autoflush=False)
        self.user,self.other=uuid4(),uuid4();self.dish=UUID(int=1);self.second=UUID(int=2)
        async with self.sessions.begin() as db:
            db.add_all([models.User(id=id_,full_name='Fixture',email=f'{i}@learning.test',password_hash='unused',
                role=models.UserRole.CUSTOMER,status=models.UserStatus.ACTIVE) for i,id_ in enumerate([self.user,self.other])])
            category=models.Category(id=1,name='Fixture')
            for id_ in [self.dish,self.second]:db.add(models.Dish(id=id_,category=category,name='Fixture',description='Test',
                base_price=50000,calories=500,spiciness_level=0,is_vegetarian=False,is_available=True))
        self.ranker=LinUCBRanker()
        self.features=DishFeatures(str(self.dish),1,50000,500,0,False,True)
        self.batch=LinUCBRecommendationService(self.ranker).recommend([self.features],history=[])
        self.context=self.batch.recommendations[0].context
        self.decision=(await log_decisions(self.sessions,self.user,self.batch,self.ranker.model,{str(self.dish)},enabled=True))[str(self.dish)]
        self.adapter=PersistedReviewAdapter()

    async def asyncTearDown(self):
        main.app.dependency_overrides.clear()
        await self.engine.dispose();self.temp.cleanup()

    async def event(self, kind='add_to_cart', user=None, dish=None, when=None):
        id_=uuid4()
        async with self.sessions.begin() as db:db.add(models.UserInteraction(event_id=id_,user_id=user or self.user,
            dish_id=dish or self.dish,event_type=kind,created_at=when or datetime.now(timezone.utc)))
        return id_

    async def bind(self,event,decision=None,**kwargs):
        return await bind_feedback(self.sessions,self.user,decision or self.decision,str(event),enabled=True,**kwargs)

    async def cycle(self,**kwargs):
        return await run_learning_cycle(self.sessions,enabled=True,**kwargs)

    async def current(self): return (await load_published(self.sessions)).model

    async def purchase(self,paid=True,completed=True):
        order,item=uuid4(),uuid4()
        async with self.sessions.begin() as db:
            db.add(models.Order(id=order,order_code=f'FIX-{order}',customer_id=self.user,delivery_address='Fixture',
                total_amount=50000,shipping_fee=0,discount_amount=0,final_amount=50000,
                order_status=models.OrderStatus.COMPLETED if completed else models.OrderStatus.PENDING,
                payment_status=models.PaymentStatus.PAID if paid else models.PaymentStatus.UNPAID,
                payment_method=models.PaymentMethod.COD))
            await db.flush()
            db.add(models.OrderItem(id=item,order_id=order,dish_id=self.dish,quantity=1,unit_price=50000,subtotal=50000,options_selected={}))
            await db.flush()
            result=await record_completed_order_purchase(db,order)
        return order,item,result

    async def review(self,item,rating=5,revision=1,status='published'):
        async with self.sessions.begin() as db:
            values=dict(user_id=self.user,dish_id=self.dish,order_item_id=item,rating=rating,revision=revision,
                        updated_at=datetime.now(timezone.utc),status=status)
            if revision==1:await db.execute(insert(reviews).values(source_id='review',**values))
            else:await db.execute(update(reviews).where(reviews.c.source_id=='review').values(**values))
            actor=await db.get(models.User,self.user)
            await record_verified_rating(db,'review',actor,source=self.adapter)

    async def bind_rating(self):
        return await bind_feedback(self.sessions,self.user,self.decision,'review',kind='rating',
            namespace=self.adapter.namespace,rating_source=self.adapter,enabled=True)

    async def test_disabled_operations_do_not_read_or_write(self):
        with self.assertRaises(LearningDisabled):await run_learning_cycle(None)
        with self.assertRaises(LearningDisabled):await bind_feedback(None,self.user,self.decision,'x')
        with self.assertRaises(LearningDisabled):await log_decisions(None,self.user,self.batch,self.ranker.model,set())

    async def test_decision_snapshot_exact_no_impression_or_learning(self):
        async with self.sessions() as db:
            row=(await db.execute(select(decisions))).mappings().one()
            self.assertEqual(row['context'],list(self.context.values))
            self.assertEqual(row['schema_id'],self.ranker.schema.fingerprint)
            self.assertEqual(row['model_revision'],0)
            self.assertEqual((await db.execute(select(func.count()).select_from(models.UserInteraction))).scalar_one(),0)
        self.assertEqual((await self.current()).revision,0)

    async def test_cart_updates_formula_and_changes_score(self):
        event=await self.event();await self.bind(event)
        before=(await self.current()).score(self.context).score
        self.assertEqual(await self.cycle(),1)
        model=await self.current();x=np.array(self.context.values)
        np.testing.assert_allclose(model.a,np.eye(28)+np.outer(x,x))
        np.testing.assert_allclose(model.b,.15*x)
        self.assertEqual(model.revision,1)
        self.assertNotEqual(model.score(self.context).score,before)

    async def test_old_snapshot_not_recomputed_after_price_and_history_change(self):
        event=await self.event();await self.bind(event)
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).where(models.Dish.id==self.dish).values(base_price=190000))
        await self.event(kind='view',dish=self.second)
        await self.cycle()
        np.testing.assert_allclose((await self.current()).b,.15*np.array(self.context.values))

    async def test_view_only_zero_observations_and_replay_noop(self):
        await self.bind(await self.event(kind='view'))
        first=await self.cycle(); model=await self.current()
        self.assertEqual(model.revision,0);np.testing.assert_array_equal(model.a,np.eye(28))
        self.assertEqual(await self.cycle(),first)

    async def test_source_and_consumer_retries_do_not_double_learn(self):
        event=await self.event();self.assertTrue(await self.bind(event));self.assertFalse(await self.bind(event))
        generation=await self.cycle();state=(await self.current()).to_state()
        for _ in range(3):self.assertEqual(await self.cycle(),generation)
        self.assertEqual((await self.current()).to_state(),state)
        async with self.sessions() as db:
            self.assertEqual((await db.execute(select(func.count()).select_from(bindings))).scalar_one(),1)

    async def test_same_event_cannot_be_attributed_to_two_decisions(self):
        second=(await log_decisions(self.sessions,self.user,self.batch,self.ranker.model,{str(self.dish)},enabled=True))[str(self.dish)]
        event=await self.event();await self.bind(event)
        with self.assertRaises(InvalidFeedback):await self.bind(event,decision=second)

    async def test_wrong_user_dish_missing_and_predecision_event_rejected(self):
        for event in [uuid4(),await self.event(user=self.other),await self.event(dish=self.second),
                      await self.event(when=datetime.now(timezone.utc)-timedelta(days=1))]:
            with self.assertRaises(InvalidFeedback):await self.bind(event)
        with self.assertRaises(InvalidFeedback):
            await bind_feedback(self.sessions,self.other,self.decision,str(await self.event()),enabled=True)
        self.assertEqual(await self.cycle(),0)

    async def test_expired_attribution_rejected(self):
        async with self.sessions.begin() as db:
            await db.execute(update(decisions).where(decisions.c.id==self.decision).values(created_at=datetime.now(timezone.utc)-timedelta(days=2)))
        with self.assertRaises(InvalidFeedback):await self.bind(await self.event())

    async def test_view_cart_purchase_are_one_observation_with_replacement(self):
        await self.bind(await self.event(kind='view'));await self.cycle()
        await self.bind(await self.event());await self.cycle()
        _,_,purchase=await self.purchase()
        with self.assertRaises(InvalidFeedback):await self.bind(purchase.event_ids[0])
        await self.bind(purchase.event_ids[0],allow_purchase=True);await self.cycle()
        model=await self.current();x=np.array(self.context.values)
        self.assertEqual(model.revision,1)
        np.testing.assert_allclose(model.a,np.eye(28)+np.outer(x,x))
        np.testing.assert_allclose(model.b,.6*x)

    async def test_unpaid_or_uncompleted_never_get_purchase_reward(self):
        for paid,completed in [(False,True),(True,False)]:
            order,item,result=await self.purchase(paid=paid,completed=completed)
            self.assertFalse(result.eligible)
            # Corrupt event fixture must still fail business verification.
            event=uuid4()
            async with self.sessions.begin() as db:db.add(models.UserInteraction(event_id=event,user_id=self.user,
                dish_id=self.dish,event_type='purchase',order_id=order,order_item_id=item,quantity=1))
            with self.assertRaises(InvalidFeedback):await self.bind(event,allow_purchase=True)
        self.assertEqual(await self.cycle(),0)

    async def test_purchase_becomes_invalid_rebuild_removes_old_contribution(self):
        order,_,result=await self.purchase();await self.bind(result.event_ids[0],allow_purchase=True);await self.cycle()
        async with self.sessions.begin() as db:
            await db.execute(update(models.Order).where(models.Order.id==order).values(payment_status=models.PaymentStatus.UNPAID))
        await self.cycle();self.assertEqual((await self.current()).revision,0)

    async def test_verified_rating_edit_replaces_contribution_and_checkpoint(self):
        _,item,result=await self.purchase();await self.bind(result.event_ids[0],allow_purchase=True)
        await self.review(item);await self.bind_rating();await self.cycle(rating_source=self.adapter)
        first=await self.current();np.testing.assert_allclose(first.b,np.array(self.context.values))
        await self.review(item,rating=1,revision=2);await self.cycle(rating_source=self.adapter)
        model=await self.current();self.assertEqual(model.revision,1)
        np.testing.assert_allclose(model.a,first.a)
        np.testing.assert_allclose(model.b,-.5*np.array(self.context.values))
        self.assertNotEqual(model.score(self.context).score,first.score(self.context).score)

    async def test_rating_missing_adapter_or_unverified_source_is_not_learning(self):
        with self.assertRaises(InvalidFeedback):
            await bind_feedback(self.sessions,self.user,self.decision,'fake',kind='rating',enabled=True)
        with self.assertRaises(InvalidFeedback):await self.bind_rating()
        self.assertEqual(await self.cycle(),0)

    async def test_rating_source_missing_during_replay_aborts_not_empty_success(self):
        _,item,_=await self.purchase();await self.review(item);await self.bind_rating()
        await self.cycle(rating_source=self.adapter);before=(await self.current()).to_state()
        with self.assertRaises(LearningError):await self.cycle()
        self.assertEqual((await self.current()).to_state(),before)

    async def test_unpublished_rating_reconciles_instead_of_accumulating(self):
        _,item,_=await self.purchase();await self.review(item);await self.bind_rating();await self.cycle(rating_source=self.adapter)
        async with self.sessions.begin() as db:
            await db.execute(update(reviews).where(reviews.c.source_id=='review').values(status='hidden'))
        await self.cycle(rating_source=self.adapter);self.assertEqual((await self.current()).revision,0)

    async def test_failure_between_generation_insert_and_publish_rolls_back(self):
        await self.bind(await self.event())
        async def fail(_):raise RuntimeError('injected crash')
        with self.assertRaises(RuntimeError):await self.cycle(before_publish=fail)
        self.assertEqual((await self.current()).revision,0)
        async with self.sessions() as db:
            self.assertEqual((await db.execute(select(func.count()).select_from(generations))).scalar_one(),1)
        await self.cycle();self.assertEqual((await self.current()).revision,1)

    async def test_two_workers_use_database_lock_not_process_lock(self):
        await self.bind(await self.event())
        # Independently constructed engine/session pool, as in separate workers.
        other_engine=create_async_engine(self.engine.url,connect_args={'timeout':5})
        try:
            other_sessions=async_sessionmaker(other_engine,expire_on_commit=False,autoflush=False)
            results=await asyncio.gather(self.cycle(),run_learning_cycle(other_sessions,enabled=True))
            self.assertEqual(results,[1,1])
            self.assertEqual((await self.current()).revision,1)
        finally:await other_engine.dispose()

    async def test_export_retry_and_new_worker_resume_no_pii_no_overwrite(self):
        await self.bind(await self.event());await self.cycle()
        directory=Path(self.temp.name)
        path=await export_generation(self.sessions,directory);original=path.read_bytes()
        with self.assertRaises(OSError):await export_generation(self.sessions,directory/'absent')
        self.assertEqual(await self.cycle(),1)
        self.assertEqual(await export_generation(self.sessions,directory),path)
        self.assertEqual(path.read_bytes(),original)
        self.assertNotIn(str(self.user).encode(),original);self.assertNotIn(str(self.decision).encode(),original)
        loaded=LinUCBRanker.load(path,expected_schema=self.ranker.schema,expected_purpose='serving')
        self.assertEqual(loaded.model.to_state(),(await self.current()).to_state())
        await self.bind(await self.event(kind='view'));await self.cycle()
        next_path=await export_generation(self.sessions,directory)
        self.assertNotEqual(next_path,path);self.assertEqual(path.read_bytes(),original)

    async def test_context_nan_dimension_schema_fail_closed(self):
        event=await self.event();await self.bind(event)
        for context,schema in [([0]*27,self.context.schema_id),([float('nan')]*28,self.context.schema_id),
                               (list(self.context.values),'wrong-schema')]:
            async with self.sessions.begin() as db:
                await db.execute(update(decisions).where(decisions.c.id==self.decision).values(context=context,schema_id=schema))
            with self.assertRaises(LinUCBError):await self.cycle()
            self.assertEqual((await self.current()).revision,0)

    async def test_policy_change_requires_explicit_lineage_migration(self):
        with self.assertRaises(LearningError):await self.cycle(policy=RewardPolicy(version='v2'))

    async def test_migration_repeat_is_nondestructive(self):
        async with self.engine.begin() as connection:await migrate(connection)
        async with self.sessions() as db:
            self.assertEqual((await db.execute(select(func.count()).select_from(decisions))).scalar_one(),1)


    async def test_two_os_processes_serialize_and_replay_one_generation(self):
        await self.bind(await self.event())
        script = """
import asyncio,os,sys
os.environ['DATABASE_URL']='sqlite+aiosqlite:///:memory:'
import dotenv
dotenv.load_dotenv=lambda *a,**k:False
def guard(event,args):
    if event=='socket.connect':raise RuntimeError('Network disabled in worker test')
sys.addaudithook(guard)
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from linucb_learning import run_learning_cycle
async def run():
    engine=create_async_engine('sqlite+aiosqlite:///'+sys.argv[1],connect_args={'timeout':10})
    try:
        print(await run_learning_cycle(async_sessionmaker(engine,expire_on_commit=False),enabled=True))
    finally:await engine.dispose()
asyncio.run(run())
"""
        processes = [await asyncio.create_subprocess_exec(sys.executable,'-B','-c',script,
            str(Path(self.temp.name)/'test.db'),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE) for _ in range(2)]
        for process in processes:
            stdout,stderr=await asyncio.wait_for(process.communicate(),timeout=20)
            self.assertEqual(process.returncode,0,stderr.decode())
            self.assertEqual(stdout.strip(),b'1')
        self.assertEqual((await self.current()).revision,1)

    async def test_database_source_error_aborts_instead_of_empty_replay(self):
        await self.bind(await self.event());await self.cycle()
        before=(await self.current()).to_state()
        with patch('linucb_learning._event',new=AsyncMock(side_effect=SQLAlchemyError('private source error'))):
            with self.assertRaises(LearningStorageError) as error:await self.cycle()
        self.assertNotIn('private',str(error.exception))
        self.assertEqual((await self.current()).to_state(),before)

    async def test_neutral_rating_is_an_observation_not_an_ignored_view(self):
        _,item,_=await self.purchase();await self.review(item,rating=3);await self.bind_rating()
        await self.cycle(rating_source=self.adapter)
        model=await self.current();self.assertEqual(model.revision,1)
        np.testing.assert_allclose(model.b,np.zeros(28))
        np.testing.assert_allclose(model.a,np.eye(28)+np.outer(self.context.values,self.context.values))

    async def test_migration_rejects_dev_target_before_any_sql(self):
        from types import SimpleNamespace
        from sqlalchemy.engine import URL
        connection=SimpleNamespace(engine=SimpleNamespace(url=URL.create('mysql+asyncmy',database='foodorder_dev')),
                                   run_sync=AsyncMock())
        with self.assertRaises(RuntimeError):await migrate(connection)
        connection.run_sync.assert_not_awaited()

    async def setup_api(self):
        async def get_db():
            async with self.sessions() as db:yield db
        main.app.dependency_overrides[main.get_db]=get_db
        main.app.dependency_overrides[main.recommendation_sessions]=lambda:self.sessions
        self.headers=[(b'authorization',('Bearer '+main.create_access_token(str(self.user))).encode())]

    async def api(self,method,path,payload=None,headers=None):
        status,_,body=await request(method,path,self.headers if headers is None else headers,payload)
        return status,json.loads(body)

    async def test_api_logs_original_decisions_but_never_learns_on_get(self):
        await self.setup_api()
        with patch.dict('os.environ',{'FOODORDER_ONLINE_LEARNING':'1'}):
            status,data=await self.api('GET','/api/recommendations')
            self.assertEqual(status,200);self.assertTrue(all(d['decision_id'] for d in data['items']))
            decision=data['items'][0]['decision_id'];dish=data['items'][0]['id']
            event=uuid4()
            status,_=await self.api('POST','/api/interactions/add-to-cart',{'event_id':str(event),'dish_id':dish})
            self.assertEqual(status,201)
            status,_=await self.api('POST','/api/recommendations/attributions',{'decision_id':decision,'event_id':str(event)})
            self.assertEqual(status,200)
            self.assertEqual((await self.current()).revision,0)
            await self.cycle()
            status,data=await self.api('GET','/api/recommendations')
            self.assertEqual(status,200);self.assertEqual(data['model_revision'],1)
            self.assertEqual(data['model_state'],'checkpoint');self.assertEqual((await self.current()).revision,1)
            async with self.sessions.begin() as db:
                await db.execute(update(models.Dish).where(models.Dish.id==UUID(dish)).values(is_available=False))
            _,filtered=await self.api('GET','/api/recommendations')
            self.assertNotIn(dish,[d['id'] for d in filtered['items']])

    async def test_feedback_http_jwt_extra_reward_context_and_foreign_source_rejected(self):
        await self.setup_api();event=await self.event()
        payload={'decision_id':str(self.decision),'event_id':str(event)}
        with patch.dict('os.environ',{'FOODORDER_ONLINE_LEARNING':'1'}):
            self.assertEqual((await self.api('POST','/api/recommendations/attributions',payload,headers=[]))[0],401)
            self.assertEqual((await self.api('POST','/api/recommendations/attributions',payload,headers=[(b'authorization',b'Bearer bad')]))[0],401)
            for extra in ({'reward':1},{'context':[0]*28},{'user_id':str(self.other)}):
                self.assertEqual((await self.api('POST','/api/recommendations/attributions',payload|extra))[0],422)
            foreign=[(b'authorization',('Bearer '+main.create_access_token(str(self.other))).encode())]
            self.assertEqual((await self.api('POST','/api/recommendations/attributions',payload,headers=foreign))[0],409)
        with patch.dict('os.environ',{'FOODORDER_ONLINE_LEARNING':'0'}):
            self.assertEqual((await self.api('POST','/api/recommendations/attributions',payload))[0],503)
