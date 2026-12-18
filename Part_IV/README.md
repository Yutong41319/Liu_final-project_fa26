# Orlando Theme Park Operations

Yutong Liu — Database Systems final project, Part IV.

## 1. Purpose and current scope

This local prototype supports park operations managers in reviewing queue performance, understanding visitor feedback, verifying potential problems, and tracking improvement actions. It extends the earlier ticketing database and reuses the Part III TF-IDF and K-means approach.

All visitor identities, operational events and feedback in the demonstration are synthetic. Bluetooth devices, scanners, real payments, authenticated visitor accounts and live park feeds are not connected. Queue collection and visitor feedback submission are upstream activities; neither is presented as an administrator data-entry page.

The administrator follows this process:

**Inspect records → Analyze operations or feedback → Review an issue → Create and track an improvement action.**

## 2. Administrator pages

| Page | Purpose and contents |
| --- | --- |
| Overview | Counts, saved-review and open-task totals, parks, attractions, and the latest published model version. A published version does not establish that the worker is currently running. |
| Tickets | Read-only AdmissionTicket records for data-quality checks. |
| Operations Analysis | Selectable attractions, visit dates, queue-entry hours, hourly/daily aggregation, and operational charts. Regular versus Express is displayed as a waiting-time trend. Raw records are available in an expander. |
| Feedback | Read-only identified business feedback, historical/training texts, or original GuestFeedback metadata. There is no visitor submission form in this administrator page. |
| Feedback Insights | Version-specific topic keywords, business-record counts, source feedback and historical training texts. Cluster options include keywords rather than only a numeric ID. |
| Issue Review | Operational summary and related feedback, association basis, supporting and conflicting evidence, unknowns, reviewer and conclusion. It links back to the corresponding analysis charts and saves a frozen review. |
| Improvement | Creates actions from saved reviews, displays the evidence model's cluster keywords, assigns an owner and due date, and records status history. Evidence charts can be opened on demand from the saved snapshot. Existing legacy tasks remain accessible. |

The main analysis charts remain in Operations Analysis. Issue Review is for checking and documenting a problem. Improvement is for executing and tracking the resulting action.

## 3. Requirements and connection

The local application was tested with Python 3.12.7 and MySQL 8.4. Exact Python package versions are recorded in `requirements.txt`.

```bash
python -m pip install -r requirements.txt
```

The active database is **orlando_p4**. `feedback_worker.make_engine()` uses this fixed database name. It reads `DB_HOST`, `DB_PORT`, `DB_USER` and `DB_PASSWORD`; setting a different `DB_NAME` does not redirect the current application.

Defaults match the author's local demonstration: host `127.0.0.1`, port `3306`, user `root`, and an empty password. Configure a password-protected local account through environment variables in each terminal that starts a component:

```bash
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
read -s DB_PASSWORD
export DB_PASSWORD
```

Enter the password interactively after `read`. Do not store credentials in source files or the submitted repository. This prototype is intended for local demonstration, not public deployment.

## 4. Restore and start

### Restore the saved database

The current submission copy includes `sql/orlando_p4_current.sql`, a full export containing business records, feedback, serialized models, version snapshots, reviews and tasks. Use the full export to reproduce the demonstration; the earlier Part III baseline SQL alone does not contain the Part IV state.

Only on a new local environment where `orlando_p4` does not already exist, run the following creation command. It deliberately fails if that database exists. Run the import only after successful creation.

```bash
mysql --protocol=TCP -h 127.0.0.1 -u root -p \
  -e "CREATE DATABASE orlando_p4 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
```

```bash
mysql --protocol=TCP -h 127.0.0.1 -u root -p orlando_p4 \
  < sql/orlando_p4_current.sql
```

On the author's Mac, the clients are installed under `/opt/homebrew/opt/mysql@8.4/bin/`. Use that absolute path if the commands are not on PATH. Model binaries use joblib serialization, so restore and load only trusted project files.

A clean restoration into an isolated local database was verified for all 26 tables, including matching model binaries and saved task evidence. The isolated validation database was then removed; the original development database was retained.

### Start the administrator application

Run from the project directory:

```bash
python -m streamlit run app.py --server.address 127.0.0.1
```

Open `http://127.0.0.1:8501`.

In a second terminal, use the same project directory and database credentials:

```bash
python feedback_worker.py
```

The worker checks feedback every 10 seconds. For one check and exit:

```bash
python feedback_worker.py --once
```

Use Control+C to stop each process. Closing the processes does not remove saved data. Refresh or interact with the web page to retrieve updated results; browser updates are not pushed automatically.

