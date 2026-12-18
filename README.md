# Orlando Theme Park Ticketing and Operations

Yutong Liu — NYU Database Systems, CSCI-GA.2433-001.

This project develops a theme park ticketing database into an operations-management application. It connects structured business and queue records with visitor feedback, then uses operational analysis and machine learning topics to support issue review and follow-up actions. The demonstration data are synthetic.

## Repository contents

| Directory | Focus | Contents |
| --- | --- | --- |
| [Part I](Part_I/) | Conceptual design | Business requirements, EER model and report |
| [Part II](Part_II/) | Relational implementation | Database schema, structured and unstructured data, SQL and report |
| [Part III](Part_III/) | Physical design and machine learning | Query optimization, TF-IDF/K-means training, model outputs, cloud work and report |
| [Part IV](Part_IV/) | End-to-end application | Administrator interface, automatic retraining, issue review, improvement workflows, database snapshot and final report |

Reports and supporting diagrams are stored within their corresponding Part directories.

## Run the final application

The current application is in [Part IV](Part_IV/). See its [README](Part_IV/README.md) for database restoration, connection settings and the walkthrough.

After installing the dependencies and preparing the database, run from `Part_IV`:

```bash
python -m streamlit run app.py --server.address 127.0.0.1
```

In a second terminal, from the same directory and with the same database settings:

```bash
python feedback_worker.py
```

The application uses Python, MySQL, Streamlit and SQLAlchemy. The worker checks feedback and visit context for changes and stores successful model updates as new database versions.

## Application workflow

Users inspect operational trends or feedback topics, save an issue review, assign an improvement task, and record progress through stage submissions and reviewer decisions. Saved evidence and review history remain available for traceability.

The model supports human interpretation. It does not automatically establish operational causes, and task completion does not demonstrate a measured improvement in park performance. Detailed design, validation and limitations are discussed in the [Part IV report](Part_IV/Liu_final-project_fa26.docx).
