"""US9.5 additive schema blueprint, intentionally outside Base.metadata/startup."""
from sqlalchemy import (MetaData, Table, Column, Integer, String, JSON, ForeignKey,
                        CheckConstraint, Index)
import models

metadata = MetaData()
options = dict(mysql_engine='InnoDB', mysql_charset='utf8mb4', mysql_collate='utf8mb4_unicode_ci',
               mariadb_engine='InnoDB', mariadb_charset='utf8mb4', mariadb_collate='utf8mb4_unicode_ci')
config = Table('linucb_learning_config', metadata,
    Column('id', Integer, primary_key=True, autoincrement=False), Column('generation', Integer, ForeignKey('linucb_learning_generations.generation', ondelete='RESTRICT'), nullable=False),
    Column('policy', JSON, nullable=False), CheckConstraint('id = 1', name='ck_linucb_single_writer'), **options)
generations = Table('linucb_learning_generations', metadata,
    Column('generation', Integer, primary_key=True, autoincrement=False), Column('bundle', JSON, nullable=False),
    Column('ledger', JSON, nullable=False), Column('digest', String(64), nullable=False),
    Column('created_at', models.UTCDateTime(), nullable=False), **options)
decisions = Table('linucb_decisions', metadata,
    Column('id', models.UUIDChar(), primary_key=True),
    Column('user_id', models.UUIDChar(), ForeignKey(models.User.__table__.c.id, ondelete='RESTRICT'), nullable=False),
    Column('dish_id', models.UUIDChar(), ForeignKey(models.Dish.__table__.c.id, ondelete='RESTRICT'), nullable=False),
    Column('context', JSON, nullable=False), Column('schema_id', String(128), nullable=False),
    Column('model_revision', Integer, nullable=False), Column('model_digest', String(64), nullable=False),
    Column('created_at', models.UTCDateTime(), nullable=False),
    Column('policy_version', String(64), nullable=False),
    Index('ix_linucb_decision_owner_time', 'user_id', 'created_at'), **options)
bindings = Table('linucb_feedback_bindings', metadata,
    Column('source_key', String(64), primary_key=True),
    Column('decision_id', models.UUIDChar(), ForeignKey(decisions.c.id, ondelete='RESTRICT'), nullable=False),
    Column('kind', String(16), nullable=False), Column('namespace', String(32), nullable=False),
    Column('source_id', String(128), nullable=False), Column('bound_at', models.UTCDateTime(), nullable=False),
    CheckConstraint("kind IN ('event', 'rating')", name='ck_linucb_binding_kind'),
    Index('ix_linucb_binding_decision', 'decision_id'), **options)