The full SQL export already includes the required tables. `python admin_workflow.py` can create missing review/link tables in an already prepared development database, but it does not reconstruct the original business schema or populate a new database.

## 5. Demonstration data

At this README checkpoint, the database contains:

| Item | Count or scope |
| --- | --- |
| Parks / attractions | 2 / 6 |
| Full-day synthetic queue visits | 7,905 |
| Preserved manual queue visits | 3 |
| Separate validation-only visits | 4 |
| Total queue visits | 7,912 |
| Feedback documents used by the worker | 173 |
| Identified business feedback | 132 |
| Latest published model | Version 7, trained on 173 records and 55 unique texts |
| Latest model selection | k = 5; silhouette approximately 0.0529 |
| Existing issue reviews / improvement tasks | 1 / 2; both tasks are IN_PROGRESS |

These are checkpoint values, not fixed application constants. New source documents, reviews or tasks change the totals.

### Full-day operational batch

The main batch covers **November 14–20, 2026**. Queue entry ranges from **09:00 to 19:59:59**, with outcomes no later than **21:00**. Morning and evening observations are fewer than afternoon observations. Some visitors have a second visit at another attraction in the same park, with non-overlapping queue intervals.

The original 1,400 batch records were updated in place; their ticket and identity references were retained. The three manual test events were preserved. Synthetic congestion and Regular/Express differences are generator assumptions, not measurements of a real park.

The current full-day generator and its summary are stored in `scripts/full_day_refresh/`. With an existing prepared dataset, validate without writing:

```bash
python scripts/full_day_refresh/refresh_full_day_data.py --check-existing
```

The refresh script is designed around the original batch identities; it is not an empty-database bootstrap script. Its `--apply` option changes generated operational records and should be used only for intentional regeneration after backup. Restore the full SQL export for routine reproduction. Do not use the historical `seed_queue_demo.py` to regenerate the current dataset; it represents the earlier two-hour batch.

### Feedback scope and identity

Normal business feedback has GuestID, TicketID, OrderID and VisitDate. Identity and order context are derived from the ticket in the demonstration submission helpers. A comment may concern a **specific attraction** or the **whole visit**. An empty AttractionID is valid for a whole-visit comment; it is not a missing identity.

The refreshed batch adds 42 identified whole-visit comments. They do not claim a specific attraction or queue event, and some are submitted after the visit or on the next day. The source is explicitly marked as constructed synthetic feedback.

The original Part III corpus contains 40 records and 30 normalized unique texts. Historical and incompletely identified texts remain available for provenance and model training, but are not silently given invented identities or treated as identified operational feedback. Their counts therefore differ from the business-feedback count.

### Validation-only day

A separate fixture at **A06, November 21, 2026** contains four Regular visits: two boarded, one left, and one still open. It adds no feedback. Its source is `VALIDATION_ONLY`, and it sits outside the normal November 14–20 demonstration range.

This fixture is intended to test sparse samples, absence of related feedback, an attraction without Express coverage, and an incomplete outcome. It is not evidence of real operating conditions. The leaving fraction is 1 / (2 + 1), or 33.3%, rather than 1 / 4, because open visits are excluded from its denominator.

## 6. Metric and association rules

- Waiting time is BoardedAt minus JoinedAt. It ends at boarding, not ride completion.
- Median and P90 waiting statistics use boarded visits only. Sample counts remain important, particularly in small hourly groups.
- Leaving rate is Left / (Boarded + Left). Still-open visits are excluded.
- Date and hour controls select a queue-entry cohort. Boarding charts count boarding events for that cohort at their recorded boarding times, which can be later than the selected entry hours.
- Entry and boarding counts represent recorded events, not attraction capacity or unique park attendance.
- Regular/Express medians are descriptive comparisons. They do not establish the causal benefit of Express access.
- Missing periods are not treated as zero. Charts do not connect line segments across missing aggregation periods. Unsupported Express queues are not assigned invented observations.
- Feedback is associated using **visit date**, not submission time. Explicit attraction/date feedback is distinguished from whole-visit background connected through a ticket's recorded itinerary.
- Whole-day feedback is never automatically attributed to an operational hour. Selecting an attraction for background review does not turn a whole-visit comment into a project-specific claim.
- K-means groups similar terms; it does not classify sentiment or determine a cause. Positive and negative comments can appear together. Cluster IDs must be read with their model version and keywords.

## 7. Administrator walkthrough

### Inspect and analyze

