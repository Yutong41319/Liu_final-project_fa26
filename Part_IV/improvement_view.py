import json
from datetime import date, datetime, time, timedelta
from uuid import uuid4, uuid5, NAMESPACE_URL

import altair as alt
import pandas as pd
import streamlit as st
from sqlalchemy import MetaData, Table, select
from sqlalchemy.orm import Session

from feedback_page import FeedbackDocument, local_now
from feedback_context import FeedbackContext
from feedback_worker import ModelVersion, snapshot, make_engine
from operational_evidence import summarize_records


METRICS = [
    "Median waiting time",
    "P90 waiting time",
    "Leaving rate",
    "Queue entries",
    "Boarding events"
]


def database_tables(engine):
    metadata = MetaData()
    return {
        name: Table(name, metadata, autoload_with=engine)
        for name in [
            "QueueVisit", "AdmissionTicket", "OrderLine",
            "Guest", "Attraction"
        ]
    }


def load_queue_data(engine):
    t = database_tables(engine)
    q, ticket, line, guest, attraction = [
        t[name] for name in [
            "QueueVisit", "AdmissionTicket", "OrderLine",
            "Guest", "Attraction"
        ]
    ]
    statement = (
        select(
            q,
            ticket.c.HolderGuestID.label("GuestID"),
            line.c.OrderID,
            guest.c.Fname,
            guest.c.Lname,
            attraction.c.AttractionName
        )
        .join(ticket, ticket.c.TicketID == q.c.TicketID)
        .join(line, line.c.OrderLineID == ticket.c.OrderLineID)
        .join(guest, guest.c.GuestID == ticket.c.HolderGuestID)
        .join(attraction, attraction.c.AttractionID == q.c.AttractionID)
        .order_by(q.c.JoinedAt)
    )
    with engine.connect() as connection:
        rows = [
            dict(row)
            for row in connection.execute(statement).mappings()
        ]
    for row in rows:
        for key, value in row.items():
            if isinstance(value, datetime):
                row[key] = value.isoformat(sep=" ")
    return rows


def complete_identity(document):
    context = document.get("VisitContext") or {}
    return all(
        context.get(key)
        for key in ["GuestID", "TicketID", "OrderID", "VisitDate"]
    )


def load_feedback(engine):
    with Session(engine) as session:
        documents = snapshot(session)
        latest = session.execute(
            select(
                ModelVersion.VersionID,
                ModelVersion.SnapshotJSON,
                ModelVersion.ResultsJSON
            )
            .order_by(ModelVersion.VersionID.desc())
            .limit(1)
        ).first()
    return documents, latest


def metric_frame(records, metric, aggregation):
    df = pd.DataFrame(records)
    if df.empty:
        return df

    for key in ["JoinedAt", "BoardedAt", "LeftAt"]:
        df[key] = pd.to_datetime(df[key])

    frequency = "h" if aggregation == "Hourly" else "D"

    if metric == "Boarding events":
        df = df[df.BoardedAt.notna()].copy()
        df["Bucket"] = df.BoardedAt.dt.floor(frequency)
    else:
        df["Bucket"] = df.JoinedAt.dt.floor(frequency)

    output = []
    for (bucket, queue_type), group in df.groupby(
        ["Bucket", "QueueType"]
    ):
        boarded = group[group.BoardedAt.notna()]
        minutes = (
            boarded.BoardedAt - boarded.JoinedAt
        ).dt.total_seconds() / 60
        left = int(group.LeftAt.notna().sum())
        finished = len(boarded) + left

        if metric == "Median waiting time":
            value = float(minutes.median()) if len(minutes) else None
            samples = len(minutes)
        elif metric == "P90 waiting time":
            value = (
                float(minutes.quantile(.9)) if len(minutes) else None
            )
            samples = len(minutes)
        elif metric == "Leaving rate":
            value = left / finished if finished else None
            samples = finished
        else:
            value = len(group)
            samples = len(group)

        output.append({
            "Bucket": bucket,
            "QueueType": queue_type,
            "Value": value,
            "Samples": samples
        })
    return pd.DataFrame(output)



