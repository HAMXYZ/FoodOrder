"""V2 numerical references, adaptation and local migration safety."""
import asyncio
import json
from pathlib import Path
import sqlite3
import uuid

import numpy as np
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from foodorder.core.database import Base
from foodorder.utils.time import utcnow
from foodorder.models.entities import (
    Category, Dish, User, UserRole, UserStatus,
    Order, OrderItem, OrderStatus, PaymentMethod, PaymentStatus,
)
from foodorder.models.extended import Interaction
from foodorder.models.linucb_learning_store import metadata, config, decisions, generations, bindings
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB, LinUCBError
from foodorder.services.linucb_personalization import (
    ONLINE_SCHEMA_ID, ONLINE_FEATURE_SIZE, FORGETTING_FACTOR, MAX_OBSERVATIONS,
    PreferenceProfile, online_vector, online_context, fit_personalized,
)
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, history_profile,
)
from foodorder.services.linucb_learning import (
    provision_state, log_decisions, bind_interaction, load_published,
    run_learning_cycle, restore_generation,
)
from foodorder.services.linucb_migration import migrate_local


def dish(category):
    return dict(base_price=50000, calories=None, spiciness_level=None,
                is_vegetarian=None, categories=[category], main_ingredient=None)


def observation(user, index, category, reward):
    x = tuple(online_vector(dish(category), history_profile([])))
    return dict(user_id=user, decision_id=str(index), decision_at=f'{index:06}',
                feedback_at=f'{index:06}', reward=reward,
                context=DecisionContext(category, ONLINE_SCHEMA_ID, x))


def test_weighted_linucb_matches_independent_normal_equations():
    model = SharedLinUCB(3, 'weighted-test', purpose='learner', alpha=.25)
    a, b = np.eye(3), np.zeros(3)
    rng = np.random.default_rng(17)
    for index in range(12):
        x = rng.uniform(-1, 1, 3)
        reward, weight = float(rng.uniform(-1, 1)), FORGETTING_FACTOR ** (11-index)
        model.update(DecisionContext('food', 'weighted-test', tuple(x)), reward, weight=weight)
        a += weight * np.outer(x, x)
        b += weight * reward * x
    x = np.array([1., .2, -.3])
    result = model.score(DecisionContext('food', 'weighted-test', tuple(x)))
    assert model.a == pytest.approx(a)
    assert model.b == pytest.approx(b)
    assert result.exploitation == pytest.approx(x @ np.linalg.solve(a, b))
    assert result.score == pytest.approx(x @ np.linalg.solve(a, b) + .25*np.sqrt(x @ np.linalg.solve(a, x)))
    for weight in [0, -1, True, float('inf'), float('nan')]:
        with pytest.raises(LinUCBError):
            model.update(DecisionContext('food', 'weighted-test', tuple(x)), 1., weight=weight)
    assert model.revision == 12


def test_legacy_prefix_preserved_and_v2_preferences_are_bounded():
    old = DecisionContext('food', CONTEXT_SCHEMA_ID, (.1,) * CONTEXT_FEATURE_SIZE)
    new = online_context(old)
    assert new.values[:CONTEXT_FEATURE_SIZE] == old.values
    assert new.values[CONTEXT_FEATURE_SIZE:] == (0.,) * (ONLINE_FEATURE_SIZE-CONTEXT_FEATURE_SIZE)
    profile = PreferenceProfile(positive=(1.,)+(0.,)*16, negative=(.5,)+(0.,)*16)
    x = online_vector(dish('com'), history_profile([]), profile)
    assert len(x) == ONLINE_FEATURE_SIZE and np.isfinite(x).all()
    assert ((x >= 0) & (x <= 1)).all()
    assert not np.array_equal(x, online_vector(dish('com'), history_profile([])))
    with pytest.raises(LinUCBError):
        PreferenceProfile(positive=(float('nan'),)*17)


