import json
from datetime import datetime, time, timedelta
from uuid import uuid4

import pandas as pd
import streamlit as st
from sqlalchemy import Table, MetaData, select
from sqlalchemy.orm import Session

from feedback_page import local_now
from feedback_worker import ModelVersion


def summarize_records(records):
    """Same entry-cohort and boarded-only wait definitions as analytics_page."""
    df = pd.DataFrame(records)
    if df.empty:
        return {"Visits": 0, "Boarded": 0, "Left": 0,
                "Active": 0, "LeftRate": None, "Waiting": [], "Comparison": []}
    for name in ["JoinedAt", "BoardedAt", "LeftAt"]:
        df[name] = pd.to_datetime(df[name])
    boarded = df[df.BoardedAt.notna()].copy()
    left = int(df.LeftAt.notna().sum())
    active = int((df.BoardedAt.isna() & df.LeftAt.isna()).sum())
    finished = len(boarded) + left
    waiting, comparison = [], []
    if not boarded.empty:
        boarded["Minutes"] = (
            boarded.BoardedAt - boarded.JoinedAt
        ).dt.total_seconds() / 60
        for (attraction, queue), group in boarded.groupby(
            ["AttractionID", "QueueType"]
        ):
            waiting.append({
                "AttractionID": attraction, "QueueType": queue,
                "BoardedSamples": len(group),
                "MedianMinutes": round(float(group.Minutes.median()), 2),
                "P90Minutes": round(float(group.Minutes.quantile(.9)), 2)
            })
        boarded["EntryHour"] = boarded.JoinedAt.dt.floor("h")
        for (attraction, hour), group in boarded.groupby(
            ["AttractionID", "EntryHour"]
        ):
            regular = group[group.QueueType == "REGULAR"].Minutes
            express = group[group.QueueType == "EXPRESS"].Minutes
            if len(regular) and len(express):
                comparison.append({
                    "AttractionID": attraction, "EntryHour": str(hour),
                    "RegularSamples": len(regular), "ExpressSamples": len(express),
                    "RegularMedian": round(float(regular.median()), 2),
                    "ExpressMedian": round(float(express.median()), 2),
                    "DifferenceMinutes": round(float(regular.median()-express.median()), 2)
                })
    return {"Visits": len(df), "Boarded": len(boarded), "Left": left,
            "Active": active, "LeftRate": left/finished if finished else None,
            "Waiting": waiting, "Comparison": comparison}


def capture_operations(engine, attraction_id, start, end, hours):
    metadata = MetaData()
    queue = Table("QueueVisit", metadata, autoload_with=engine)
    statement = select(queue).where(
        queue.c.JoinedAt >= datetime.combine(start, time.min),
        queue.c.JoinedAt < datetime.combine(end + timedelta(days=1), time.min)
    ).order_by(queue.c.QueueVisitID)
    if attraction_id != "ALL":
        statement = statement.where(queue.c.AttractionID == attraction_id)
    with engine.connect() as connection:
        records = [dict(row) for row in connection.execute(statement).mappings()]
    records = [row for row in records if hours[0] <= row["JoinedAt"].hour < hours[1]]
    captured = local_now().isoformat()
    for row in records:
        for key, value in row.items():
            if isinstance(value, datetime):
                row[key] = value.isoformat(sep=" ")
    return {
        "SchemaVersion": 1, "CapturedAt": captured,
        "Filters": {"AttractionID": attraction_id, "From": str(start),
                    "Through": str(end), "EntryHours": list(hours)},
        "Definitions": {
            "Timezone": "America/New_York",
            "Cohort": "Queue entry date and hour; hour upper bound excluded",
            "Wait": "BoardedAt minus JoinedAt, boarded visits only",
            "LeftRate": "Left / (Boarded + Left), excluding active visits",
            "Comparison": "Same attraction, date and queue-entry hour; descriptive only",
            "Data": "Synthetic demonstration records; no measured operational impact"
        },
        "Metrics": summarize_records(records), "Records": records
    }


def show_operations(evidence):
    st.caption("Frozen operational evidence: " + evidence["CapturedAt"])
    filters = evidence["Filters"]
    attraction_id = filters["AttractionID"]
    attraction_label = (
        "All attractions" if attraction_id == "ALL" else attraction_id
    )
    start_hour, end_hour = filters["EntryHours"]
    st.markdown("**Evidence scope**")
    st.write("Attraction:", attraction_label)
    st.write("Queue-entry dates:", filters["From"], "to", filters["Through"])
    st.write(
        "Queue-entry hours:",
        f"{start_hour:02d}:00 to {end_hour:02d}:00 (end excluded)"
    )
    metrics = evidence["Metrics"]
    cards = st.columns(4)
    for card, name in zip(cards[:3], ["Visits", "Boarded", "Active"]):
        card.metric(name, metrics[name])
    rate = metrics["LeftRate"]
    cards[3].metric("Left among finished", f"{rate:.1%}" if rate is not None else "N/A")
    if metrics["Waiting"]:
        st.dataframe(pd.DataFrame(metrics["Waiting"]), hide_index=True, use_container_width=True)
    if metrics["Comparison"]:
        with st.expander("Same-attraction, same-entry-hour comparison"):
            st.dataframe(pd.DataFrame(metrics["Comparison"]), hide_index=True, use_container_width=True)
    st.caption("Synthetic data. Metrics identify questions for investigation; they do not establish causes.")
    if any(row["BoardedSamples"] < 10 for row in metrics["Waiting"]):
        st.warning("Some groups have fewer than 10 boarded samples. Interpret cautiously.")