def show_selected_charts(records, metrics, aggregation="Hourly"):
    import math

    if isinstance(records, pd.DataFrame):
        records = json.loads(
            records.to_json(orient="records", date_format="iso")
        )
    if not records:
        st.info("No operational records match this scope.")
        return

    frame = pd.DataFrame(records)
    names = (
        frame.groupby("AttractionID")["AttractionName"].first().to_dict()
        if "AttractionName" in frame
        else {
            value: value for value in frame.AttractionID.unique()
        }
    )

    for attraction_id, attraction_name in names.items():
        project_records = [
            row for row in records
            if row["AttractionID"] == attraction_id
        ]
        st.markdown(f"**{attraction_name}**")

        for metric in metrics:
            values = metric_frame(
                project_records, metric, aggregation
            )
            if values.empty:
                st.caption(f"{metric}: no samples.")
                continue

            values["Bucket"] = pd.to_datetime(values["Bucket"])
            label_format = (
                "%b %d" if aggregation == "Daily"
                else "%m/%d %H:%M"
            )
            values["Period"] = values["Bucket"].dt.strftime(
                label_format
            )
            order = (
                values.sort_values("Bucket")["Period"]
                .drop_duplicates().tolist()
            )
            values = values[values.Value.notna()].copy()

            if values.empty:
                st.caption(f"{metric}: no completed samples.")
                continue

            values = values.sort_values(["QueueType", "Bucket"])
            expected = (
                pd.Timedelta(days=1)
                if aggregation == "Daily"
                else pd.Timedelta(hours=1)
            )
            values["Segment"] = (
                values.groupby("QueueType")["Bucket"]
                .transform(
                    lambda series:
                        series.diff().ne(expected).cumsum()
                )
                .astype(str) + values.QueueType
            )

            is_wait = metric in [
                "Median waiting time", "P90 waiting time"
            ]
            is_rate = metric == "Leaving rate"
            is_count = metric in [
                "Queue entries", "Boarding events"
            ]

            if is_wait:
                maximum = float(values.Value.max())
                step = 10 if maximum <= 120 else 30
                upper = max(
                    step, int(math.ceil(maximum / step) * step)
                )
                y_axis = alt.Axis(
                    values=list(range(0, upper + 1, step)),
                    format=".0f"
                )
                y_scale = alt.Scale(domain=[0, upper])
                y_title = metric + " (minutes)"
                value_format = ".1f"
            elif is_rate:
                y_axis = alt.Axis(format=".0%", tickCount=5)
                y_scale = alt.Scale(zero=True)
                y_title = "Left among finished visits (%)"
                value_format = ".1%"
            else:
                y_axis = alt.Axis(
                    format=".0f", tickMinStep=1, tickCount=6
                )
                y_scale = alt.Scale(zero=True)
                y_title = metric + " (count)"
                value_format = ".0f"

            x_title = (
                "Boarding date"
                if metric == "Boarding events"
                else "Queue-entry date"
            )
            if aggregation == "Hourly":
                x_title += " and hour (24-hour time)"

            x = alt.X(
                "Period:O",
                sort=order,
                title=x_title,
                axis=alt.Axis(
                    labelAngle=0 if aggregation == "Daily" else -45,
                    labelOverlap=True,
                    labelLimit=150
                )
            )
            y = alt.Y(
                "Value:Q",
                title=y_title,
                axis=y_axis,
                scale=y_scale
            )
            color = alt.Color(
                "QueueType:N",
                title="Queue",
                scale=alt.Scale(
                    domain=["REGULAR", "EXPRESS"],
                    range=["#69B3E7", "#0072B2"]
                )
            )
            tooltip = [
                alt.Tooltip("Period:N", title="Period"),
                alt.Tooltip("QueueType:N", title="Queue"),
                alt.Tooltip(
                    "Value:Q", title=metric,
                    format=value_format
                ),
                alt.Tooltip("Samples:Q", title="Sample count")
            ]

            if is_count:
                chart = alt.Chart(values).mark_bar().encode(
                    x=x, xOffset="QueueType:N",
                    y=y, color=color, tooltip=tooltip
                )
            else:
                chart = alt.Chart(values).mark_line(
                    point=True
                ).encode(
                    x=x, y=y, color=color,
                    detail="Segment:N",
                    tooltip=tooltip
                )

            st.altair_chart(
                chart.properties(height=270),
                use_container_width=True
            )

    st.caption(
        "Orlando local time. Waiting statistics use boarded visits. "
        "Leaving rate excludes active visits. Missing periods are not zero."
    )


