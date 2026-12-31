from datetime import datetime, date, timezone
from decimal import Decimal
from io import StringIO

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import MetaData, create_engine, inspect, select

from backend.app.db import Base
from backend.app import models  # noqa: F401


def migration_config(tmp_path, monkeypatch):
    monkeypatch.delenv("NYAYA_DATABASE_URL", raising=False)
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{(tmp_path / 'migration.db').as_posix()}")
    return config


def test_fresh_migration_matches_models_and_roundtrips(tmp_path, monkeypatch):
    config = migration_config(tmp_path, monkeypatch)
    command.upgrade(config, "head")
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    command.upgrade(config, "head")
    engine.dispose()


def test_payment_reversal_migration_preserves_existing_records(tmp_path, monkeypatch):
    config = migration_config(tmp_path, monkeypatch)
    command.upgrade(config, "0001_initial_schema")
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    metadata = MetaData()
    metadata.reflect(engine)
    now = datetime.now(timezone.utc)
    with engine.begin() as connection:
        connection.execute(metadata.tables["organizations"].insert(), dict(id="org", name="Synthetic migration fixture", currency="INR", created_at=now))
        connection.execute(metadata.tables["users"].insert(), dict(id="user", email="synthetic@example.invalid", full_name="Synthetic", password_hash="unused", is_active=True, created_at=now))
        connection.execute(metadata.tables["customers"].insert(), dict(id="customer", organization_id="org", name="Synthetic customer", created_at=now))
        connection.execute(metadata.tables["payments"].insert(), dict(id="payment", organization_id="org", customer_id="customer", received_date=date(2026, 1, 1), amount=Decimal("600.00"), currency="INR", idempotency_key="synthetic-payment", request_hash="a" * 64, created_by="user", created_at=now))
    command.upgrade(config, "head")
    updated = MetaData()
    updated.reflect(engine)
    with engine.connect() as connection:
        payment = connection.execute(select(updated.tables["payments"])).mappings().one()
        assert payment["amount"] == Decimal("600.00")
        assert payment["id"] == "payment"
        assert payment["reversal_key"] is None
        assert payment["reversed_at"] is None
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    engine.dispose()


def test_postgresql_migrations_render_offline(tmp_path, monkeypatch):
    config = migration_config(tmp_path, monkeypatch)
    config.set_main_option("sqlalchemy.url", "postgresql://unused:unused@localhost/unused")
    config.output_buffer = StringIO()
    command.upgrade(config, "head", sql=True)
    sql = config.output_buffer.getvalue()
    assert "CREATE TABLE credit_notes" in sql
    assert "request_hash VARCHAR(64)" in sql
    assert "ADD CONSTRAINT uq_payment_org_reversal_key" in sql