def test_user_isolation_recency_and_window_without_wall_clock_drift():
    user, other = str(uuid.uuid4()), str(uuid.uuid4())
    records = [observation(user, index, 'com', 1.) for index in range(12)]
    records += [observation(user, index+12, 'do-uong', -.5) for index in range(12)]
    first, _ = fit_personalized(records)
    # New evidence reverses preference without editing/deleting old feedback.
    records += [observation(user, index+24, 'com', -.5) for index in range(16)]
    records += [observation(user, index+40, 'do-uong', 1.) for index in range(16)]
    second, weights = fit_personalized(records)
    assert first['users'][user]['preferences']['positive'][0] > second['users'][user]['preferences']['positive'][0]
    assert second['users'][user]['preferences']['negative'][0] > 0
    from foodorder.services.linucb_learning import model_from_bundle
    for bundle, preferred, rejected in [(first, 'com', 'do-uong'), (second, 'do-uong', 'com')]:
        model = model_from_bundle(bundle, user)
        prefs = PreferenceProfile.restore(bundle['users'][user]['preferences'])
        score = lambda category: model.score(DecisionContext(category, ONLINE_SCHEMA_ID,
            tuple(online_vector(dish(category), history_profile([]), prefs)))).score
        assert score(preferred) > score(rejected)
    before = second['users'][user]
    records += [observation(other, 200+index, 'com', -.5) for index in range(5)]
    third, _ = fit_personalized(records)
    assert third['users'][user] == before
    assert fit_personalized(records)[0] == third
    records += [observation(user, index+300, 'do-uong', 1.) for index in range(70)]
    capped, weights = fit_personalized(records)
    assert capped['users'][user]['observations'] == MAX_OBSERVATIONS
    assert sum(key in weights for key in [str(index) for index in range(56)]) == 0
    assert all(0 < value <= 1 for value in weights.values())


async def legacy_database(path):
    engine = create_async_engine('sqlite+aiosqlite:///' + str(path))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(metadata.create_all)
    user_id, dish_id = uuid.uuid4(), uuid.uuid4()
    async with sessions.begin() as db:
        category = Category(name='Migration rice')
        db.add(category)
        await db.flush()
        db.add(User(id=user_id, full_name='Migration account', email=f'{user_id}@example.com',
                    password_hash='not-used', role=UserRole.CUSTOMER, status=UserStatus.ACTIVE))
        db.add(Dish(id=dish_id, category_id=category.id, name='Existing dish', description='unchanged',
                    base_price=50000, calories=0, spiciness_level=0, is_vegetarian=False))
        await db.flush()
        order = Order(order_code='legacy-order', customer_id=user_id,
                      delivery_address='QA local address', total_amount=50000,
                      final_amount=50000, shipping_fee=0, discount_amount=0,
                      order_status=OrderStatus.PENDING, payment_method=PaymentMethod.COD,
                      payment_status=PaymentStatus.UNPAID)
        db.add(order)
        await db.flush()
        db.add(OrderItem(order_id=order.id, dish_id=dish_id, quantity=1,
                         unit_price=50000, subtotal=50000, options_selected={}))
        await provision_state(db, version=1)
    model = SharedLinUCB(CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID)
    x = (.1,) * CONTEXT_FEATURE_SIZE
    async with sessions.begin() as db:
        ids = await log_decisions(db, user_id, model, [model.score(
            DecisionContext(str(dish_id), CONTEXT_SCHEMA_ID, x))], enabled=True)
        event = Interaction(id=uuid.uuid4(), user_id=user_id, dish_id=dish_id, kind='cart',
                            source_key='cart:migration-example', reward=.4, quantity=1,
                            created_at=utcnow())
        db.add(event)
        await db.flush()
        await bind_interaction(db, user_id, uuid.UUID(ids[str(dish_id)]), event, enabled=True)
    await run_learning_cycle(sessions, enabled=True)
    await engine.dispose()
    return user_id, dish_id