def match_feedback(documents, all_records, attractions, start, end):
    matched = []
    for document in documents:
        if not complete_identity(document):
            continue
        context = document["VisitContext"]
        visit_date = context["VisitDate"]
        if not str(start) <= visit_date <= str(end):
            continue

        stated = context.get("AttractionID")
        if stated and stated not in attractions:
            continue

        personal = [
            row for row in all_records
            if row["AttractionID"] in attractions
            and row["JoinedAt"][:10] == visit_date
            and row["TicketID"] == context["TicketID"]
        ]

        if stated:
            basis = (
                "Explicit project and visit date; hour not established"
            )
        elif personal:
            basis = (
                "Same ticket and visit date; whole-visit background, "
                "not a project-specific or hourly claim"
            )
        else:
            continue

        item = dict(document)
        item["AssociationBasis"] = basis
        item["PersonalQueueContext"] = personal
        matched.append(item)
    return matched


def render_business_feedback(engine, tables=None, dataframe=None):
    st.subheader("Feedback")
    st.caption(
        "Synthetic business feedback. Guest and order are derived from "
        "the admission ticket. A queue-visit link is not required."
    )

    t = database_tables(engine)
    ticket, line, guest = [
        t[name] for name in ["AdmissionTicket", "OrderLine", "Guest"]
    ]
    statement = (
        select(
            ticket,
            line.c.OrderID,
            guest.c.Fname,
            guest.c.Lname
        )
        .join(line, line.c.OrderLineID == ticket.c.OrderLineID)
        .join(guest, guest.c.GuestID == ticket.c.HolderGuestID)
        .order_by(ticket.c.TicketID)
    )
    with engine.connect() as connection:
        ticket_map = {
            row["TicketID"]: dict(row)
            for row in connection.execute(statement).mappings()
        }
        attractions = {
            row.AttractionID: row.AttractionName
            for row in connection.execute(select(t["Attraction"]))
        }

    if not ticket_map:
        st.info("Create a valid admission ticket first.")
        return

    selected_ticket = st.selectbox(
        "Admission ticket",
        list(ticket_map),
        format_func=lambda key:
            f"{key} — {ticket_map[key]['Fname']} "
            f"{ticket_map[key]['Lname']}"
    )
    identity = ticket_map[selected_ticket]
    st.caption(
        f"Guest: {identity['HolderGuestID']} | "
        f"Order: {identity['OrderID']}"
    )
    visit_date = st.date_input(
        "Visit date",
        value=identity["ValidFrom"],
        key=f"business_visit_{selected_ticket}"
    )
    scope = st.radio(
        "Feedback scope", ["Whole visit", "Specific attraction"],
        horizontal=True
    )
    attraction_id = st.selectbox(
        "Attraction", list(attractions),
        format_func=lambda key: attractions[key]
    ) if scope == "Specific attraction" else None

    with st.form("identified_business_feedback", clear_on_submit=True):
        body = st.text_area("Feedback text", max_chars=5000)
        save = st.form_submit_button("Save feedback")

    if save:
        try:
            if not body.strip():
                raise ValueError("Enter feedback text.")
            if not identity["ValidFrom"] <= visit_date <= identity["ValidThrough"]:
                raise ValueError("Visit date is outside ticket validity.")
            if visit_date > local_now().date():
                raise ValueError("Visit date cannot be in the future.")

            document_id, now = str(uuid4()), local_now()
            with Session(engine) as session, session.begin():
                session.add(FeedbackDocument(
                    DocumentID=document_id,
                    OriginalFeedbackID=None,
                    QueueVisitID=None,
                    Body=body.strip(),
                    Source="Part IV synthetic business feedback",
                    CreatedAt=now, UpdatedAt=now
                ))
                session.flush()
                session.add(FeedbackContext(
                    DocumentID=document_id,
                    GuestID=identity["HolderGuestID"],
                    TicketID=selected_ticket,
                    OrderID=identity["OrderID"],
                    AttractionID=attraction_id,
                    VisitDate=visit_date,
                    Scope=(
                        "ATTRACTION" if attraction_id else "WHOLE_VISIT"
                    ),
                    ContextSource="Ticket-derived business context"
                ))
            st.success("Feedback saved. The worker will detect the change.")
        except ValueError as error:
            st.error(str(error))
        except Exception:
            st.error("Unable to save feedback; transaction rolled back.")

    documents, _ = load_feedback(engine)
    normal = [
        document for document in documents
        if complete_identity(document)
    ]
    historical = [
        document for document in documents
        if not complete_identity(document)
    ]

    st.metric("Identified business feedback", len(normal))
    if normal:
        st.dataframe(
            pd.DataFrame([
                {
                    "GuestID": d["VisitContext"]["GuestID"],
                    "TicketID": d["VisitContext"]["TicketID"],
                    "OrderID": d["VisitContext"]["OrderID"],
                    "VisitDate": d["VisitContext"]["VisitDate"],
                    "Scope": d["VisitContext"]["Scope"],
                    "Attraction": attractions.get(
                        d["VisitContext"].get("AttractionID"),
                        "Whole visit"
                    ),
                    "Text": d["Text"]
                } for d in normal
            ]),
            use_container_width=True, hide_index=True
        )
    with st.expander(
        f"Historical / training records ({len(historical)})"
    ):
        st.caption(
            "These texts are retained for model training and provenance. "
            "Missing identities are not fabricated."
        )
        if historical:
            st.dataframe(
                pd.DataFrame(historical)[
                    ["OriginalFeedbackID", "Source", "Text"]
                ].fillna("Not recorded"),
                use_container_width=True, hide_index=True
            )