1. In Overview, inspect parks, attractions, counts and the published model version.
2. Use Tickets and Feedback to inspect source records and identity completeness. They are read-only pages.
3. In Operations Analysis, select River Adventure and November 14–20. Choose the desired charts and hourly or daily aggregation. The Regular versus Express section displays waiting-time lines with minute units.
4. For a focused synthetic congestion example, inspect River Adventure on November 17, particularly afternoon entry hours. The generator deliberately reduces the Express advantage in part of this period; this is a constructed investigation scenario.
5. Select **Review this operational issue** to carry the analysis scope into Issue Review.

### Cross-check an issue

6. Review the operational summary and the related feedback's association basis. Use **Open corresponding operational charts** to return to the matching analysis scope.
7. Select relevant feedback, or leave it empty for a data-only investigation. Record the issue summary, reviewing team, supporting evidence, conflicting evidence or alternatives, remaining unknowns, and conclusion.
8. Save the review. `Action needed` and `Further investigation` reviews can be selected for an improvement action. `Insufficient evidence` reviews are retained but are not offered as action sources in the current task-creation form.

The reverse route starts in Feedback Insights: inspect keyword-labelled topics and representative business comments, then select **Review this feedback topic**. The review receives the source model version, relevant document IDs, visit dates and explicit project context where available.

### Track an improvement action

9. In Improvement, choose a saved review. Inspect its summary, supporting/conflicting evidence, unknowns, and the evidence model's keyword list. The list marks which clusters were used in that review.
10. Enter an action title, responsible team, due date and action plan. Task creation preserves the review linkage, model version, feedback evidence and operational snapshot.
11. Add repeated progress updates while a task remains IN_PROGRESS. Each update records the stage, submitter, note, optional references and an attachment up to 10 MB. Submit a stage for review to set PENDING_REVIEW. A different named reviewer can request changes, approve the stage and continue, or approve final completion. Requesting changes or approving an intermediate stage returns the task to IN_PROGRESS; only final approval sets COMPLETED. Names are demonstration labels, not authenticated identities. Existing earlier tasks remain available as legacy tasks.
12. Use the evidence controls to reopen the saved charts. Saved evidence is a historical snapshot; it does not silently change when source data or model versions change.

Marking a task complete records execution progress, not a measured improvement in satisfaction or efficiency. The original entrance-sign task remains IN_PROGRESS; it has not been presented as a completed real-world intervention.

### Special situations to demonstrate

- **No related feedback / sparse samples:** choose A06 on November 21. The review can be based on operational data alone. Explain the two boarded samples and the open visit rather than generalizing from them.
- **Whole-visit feedback:** inspect an identified whole-visit comment. Show complete identity and visit date while retaining the distinction between itinerary background and attraction/hour attribution.
- **Conflicting evidence:** compare a subjective comment with its available operational background. Document uncertainty rather than automatically rejecting the visitor's account or declaring a cause.
- **No matching operational records:** choose a date outside the generated range. The application should show the empty state; it cannot provide evidence for an operational scope with no records.
- **Unchanged feedback:** run the worker once without a source change. It should skip training.
- **Invalid model input:** isolated training-function checks reject insufficient unique texts or texts without usable features. A full live worker-failure recovery demonstration has not yet been completed at this checkpoint.

The project owner completed the screenshot walkthrough on December 18, 2026, including issue review, action creation, repeated progress updates, attachment upload and retrieval, requested changes, resubmission and intermediate approval. The Space Flight investigation remains IN_PROGRESS. Final approval was validated with a temporary test task, not presented as a completed operational intervention.

## 8. Model processing and persistence

The worker reads feedback documents and their known visit context, hashes the ordered source snapshot, and skips processing when it matches the latest successful version. It removes normalized duplicate texts before fitting TF-IDF and evaluates K-means candidates from k = 2 to 6 using silhouette score, with random_state 42 and n_init 20.

The Part III model is retained as a baseline. A successful update saves the model binary, source hash, metrics, input snapshot and all document assignments together in FeedbackModelVersion. An advisory lock prevents two workers from publishing concurrently. Failed processing does not overwrite already saved successful versions. Context enrichment can also change the source hash and produce a version without increasing the document count.

The silhouette score is an internal separation measure, not prediction accuracy. The current small synthetic corpus has weak separation and requires human interpretation. Model versions are stored in MySQL rather than as new standalone model files in the application directory.

## 9. Active files and historical material

