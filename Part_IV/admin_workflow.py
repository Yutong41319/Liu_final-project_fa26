import json
from datetime import date, datetime, timedelta
from uuid import uuid4

import pandas as pd
import streamlit as st
from sqlalchemy import (
    String, Date, DateTime, ForeignKey, MetaData,
    Table, select, func
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, Session

from feedback_worker import Base, ModelVersion, make_engine
from feedback_page import FeedbackDocument, local_now
from tasks_page import (
    ImprovementTask, TaskEvent, OperationalTaskEvidence
)
from operational_evidence import summarize_records
from improvement_view import (
    METRICS, load_queue_data, load_feedback, complete_identity,
    match_feedback, show_selected_charts, metric_frame
)


class ReviewIssue(Base):
    __tablename__ = "ReviewIssue"

    ReviewID: Mapped[str] = mapped_column(String(36), primary_key=True)
    Summary: Mapped[str] = mapped_column(String(200))
    Conclusion: Mapped[str] = mapped_column(String(40))
    Reviewer: Mapped[str] = mapped_column(String(100))
    EvidenceJSON: Mapped[str] = mapped_column(LONGTEXT)
    ModelVersionID: Mapped[int | None] = mapped_column(
        ForeignKey("FeedbackModelVersion.VersionID"), nullable=True
    )
    CreatedAt: Mapped[datetime] = mapped_column(DateTime)


class TaskReviewLink(Base):
    __tablename__ = "TaskReviewLink"

    TaskID: Mapped[str] = mapped_column(
        ForeignKey("ImprovementTask.TaskID"), primary_key=True
    )
    ReviewID: Mapped[str] = mapped_column(
        ForeignKey("ReviewIssue.ReviewID"), index=True
    )
    DueDate: Mapped[date] = mapped_column(Date)


def navigate(destination, seed=None):
    if seed is not None:
        prefix = {
            "Issue Review": "issue_",
            "Operations Analysis": "analysis_"
        }.get(destination)
        if prefix:
            for key in list(st.session_state):
                if key.startswith(prefix):
                    del st.session_state[key]
        st.session_state[destination + "_seed"] = seed
    st.session_state["admin_page"] = destination


def read_table(engine, name):
    table = Table(name, MetaData(), autoload_with=engine)
    with engine.connect() as connection:
        return pd.DataFrame(
            connection.execute(select(table)).mappings().all()
        )


def model_pack(engine, version_id=None):
    with Session(engine) as session:
        statement = select(
            ModelVersion.VersionID,
            ModelVersion.SnapshotJSON,
            ModelVersion.ResultsJSON,
            ModelVersion.MetricsJSON
        )
        if version_id is not None:
            statement = statement.where(
                ModelVersion.VersionID == version_id
            )
        row = session.execute(
            statement.order_by(ModelVersion.VersionID.desc()).limit(1)
        ).first()
    if row is None:
        return None
    return {
        "VersionID": row.VersionID,
        "Documents": json.loads(row.SnapshotJSON),
        "Results": json.loads(row.ResultsJSON),
        "Metrics": json.loads(row.MetricsJSON)
    }


def scope_controls(records, prefix, seed=None):
    seed = seed or {}
    names = {
        row["AttractionID"]: row["AttractionName"]
        for row in records
    }
    if not names:
        st.info("No operational records.")
        return None

    defaults = [
        value for value in seed.get("Projects", ["A02"])
        if value in names
    ]
    if not defaults:
        defaults = [next(iter(names))]

    projects = st.multiselect(
        "Attractions", list(names), default=defaults,
        format_func=lambda value: names[value],
        key=prefix + "projects"
    )
    columns = st.columns(2)
    start = columns[0].date_input(
        "From visit date",
        date.fromisoformat(seed.get("From", "2026-11-14")),
        key=prefix + "start"
    )
    end = columns[1].date_input(
        "Through visit date",
        date.fromisoformat(seed.get("Through", "2026-11-20")),
        key=prefix + "end"
    )
    hours = st.slider(
        "Queue-entry hours", 0, 24,
        tuple(seed.get("Hours", [0, 24])),
        key=prefix + "hours"
    )
    if not projects or start > end or hours[0] >= hours[1]:
        st.info("Select attractions and a valid date/hour range.")
        return None

    scope = {
        "Projects": projects,
        "From": str(start),
        "Through": str(end),
        "Hours": list(hours),
        "Metrics": seed.get("Metrics", METRICS[:1]),
        "Aggregation": seed.get("Aggregation", "Hourly")
    }
    selected = [
        row for row in records
        if row["AttractionID"] in projects
        and str(start) <= row["JoinedAt"][:10] <= str(end)
        and hours[0] <= datetime.fromisoformat(
            row["JoinedAt"]
        ).hour < hours[1]
    ]
    return scope, selected


def topic_lookup(pack):
    if not pack:
        return {}, {}
    labels = {
        row["DocumentID"]: row["Cluster"]
        for row in pack["Results"]["assignments"]
    }
    terms = {
        row["Cluster"]: row["TopTerms"]
        for row in pack["Results"]["summary"]
    }
    return labels, terms


def topic_text(cluster, terms):
    return f"Cluster {cluster} — {terms.get(cluster, 'Keywords unavailable')}"


def show_topic_list(topics, selected_clusters=None):
    selected_clusters = set(selected_clusters or [])
    if not topics:
        st.caption("Operational evidence only; no model topic selected.")
        return
    st.dataframe(
        pd.DataFrame([
            {
                "Cluster": row["Cluster"],
                "Keywords": row["TopTerms"],
                "UsedInReview": row["Cluster"] in selected_clusters
            }
            for row in topics
        ]),
        use_container_width=True, hide_index=True
    )


def show_overview(engine):
    st.subheader("Overview")
    parks = read_table(engine, "Park")
    attractions = read_table(engine, "Attraction")
    tickets = read_table(engine, "AdmissionTicket")
    documents, pack_row = load_feedback(engine)
    business_count = sum(complete_identity(d) for d in documents)

    with Session(engine) as session:
        open_tasks = session.scalar(
            select(func.count()).select_from(ImprovementTask)
            .where(ImprovementTask.Status != "COMPLETED")
        )
        review_count = session.scalar(
            select(func.count()).select_from(ReviewIssue)
        )

    cards = st.columns(4)
    for card, label, value in zip(
        cards,
        ["Parks", "Attractions", "Admission tickets", "Business feedback"],
        [len(parks), len(attractions), len(tickets), business_count]
    ):
        card.metric(label, value)

    st.caption(
        f"Saved issue reviews: {review_count} | "
        f"Open improvement tasks: {open_tasks}"
    )
    st.markdown("#### Parks")
    st.dataframe(parks, use_container_width=True, hide_index=True)
    st.markdown("#### Attractions")
    st.dataframe(attractions, use_container_width=True, hide_index=True)

    if pack_row:
        st.caption(
            f"Latest published model: version {pack_row.VersionID}."
        )
    st.caption("Demonstration data.")


def show_operations(engine):
    st.subheader("Operations Analysis")
    records = load_queue_data(engine)
    seed = st.session_state.get("Operations Analysis_seed", {})
    selected = scope_controls(records, "analysis_", seed)
    if selected is None:
        return
    scope, rows = selected

    metrics = st.multiselect(
        "Charts to display", METRICS,
        default=scope["Metrics"],
        key="analysis_metrics"
    )
    aggregation = st.radio(
        "Aggregation", ["Hourly", "Daily"],
        index=0 if scope["Aggregation"] == "Hourly" else 1,
        horizontal=True,
        key="analysis_aggregation"
    )
    scope.update(Metrics=metrics, Aggregation=aggregation)

    if "Median waiting time" in metrics:
        st.markdown("### Regular versus Express")
        show_selected_charts(
            rows, ["Median waiting time"], aggregation
        )
    other = [
        metric for metric in metrics
        if metric != "Median waiting time"
    ]
    if other:
        show_selected_charts(rows, other, aggregation)
    if not metrics:
        st.info("Select a chart.")

    st.button(
        "Review this operational issue",
        on_click=navigate,
        args=("Issue Review", scope),
        disabled=not rows
    )
    with st.expander("View raw records"):
        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True, hide_index=True
        )


