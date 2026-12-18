# Orlando Theme Park Ticketing and Operations

**Yutong Liu — NYU Database Systems, CSCI-GA.2433-001**  
Final project materials for Parts I–IV, Fall 2026.

This project develops a fictional theme park database from a conceptual ticketing model into a working operations-management application. The final application brings structured queue records and unstructured visitor feedback into one review process: managers identify a potential issue, check supporting and conflicting evidence, and track follow-up actions through stage submissions and review.

All demonstration identities, feedback and queue events are synthetic. The application supports human investigation; it does not automatically establish causes or prove improvements in real park performance.

## Project development across Parts I–IV

| Part | Focus | Included materials |
| --- | --- | --- |
| [Part I](Part_I/) | Conceptual database design | EER model, editable diagram and design report covering orders, ticket holders, admission and Express access |
| [Part II](Part_II/) | Relational implementation and hybrid data | MySQL schema, structured CSV data, original feedback texts, validation results and reference architecture |
| [Part III](Part_III/) | Physical design and feedback clustering | Composite indexes, EXPLAIN evidence, TF-IDF and K-means training code, trusted model artifacts, evaluation and earlier cloud-training material |
| [Part IV](Part_IV/) | End-to-end workflow application | Administrator interface, automatic model-version processing, evidence-based issue review, staged improvement tasks and a reproducible database snapshot |

Parts I–III retain the earlier submitted materials. Part IV is the current integrated local implementation. Azure references in earlier parts describe previous storage and training work; the Part IV runtime is local Python and MySQL.

## Final application workflow

1. **Inspect source records:** read tickets and feedback to check identity, visit date and provenance.
2. **Analyze:** inspect operational trends or version-specific feedback topics.
3. **Review an issue:** compare data and comments, state conflicting evidence and unknowns, and save the assessment.
4. **Create an action:** assign a responsible team, due date and action plan from a saved review.
5. **Track and review stages:** add repeated progress updates, upload material, request review, respond to requested changes and record approvals.

A whole-visit comment can retain complete GuestID, TicketID, OrderID and VisitDate while leaving AttractionID empty. Feedback is linked using known visit context; whole-day comments are not assigned to a specific queue-entry hour.

## Administrator pages

| Page | Main purpose |
| --- | --- |
| Overview | Business totals, parks, attractions and published-model information |
| Tickets | Read-only ticket records |
| Operations Analysis | Waiting-time, leaving-rate and event-count charts with scope controls |
| Feedback | Read-only business feedback and historical source records |
| Feedback Insights | Model-specific keywords and corresponding comments |
| Issue Review | Human cross-checking and saved evidence assessments |
| Improvement | Owned actions, stage materials, reviewer decisions and task history |

Visitor submission and Bluetooth/scanner collection are upstream activities, not administrator input forms. Live devices, authenticated accounts and production ingestion are not implemented.

## Run Part IV

See the detailed [Part IV README](Part_IV/README.md) for database restoration, configuration, data definitions and validation limits.

From the `Part_IV` directory:

```bash
python -m pip install -r requirements.txt
# Restore sql/orlando_p4_current.sql into a NEW local orlando_p4 database first.
python -m streamlit run app.py --server.address 127.0.0.1
```

In a second terminal, from the same directory:

```bash
python feedback_worker.py
```

The application uses Python 3.12, MySQL 8.4, Streamlit, SQLAlchemy, pandas and scikit-learn. Connection settings use DB_HOST, DB_PORT, DB_USER and DB_PASSWORD. The database name is currently fixed to `orlando_p4`. Do not import the snapshot over an existing database without backing it up. Serialized models must be loaded only from trusted project artifacts.

## Data and model checkpoint

- 2 parks and 6 attractions; 7,912 queue visits.
- 173 feedback documents, including 132 identified business records.
- Latest retained model: version 7, 55 unique training texts, 458 features and 5 clusters.
- Silhouette score: approximately 0.0529; exploratory separation, not prediction accuracy.
- 26 database tables, including saved reviews, task history, stage submissions and attachments.

The worker checks source snapshots every 10 seconds, skips unchanged input and publishes a new model version after successful retraining. Keywords support human interpretation; cluster IDs are specific to a model version.

## Report and verification

The [Part IV Word report](report/Yutong_Liu_Part_IV_Report.docx) documents use cases, the application design, workflow, database/ORM choices, the four-domain reference architecture, governance and limitations. A [PDF reading copy](report/Yutong_Liu_Part_IV_Report.pdf) and diagrams are included alongside it.

Verification material is in [Part IV evidence](Part_IV/evidence/). The current SQL export was restored into a fresh isolated database and all rows from all 26 tables matched by digest, including model binaries, attachments and review history. The owner demonstrated repeated updates, material upload and retrieval, requested changes, resubmission and intermediate approval.

The main investigation remains IN_PROGRESS. The demonstration does not establish an operational cause or measured before/after improvement. Known limits include weak synthetic text clustering, no authentication, Python-side filtering of the full queue dataset, a static Express legend in some empty-series cases, and no prominent small-sample warning in the current analysis page.

## Repository and submission

Repository: https://github.com/Yutong41319/Liu_final-project_fa26

The repository contains final materials for Parts I–IV. The course submission is a separately packaged ZIP with the Word report and the clearly stated repository link. Local backups, credentials, caches and unused Part IV drafts are excluded from this repository.
