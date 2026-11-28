import json
from uuid import uuid4
from unittest.mock import AsyncMock, patch
from sqlalchemy.exc import SQLAlchemyError
import unittest
import test_orders
from test_development import request
import models
import admin_availability

class AvailabilityTests(unittest.IsolatedAsyncioTestCase):
    # Reuse isolated database and JWT fixtures without duplicating ownership tests.
    asyncSetUp = test_orders.CustomerOrders.asyncSetUp
    asyncTearDown = test_orders.CustomerOrders.asyncTearDown
    new_order = test_orders.CustomerOrders.new_order
    headers = test_orders.CustomerOrders.headers
    async def update(self, value, user=2, headers=None, identifier=None):
        result = await request('PATCH', f'/api/admin/dishes/{identifier or self.dish}/availability',
            self.headers(user) if headers is None else headers, value)
        return result[0], json.loads(result[2])

    async def test_toggle_persists_and_menu_tracks_state(self):
        for value in [True, False, True]:
            status, data = await self.update({'is_available': value})
            self.assertEqual(status, 200)
            self.assertEqual(data['is_available'], value)
            async with self.sessions() as db:
                self.assertEqual((await db.get(models.Dish, self.dish)).is_available, value)
            menu = await request('GET', '/api/dishes')
            self.assertEqual(str(self.dish) in [d['id'] for d in json.loads(menu[2])], value)
            from linucb_candidates import SQLAlchemyDishSource
            candidates = await SQLAlchemyDishSource(self.sessions).read()
            self.assertEqual(str(self.dish) in [str(d.dish_id) for d in candidates], value)

    async def test_auth_and_input(self):
        self.assertEqual((await self.update({'is_available': True}, user=0))[0], 403)
        self.assertEqual((await self.update({'is_available': True}, headers=[]))[0], 401)
        self.assertEqual((await self.update({'is_available': True}, headers=self.headers(token='invalid')))[0], 401)
        self.assertEqual((await self.update({'is_available': True}, identifier=uuid4()))[0], 404)
        for body in [{'is_available':'false'}, {'is_available':1}, {}, {'is_available':True,'role':'admin'}]:
            self.assertEqual((await self.update(body))[0], 422)

    async def test_database_failure_rolls_back(self):
        db = AsyncMock()
        db.scalar.side_effect = SQLAlchemyError('fixture')
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as error:
            await admin_availability.set_availability(db, self.dish, True)
        self.assertEqual(error.exception.status_code,503)
        db.rollback.assert_awaited_once()