def show_feedback_insights(engine):
    st.subheader("Feedback Insights")
    with Session(engine) as session:
        versions = list(session.scalars(
            select(ModelVersion.VersionID)
            .order_by(ModelVersion.VersionID.desc())
        ))
    if not versions:
        st.info("No processed feedback model.")
        return

    version = st.selectbox(
        "Model version", versions,
        format_func=lambda value: f"Version {value}"
    )
    pack = model_pack(engine, version)
    labels, terms = topic_lookup(pack)
    business = [
        d for d in pack["Documents"] if complete_identity(d)
    ]
    counts = {
        cluster: sum(
            labels.get(d["DocumentID"]) == cluster
            for d in business
        )
        for cluster in terms
    }

    st.caption(
        "Read-only model results. Topics are not sentiment labels. "
        "Cluster IDs apply only to the selected model version."
    )
    show_topic_list(pack["Results"]["summary"])
    cluster = st.selectbox(
        "Topic",
        list(terms),
        format_func=lambda value:
            f"{topic_text(value, terms)} — "
            f"{counts[value]} business records"
    )
    selected = [
        d for d in business
        if labels.get(d["DocumentID"]) == cluster
    ]
    st.write("Keywords:", terms[cluster])
    if selected:
        st.dataframe(
            pd.DataFrame([
                {
                    "GuestID": d["VisitContext"]["GuestID"],
                    "TicketID": d["VisitContext"]["TicketID"],
                    "OrderID": d["VisitContext"]["OrderID"],
                    "VisitDate": d["VisitContext"]["VisitDate"],
                    "Text": d["Text"]
                }
                for d in selected
            ]),
            use_container_width=True, hide_index=True
        )
        dates = [d["VisitContext"]["VisitDate"] for d in selected]
        projects = list(dict.fromkeys(
            d["VisitContext"]["AttractionID"]
            for d in selected
            if d["VisitContext"].get("AttractionID")
        ))
        seed = {
            "From": min(dates), "Through": max(dates),
            "Projects": projects,
            "ModelVersionID": version,
            "DocumentIDs": [d["DocumentID"] for d in selected]
        }
        st.button(
            "Review this feedback topic",
            on_click=navigate, args=("Issue Review", seed)
        )
    else:
        st.info(
            "No identified business feedback in this topic. "
            "Training texts alone cannot establish a project/day issue."
        )

    with st.expander("Historical / training texts in this topic"):
        training = [
            {"Source": d["Source"], "Text": d["Text"]}
            for d in pack["Documents"]
            if not complete_identity(d)
            and labels.get(d["DocumentID"]) == cluster
        ]
        st.dataframe(
            pd.DataFrame(training),
            use_container_width=True, hide_index=True
        )


