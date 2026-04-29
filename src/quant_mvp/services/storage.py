from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, DateTime, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from quant_mvp.settings import Settings


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"

    kind: Mapped[str] = mapped_column(String(64), primary_key=True)
    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Storage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        connect_args: dict[str, Any] = {}
        if settings.database_url.startswith("sqlite:///"):
            db_path = Path(settings.database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            connect_args["check_same_thread"] = False
        self.engine = create_engine(settings.database_url, future=True, connect_args=connect_args)
        Base.metadata.create_all(self.engine)

    def save(self, kind: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with Session(self.engine) as session:
            record = session.get(Record, {"kind": kind, "id": record_id})
            if record is None:
                record = Record(
                    kind=kind,
                    id=record_id,
                    payload=payload,
                    created_at=now,
                    updated_at=now,
                )
                session.add(record)
            else:
                record.payload = payload
                record.updated_at = now
            session.commit()
        return payload

    def get(self, kind: str, record_id: str) -> dict[str, Any] | None:
        with Session(self.engine) as session:
            record = session.get(Record, {"kind": kind, "id": record_id})
            return None if record is None else dict(record.payload)

    def list(self, kind: str, limit: int = 100) -> list[dict[str, Any]]:
        stmt = select(Record).where(Record.kind == kind).order_by(Record.updated_at.desc()).limit(limit)
        with Session(self.engine) as session:
            return [dict(record.payload) for record in session.scalars(stmt).all()]

