# Orlando Theme Park Operations

Yutong Liu — NYU Database Systems, CSCI-GA.2433-001, Part IV.

This local application combines queue records and visitor feedback to support operational analysis, issue review and improvement-task tracking. It extends the earlier ticketing database and reuses the Part III TF-IDF and K-means model. Demonstration records are synthetic.

This README explains how to run and check the application. Business requirements, system design, screenshots, query optimization and the final reference architecture are documented in [the Word report](Liu_final-project_fa26.docx).

## 1. Files

| File or directory | Purpose |
| --- | --- |
| `app.py` | Streamlit administrator application |
| `feedback_worker.py` | Source-change checks, retraining and model-version storage |
| `admin_workflow.py` | Administrator pages, issue reviews and task creation |
| `improvement_view.py`, `operational_evidence.py` | Operational metrics, charts and feedback association |
| `feedback_page.py`, `feedback_context.py` | Feedback records, visit context and provenance |
| `tasks_page.py`, `task_progress.py` | Task records, repeated updates, stage submissions, attachments and reviews |
| `requirements.txt` | Tested Python dependency versions |
| `sql/orlando_p4_current.sql` | Full Part IV database snapshot, including models and saved workflow records |
| `ml/part3_baseline/` | Part III corpus, training code and trusted model artifacts used by the worker |
| `diagrams/` | Editable draw.io diagrams and exported figures |
| `evidence/` | Recorded verification material |
| `scripts/` | Optional maintenance and data-generation tools; not needed for normal startup |
| `Liu_final-project_fa26.docx` | Final Part IV report |

The remaining `analytics_page.py` is a historical helper, not a page used by the current administrator navigation.

## 2. Requirements and installation

Tested with **Python 3.12.7** and **MySQL 8.4**. Run all commands from this directory, which contains `app.py`.

```bash
python -m pip install -r requirements.txt
```

The application database name is fixed to **orlando_p4**. Connection settings are read from `DB_HOST`, `DB_PORT`, `DB_USER` and `DB_PASSWORD`. Setting `DB_NAME` does not change the database used by this version.

Configure these variables in both the application and worker terminals:

```bash
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
read -s DB_PASSWORD
export DB_PASSWORD
```

After `read`, enter your MySQL password and press Enter. Without environment variables, the defaults are `127.0.0.1:3306`, user `root`, and an empty password. Credentials should not be committed to GitHub.

## 3. Restore the database

Use `sql/orlando_p4_current.sql` for normal reproduction. The earlier baseline SQL does not contain the complete Part IV state.

On a new environment, create the database first:

```bash
mysql --protocol=TCP -h 127.0.0.1 -P 3306 -u root -p \
  -e "CREATE DATABASE orlando_p4 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
```

This command intentionally fails if the database already exists. Import only after successful creation; the SQL snapshot can replace tables, so do not import it over a working database without a backup.

```bash
mysql --protocol=TCP -h 127.0.0.1 -P 3306 -u root -p orlando_p4 \
  < sql/orlando_p4_current.sql
```

Adjust the host, port and user in these MySQL commands if your connection differs. On the author's Mac, the MySQL clients are under `/opt/homebrew/opt/mysql@8.4/bin/`; add that directory to PATH if `mysql` is not found.

The full snapshot already includes all 26 tables. No migration or seed script is required after restoration. It also contains serialized models, so use only trusted project files.

## 4. Start the application and worker

In the first terminal:

```bash
python -m streamlit run app.py --server.address 127.0.0.1
```

Open <http://127.0.0.1:8501>.

In a second terminal, from the same directory and with the same database settings:

```bash
python feedback_worker.py
```

The worker checks feedback and visit context every ten seconds. It skips unchanged input and saves a new model version after successful retraining. To perform one check and exit:

```bash
python feedback_worker.py --once
```

Use Control+C to stop either process. Saved data remains in MySQL. Refresh or interact with the application to retrieve new results; updates are not pushed automatically to the browser.