def show_issue_review(engine):
    st.subheader("Issue Review")
    st.caption(
        "Cross-check evidence and save a reviewed issue. "
        "Charts remain in Operations Analysis."
    )
    seed = st.session_state.get("Issue Review_seed", {})
    records = load_queue_data(engine)
    selected = scope_controls(records, "issue_", seed)
    if selected is None:
        return
    scope, rows = selected

    st.button(
        "Open corresponding operational charts",
        on_click=navigate,
        args=("Operations Analysis", scope)
    )

    metrics = summarize_records(rows)
    cards = st.columns(3)
    cards[0].metric("Recorded visits", metrics["Visits"])
    cards[1].metric("Boarded samples", metrics["Boarded"])
    rate = metrics["LeftRate"]
    cards[2].metric(
        "Left among finished", f"{rate:.1%}" if rate is not None else "N/A"
    )
    with st.expander("Operational evidence summary"):
        st.dataframe(
            pd.DataFrame(metrics["Waiting"]),
            use_container_width=True, hide_index=True
        )

    pack = model_pack(engine, seed.get("ModelVersionID"))
    labels, terms = topic_lookup(pack)
    business = [
        d for d in pack["Documents"] if complete_identity(d)
    ] if pack else []
    related = match_feedback(
        business, records, scope["Projects"],
        date.fromisoformat(scope["From"]),
        date.fromisoformat(scope["Through"])
    )
    related_map = {d["DocumentID"]: d for d in related}

    available_clusters = sorted({
        labels[d["DocumentID"]] for d in related
        if d["DocumentID"] in labels
    })
    topic = st.selectbox(
        "Related topic",
        ["ALL"] + available_clusters,
        format_func=lambda value:
            "All related topics" if value == "ALL"
            else topic_text(value, terms)
    )
    visible = [
        d for d in related
        if topic == "ALL"
        or labels.get(d["DocumentID"]) == topic
    ]
    st.markdown("#### Related feedback evidence")
    if visible:
        st.dataframe(
            pd.DataFrame([
                {
                    "DocumentID": d["DocumentID"],
                    "GuestID": d["VisitContext"]["GuestID"],
                    "TicketID": d["VisitContext"]["TicketID"],
                    "VisitDate": d["VisitContext"]["VisitDate"],
                    "AssociationBasis": d["AssociationBasis"],
                    "Text": d["Text"]
                }
                for d in visible
            ]),
            use_container_width=True, hide_index=True
        )
    else:
        st.info(
            "No related identified feedback. "
            "An operational investigation can still be recorded."
        )
    st.caption(
        "Whole-day feedback is not attributed to a specific hour. "
        "Agreement does not prove a cause; disagreement also requires review."
    )

    defaults = [
        value for value in seed.get("DocumentIDs", [])
        if value in related_map
    ]
    with st.form("save_issue_review"):
        evidence_ids = st.multiselect(
            "Feedback to include in the review",
            list(related_map), default=defaults,
            format_func=lambda value: related_map[value]["Text"][:110]
        )
        summary = st.text_input("Issue summary", max_chars=200)
        reviewer = st.text_input(
            "Reviewing team or person", max_chars=100
        )
        supporting = st.text_area("Supporting evidence", max_chars=5000)
        conflicting = st.text_area(
            "Conflicting evidence or alternative explanations",
            max_chars=5000
        )
        unknown = st.text_area(
            "What remains unknown?", max_chars=5000
        )
        conclusion = st.selectbox(
            "Review conclusion",
            ["Action needed", "Further investigation", "Insufficient evidence"]
        )
        save = st.form_submit_button("Save issue review")

    if save:
        if not all(value.strip() for value in [
            summary, reviewer, supporting, conflicting, unknown
        ]):
            st.error(
                "Complete the review fields. Explicitly state when "
                "no conflicting evidence was identified."
            )
        else:
            evidence = {
                "Scope": scope,
                "Records": rows,
                "Metrics": metrics,
                "Feedback": [related_map[key] for key in evidence_ids],
                "Supporting": supporting.strip(),
                "Conflicting": conflicting.strip(),
                "Unknown": unknown.strip(),
                "Topics": [
                    {
                        "Cluster": cluster,
                        "TopTerms": terms.get(cluster, "")
                    }
                    for cluster in sorted({
                        labels[key] for key in evidence_ids
                        if key in labels
                    })
                ],
                "AllModelTopics": (
                    pack["Results"]["summary"] if evidence_ids else []
                )
            }
            review_id = str(uuid4())
            with Session(engine) as session, session.begin():
                session.add(ReviewIssue(
                    ReviewID=review_id,
                    Summary=summary.strip(),
                    Conclusion=conclusion,
                    Reviewer=reviewer.strip(),
                    EvidenceJSON=json.dumps(
                        evidence, ensure_ascii=False, allow_nan=False
                    ),
                    ModelVersionID=(
                        pack["VersionID"] if evidence_ids else None
                    ),
                    CreatedAt=local_now()
                ))
            st.success("Issue review saved.")
            st.session_state["last_review_id"] = review_id

    if st.session_state.get("last_review_id"):
        st.button(
            "Continue to Improvement",
            on_click=navigate, args=("Improvement",)
        )


