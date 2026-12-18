# Stage progress and review update

Task updates and task status changes are separate. Administrators can add repeated updates with a stage, submitter, note, material references, and an optional attachment (10 MB maximum). Submitting a stage sets PENDING_REVIEW. A different named reviewer can request changes, approve the stage and continue, or approve final completion. Names are demonstration labels, not authenticated identities. Each submission, attachment, review, and task event is retained. No operational improvement is inferred from task completion.

## Install

Back up the existing project. Copy admin_workflow.py, tasks_page.py, task_progress.py, and scripts/migrate_task_progress.py into the corresponding locations. From the project root run:

```bash
PYTHONPATH=. python scripts/migrate_task_progress.py
```

Restart Streamlit. The migration is idempotent and preserves existing tasks. The local database migration has already been applied during validation.

## Validation

Passed repeated progress updates, attachment storage, rejection of same-name self-review, changes requested, stage approval followed by another stage, final approval, and eight retained audit events. The temporary validation task and its records were removed. Existing tasks were preserved.
