from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo
import os

import pandas as pd
import streamlit as st
from sqlalchemy import (
    create_engine, String, DateTime, Text, ForeignKey,
    select, func, or_
)
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session


ROOT = Path(__file__).resolve().parent


class Base(DeclarativeBase):
    pass


class FeedbackDocument(Base):
    __tablename__ = "FeedbackDocument"

    DocumentID: Mapped[str] = mapped_column(String(36), primary_key=True)
    # Original ID is retained for provenance, not an invented guest record.
    OriginalFeedbackID: Mapped[str | None] = mapped_column(
        String(10), unique=True, nullable=True
    )
    QueueVisitID: Mapped[str | None] = mapped_column(
        String(36), nullable=True, index=True
    )
    Body: Mapped[str] = mapped_column(Text)
    Source: Mapped[str] = mapped_column(String(100))
    CreatedAt: Mapped[datetime] = mapped_column(DateTime)
    UpdatedAt: Mapped[datetime] = mapped_column(DateTime)


def local_now():
    return datetime.now(ZoneInfo("America/New_York")).replace(
        tzinfo=None, microsecond=0
    )


def setup():
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        database="orlando_p4",
        query={"charset": "utf8mb4"}
    )
    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)

    corpus = pd.read_csv(
        ROOT / "ml/part3_baseline/data/feedback_corpus.csv",
        keep_default_na=False
    )
    required = {"FeedbackID", "Text", "Source"}
    if not required.issubset(corpus.columns):
        raise ValueError("Missing corpus columns.")
    if corpus["FeedbackID"].duplicated().any():
        raise ValueError("Duplicate source IDs.")

    now = local_now()
    added = 0
    with Session(engine) as session, session.begin():
        for record in corpus.itertuples(index=False):
            body = record.Text.strip()
            if not body:
                raise ValueError("Empty baseline feedback.")
            existing = session.scalar(
                select(FeedbackDocument).where(
                    FeedbackDocument.OriginalFeedbackID == record.FeedbackID
                )
            )
            if existing:
                if existing.Body != body or existing.Source != record.Source:
                    raise ValueError(
                        f"Existing baseline differs: {record.FeedbackID}"
                    )
                continue

            session.add(FeedbackDocument(
                DocumentID=str(uuid4()),
                OriginalFeedbackID=record.FeedbackID,
                QueueVisitID=None,
                Body=body,
                Source=record.Source,
                CreatedAt=now,
                UpdatedAt=now
            ))
            added += 1

    print("FeedbackDocument table ready.")
    print("Baseline documents added:", added)
    print("Original business records preserved.")
    engine.dispose()


def render_feedback_page(engine, tables, dataframe):
    from feedback_context import render_visit_feedback
    render_visit_feedback(engine, tables, dataframe)


if __name__ == "__main__":
    setup()