def show_improvement(engine):
    st.subheader("Improvement")
    st.caption(
        "Create actions from saved issue reviews, assign ownership "
        "and track execution. Reviewing teams are demonstration labels, "
        "not authenticated accounts."
    )
    with Session(engine) as session:
        issues = list(session.scalars(
            select(ReviewIssue)
            .where(ReviewIssue.Conclusion.in_([
                "Action needed", "Further investigation"
            ]))
            .order_by(ReviewIssue.CreatedAt.desc())
        ))

    if issues:
        issue_map = {row.ReviewID: row for row in issues}
        options = list(issue_map)
        last = st.session_state.get("last_review_id")
        review_id = st.selectbox(
            "Reviewed issue",
            options,
            index=options.index(last) if last in options else 0,
            format_func=lambda value: issue_map[value].Summary
        )
        issue = issue_map[review_id]
        evidence = json.loads(issue.EvidenceJSON)
        st.write("Review conclusion:", issue.Conclusion)
        st.write("Supporting evidence:", evidence["Supporting"])
        st.write("Conflicting evidence:", evidence["Conflicting"])
        st.write("Still unknown:", evidence["Unknown"])

        st.markdown("#### Evidence model topics")
        st.caption(
            f"Model version: {issue.ModelVersionID}"
            if issue.ModelVersionID else "Operational evidence only"
        )
        show_topic_list(
            evidence["AllModelTopics"],
            [row["Cluster"] for row in evidence["Topics"]]
        )

        if st.checkbox("View evidence charts", key="new_task_charts"):
            chosen_metrics = st.multiselect(
                "Evidence chart",
                METRICS,
                default=evidence["Scope"].get(
                    "Metrics", ["Median waiting time"]
                )
            )
            show_selected_charts(
                evidence["Records"], chosen_metrics,
                evidence["Scope"].get("Aggregation", "Hourly")
            )
            st.caption("Frozen review evidence, not live recomputation.")

        with st.form("create_review_action"):
            title = st.text_input(
                "Action title", value=issue.Summary, max_chars=200
            )
            owner = st.text_input("Responsible team", max_chars=100)
            due = st.date_input(
                "Due date", local_now().date() + timedelta(days=7)
            )
            action = st.text_area("Action plan", max_chars=5000)
            create = st.form_submit_button("Create improvement task")

        if create:
            if not all(value.strip() for value in [title, owner, action]):
                st.error("Complete the task fields.")
            elif due < local_now().date():
                st.error("Due date cannot be in the past.")
            else:
                task_id, now = str(uuid4()), local_now()
                scope = evidence["Scope"]
                operational = {
                    "CapturedAt": now.isoformat(),
                    "Filters": {
                        "AttractionID": ", ".join(scope["Projects"]),
                        "From": scope["From"],
                        "Through": scope["Through"],
                        "EntryHours": scope["Hours"]
                    },
                    "Records": evidence["Records"],
                    "Metrics": evidence["Metrics"]
                }
                with Session(engine) as session, session.begin():
                    session.add(ImprovementTask(
                        TaskID=task_id,
                        ModelVersionID=issue.ModelVersionID,
                        ClusterID=(
                            evidence["Topics"][0]["Cluster"]
                            if len(evidence["Topics"]) == 1 else None
                        ),
                        Title=title.strip(),
                        Owner=owner.strip(),
                        Rationale=(
                            issue.Summary + "\n"
                            + evidence["Supporting"] + "\n"
                            + evidence["Conflicting"] + "\n"
                            + evidence["Unknown"]
                        ),
                        ActionPlan=action.strip(),
                        EvidenceJSON=json.dumps(
                            evidence["Feedback"], ensure_ascii=False
                        ),
                        Status="OPEN", Revision=1,
                        CreatedAt=now, UpdatedAt=now
                    ))
                    session.flush()
                    session.add(TaskReviewLink(
                        TaskID=task_id, ReviewID=review_id, DueDate=due
                    ))
                    session.add(OperationalTaskEvidence(
                        TaskID=task_id,
                        SnapshotJSON=json.dumps(
                            operational, ensure_ascii=False
                        )
                    ))
                    session.add(TaskEvent(
                        EventID=str(uuid4()), TaskID=task_id,
                        Status="OPEN",
                        Note="Created from saved issue review " + review_id,
                        RecordedAt=now
                    ))
                st.success("Improvement task created.")
    else:
        st.info(
            "Save an issue review with Action needed or "
            "Further investigation before creating a new task."
        )

    st.markdown("#### Task tracking")
    with Session(engine) as session:
        tasks = list(session.scalars(
            select(ImprovementTask)
            .order_by(ImprovementTask.CreatedAt.desc())
        ))
        links = {
            row.TaskID: row
            for row in session.scalars(select(TaskReviewLink))
        }
    if not tasks:
        return

    st.dataframe(
        pd.DataFrame([
            {
                "Title": row.Title,
                "Owner": row.Owner,
                "Status": row.Status,
                "DueDate": (
                    str(links[row.TaskID].DueDate)
                    if row.TaskID in links else "Legacy task"
                ),
                "UpdatedAt": row.UpdatedAt
            } for row in tasks
        ]),
        use_container_width=True, hide_index=True
    )
    task_map = {row.TaskID: row for row in tasks}
    task_id = st.selectbox(
        "Task", list(task_map),
        format_func=lambda value:
            f"{task_map[value].Title} — {task_map[value].Status}"
    )
    task = task_map[task_id]
    st.write("Action plan:", task.ActionPlan)
    st.write("Review rationale:", task.Rationale)

    if task_id in links:
        with Session(engine) as session:
            issue = session.get(
                ReviewIssue, links[task_id].ReviewID
            )
            saved = json.loads(issue.EvidenceJSON)
        st.write("Source issue:", issue.Summary)
        st.caption(f"Evidence model version: {issue.ModelVersionID or 'Not used'}")
        show_topic_list(
            saved["AllModelTopics"],
            [row["Cluster"] for row in saved["Topics"]]
        )
        if st.checkbox("View saved evidence", key="tracked_task_evidence"):
            chart = st.selectbox("Saved chart", METRICS)
            show_selected_charts(
                saved["Records"], [chart],
                saved["Scope"].get("Aggregation", "Hourly")
            )
            with st.expander("Saved feedback"):
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Source": row["Source"],
                            "AssociationBasis": row.get(
                                "AssociationBasis", "Recorded source"
                            ),
                            "Text": row["Text"]
                        } for row in saved["Feedback"]
                    ]),
                    use_container_width=True, hide_index=True
                )
    else:
        st.caption(
            "Legacy task retained from the earlier workflow."
        )
        if task.ModelVersionID:
            pack = model_pack(engine, task.ModelVersionID)
            show_topic_list(
                pack["Results"]["summary"],
                [task.ClusterID] if task.ClusterID is not None else []
            )

    from task_progress import render_task_progress
    render_task_progress(engine, task)
    st.caption(
        "Completion records execution progress; it does not prove "
        "an improvement in guest satisfaction or operational performance."
    )


def show_raw_feedback(engine):
    st.subheader("Feedback")
    dataset = st.selectbox(
        "Raw dataset",
        [
            "Identified business feedback",
            "Historical / training corpus",
            "Original GuestFeedback metadata"
        ]
    )
    if dataset == "Original GuestFeedback metadata":
        frame = read_table(engine, "GuestFeedback")
    else:
        documents, _ = load_feedback(engine)
        if dataset == "Identified business feedback":
            frame = pd.DataFrame([
                {
                    "DocumentID": d["DocumentID"],
                    **d["VisitContext"],
                    "Source": d["Source"],
                    "Text": d["Text"]
                }
                for d in documents if complete_identity(d)
            ])
        else:
            frame = pd.DataFrame([
                {
                    "DocumentID": d["DocumentID"],
                    "OriginalFeedbackID": d["OriginalFeedbackID"],
                    "Source": d["Source"],
                    "Text": d["Text"]
                }
                for d in documents if not complete_identity(d)
            ])
    st.dataframe(frame, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    engine = make_engine()
    Base.metadata.create_all(engine)
    engine.dispose()
    print("ReviewIssue and TaskReviewLink tables ready.")
    print("Existing records and task history preserved.")
