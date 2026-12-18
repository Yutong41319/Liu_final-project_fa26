from sqlalchemy import text
from feedback_worker import make_engine
from task_progress import StageSubmission

def migrate(engine):
    StageSubmission.__table__.create(engine, checkfirst=True)
    with engine.begin() as conn:
        definition = conn.execute(text("SHOW CREATE TABLE ImprovementTask")).first()[1]
        if "PENDING_REVIEW" not in definition:
            conn.execute(text("ALTER TABLE ImprovementTask DROP CHECK chk_improvement_status, ADD CONSTRAINT chk_improvement_status CHECK (Status IN ('OPEN','IN_PROGRESS','PENDING_REVIEW','COMPLETED'))"))

if __name__ == "__main__":
    engine = make_engine()
    migrate(engine)
    print("Stage review schema ready. Existing tasks preserved.")