def render_improvement(engine):
    from tasks_page import (
        ImprovementTask, OperationalTaskEvidence, TaskEvent
    )

    st.markdown("#### Cross-check feedback and operational evidence")
    all_records = load_queue_data(engine)
    documents, latest = load_feedback(engine)

    business = [
        document for document in documents
        if complete_identity(document)
    ]
    model_docs = {}
    assignments = {}
    keywords = {}
    if latest:
        model_docs = {
            row["DocumentID"]: row
            for row in json.loads(latest.SnapshotJSON)
        }
        results = json.loads(latest.ResultsJSON)
        assignments = {
            row["DocumentID"]: row["Cluster"]
            for row in results["assignments"]
        }
        keywords = {
            row["Cluster"]: row["TopTerms"]
            for row in results["summary"]
        }

    names = {
        row["AttractionID"]: row["AttractionName"]
        for row in all_records
    }
    if not names:
        st.info("No operational records available.")
        return

    entry = st.radio(
        "Start from", ["Operational data", "Feedback"],
        horizontal=True
    )
    initial = None
    if entry == "Feedback" and business:
        lookup = {d["DocumentID"]: d for d in business}
        feedback_id = st.selectbox(
            "Business feedback",
            list(lookup),
            format_func=lambda key:
                f"{lookup[key]['VisitContext']['GuestID']} — "
                f"{lookup[key]['Text'][:95]}"
        )
        initial = lookup[feedback_id]
        context = initial["VisitContext"]
        initial_date = date.fromisoformat(context["VisitDate"])
        defaults = (
            [context["AttractionID"]]
            if context.get("AttractionID") in names
            else list(dict.fromkeys(
                row["AttractionID"] for row in all_records
                if row["TicketID"] == context["TicketID"]
                and row["JoinedAt"][:10] == context["VisitDate"]
            ))
        )
        st.write(initial["Text"])
        st.caption(
            f"Guest {context['GuestID']} | "
            f"Ticket {context['TicketID']} | "
            f"Order {context['OrderID']} | "
            f"Visit date {context['VisitDate']}"
        )
        selector_key = initial["DocumentID"]
    else:
        initial_date = date(2026, 11, 14)
        defaults = ["A02"] if "A02" in names else [next(iter(names))]
        selector_key = "data"

    selected_projects = st.multiselect(
        "Attractions to display",
        list(names), default=defaults,
        format_func=lambda key: names[key],
        key=f"review_projects_{selector_key}"
    )
    left, right = st.columns(2)
    start = left.date_input(
        "From visit date", initial_date,
        key=f"review_start_{selector_key}"
    )
    end = right.date_input(
        "Through visit date", initial_date,
        key=f"review_end_{selector_key}"
    )
    aggregation = st.radio(
        "Chart aggregation", ["Hourly", "Daily"], horizontal=True
    )
    metrics = st.multiselect(
        "Operational metrics to display",
        METRICS,
        default=["Median waiting time", "Leaving rate"]
    )
    hours = st.slider("Queue-entry hours", 0, 24, (0, 24))
    if not selected_projects or not metrics:
        st.info("Select at least one attraction and metric.")
        return
    if start > end or hours[0] >= hours[1]:
        st.error("Select a valid date and hour range.")
        return

    day_records = [
        row for row in all_records
        if row["AttractionID"] in selected_projects
        and str(start) <= row["JoinedAt"][:10] <= str(end)
    ]
    chart_records = [
        row for row in day_records
        if hours[0] <= datetime.fromisoformat(
            row["JoinedAt"]
        ).hour < hours[1]
    ]

    related = match_feedback(
        business, all_records, selected_projects, start, end
    )
    st.caption(
        "Operational hour filters do not assign whole-day comments "
        "to those hours. Feedback is matched by visit date, explicit "
        "attraction or the ticket's recorded visit background."
    )

    charts, comments = st.columns([1.2, 1])
    with charts:
        st.markdown("**Selected operational charts**")
        show_selected_charts(chart_records, metrics, aggregation)
        with st.expander("Operational record details"):
            st.dataframe(
                pd.DataFrame(chart_records),
                use_container_width=True, hide_index=True
            )

    related_map = {
        document["DocumentID"]: document for document in related
    }
    with comments:
        st.markdown("**Related feedback and model topics**")
        st.caption(
            f"{len(related)} identified business comments. "
            "Training-only records are excluded from this review."
        )

        def processed(document):
            original = {
                key: value for key, value in document.items()
                if key not in [
                    "AssociationBasis", "PersonalQueueContext"
                ]
            }
            return model_docs.get(document["DocumentID"]) == original

        topic_counts = {}
        for document in related:
            cluster = (
                assignments.get(document["DocumentID"])
                if processed(document) else "PENDING"
            )
            topic_counts[cluster] = topic_counts.get(cluster, 0) + 1

        topics = ["ALL"] + sorted(
            [key for key in topic_counts if isinstance(key, int)]
        )
        if "PENDING" in topic_counts:
            topics.append("PENDING")

        def topic_label(value):
            if value == "ALL":
                return f"All related topics — {len(related)} records"
            if value == "PENDING":
                return (
                    "Pending model processing — "
                    f"{topic_counts[value]} records"
                )
            return (
                f"Cluster {value} — {keywords.get(value, 'Keywords unavailable')}"
                f" — {topic_counts[value]} related records"
            )

        topic = st.selectbox(
            "Topic keywords and related sample count",
            topics, format_func=topic_label
        )

        visible = [
            document for document in related
            if topic == "ALL"
            or (
                topic == "PENDING" and not processed(document)
            )
            or (
                isinstance(topic, int)
                and processed(document)
                and assignments.get(document["DocumentID"]) == topic
            )
        ]

        if isinstance(topic, int):
            unique_count = len({
                " ".join(document["Text"].lower().split())
                for document in visible
            })
            st.write("Keywords:", keywords.get(topic, "Unavailable"))
            st.caption(
                f"{len(visible)} related records; "
                f"{unique_count} unique texts. "
                "Keywords describe topics, not sentiment."
            )

        if visible:
            visible_map = {
                document["DocumentID"]: document
                for document in visible
            }
            inspect_id = st.selectbox(
                "Read related feedback",
                list(visible_map),
                format_func=lambda key:
                    visible_map[key]["Text"][:100]
            )
            document = visible_map[inspect_id]
            context = document["VisitContext"]
            st.write(document["Text"])
            st.caption(
                f"Guest {context['GuestID']} | "
                f"Ticket {context['TicketID']} | "
                f"Order {context['OrderID']} | "
                f"Visit date {context['VisitDate']}"
            )
            st.info(document["AssociationBasis"])
            with st.expander("Related personal record details"):
                st.dataframe(
                    pd.DataFrame(
                        document["PersonalQueueContext"]
                    ),
                    use_container_width=True, hide_index=True
                )
        else:
            st.info(
                "No feedback at this topic or association level. "
                "Data-only investigation is still possible."
            )

    if not chart_records:
        st.info("No operational records to save for this scope.")
        return

    st.markdown("#### Record the cross-check and create a task")
    with st.form(
        f"review_task_{selector_key}_{start}_{end}"
    ):
        selected_feedback = st.multiselect(
            "Feedback evidence (optional)",
            list(related_map),
            format_func=lambda key:
                related_map[key]["Text"][:110]
        )
        finding = st.selectbox(
            "Human review finding",
            [
                "Needs investigation",
                "Text and data broadly consistent",
                "Text and data differ / context uncertain",
                "Insufficient evidence"
            ]
        )
        title = st.text_input("Task title", max_chars=200)
        owner = st.text_input("Responsible team", max_chars=100)
        rationale = st.text_area(
            "What agrees, what differs, and what is still unknown?",
            max_chars=5000
        )
        action = st.text_area("Next action", max_chars=5000)
        save = st.form_submit_button(
            "Save evidence and create improvement task"
        )

    if save:
        try:
            if not all(
                value.strip()
                for value in [title, owner, rationale, action]
            ):
                raise ValueError("Complete all task fields.")

            feedback = [
                related_map[key] for key in selected_feedback
            ]
            for document in feedback:
                original = {
                    key: value for key, value in document.items()
                    if key not in [
                        "AssociationBasis", "PersonalQueueContext"
                    ]
                }
                if model_docs.get(document["DocumentID"]) != original:
                    raise ValueError(
                        "Selected feedback is still awaiting model "
                        "processing. Wait and refresh."
                    )

            now, task_id = local_now(), str(uuid4())
            evidence = {
                "SchemaVersion": 4,
                "CapturedAt": now.isoformat(),
                "Filters": {
                    "AttractionID": (
                        selected_projects[0]
                        if len(selected_projects) == 1
                        else ", ".join(selected_projects)
                    ),
                    "From": str(start),
                    "Through": str(end),
                    "EntryHours": list(hours)
                },
                "Metrics": summarize_records(chart_records),
                "Records": chart_records,
                "ChartReview": {
                    "Metrics": metrics,
                    "Aggregation": aggregation,
                    "Finding": finding,
                    "AssociationPolicy": (
                        "Visit-date and project / ticket background. "
                        "No inferred hourly feedback attribution."
                    )
                }
            }

            with Session(engine) as session, session.begin():
                session.add(ImprovementTask(
                    TaskID=task_id,
                    ModelVersionID=(
                        latest.VersionID if feedback else None
                    ),
                    ClusterID=None,
                    Title=title.strip(),
                    Owner=owner.strip(),
                    Rationale=rationale.strip(),
                    ActionPlan=action.strip(),
                    EvidenceJSON=json.dumps(
                        feedback, ensure_ascii=False
                    ),
                    Status="OPEN", Revision=1,
                    CreatedAt=now, UpdatedAt=now
                ))
                session.flush()
                session.add(OperationalTaskEvidence(
                    TaskID=task_id,
                    SnapshotJSON=json.dumps(
                        evidence, ensure_ascii=False,
                        allow_nan=False
                    )
                ))
                session.add(TaskEvent(
                    EventID=str(uuid4()),
                    TaskID=task_id,
                    Status="OPEN",
                    Note="Task created after cross-check: " + finding,
                    RecordedAt=now
                ))
            st.success("Task saved with charts and evidence snapshots.")
        except ValueError as error:
            st.error(str(error))
        except Exception:
            st.error("Unable to save task; transaction rolled back.")


