"""Repeated progress updates and stage reviews, with transactional audit history."""
import json
from uuid import uuid4
import streamlit as st
from sqlalchemy import String, DateTime, ForeignKey, select
from sqlalchemy.dialects.mysql import LONGTEXT, LONGBLOB
from sqlalchemy.orm import Mapped, mapped_column, Session
from feedback_worker import Base
from feedback_page import local_now
from tasks_page import ImprovementTask, TaskEvent


class StageSubmission(Base):
    __tablename__ = "TaskStageSubmission"
    SubmissionID: Mapped[str] = mapped_column(String(36), primary_key=True)
    TaskID: Mapped[str] = mapped_column(ForeignKey("ImprovementTask.TaskID"), index=True)
    Stage: Mapped[str] = mapped_column(String(200))
    SubmittedBy: Mapped[str] = mapped_column(String(100))
    Note: Mapped[str] = mapped_column(LONGTEXT)
    Materials: Mapped[str] = mapped_column(LONGTEXT)
    Filename: Mapped[str | None] = mapped_column(String(255))
    FileData: Mapped[bytes | None] = mapped_column(LONGBLOB, deferred=True)
    State: Mapped[str] = mapped_column(String(30))
    Reviewer: Mapped[str | None] = mapped_column(String(100))
    ReviewNote: Mapped[str | None] = mapped_column(LONGTEXT)
    SubmittedAt: Mapped[object] = mapped_column(DateTime)
    ReviewedAt: Mapped[object | None] = mapped_column(DateTime)


def apply_update(engine, task_id, revision, operation, actor, stage, note,
                 materials="", upload=None, submission_id=None, decision=None):
    if not actor.strip() or not note.strip():
        raise ValueError("Enter your name and a note.")
    if operation in ("Add progress update", "Submit for review") and not stage.strip():
        raise ValueError("Enter a stage or milestone.")
    if upload and len(upload[1]) > 10 * 1024 * 1024:
        raise ValueError("Attachments must be 10 MB or smaller.")
    with Session(engine) as session, session.begin():
        task = session.scalar(select(ImprovementTask).where(
            ImprovementTask.TaskID == task_id).with_for_update())
        if task is None or task.Revision != revision:
            raise ValueError("Task changed. Refresh before submitting again.")
        if task.Status == "COMPLETED":
            raise ValueError("Completed tasks are read-only.")
        detail = {"Operation": operation, "Actor": actor.strip(), "Stage": stage.strip(),
                  "Note": note.strip(), "Materials": materials.strip()}
        if operation in ("Add progress update", "Submit for review"):
            if task.Status == "PENDING_REVIEW":
                raise ValueError("Review the pending submission before adding another update.")
            submission_id = str(uuid4())
            session.add(StageSubmission(
                SubmissionID=submission_id, TaskID=task_id, Stage=stage.strip(),
                SubmittedBy=actor.strip(), Note=note.strip(), Materials=materials.strip(),
                Filename=upload[0] if upload else None, FileData=upload[1] if upload else None,
                State="PENDING_REVIEW" if operation == "Submit for review" else "PROGRESS",
                SubmittedAt=local_now()))
            task.Status = "PENDING_REVIEW" if operation == "Submit for review" else "IN_PROGRESS"
        elif operation == "Review submission":
            submission = session.scalar(select(StageSubmission).where(
                StageSubmission.SubmissionID == submission_id,
                StageSubmission.TaskID == task_id).with_for_update())
            if task.Status != "PENDING_REVIEW" or not submission or submission.State != "PENDING_REVIEW":
                raise ValueError("This submission is no longer pending review.")
            if submission.SubmittedBy.casefold() == actor.strip().casefold():
                raise ValueError("Use a different reviewer from the submitter.")
            states = {"Approve stage and continue": "APPROVED",
                      "Request changes": "CHANGES_REQUESTED",
                      "Approve final completion": "FINAL_APPROVED"}
            if decision not in states:
                raise ValueError("Select a review decision.")
            submission.State = states[decision]
            submission.Reviewer = actor.strip()
            submission.ReviewNote = note.strip()
            submission.ReviewedAt = local_now()
            task.Status = "COMPLETED" if decision == "Approve final completion" else "IN_PROGRESS"
            detail["Decision"] = decision
            detail["Stage"] = submission.Stage
        else:
            raise ValueError("Unknown operation.")
        detail["SubmissionID"] = submission_id
        task.Revision += 1
        task.UpdatedAt = local_now()
        session.add(TaskEvent(EventID=str(uuid4()), TaskID=task_id,
            Status=task.Status, Note=json.dumps(detail), RecordedAt=task.UpdatedAt))


