"""Real ASGI + SQLite checkout transactions; no development database."""
import asyncio
import json
import unittest
from datetime import datetime, timedelta, timezone
from jose import jwt
import main
from uuid import uuid4
from unittest.mock import patch
from sqlalchemy import select, func, update
from sqlalchemy.exc import OperationalError
import models
from checkout import metadata, checkout_records
import test_orders
from test_development import request

class Checkout(unittest.IsolatedAsyncioTestCase):
    # Reuse the isolated fixture without rediscovering inherited US4.1 tests.
    new_order = test_orders.CustomerOrders.new_order
    headers = test_orders.CustomerOrders.headers
    asyncTearDown = test_orders.CustomerOrders.asyncTearDown
    async def asyncSetUp(self):
        await test_orders.CustomerOrders.asyncSetUp(self)
        async with self.engine.begin() as c:
            await c.run_sync(metadata.create_all)
            await c.execute(update(models.Dish).values(is_available=True))
        self.body = {'request_key':str(uuid4()),'recipient':{'recipient_name':'Khách thử', 'recipient_phone':'0901234567','delivery_address':'12 đường kiểm thử'},
                     'items':[{'dish_id':str(self.dish), 'quantity':2}]}

    async def post(self, body=None, headers=None):
        return await request('POST','/api/orders',self.headers() if headers is None else headers,self.body if body is None else body)

    async def test_checkout_persists_and_replays(self):
        status, _, body = await self.post()
        self.assertEqual(status,201,body)
        order=json.loads(body)
        self.assertEqual(order['order_status'],'pending')
        self.assertEqual(order['payment_status'],'unpaid')
        self.assertEqual(order['total_amount'],'198000.00')
        again=await self.post()
        self.assertEqual(json.loads(again[2])['id'],order['id'])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(checkout_records)),1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.UserInteraction)),0)
            await db.execute(update(models.Dish).values(name='Changed',base_price=1))
            await db.commit()
        read=await request('GET','/api/orders/'+order['id'],self.headers())
        self.assertEqual(json.loads(read[2])['items'][0]['dish_name'],order['items'][0]['dish_name'])
        other=await request('GET','/api/orders/'+order['id'],self.headers(1))
        self.assertEqual(other[0],404)

    async def test_conflicting_replay(self):
        self.assertEqual((await self.post())[0],201)
        changed={**self.body,'items':[{'dish_id':str(self.dish),'quantity':3}]}
        self.assertEqual((await self.post(changed))[0],409)

    async def test_validation_and_identity(self):
        for extra in ({'customer_id':str(self.users[1])},{'total_amount':1},{'payment_status':'paid'},{'order_status':'completed'},{'items':[]},{'recipient':{}},{'payment_method':'MOMO'}):
            self.assertEqual((await self.post(self.body|extra))[0],422)
        for line in ({'quantity':0},{'quantity':100},{'quantity':1.5},{'quantity':True},{'size':'L'},{'topping_ids':['egg']},{'unit_price':1}):
            self.assertEqual((await self.post(self.body|{'items':[self.body['items'][0]|line]}))[0],422)
        self.assertEqual((await self.post(headers=[]))[0],401)
        self.assertEqual((await self.post(headers=[(b'authorization',b'Bearer invalid')]))[0],401)

    async def test_unavailable_and_missing_dish(self):
        self.assertEqual((await self.post(self.body|{'items':[{'dish_id':str(uuid4()),'quantity':1}]}))[0],400)
        async with self.sessions.begin() as db: await db.execute(update(models.Dish).values(is_available=False))
        self.assertEqual((await self.post())[0],400)

    async def test_multiple_lines_and_recipient_snapshot(self):
        body=self.body|{'items':[self.body['items'][0],self.body['items'][0]|{'note':'Không hành'}]}
        result=await self.post(body)
        self.assertEqual(result[0],201,result[2])
        self.assertEqual(len(json.loads(result[2])['items']),2)
        async with self.sessions() as db:
            record=(await db.execute(select(checkout_records))).mappings().one()
            self.assertEqual(record['recipient']['recipient_phone'],'0901234567')

    async def test_rollback_on_sidecar_failure(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        original=AsyncSession.execute
        async def fail(session, statement, *args, **kwargs):
            if getattr(statement,'is_insert',False) and statement.table is checkout_records:
                raise OperationalError('fixture',{},Exception('fixture'))
            return await original(session,statement,*args,**kwargs)
        async with self.sessions() as db: before=await db.scalar(select(func.count()).select_from(models.Order))
        with patch.object(AsyncSession,'execute',fail): self.assertEqual((await self.post())[0],503)
        async with self.sessions() as db: self.assertEqual(await db.scalar(select(func.count()).select_from(models.Order)),before)

    async def test_concurrent_same_key(self):
        results=await asyncio.gather(self.post(),self.post())
        self.assertTrue(all(r[0] in (201,503) for r in results),results)
        retry=await self.post()
        self.assertEqual(retry[0],201,retry[2])
        async with self.sessions() as db: self.assertEqual(await db.scalar(select(func.count()).select_from(checkout_records)),1)

    async def test_roles_and_expired_token(self):
        for user in (2, 3, 4):
            self.assertEqual((await self.post(headers=self.headers(user)))[0],403)
        expired = jwt.encode({'sub':str(self.users[0]),'exp':datetime.now(timezone.utc)-timedelta(seconds=1)}, main.SECRET_KEY, algorithm=main.ALGORITHM)
        self.assertEqual((await self.post(headers=self.headers(token=expired)))[0],401)

    async def test_same_key_separate_customers(self):
        first, second = await self.post(), await self.post(headers=self.headers(1))
        self.assertEqual((first[0],second[0]),(201,201))
        self.assertNotEqual(json.loads(first[2])['id'],json.loads(second[2])['id'])
        async with self.sessions() as db:
            owners=(await db.execute(select(checkout_records.c.customer_id))).scalars().all()
            self.assertCountEqual(owners,self.users[:2])

    async def test_shipping_and_database_price(self):
        result=await self.post(self.body|{'items':[self.body['items'][0]|{'quantity':1}]})
        order=json.loads(result[2])
        self.assertEqual(result[0],201,result[2])
        self.assertEqual(order['shipping_fee'],'15000.00')
        self.assertEqual(order['final_amount'],'114000.00')
        self.assertEqual(order['discount_amount'],'0.00')
        self.assertEqual(order['payment_method'],'COD')
        async with self.sessions() as db:
            row=await db.get(models.Order, __import__('uuid').UUID(order['id']))
            self.assertEqual(row.customer_id,self.users[0])
            items=(await db.execute(select(models.OrderItem).where(models.OrderItem.order_id==row.id))).scalars().all()
            self.assertEqual(len(items),1)
            self.assertEqual(items[0].unit_price,99000)

    async def test_duplicates_required_options_and_overflow_fail_without_order(self):
        async with self.sessions() as db:
            before=await db.scalar(select(func.count()).select_from(models.Order))
        self.assertEqual((await self.post(self.body|{'items':self.body['items']*2}))[0],422)
        async with self.sessions.begin() as db:
            db.add(models.DishOption(dish_id=self.dish,title='Required',is_required=True,is_multiple=False))
        self.assertEqual((await self.post())[0],422)
        async with self.sessions.begin() as db:
            await db.execute(update(models.DishOption).values(is_required=False))
            await db.execute(update(models.Dish).values(base_price=99999999))
        self.assertEqual((await self.post())[0],422)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.Order)),before)
            self.assertEqual(await db.scalar(select(func.count()).select_from(checkout_records)),0)

    async def test_invalid_prices_and_quantity_boundary(self):
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).values(base_price=-1))
        self.assertEqual((await self.post())[0],400)
        async with self.sessions.begin() as db:
            await db.execute(update(models.Dish).values(base_price=100))
        result=await self.post(self.body|{'items':[self.body['items'][0]|{'quantity':99}]})
        self.assertEqual(result[0],201,result[2])
        self.assertEqual(json.loads(result[2])['items'][0]['quantity'],99)

    async def test_commit_succeeds_but_response_fails_then_retry(self):
        from fastapi import HTTPException
        with patch('checkout.get_customer_order',side_effect=HTTPException(503,'isolated lost response')):
            self.assertEqual((await self.post())[0],503)
        result=await self.post()
        self.assertEqual(result[0],201,result[2])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(checkout_records)),1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.Order)),3) # 2 fixture orders
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.UserInteraction)),0)

    async def test_concurrent_conflicting_payload_has_one_winner(self):
        other=self.body|{'items':[self.body['items'][0]|{'quantity':3}]}
        results=await asyncio.gather(self.post(),self.post(other))
        self.assertIn(201,[r[0] for r in results])
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(checkout_records)),1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.Order)),3)
        replays=await asyncio.gather(self.post(),self.post(other))
        self.assertCountEqual([r[0] for r in replays],[201,409])

    async def test_missing_checkout_table_does_not_create_order(self):
        async with self.engine.begin() as connection:
            await connection.run_sync(metadata.drop_all) # disposable SQLite fixture only
        result=await self.post()
        self.assertEqual(result[0],503)
        async with self.sessions() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(models.Order)),2)

