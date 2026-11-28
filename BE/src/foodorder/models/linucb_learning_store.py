"""Additive online-learning tables, deliberately excluded from Base.metadata."""

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    MetaData,
    String,
    Table,
)

from foodorder.models.entities import UUIDChar, User, Dish


metadata = MetaData()
_engine_options = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
    "mariadb_engine": "InnoDB",
    "mariadb_charset": "utf8mb4",
    "mariadb_collate": "utf8mb4_unicode_ci",
}

generations = Table(
    "linucb_learning_generations",
    metadata,
    Column("generation", Integer, primary_key=True, autoincrement=False),
    Column("bundle", JSON, nullable=False),
    Column("ledger", JSON, nullable=False),
    Column("digest", String(64), nullable=False),
    Column("created_at", DateTime, nullable=False),
    **_engine_options,
)

config = Table(
    "linucb_learning_config",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column(
        "generation",
        Integer,
        ForeignKey("linucb_learning_generations.generation", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("policy", JSON, nullable=False),
    Column("lock_version", Integer, nullable=False, default=0),
    CheckConstraint("id = 1", name="ck_linucb_learning_singleton"),
    **_engine_options,
)

decisions = Table(
    "linucb_decisions",
    metadata,
    Column("id", UUIDChar(), primary_key=True),
    Column(
        "user_id",
        UUIDChar(),
        ForeignKey(User.__table__.c.id, ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "dish_id",
        UUIDChar(),
        ForeignKey(Dish.__table__.c.id, ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("context", JSON, nullable=False),
    Column("schema_id", String(128), nullable=False),
    Column("model_revision", Integer, nullable=False),
    Column("model_digest", String(64), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("policy_version", String(64), nullable=False),
    Index("ix_linucb_decision_owner_time", "user_id", "created_at"),
    **_engine_options,
)

bindings = Table(
    "linucb_feedback_bindings",
    metadata,
    Column("source_key", String(64), primary_key=True),
    Column(
        "decision_id",
        UUIDChar(),
        ForeignKey(decisions.c.id, ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("kind", String(16), nullable=False),
    Column("source_id", String(128), nullable=False),
    Column("bound_at", DateTime, nullable=False),
    CheckConstraint(
        "kind IN ('view', 'cart', 'purchase', 'rating')",
        name="ck_linucb_feedback_kind",
    ),
    Index("ix_linucb_binding_decision", "decision_id"),
    **_engine_options,
)
