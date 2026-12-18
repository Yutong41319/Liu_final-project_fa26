import altair as alt
from datetime import datetime, time, timedelta

import pandas as pd
import streamlit as st
from sqlalchemy import select, func
from sqlalchemy.orm import Session



def _open_operational_task(selected, start, end, hours):
    st.session_state["ops_task_filters"] = {
        "AttractionID": selected, "From": start, "Through": end,
        "EntryHours": list(hours)
    }
    for key in ["task_ops_attraction", "task_ops_start", "task_ops_end", "task_ops_hours"]:
        st.session_state.pop(key, None)
    st.session_state["task_evidence_mode"] = "Operations only"
    st.session_state["page_nav"] = "Improvement tasks"


def render_analytics_page(engine, tables, dataframe):
    Queue = tables["QueueVisit"]
    Attraction = tables["Attraction"]
    Park = tables["Park"]

    st.subheader("Queue analytics")
    st.caption("Batch demo: simulated visitors and waiting times. Patterns reflect generator assumptions, not measured park performance.")
    st.caption(
        "Synthetic demonstration data · Orlando local time · "
        "Waiting time ends at boarding, not at the end of the ride."
    )

    with Session(engine) as session:
        attractions = session.execute(
            select(
                Attraction.AttractionID,
                Attraction.AttractionName,
                Park.ParkName
            )
            .join(Park, Park.ParkID == Attraction.ParkID)
            .order_by(Attraction.AttractionID)
        ).all()
        first_date, last_date = session.execute(
            select(func.min(Queue.JoinedAt), func.max(Queue.JoinedAt))
        ).one()

    if first_date is None:
        st.info("No queue visits yet. Record a visit in Queue operations.")
        return

    names = {
        row.AttractionID:
        f"{row.AttractionID} — {row.AttractionName} ({row.ParkName})"
        for row in attractions
    }

    left, right = st.columns(2)
    with left:
        selected = st.selectbox(
            "Attraction",
            ["ALL"] + list(names),
            format_func=lambda x: "All attractions" if x == "ALL" else names[x]
        )
        start_date = st.date_input("From date", value=first_date.date())
    with right:
        end_date = st.date_input("Through date", value=last_date.date())
        hours = st.slider(
            "Queue entry hour range", 0, 24, (0, 24),
            help="Filters visits by their queue entry hour."
        )

    if start_date > end_date:
        st.error("From date must not be after Through date.")
        return
    if hours[0] == hours[1]:
        st.info("Select a non-empty hour range.")
        return

    statement = (
        select(
            Queue.QueueVisitID,
            Queue.AttractionID,
            Attraction.AttractionName,
            Queue.QueueType,
            Queue.JoinedAt,
            Queue.BoardedAt,
            Queue.LeftAt,
            Queue.DataSource
        )
        .join(Attraction, Attraction.AttractionID == Queue.AttractionID)
        .where(
            Queue.JoinedAt >= datetime.combine(start_date, time.min),
            Queue.JoinedAt < datetime.combine(
                end_date + timedelta(days=1), time.min
            )
        )
    )
    if selected != "ALL":
        statement = statement.where(Queue.AttractionID == selected)

    with Session(engine) as session:
        df = dataframe(session, statement)

    if df.empty:
        st.info("No visits match these filters.")
        return

    for column in ["JoinedAt", "BoardedAt", "LeftAt"]:
        df[column] = pd.to_datetime(df[column])

    entry_hours = df["JoinedAt"].dt.hour
    df = df[
        (entry_hours >= hours[0]) & (entry_hours < hours[1])
    ].copy()

    if df.empty:
        st.info("No visits match the selected hours.")
        return

    df["Status"] = "QUEUEING"
    df.loc[df["BoardedAt"].notna(), "Status"] = "BOARDED"
    df.loc[df["LeftAt"].notna(), "Status"] = "LEFT"
    df["WaitMinutes"] = (
        df["BoardedAt"] - df["JoinedAt"]
    ).dt.total_seconds() / 60

    boarded = df[df["Status"] == "BOARDED"].copy()
    left_count = int((df["Status"] == "LEFT").sum())
    finished_count = len(boarded) + left_count

    cards = st.columns(4)
    cards[0].metric("Queue visits", len(df))
    cards[1].metric("Boarded", len(boarded))
    cards[2].metric("Still queueing", int((df["Status"] == "QUEUEING").sum()))
    cards[3].metric(
        "Left among finished visits",
        f"{left_count / finished_count:.1%}" if finished_count else "N/A"
    )

    st.button("Create improvement task from these filters",
              on_click=_open_operational_task,
              args=(selected, start_date, end_date, hours))

    st.caption(
        "Visits are selected by queue entry date and hour. "
        "The leaving percentage excludes visits that are still queueing."
    )

    if boarded.empty:
        st.info("No boarding outcomes yet; waiting statistics are unavailable.")
    else:
        summary = (
            boarded.groupby(
                ["AttractionID", "AttractionName", "QueueType"]
            )["WaitMinutes"]
            .agg(
                BoardedSamples="count",
                MedianMinutes="median",
                P90Minutes=lambda values: values.quantile(0.9)
            )
            .reset_index()
        )
        summary[["MedianMinutes", "P90Minutes"]] = summary[
            ["MedianMinutes", "P90Minutes"]
        ].round(2)

        st.markdown("#### Waiting time by attraction and queue")
        st.dataframe(
            summary, use_container_width=True, hide_index=True
        )

        if (summary["BoardedSamples"] < 10).any():
            st.warning(
                "Some groups have fewer than 10 boarded samples. "
                "Their median and P90 are descriptive only; "
                "they do not establish typical performance."
            )

        chart = summary.pivot(
            index="AttractionName",
            columns="QueueType",
            values="MedianMinutes"
        )

        wait_plot = alt.Chart(summary).mark_bar().encode(
            x=alt.X(
                "AttractionName:N",
                title="Attraction",
                axis=alt.Axis(labelAngle=0, labelLimit=220)
            ),
            xOffset=alt.XOffset(
                "QueueType:N", sort=["REGULAR", "EXPRESS"]
            ),
            y=alt.Y(
                "MedianMinutes:Q",
                title="Median waiting time (minutes)",
                scale=alt.Scale(zero=True),
                stack=None
            ),
            color=alt.Color(
                "QueueType:N",
                title="Queue",
                scale=alt.Scale(
                    domain=["REGULAR", "EXPRESS"],
                    range=["#69B3E7", "#0072B2"]
                )
            ),
            tooltip=[
                alt.Tooltip("AttractionName:N", title="Attraction"),
                alt.Tooltip("QueueType:N", title="Queue"),
                alt.Tooltip("BoardedSamples:Q", title="Samples"),
                alt.Tooltip("MedianMinutes:Q", title="Median", format=".2f"),
                alt.Tooltip("P90Minutes:Q", title="P90", format=".2f")
            ]
        ).properties(height=320)

        st.altair_chart(wait_plot, use_container_width=True)


        st.markdown("#### Regular versus Express")
        # Compare within the same attraction AND queue-entry hour.
        boarded["EntryHour"] = boarded["JoinedAt"].dt.floor("h")
        groups = boarded.groupby(
            ["AttractionName", "EntryHour", "QueueType"]
        )["WaitMinutes"]
        medians = groups.median().unstack("QueueType")
        counts = groups.size().unstack("QueueType")

        if {"REGULAR", "EXPRESS"}.issubset(medians.columns):
            comparison = medians.dropna(
                subset=["REGULAR", "EXPRESS"]
            ).copy()
            if not comparison.empty:
                comparison["RegularSamples"] = counts.loc[
                    comparison.index, "REGULAR"
                ]
                comparison["ExpressSamples"] = counts.loc[
                    comparison.index, "EXPRESS"
                ]
                comparison["MedianDifferenceMinutes"] = (
                    comparison["REGULAR"] - comparison["EXPRESS"]
                )
                st.dataframe(
                    comparison.reset_index().round(2),
                    use_container_width=True,
                    hide_index=True
                )
                st.caption(
                    "Difference = regular median minus Express median "
                    "within the same attraction and entry hour. "
                    "This is an observed comparison, not a causal estimate."
                )
            else:
                st.info(
                    "No same-attraction, same-hour groups contain both "
                    "regular and Express boarding records yet."
                )
        else:
            st.info("Both queue types are needed for a comparison.")

        st.markdown("#### Boarding events by hour")
        hourly = (
            boarded.assign(
                BoardingHour=boarded["BoardedAt"].dt.floor("h")
            )
            .groupby(["BoardingHour", "QueueType"])
            .size()
            .unstack(fill_value=0)
        )

        hour_data = (
            hourly.reset_index()
            .melt(
                id_vars="BoardingHour",
                var_name="QueueType",
                value_name="BoardingCount"
            )
        )
        hour_data["HourLabel"] = (
            hour_data["BoardingHour"].dt.strftime("%m/%d %H:00") + "–" + hour_data["BoardingHour"].dt.strftime("%H:59")
        )
        hour_order = (
            hour_data.sort_values("BoardingHour")["HourLabel"]
            .drop_duplicates().tolist()
        )

        hourly_plot = alt.Chart(hour_data).mark_bar().encode(
            x=alt.X(
                "HourLabel:N",
                sort=hour_order,
                title="Boarding hour (Orlando local time)",
                axis=alt.Axis(labelAngle=-45, labelOverlap=False)
            ),
            xOffset=alt.XOffset(
                "QueueType:N", sort=["REGULAR", "EXPRESS"]
            ),
            y=alt.Y(
                "BoardingCount:Q",
                title="Boarding events",
                stack=None,
                scale=alt.Scale(zero=True),
                axis=alt.Axis(tickMinStep=1, format="d")
            ),
            color=alt.Color(
                "QueueType:N",
                title="Queue",
                scale=alt.Scale(
                    domain=["REGULAR", "EXPRESS"],
                    range=["#69B3E7", "#0072B2"]
                )
            ),
            tooltip=[
                alt.Tooltip("HourLabel:N", title="Boarding hour"),
                alt.Tooltip("QueueType:N", title="Queue"),
                alt.Tooltip("BoardingCount:Q", title="Boarding events")
            ]
        ).properties(height=300)

        st.altair_chart(hourly_plot, use_container_width=True)

        st.caption(
            "Boarding counts for the selected queue-entry cohort; "
            "not a measurement of ride capacity."
        )

    with st.expander("Underlying queue records"):
        display = df.sort_values("JoinedAt").copy()
        display["WaitMinutes"] = display["WaitMinutes"].round(2)
        st.dataframe(display, use_container_width=True, hide_index=True)
        st.download_button(
            "Download filtered records",
            display.to_csv(index=False).encode("utf-8"),
            file_name="queue_records.csv",
            mime="text/csv"
        )