| Active file | Role |
| --- | --- |
| app.py | Current seven-page administrator entry point |
| admin_workflow.py | Administrator pages, issue-review records and task/review linkage |
| improvement_view.py | Shared chart generation, metric calculations, identity checks and feedback association |
| feedback_worker.py | Baseline reuse, source checks, retraining and model-version storage |
| feedback_page.py | FeedbackDocument definition, baseline setup and retained submission helper |
| feedback_context.py | Optional visit context and provenance resolution |
| task_progress.py | Repeatable stage submissions, attachments, review decisions and readable task history |
| tasks_page.py | Existing task/event/evidence ORM models and historical task implementation |
| operational_evidence.py | Operational metric summary and retained evidence helpers |
| requirements.txt | Pinned Python dependencies |

The administrator does not call the older queue-entry or feedback-submission pages. Historical files such as analytics_page.py, diagnosis_page.py, insights_page.py and earlier installers are retained for implementation history, not used as the current navigation flow. The source audit is in `evidence/code_manifest.json`.

An obsolete improvement_review.py draft contained pasted shell text and was not imported by the running application. In this submission copy it is preserved as text under `archive/legacy_sources/` and excluded from runnable Python files. All nine active runtime files passed syntax checking. The current code hashes match the running original project at the December 18 checkpoint.

The database has 26 tables: the original 16 business tables and QueueVisit, FeedbackDocument, FeedbackContext, FeedbackModelVersion, ImprovementTask, ImprovementTaskEvent, OperationalTaskEvidence, ReviewIssue, TaskReviewLink and TaskStageSubmission.

## 10. Verification and remaining work

Verified checks include full-day coverage and deterministic regeneration checks; admission validity and prior park entry; Express holder, date, coverage and redemption consistency; non-overlapping generated queue intervals; preservation of manual records and historical model/task evidence; complete identities for the added whole-visit feedback; matching latest model/source hashes; and rendering of Overview and Operations Analysis. Earlier demonstrations also recorded task creation, OPEN-to-IN_PROGRESS history, model updates after new comments, and unchanged-input skipping.

Clean SQL restoration was verified in an isolated database. Read-only model checks confirmed matching input snapshots and assignments. Isolated training-function tests rejected invalid feature inputs. These checks do not establish production reliability or validate a live sensor integration.

The Issue Review-to-Improvement walkthrough is complete through intermediate approval, with 12 task-history events and five stage submissions across two tasks. Owner-confirmed attachment retrieval matched the uploaded image. Limitations include simulated collection, no authentication, English-oriented text processing, weak clustering, manual browser refresh, no current administrator UI for source edits/deletion, and no measured before/after operational impact.

The final folder and archive names are `Liu_final-project_fa26` and `Liu_final-project_fa26.zip`. The submission directory includes an English Word report, workflow and reference-architecture diagrams, selected owner-captured screenshots, and a requirements checklist. The public software repository is https://github.com/Yutong41319/Liu_final-project_fa26. Its root README covers Parts I–IV; this README documents the Part IV runtime.


## 11. December 18 submission checkpoint

The SQL export was refreshed after the review walkthrough. All rows from all 26 tables were restored into a fresh isolated database and compared by SHA-256, including serialized models, uploaded material bytes and review/event history. The test database was removed after validation. See `evidence/restore_validation.json`.

The screenshot fixture confirms 4 visits, 2 boarded, 1 left and 1 still open, giving a 33.3% leaving fraction. No matching feedback and no matching operational records are displayed explicitly. Known presentation limits: the chart legend can still list EXPRESS when no Express observations exist, and a prominent small-sample warning is not implemented in the current Operations Analysis page. Do not interpret these charts as evidence of Express observations or reliable typical performance.

`evidence/space_flight_hourly_comparison.csv` provides post-walkthrough hourly boarded counts, medians and P90 for November 17–19. It was generated from the saved database for report validation; it was not retrospectively added to previously saved task submissions. The task history correctly retains the evidence gaps documented at submission time.

`evidence/query_plans_current.txt` records current EXPLAIN plans. The latest-version lookup uses a backward primary-key index scan and returns one estimated row without loading ModelBlob. Stage submissions use the TaskID index. Queue loading currently reads the full operational dataset and filters it in Python; the unfiltered sort can require a filesort. These are limitations, not measured speed improvements. MySQL indexes from Part III are retained, but the current dashboard should push scope filtering and pagination into SQL for larger datasets.

The review timeline supports multiple updates, material submission and reviewer decisions. These workflow checks do not prove that waiting times fell or that a real operational cause was identified. Authentication, malware scanning, retention enforcement, sensor ingestion and production deployment remain future work.
