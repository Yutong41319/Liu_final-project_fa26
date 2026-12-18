import json
from uuid import uuid4

import pandas as pd
import streamlit as st
from sqlalchemy import (
    String, Integer, DateTime, ForeignKey, CheckConstraint, select
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, Session

from feedback_worker import Base, ModelVersion, make_engine
from feedback_page import local_now


class ImprovementTask(Base):
    __tablename__ = "ImprovementTask"
    __table_args__ = (
        CheckConstraint(
            "Status IN ('OPEN','IN_PROGRESS','PENDING_REVIEW','COMPLETED')",
            name="chk_improvement_status"
        ),
    )

    TaskID: Mapped[str] = mapped_column(String(36), primary_key=True)
    ModelVersionID: Mapped[int | None] = mapped_column(
        ForeignKey("FeedbackModelVersion.VersionID")
    )
    ClusterID: Mapped[int | None] = mapped_column(Integer)
    Title: Mapped[str] = mapped_column(String(200))
    Owner: Mapped[str] = mapped_column(String(100))
    Rationale: Mapped[str] = mapped_column(LONGTEXT)
    ActionPlan: Mapped[str] = mapped_column(LONGTEXT)
    EvidenceJSON: Mapped[str] = mapped_column(LONGTEXT)
    Status: Mapped[str] = mapped_column(String(20))
    Revision: Mapped[int] = mapped_column(Integer, default=1)
    CreatedAt: Mapped[object] = mapped_column(DateTime)
    UpdatedAt: Mapped[object] = mapped_column(DateTime)


class TaskEvent(Base):
    __tablename__ = "ImprovementTaskEvent"

    EventID: Mapped[str] = mapped_column(String(36), primary_key=True)
    TaskID: Mapped[str] = mapped_column(
        ForeignKey("ImprovementTask.TaskID"), index=True
    )
    Status: Mapped[str] = mapped_column(String(20))
    Note: Mapped[str] = mapped_column(LONGTEXT)
    RecordedAt: Mapped[object] = mapped_column(DateTime)



class OperationalTaskEvidence(Base):
    __tablename__ = "OperationalTaskEvidence"
    TaskID: Mapped[str] = mapped_column(
        ForeignKey("ImprovementTask.TaskID"), primary_key=True
    )
    SnapshotJSON: Mapped[str] = mapped_column(LONGTEXT)


def render_tasks_page(engine):
    from operational_evidence import render_create_task, render_saved_evidence
    st.subheader("Improvement tasks")
    st.caption("Human-reviewed tasks based on synthetic operational data, feedback, or both. Owner labels are not authenticated accounts.")
    render_create_task(engine)

    st.markdown("#### Track improvement tasks")
    with Session(engine) as session:
        tasks = session.scalars(
            select(ImprovementTask)
            .order_by(ImprovementTask.CreatedAt.desc())
        ).all()

    if not tasks:
        st.info("No improvement tasks yet.")
        return

    st.dataframe(
        pd.DataFrame([
            {
                "TaskID": row.TaskID,
                "Title": row.Title,
                "Owner": row.Owner,
                "Status": row.Status,
                "ModelVersion": row.ModelVersionID,
                "Evidence": "Operations" if row.ModelVersionID is None else "Feedback / combined",
                "Cluster": row.ClusterID,
                "UpdatedAt": row.UpdatedAt
            }
            for row in tasks
        ]),
        use_container_width=True, hide_index=True
    )
    task_map = {row.TaskID: row for row in tasks}
    task_id = st.selectbox(
        "Review or update task",
        list(task_map),
        format_func=lambda key:
            f"{task_map[key].Title} · {task_map[key].Status} [{key[:8]}]"
    )
    task = task_map[task_id]
    st.write("**Review rationale:**", task.Rationale)
    st.write("**Proposed action:**", task.ActionPlan)
    render_saved_evidence(engine, task)

    transitions = {
        "OPEN": ["IN_PROGRESS"],
        "IN_PROGRESS": ["COMPLETED"],
        "COMPLETED": []
    }
    choices = transitions[task.Status]
    if choices:
        with st.form(f"update_task_{task_id}_{task.Revision}"):
            target = st.selectbox("Next status", choices)
            note = st.text_area(
                "Progress or completion note", max_chars=5000,
                help="Record what was done. Completion alone does not prove impact."
            )
            update = st.form_submit_button("Save progress")

        if update:
            if not note.strip():
                st.error("Enter a progress note.")
            else:
                try:
                    with Session(engine) as session, session.begin():
                        locked = session.scalar(
                            select(ImprovementTask)
                            .where(ImprovementTask.TaskID == task_id)
                            .with_for_update()
                        )
                        if locked.Revision != task.Revision:
                            raise ValueError(
                                "Task changed in another session. Refresh first."
                            )
                        if target not in transitions[locked.Status]:
                            raise ValueError("Invalid status transition.")
                        locked.Status = target
                        locked.Revision += 1
                        locked.UpdatedAt = local_now()
                        session.add(TaskEvent(
                            EventID=str(uuid4()), TaskID=task_id,
                            Status=target, Note=note.strip(),
                            RecordedAt=locked.UpdatedAt
                        ))
                    st.success("Progress saved. Refresh to update the task list.")
                except ValueError as error:
                    st.error(str(error))
                except Exception:
                    st.error("Unable to update task; transaction rolled back.")

    with Session(engine) as session:
        events = session.execute(
            select(
                TaskEvent.RecordedAt, TaskEvent.Status, TaskEvent.Note
            )
            .where(TaskEvent.TaskID == task_id)
            .order_by(TaskEvent.RecordedAt, TaskEvent.EventID)
        ).all()
    st.markdown("#### Task history")
    st.dataframe(
        pd.DataFrame(
            events, columns=["RecordedAt", "Status", "Note"]
        ),
        use_container_width=True, hide_index=True
    )


if __name__ == "__main__":
    engine = make_engine()
    Base.metadata.create_all(engine)
    engine.dispose()
    print("Improvement task tables ready.")