class CheckoutMigrationGuards(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_target_never_connects_or_runs_ddl(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from sqlalchemy.engine import URL
        from migrate_checkout import migrate
        connection=SimpleNamespace(engine=SimpleNamespace(url=URL.create('mysql+asyncmy',username='foodorder_app',database='not_dev')),
            execute=AsyncMock(),run_sync=AsyncMock())
        with self.assertRaises(RuntimeError): await migrate(connection)
        connection.execute.assert_not_called()
        connection.run_sync.assert_not_called()

    async def test_existing_incompatible_schema_is_not_repaired(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, MagicMock
        from sqlalchemy.engine import URL
        import migrate_checkout
        connection=SimpleNamespace(engine=SimpleNamespace(url=URL.create('mysql+asyncmy',username='foodorder_app',database='foodorder_dev')))
        inspector=MagicMock()
        inspector.has_table.return_value=True
        inspector.get_table_options.return_value={'mysql_engine':'InnoDB'}
        async def run(callback): callback(MagicMock())
        connection.run_sync=run
        with patch.object(migrate_checkout,'verify_connection',AsyncMock()), patch.object(migrate_checkout,'inspect',return_value=inspector), patch.object(migrate_checkout,'inspect_schema',return_value=(set(),['missing unique'])), patch.object(checkout_records,'create') as create:
            with self.assertRaises(RuntimeError): await migrate_checkout.migrate(connection)
            create.assert_not_called()