def render_task_progress(engine, task):
    st.markdown("#### Progress and stage reviews")
    st.caption("Names are demonstration labels, not authenticated accounts. Each update and review is retained.")
    with Session(engine) as session:
        submissions = session.scalars(select(StageSubmission).where(
            StageSubmission.TaskID == task.TaskID).order_by(StageSubmission.SubmittedAt,
            StageSubmission.SubmissionID)).all()
    pending = [s for s in submissions if s.State == "PENDING_REVIEW"]
    if task.Status != "COMPLETED":
        if pending:
            selected = st.selectbox("Submission to review", [s.SubmissionID for s in pending],
                format_func=lambda v: next(s.Stage for s in pending if s.SubmissionID == v))
            with st.form(f"review_{task.TaskID}_{task.Revision}"):
                left, right = st.columns(2)
                actor = left.text_input("Reviewer")
                decision = right.selectbox("Review decision", ["Approve stage and continue",
                    "Request changes", "Approve final completion"])
                note = st.text_area("Review comments", max_chars=5000)
                save = st.form_submit_button("Save review")
            if save:
                try:
                    apply_update(engine, task.TaskID, task.Revision, "Review submission",
                        actor, "", note, submission_id=selected, decision=decision)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        else:
            with st.form(f"stage_{task.TaskID}_{task.Revision}", clear_on_submit=False):
                operation = st.radio("Update type", ["Add progress update", "Submit for review"], horizontal=True)
                left, right = st.columns(2)
                stage = left.text_input("Stage / milestone", max_chars=200)
                actor = right.text_input("Submitted by", max_chars=100)
                note = st.text_area("Progress / submission note", max_chars=5000, height=110)
                with st.expander("Add supporting materials (optional)"):
                    materials = st.text_area("Material references / links", max_chars=5000, height=80)
                    uploaded = st.file_uploader("Supporting material (up to 10 MB)",
                        type=["pdf", "csv", "txt", "png", "jpg", "jpeg", "docx", "xlsx"])
                save = st.form_submit_button("Save update")
            if save:
                try:
                    attachment = (uploaded.name, uploaded.getvalue()) if uploaded else None
                    apply_update(engine, task.TaskID, task.Revision, operation, actor,
                                 stage, note, materials, attachment)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    else:
        st.success("Final completion approved. Records are retained below.")
    with Session(engine) as session:
        rows = session.execute(select(TaskEvent.RecordedAt, TaskEvent.Status, TaskEvent.Note)
            .where(TaskEvent.TaskID == task.TaskID)
            .order_by(TaskEvent.RecordedAt, TaskEvent.EventID)).all()
    st.markdown("#### Task history")
    expanded = st.checkbox("Expand all details", value=True,
                           key=f"expand_history_{task.TaskID}")
    submission_map = {item.SubmissionID: item for item in submissions}
    for index, (recorded_at, status, raw_note) in enumerate(rows, 1):
        detail = parse_event_note(raw_note)
        title = detail.get("Operation", "Task update")
        stage = detail.get("Stage", "")
        label = f"{index}. {title} — {stage + ' — ' if stage else ''}{status}"
        with st.expander(label, expanded=expanded):
            st.caption(f"Recorded at: {recorded_at}")
            if detail.get("Actor"):
                st.write("Recorded by:", detail["Actor"])
            if detail.get("Decision"):
                st.write("Review decision:", detail["Decision"])
            st.markdown(escape_display_text(detail.get("Note", "")))
            if detail.get("Materials"):
                st.write("Material references:")
                st.markdown(escape_display_text(detail["Materials"]))
            item = submission_map.get(detail.get("SubmissionID"))
            if item and item.Filename and title != "Review submission":
                with Session(engine) as session:
                    blob = session.scalar(select(StageSubmission.FileData).where(
                        StageSubmission.SubmissionID == item.SubmissionID))
                st.download_button("Download supporting material", blob,
                    file_name=item.Filename, key=f"material_{task.TaskID}_{index}")


def parse_event_note(raw_note):
    """Keep legacy plain notes readable alongside structured audit events."""
    try:
        value = json.loads(raw_note)
    except (ValueError, TypeError):
        value = None
    if isinstance(value, dict) and isinstance(value.get("Note"), str):
        return value
    return {"Note": str(raw_note or "")}


def escape_display_text(value):
    """Render user text as wrapping prose without Markdown formatting injection."""
    import re
    return re.sub(r"([\\`*_{}\[\]()<>#+.!|~-])", r"\\\1", str(value)).replace("\n", "  \n")