def render_create_task(engine):
    # Delayed import avoids a circular import during schema setup.
    from tasks_page import ImprovementTask, TaskEvent, OperationalTaskEvidence

    st.markdown("#### Create an evidence-based task")
    seed = st.session_state.get("ops_task_filters", {})
    mode = st.selectbox("Evidence type", ["Feedback only", "Operations only", "Combined"],
                        key="task_evidence_mode")
    use_ops = mode in ["Operations only", "Combined"]
    use_feedback = mode in ["Feedback only", "Combined"]
    operational = None
    available, version_id, cluster = {}, None, None

    if use_ops:
        metadata = MetaData()
        attraction = Table("Attraction", metadata, autoload_with=engine)
        with engine.connect() as connection:
            names = {row.AttractionID: row.AttractionName for row in connection.execute(select(attraction))}
        options = ["ALL"] + list(names)
        initial = seed.get("AttractionID", "ALL")
        selected = st.selectbox("Operational attraction", options,
            index=options.index(initial) if initial in options else 0,
            format_func=lambda key: "All attractions" if key == "ALL" else f"{key} — {names[key]}",
            key="task_ops_attraction")
        start = st.date_input("Operational from date", value=seed.get("From", datetime(2026,11,14).date()), key="task_ops_start")
        end = st.date_input("Operational through date", value=seed.get("Through", datetime(2026,11,20).date()), key="task_ops_end")
        hours = st.slider("Operational queue-entry hours", 0, 24, tuple(seed.get("EntryHours", [0,24])), key="task_ops_hours")
        if start > end or hours[0] >= hours[1]:
            st.error("Select valid dates and a non-empty hour range.")
            return
        operational = capture_operations(engine, selected, start, end, hours)
        if not operational["Metrics"]["Visits"]:
            st.info("No queue records match these filters. Select another period.")
            return
        show_operations(operational)

    if use_feedback:
        with Session(engine) as session:
            versions = list(session.scalars(select(ModelVersion.VersionID).order_by(ModelVersion.VersionID.desc())))
        if not versions:
            st.info("Process feedback first, or choose Operations only.")
            return
        version_id = st.selectbox("Evidence model version", versions, format_func=lambda value: f"Version {value}")
        with Session(engine) as session:
            version = session.execute(select(ModelVersion.SnapshotJSON, ModelVersion.ResultsJSON).where(ModelVersion.VersionID == version_id)).one()
        docs = {row["DocumentID"]: row for row in json.loads(version.SnapshotJSON)}
        assignments = {row["DocumentID"]: row["Cluster"] for row in json.loads(version.ResultsJSON)["assignments"]}
        cluster = st.selectbox("Evidence cluster", sorted(set(assignments.values())))
        available = {key: row for key, row in docs.items() if assignments[key] == cluster}
        st.dataframe(pd.DataFrame(available.values())[["DocumentID","Source","Text"]], hide_index=True, use_container_width=True)
        if use_ops:
            st.info("Feedback is not automatically matched to these operational filters. Explain its relevance; baseline extension texts have no visit metadata.")

    with st.form(f"new_evidence_task_{mode}_{version_id}_{cluster}", clear_on_submit=True):
        evidence_ids = st.multiselect("Supporting feedback", list(available),
            format_func=lambda key: f"{available[key]['Text'][:110]} [{key[:8]}]") if use_feedback else []
        title = st.text_input("Task title", max_chars=200)
        owner = st.text_input("Responsible team or person", max_chars=100)
        rationale = st.text_area("Review rationale", max_chars=5000,
            help="Explain the evidence, limitations and why investigation is needed. Combined evidence need not establish a cause.")
        action = st.text_area("Proposed action", max_chars=5000)
        submitted = st.form_submit_button("Create improvement task")
    if not submitted:
        return
    if not all(value.strip() for value in [title,owner,rationale,action]) or (use_feedback and not evidence_ids):
        st.error("Complete every task field and select feedback when required.")
        return
    task_id, now = str(uuid4()), local_now()
    try:
        with Session(engine) as session, session.begin():
            session.add(ImprovementTask(
                TaskID=task_id, ModelVersionID=version_id, ClusterID=int(cluster) if cluster is not None else None,
                Title=title.strip(), Owner=owner.strip(), Rationale=rationale.strip(), ActionPlan=action.strip(),
                EvidenceJSON=json.dumps([available[key] for key in evidence_ids], ensure_ascii=False),
                Status="OPEN", Revision=1, CreatedAt=now, UpdatedAt=now))
            session.flush()
            if operational is not None:
                session.add(OperationalTaskEvidence(TaskID=task_id, SnapshotJSON=json.dumps(operational, ensure_ascii=False)))
            session.add(TaskEvent(EventID=str(uuid4()),TaskID=task_id,Status="OPEN",
                Note=f"Task created after human review; evidence type: {mode}.", RecordedAt=now))
        st.success("Task created with its evidence snapshot.")
    except Exception:
        st.error("Unable to create task; transaction rolled back.")


def render_saved_evidence(engine, task):
    from tasks_page import OperationalTaskEvidence
    with Session(engine) as session:
        operational = session.get(OperationalTaskEvidence, task.TaskID)
    if operational:
        st.markdown("#### Operational evidence saved with this task")
        value = json.loads(operational.SnapshotJSON)
        show_operations(value)
        with st.expander("Frozen queue records"):
            st.dataframe(pd.DataFrame(value["Records"]), hide_index=True, use_container_width=True)
    feedback = json.loads(task.EvidenceJSON)
    if feedback:
        st.caption(f"Feedback evidence: model version {task.ModelVersionID}. See the saved source snapshot for cluster assignments.")
        st.dataframe(pd.DataFrame(feedback)[["DocumentID","Source","Text"]], hide_index=True, use_container_width=True)
    else:
        st.caption("Operations-only task: no feedback or model version is required.")
