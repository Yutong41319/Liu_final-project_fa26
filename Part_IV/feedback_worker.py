"""Versioned feedback clustering worker for the local coursework application."""
import argparse
import hashlib
import io
import json
import logging
import os
import platform
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import pandas as pd
import sklearn
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sqlalchemy import (
    create_engine, select, Integer, String, DateTime, Text
)
from sqlalchemy.dialects.mysql import LONGTEXT, LONGBLOB
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session

from feedback_page import FeedbackDocument
from feedback_context import enrich_snapshot

ROOT = Path(__file__).resolve().parent
BASELINE = ROOT / "ml/part3_baseline"
LOG = logging.getLogger("feedback_worker")


class Base(DeclarativeBase):
    pass


class ModelVersion(Base):
    __tablename__ = "FeedbackModelVersion"

    VersionID: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    Kind: Mapped[str] = mapped_column(String(30))
    SourceHash: Mapped[str] = mapped_column(String(64), index=True)
    CreatedAt: Mapped[datetime] = mapped_column(DateTime)
    SnapshotJSON: Mapped[str] = mapped_column(LONGTEXT)
    ResultsJSON: Mapped[str] = mapped_column(LONGTEXT)
    MetricsJSON: Mapped[str] = mapped_column(Text)
    ModelBlob: Mapped[bytes] = mapped_column(LONGBLOB)


def make_engine():
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        database="orlando_p4",
        query={"charset": "utf8mb4"}
    )
    return create_engine(url, pool_pre_ping=True)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def source_hash(records):
    return hashlib.sha256(encode(records).encode("utf-8")).hexdigest()


def snapshot(session):
    documents = session.scalars(
        select(FeedbackDocument).order_by(FeedbackDocument.DocumentID)
    ).all()
    records = [
        {
            "DocumentID": row.DocumentID,
            "OriginalFeedbackID": row.OriginalFeedbackID,
            "QueueVisitID": row.QueueVisitID,
            "Text": row.Body,
            "Source": row.Source
        }
        for row in documents
    ]
    if not records:
        raise ValueError("No feedback documents.")
    if any(not record["Text"].strip() for record in records):
        raise ValueError("Empty feedback text found.")
    return enrich_snapshot(session, records)


def pack_results(bundle, records):
    texts = [record["Text"] for record in records]
    features = bundle["vectorizer"].transform(texts)
    if (features.getnnz(axis=1) == 0).any():
        raise ValueError(
            "Some feedback has no usable English features; "
            "the previous model remains available."
        )
    labels = bundle["model"].predict(features)
    terms = bundle["vectorizer"].get_feature_names_out()
    assignments = [
        {"DocumentID": record["DocumentID"], "Cluster": int(label)}
        for record, label in zip(records, labels)
    ]
    summary = []
    for cluster, center in enumerate(bundle["model"].cluster_centers_):
        summary.append({
            "Cluster": cluster,
            "TopTerms": ", ".join(terms[center.argsort()[-8:][::-1]]),
            "RecordCount": int((labels == cluster).sum())
        })
    return {"assignments": assignments, "summary": summary}


def save_version(session, kind, records, bundle, metrics):
    results = pack_results(bundle, records)
    buffer = io.BytesIO()
    joblib.dump(bundle, buffer)
    version = ModelVersion(
        Kind=kind,
        SourceHash=source_hash(records),
        CreatedAt=datetime.now(
            ZoneInfo("America/New_York")
        ).replace(tzinfo=None, microsecond=0),
        SnapshotJSON=encode(records),
        ResultsJSON=encode(results),
        MetricsJSON=encode(metrics),
        ModelBlob=buffer.getvalue()
    )
    session.add(version)
    session.commit()
    LOG.info(
        "Saved version %s (%s), %s records, k=%s",
        version.VersionID, kind, len(records), metrics["selected_k"]
    )