def show_topic_feedback(selected):
    if "VisitContext" not in selected:
        st.dataframe(
            selected[["Source", "Text"]],
            use_container_width=True, hide_index=True
        )
        return

    normal = []
    training = []
    for row in selected.to_dict("records"):
        context = (
            row.get("VisitContext")
            if isinstance(row.get("VisitContext"), dict) else {}
        )
        if all(
            context.get(key)
            for key in ["GuestID", "TicketID", "OrderID", "VisitDate"]
        ):
            normal.append({
                "GuestID": context["GuestID"],
                "TicketID": context["TicketID"],
                "OrderID": context["OrderID"],
                "VisitDate": context["VisitDate"],
                "Text": row["Text"]
            })
        else:
            training.append({
                "Source": row["Source"], "Text": row["Text"]
            })

    st.caption(f"Identified business records: {len(normal)}")
    if normal:
        st.dataframe(
            pd.DataFrame(normal),
            use_container_width=True, hide_index=True
        )
    with st.expander(
        f"Historical / training texts ({len(training)})"
    ):
        if training:
            st.dataframe(
                pd.DataFrame(training),
                use_container_width=True, hide_index=True
            )


def seed_business_feedback():
    engine = make_engine()
    records = load_queue_data(engine)
    groups = {}
    for row in records:
        if row["BoardedAt"]:
            key = (row["AttractionID"], row["JoinedAt"][:10])
            groups.setdefault(key, []).append(row)

    def wait_minutes(row):
        return (
            datetime.fromisoformat(row["BoardedAt"])
            - datetime.fromisoformat(row["JoinedAt"])
        ).total_seconds() / 60

    added = 0
    with Session(engine) as session, session.begin():
        for (attraction_id, visit), rows in sorted(groups.items()):
            regular = [
                row for row in rows
                if row["QueueType"] == "REGULAR"
            ]
            express = [
                row for row in rows
                if row["QueueType"] == "EXPRESS"
            ]
            choices = [
                ("waiting", max(regular or rows, key=wait_minutes)),
                ("experience", min(express or rows, key=wait_minutes))
            ]
            for scenario, row in choices:
                document_id = str(uuid5(
                    NAMESPACE_URL,
                    f"orlando-business-feedback-v1/"
                    f"{attraction_id}/{visit}/{scenario}"
                ))
                if session.get(FeedbackDocument, document_id):
                    continue

                name = row["AttractionName"]
                if scenario == "waiting":
                    body = (
                        f"During our visit to {name}, the regular queue "
                        "felt long. Clearer information about waiting "
                        "and delays would have helped."
                    )
                else:
                    body = (
                        f"We enjoyed {name} during our visit. "
                        "Access felt convenient, although clearer "
                        "entrance signs would make navigation easier."
                    )

                now = local_now()
                session.add(FeedbackDocument(
                    DocumentID=document_id,
                    OriginalFeedbackID=None,
                    QueueVisitID=None,
                    Body=body,
                    Source="Part IV constructed business feedback",
                    CreatedAt=now, UpdatedAt=now
                ))
                session.flush()
                session.add(FeedbackContext(
                    DocumentID=document_id,
                    GuestID=row["GuestID"],
                    TicketID=row["TicketID"],
                    OrderID=row["OrderID"],
                    AttractionID=attraction_id,
                    VisitDate=date.fromisoformat(visit),
                    Scope="ATTRACTION",
                    ContextSource="Constructed identified visit context"
                ))
                added += 1

    engine.dispose()
    print("Identified synthetic business feedback added:", added)
    print("Existing feedback and queue records preserved.")
    print("No new feedback was linked to a specific QueueVisitID.")
    print("Comments are constructed examples, not measured guest opinions.")


if __name__ == "__main__":
    import sys
    if "--seed" in sys.argv:
        seed_business_feedback()
