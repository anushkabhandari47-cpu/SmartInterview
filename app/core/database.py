from typing import Generator
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, inspect, text, update
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.core.config import DATABASE_URL, BASE_DIR

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def _upgrade_question_source_references(target_engine) -> None:
    """Add the nullable citation column without rewriting existing question records."""
    if not inspect(target_engine).has_table("questions"):
        return
    columns = {column["name"] for column in inspect(target_engine).get_columns("questions")}
    if "source_references" not in columns:
        with target_engine.begin() as connection:
            connection.execute(text("ALTER TABLE questions ADD COLUMN source_references JSON"))


def init_db() -> None:
    """
    Initialize database schema.
    Safely upgrades legacy users table if hashed_password column is missing.
    """
    if DATABASE_URL.startswith("sqlite"):
        database_path = engine.url.database
        db_file = Path(database_path) if database_path and database_path != ":memory:" else None
        if db_file is not None and not db_file.is_absolute():
            db_file = (BASE_DIR / db_file).resolve()
        if db_file is not None and db_file.exists():
            con = sqlite3.connect(db_file)
            cur = con.cursor()
            tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            if "users" in tables:
                cols = [r[1] for r in cur.execute("PRAGMA table_info(users)").fetchall()]
                if "hashed_password" not in cols:
                    count = cur.execute("SELECT count(*) FROM users").fetchone()[0]
                    if count == 0:
                        cur.execute("DROP TABLE users")
                        con.commit()
                    else:
                        cur.execute("ALTER TABLE users ADD COLUMN hashed_password VARCHAR(255)")
                        cur.execute("UPDATE users SET hashed_password = password WHERE hashed_password IS NULL")
                        if "role" not in cols:
                            cur.execute("ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'candidate'")
                        if "created_at" not in cols:
                            cur.execute("ALTER TABLE users ADD COLUMN created_at DATETIME")
                        if "updated_at" not in cols:
                            cur.execute("ALTER TABLE users ADD COLUMN updated_at DATETIME")
                        con.commit()
                # Check reset token columns
                cols = [r[1] for r in cur.execute("PRAGMA table_info(users)").fetchall()]
                if "reset_token" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN reset_token VARCHAR(255)")
                if "reset_token_expires_at" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN reset_token_expires_at DATETIME")
                if "reset_code_verified" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN reset_code_verified BOOLEAN NOT NULL DEFAULT 0")
                if "welcome_email_sent" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN welcome_email_sent BOOLEAN NOT NULL DEFAULT 0")
                if "last_login_at" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN last_login_at DATETIME")
                con.commit()

            if "candidate_profiles" in tables:
                p_cols = [r[1] for r in cur.execute("PRAGMA table_info(candidate_profiles)").fetchall()]
                if "summary" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN summary TEXT")
                if "projects" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN projects JSON")
                if "certifications" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN certifications JSON")
                if "resume_filename" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN resume_filename VARCHAR(255)")
                if "resume_status" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN resume_status VARCHAR(50) DEFAULT 'not_uploaded'")
                if "resume_file_path" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN resume_file_path VARCHAR(500)")
                if "resume_uploaded_at" not in p_cols:
                    cur.execute("ALTER TABLE candidate_profiles ADD COLUMN resume_uploaded_at DATETIME")
                # Backfill legacy resume dates using their existing profile update timestamp.
                cur.execute("UPDATE candidate_profiles SET resume_uploaded_at = updated_at WHERE resume_uploaded_at IS NULL AND COALESCE(resume_filename, '') <> ''")
                con.commit()

            if "interview_sessions" in tables:
                s_cols = [r[1] for r in cur.execute("PRAGMA table_info(interview_sessions)").fetchall()]
                if "completion_reason" not in s_cols:
                    cur.execute("ALTER TABLE interview_sessions ADD COLUMN completion_reason VARCHAR(500)")
                con.commit()
            con.close()

    if inspect(engine).has_table("interview_sessions"):
        session_columns = {column["name"] for column in inspect(engine).get_columns("interview_sessions")}
        if "resume_practice" not in session_columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE interview_sessions ADD COLUMN resume_practice BOOLEAN NOT NULL DEFAULT 0")
                )
            session_columns.add("resume_practice")
        if "mode" not in session_columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE interview_sessions ADD COLUMN mode VARCHAR(20) NOT NULL DEFAULT 'text'")
                )
        if "consecutive_incorrect_answers" not in session_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE interview_sessions ADD COLUMN consecutive_incorrect_answers INTEGER"))
        if "unit_number" not in session_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE interview_sessions ADD COLUMN unit_number INTEGER"))
        if "source_document_ids" not in session_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE interview_sessions ADD COLUMN source_document_ids JSON"))
        if "selected_subject_ids" not in session_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE interview_sessions ADD COLUMN selected_subject_ids JSON"))

    if inspect(engine).has_table("knowledge_documents"):
        document_columns = {column["name"] for column in inspect(engine).get_columns("knowledge_documents")}
        if "unit_number" not in document_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE knowledge_documents ADD COLUMN unit_number INTEGER"))
        if "ingestion_status" not in document_columns:
            with engine.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE knowledge_documents ADD COLUMN ingestion_status VARCHAR(20) NOT NULL DEFAULT 'indexed'"
                ))
        if "ingestion_error" not in document_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE knowledge_documents ADD COLUMN ingestion_error TEXT"))

    if inspect(engine).has_table("interview_interactions"):
        interaction_columns = {column["name"] for column in inspect(engine).get_columns("interview_interactions")}
        if "answered_at" not in interaction_columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE interview_interactions ADD COLUMN answered_at DATETIME"))

    if inspect(engine).has_table("coding_interview_sessions"):
        coding_columns = {column["name"] for column in inspect(engine).get_columns("coding_interview_sessions")}
        if "activity_events" not in coding_columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE coding_interview_sessions ADD COLUMN activity_events JSON NOT NULL DEFAULT '[]'")
                )

    # Create all tables defined in metadata
    Base.metadata.create_all(bind=engine)
    _upgrade_question_source_references(engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for yielding database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