def import_baseline(session, records):
    exists = session.scalar(
        select(ModelVersion.VersionID)
        .where(ModelVersion.Kind == "PART3_BASELINE")
        .limit(1)
    )
    if exists is not None:
        return

    corpus = pd.read_csv(
        BASELINE / "data/feedback_corpus.csv", keep_default_na=False
    )
    originals = {
        record["OriginalFeedbackID"]: record
        for record in records if record["OriginalFeedbackID"]
    }
    selected = []
    for row in corpus.itertuples(index=False):
        record = originals.get(row.FeedbackID)
        if record is None or record["Text"].strip() != row.Text.strip():
            raise ValueError(
                f"Baseline source missing or changed: {row.FeedbackID}"
            )
        selected.append(record)
    selected.sort(key=lambda record: record["DocumentID"])

    metrics = json.loads(
        (BASELINE / "ml/outputs/model_metadata.json").read_text()
    )
    if metrics["scikit_learn"] != sklearn.__version__:
        raise ValueError("Baseline scikit-learn version mismatch.")

    # Load only the trusted model copied from this project's Part III.
    bundle = joblib.load(
        BASELINE / "ml/outputs/feedback_clustering.joblib"
    )
    save_version(session, "PART3_BASELINE", selected, bundle, metrics)


def train(records):
    unique = {}
    for record in records:
        key = " ".join(record["Text"].lower().split())
        unique.setdefault(key, record["Text"].strip())

    texts = list(unique.values())
    if len(texts) < 3:
        raise ValueError("At least three unique texts are required.")

    vectorizer = TfidfVectorizer(
        stop_words="english", lowercase=True, ngram_range=(1, 2),
        min_df=1, max_df=0.9, sublinear_tf=True
    )
    features = vectorizer.fit_transform(texts)
    if (features.getnnz(axis=1) == 0).any():
        raise ValueError("Some training texts have no usable features.")

    candidates = []
    for k in range(2, min(6, len(texts) - 1) + 1):
        model = KMeans(n_clusters=k, random_state=42, n_init=20)
        labels = model.fit_predict(features)
        if not 1 < len(set(labels)) < len(texts):
            continue
        score = float(silhouette_score(features, labels))
        candidates.append((score, k, model))

    if not candidates:
        raise ValueError("No valid clustering candidate.")

    score, k, model = max(candidates, key=lambda item: (item[0], -item[1]))
    metrics = {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "input_records": len(records),
        "unique_training_texts": len(texts),
        "feature_count": features.shape[1],
        "selected_k": k,
        "silhouette_score": score,
        "random_state": 42,
        "n_init": 20,
        "candidates": [
            {"k": candidate_k, "silhouette_score": candidate_score}
            for candidate_score, candidate_k, _ in candidates
        ],
        "limitations": [
            "Synthetic coursework data; exploratory clustering only.",
            "Silhouette is not prediction accuracy.",
            "Cluster IDs are specific to each model version.",
            "Human review is required; clusters may mix topics."
        ]
    }
    return {"vectorizer": vectorizer, "model": model}, metrics


def process(engine):
    # Dedicated advisory lock prevents two workers publishing concurrently.
    lock_connection = engine.raw_connection()
    acquired = False
    try:
        with lock_connection.cursor() as cursor:
            cursor.execute(
                "SELECT GET_LOCK('orlando_p4_feedback_worker', 0)"
            )
            acquired = cursor.fetchone()[0] == 1
        if not acquired:
            LOG.info("Another worker is processing; skipped.")
            return

        with Session(engine) as session:
            records = snapshot(session)
            import_baseline(session, records)

            latest = session.scalar(
                select(ModelVersion)
                .order_by(ModelVersion.VersionID.desc())
                .limit(1)
            )
            if latest.SourceHash == source_hash(records):
                LOG.info("Feedback unchanged; training skipped.")
                return

            bundle, metrics = train(records)

            # Recheck after training so a changed source is not published
            # as if it represented the current documents.
            session.rollback()
            if source_hash(snapshot(session)) != source_hash(records):
                LOG.info("Feedback changed during training; retry next cycle.")
                return

            save_version(session, "RETRAINED", records, bundle, metrics)

    finally:
        if acquired:
            with lock_connection.cursor() as cursor:
                cursor.execute(
                    "SELECT RELEASE_LOCK('orlando_p4_feedback_worker')"
                )
        lock_connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s"
    )
    engine = make_engine()
    Base.metadata.create_all(engine)

    try:
        while True:
            try:
                process(engine)
            except Exception:
                LOG.exception(
                    "Processing failed. Previous successful versions retained."
                )
                if args.once:
                    raise
            if args.once:
                break
            time.sleep(10)
    except KeyboardInterrupt:
        LOG.info("Worker stopped.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