def test_migration_backup_rollback_and_mixed_schema_preserve_data(tmp_path):
    async def scenario():
        path = (tmp_path/'legacy.db').resolve()
        user, dish_id = await legacy_database(path)
        with sqlite3.connect(path) as db:
            old = db.execute('SELECT bundle, ledger, digest FROM linucb_learning_generations WHERE generation=1').fetchone()
            count = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        with pytest.raises(Exception):
            await migrate_local(path, confirmation='wrong', action='upgrade', backup_directory=tmp_path/'backups')
        upgraded = await migrate_local(path, confirmation=str(path), action='upgrade', backup_directory=tmp_path/'backups')
        assert upgraded['from_version'] == 1 and upgraded['to_version'] == 2
        backup = Path(upgraded['backup'])
        assert backup.exists() and backup.stat().st_mode & 0o777 == 0o600
        with sqlite3.connect(backup) as db:
            assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
            assert db.execute('SELECT generation FROM linucb_learning_config').fetchone()[0] == 1
        assert json.loads(backup.with_suffix('.json').read_text())['to_version'] == 2
        engine = create_async_engine('sqlite+aiosqlite:///' + str(path))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        async with sessions() as db:
            model, generation = await load_published(db, user)
            assert model.to_state()['dimension'] == ONLINE_FEATURE_SIZE and model.revision == 1
            saved = model.to_state()
        assert await run_learning_cycle(sessions, enabled=True) == generation
        await engine.dispose()
        # New process/engine gets exactly the same persisted model.
        engine = create_async_engine('sqlite+aiosqlite:///' + str(path))
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        async with sessions() as db:
            restored, _ = await load_published(db, user)
            assert restored.to_state() == saved
        async with sessions.begin() as db:
            db.add(Order(order_code='post-upgrade-order', customer_id=user,
                         delivery_address='New local address', total_amount=50000,
                         final_amount=50000, shipping_fee=0, discount_amount=0,
                         order_status=OrderStatus.PENDING, payment_method=PaymentMethod.COD,
                         payment_status=PaymentStatus.UNPAID))
            restored, _ = await load_published(db, user)
            context = DecisionContext(str(dish_id), ONLINE_SCHEMA_ID, (.1,)*ONLINE_FEATURE_SIZE)
            ids = await log_decisions(db, user, restored, [restored.score(context)], enabled=True)
            event = Interaction(id=uuid.uuid4(), user_id=user, dish_id=dish_id, kind='cart',
                                source_key='cart:new-v2', reward=.4, quantity=1,
                                created_at=utcnow())
            db.add(event)
            await db.flush()
            await bind_interaction(db, user, uuid.UUID(ids[str(dish_id)]), event, enabled=True)
        later = await run_learning_cycle(sessions, enabled=True)
        await engine.dispose()
        rolled = await migrate_local(path, confirmation=str(path), action='rollback',
            backup_directory=tmp_path/'backups', target_generation=1)
        assert rolled['to_generation'] == 1 and rolled['to_version'] == 1
        with sqlite3.connect(path) as db:
            assert db.execute('SELECT bundle, ledger, digest FROM linucb_learning_generations WHERE generation=1').fetchone() == old
            assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == count
            assert db.execute('SELECT order_code FROM orders ORDER BY order_code').fetchall() == [('legacy-order',), ('post-upgrade-order',)]
            assert db.execute('SELECT COUNT(*) FROM linucb_decisions').fetchone()[0] == 2
            assert db.execute('SELECT MAX(generation) FROM linucb_learning_generations').fetchone()[0] == later
        upgraded_again = await migrate_local(path, confirmation=str(path), action='upgrade', backup_directory=tmp_path/'backups')
        assert upgraded_again['to_generation'] > later
    asyncio.run(scenario())


@pytest.mark.parametrize('failed_step', ['_backup', '_write_manifest'])
def test_backup_failure_cannot_change_active_generation(tmp_path, monkeypatch, failed_step):
    async def scenario():
        path = (tmp_path/'legacy.db').resolve()
        await legacy_database(path)
        from foodorder.services import linucb_migration
        def failure(*_):
            raise OSError('test disk full')
        monkeypatch.setattr(linucb_migration, failed_step, failure)
        with pytest.raises(OSError, match='disk full'):
            await migrate_local(path, confirmation=str(path), action='upgrade', backup_directory=tmp_path/'backups')
        with sqlite3.connect(path) as db:
            assert db.execute('SELECT generation FROM linucb_learning_config').fetchone()[0] == 1
            assert db.execute('SELECT COUNT(*) FROM linucb_learning_generations').fetchone()[0] == 2
    asyncio.run(scenario())


def test_manifest_update_failure_after_commit_reports_actual_database_state(tmp_path, monkeypatch):
    async def scenario():
        path = (tmp_path/'legacy.db').resolve()
        await legacy_database(path)
        from foodorder.services import linucb_migration
        original, calls = linucb_migration._write_manifest, []
        def flaky(file, value):
            calls.append(value)
            if len(calls) == 2:
                raise OSError('test final manifest disk full')
            return original(file, value)
        monkeypatch.setattr(linucb_migration, '_write_manifest', flaky)
        result = await migrate_local(path, confirmation=str(path), action='upgrade', backup_directory=tmp_path/'backups')
        assert result['state'] == 'committed' and result['manifest_warning']
        initial = json.loads(Path(result['backup']).with_suffix('.json').read_text())
        assert initial['state'] == 'backup_verified' and initial['from_generation'] == 1
        status = await migrate_local(path, confirmation=str(path))
        assert status['to_version'] == 2
    asyncio.run(scenario())


def test_local_migration_cli_ignores_inherited_database_url(tmp_path):
    import os
    import subprocess
    import sys
    path = (tmp_path/'legacy.db').resolve()
    asyncio.run(legacy_database(path))
    root = Path(__file__).resolve().parents[2]
    command = [sys.executable, str(root/'BE/scripts/migrate_linucb_personalization.py'),
               '--database', str(path), '--confirm-database', str(path), '--action', 'status']
    result = subprocess.run(command, capture_output=True, text=True, timeout=30,
        env={**os.environ, 'DATABASE_URL': 'unknown-forbidden-driver://do-not-connect.invalid'})
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['to_version'] == 1
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT generation FROM linucb_learning_config').fetchone()[0] == 1
