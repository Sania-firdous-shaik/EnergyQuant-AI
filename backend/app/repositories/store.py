from datetime import datetime, timezone
import os
from uuid import uuid4

import pandas as pd
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    password: Mapped[str] = mapped_column(String(512))


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(254), index=True)
    source: Mapped[str] = mapped_column(String(100))
    quality: Mapped[dict] = mapped_column(JSON)


class Observation(Base):
    __tablename__ = "observations"
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    field: Mapped[str] = mapped_column(String(30), primary_key=True)
    value: Mapped[float] = mapped_column(Float)


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (Index("ix_runs_owner_kind", "owner", "kind"),
                      Index("ix_runs_state_created", "state", "created_at"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(254))
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    kind: Mapped[str] = mapped_column(String(30))
    state: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    payload: Mapped[dict] = mapped_column(JSON)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    active_key: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)


database_url = os.getenv("DATABASE_URL", "sqlite:///./energyquant.sqlite")
if os.getenv("APP_ENV") == "production":
    database = make_url(database_url)
    if database.get_backend_name() != "postgresql" or database.password in (None, "", "energyquant-local"):
        raise RuntimeError("Production requires PostgreSQL with a configured non-demo database password.")
engine = create_engine(database_url, pool_pre_ping=True)


def store_dataset(session, owner, source, frame, quality, key=None):
    key = key or str(uuid4())
    session.add(Dataset(id=key, owner=owner, source=source, quality=quality))
    session.flush()
    stacked = frame.stack()
    rows = [{"dataset_id": key, "timestamp": stamp.to_pydatetime(), "field": field, "value": float(value)}
            for (stamp, field), value in stacked.items()]
    from sqlalchemy import insert
    for offset in range(0, len(rows), 5000):
        session.execute(insert(Observation), rows[offset:offset+5000])
    session.commit()
    return key


def load_frame(session: Session, dataset: Dataset):
    query = select(Observation.timestamp, Observation.field, Observation.value).where(
        Observation.dataset_id == dataset.id
    )
    rows = pd.DataFrame(session.execute(query).all(), columns=["timestamp", "field", "value"])
    rows["timestamp"] = pd.to_datetime(rows.timestamp, utc=True)
    quality = dataset.quality
    grid = pd.date_range(quality["start"], quality["latest"], freq=f'{quality["cadence_minutes"]}min')
    return rows.pivot(index="timestamp", columns="field", values="value").reindex(
        index=grid, columns=list(quality["missing_percent"])
    )


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(254), index=True)
    title: Mapped[str] = mapped_column(String(180))
    source: Mapped[str] = mapped_column(String(1000))
    body: Mapped[str] = mapped_column(String)


class ConversationTurn(Base):
    __tablename__ = "conversation_turns"
    __table_args__ = (Index("ix_conversation_owner_created", "owner", "created_at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(ForeignKey("users.email", ondelete="CASCADE"))
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    question: Mapped[str] = mapped_column(String(1000))
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