## 5. Quick walkthrough

| Page | What to check |
| --- | --- |
| Overview | Parks, attractions, record totals and latest published model |
| Tickets | Read-only admission-ticket records |
| Operations Analysis | Attraction/date/hour filters, waiting-time charts and raw queue records |
| Feedback | Identified business feedback and historical training records |
| Feedback Insights | Model-version-specific topic keywords and associated comments |
| Issue Review | Supporting evidence, conflicting evidence, unknowns and a saved conclusion |
| Improvement | Task ownership, due date, progress updates, stage materials and review history |

1. In **Operations Analysis**, select **Space Flight**, November 18, 2026, and display median and P90 waiting times. Compare November 17–19 for context.
2. Select **Review this operational issue**. Check the related comments and their association basis. Save a review with supporting evidence, conflicting evidence and unknowns. Reviews marked `Action needed` or `Further investigation` can be used to create tasks.
3. In **Improvement**, select an eligible saved review and enter a title, responsible team, due date and action plan.
4. Add progress updates or submit a milestone for review. An optional attachment can be up to **10 MB**.
5. Use a different reviewer name to request changes, approve the stage and continue, or approve final completion. Names are demonstration labels, not authenticated accounts.

Progress updates may be repeated. Stage submission sets `PENDING_REVIEW`; requested changes and intermediate approval return the task to `IN_PROGRESS`. Only final approval sets `COMPLETED`. Saved reviews and task evidence retain their original snapshots and model versions.

The alternative route starts in **Feedback Insights**: inspect a topic and select **Review this feedback topic**.

## 6. Data and useful checks

The saved December 18 checkpoint contains:

| Item | Recorded value |
| --- | --- |
| Parks / attractions | 2 / 6 |
| Queue visits | 7,912 |
| Feedback documents / identified business feedback | 173 / 132 |
| Latest model | Version 7; 55 unique texts, 458 features, 5 clusters |
| Silhouette score | Approximately 0.0529 |
| Issue reviews / tasks | 1 / 2; both tasks remain `IN_PROGRESS` |

These values can change after new records or workflow actions are saved. The main operational batch covers **November 14–20, 2026**.

Useful checks:

- **Sparse data and no related feedback:** select **Jungle Ride (A06), November 21, 2026**. The fixture contains two boarded visits, one left visit and one active visit. Leaving rate is `1 / (2 + 1) = 33.3%`.
- **No operational records:** select **Space Flight, November 22, 2026**. The application displays an empty-state message.
- **Unchanged source:** run the worker with `--once` after restoration. If the source matches the latest model snapshot, the log reports that training was skipped.
- **Saved workflow:** inspect the retained Space Flight investigation to see repeated updates, supporting material, requested changes, resubmission and intermediate approval.

All seven pages loaded without exceptions during the final application check. The SQL snapshot was previously restored into an isolated database and compared across all 26 tables, including model binaries and saved task material. Recorded restoration evidence is included in `evidence/restore_validation.json`. The final report summarizes the validation and query plans.

## 7. Interpretation and limitations

Waiting time is measured from queue entry to boarding. Median and P90 use boarded visits only. Leaving rate is `Left / (Boarded + Left)`; active visits are excluded. Missing periods are not zero observations, and small groups should be interpreted with their sample counts.

Feedback is associated by visit date and known attraction or itinerary context. Whole-visit comments are background evidence, not claims about a particular queue-entry hour. K-means topics support exploration; they are not sentiment labels or proof of a cause.

This is a local coursework prototype. Live collection devices, real payments and authenticated accounts are not connected. Other limits include weak clustering, English-oriented text processing, manual browser refresh, Python-side queue filtering, and no prominent small-sample warning. Some charts can retain an Express legend even when that series has no observations. Task completion records workflow progress, not a measured improvement in park performance.

## 8. Report and submission

GitHub: <https://github.com/Yutong41319/Liu_final-project_fa26>

