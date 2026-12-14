from sqlalchemy import create_engine, inspect, text

from app.core.database import _upgrade_question_source_references


def test_additive_question_citation_migration_preserves_existing_rows(tmp_path):
    database = tmp_path / "legacy-questions.db"
    engine = create_engine(f"sqlite:///{database}")
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE questions ("
                    "id INTEGER PRIMARY KEY, question_text TEXT NOT NULL)"
                )
            )
            connection.execute(
                text("INSERT INTO questions (id, question_text) VALUES (1, 'Existing question?')")
            )

        _upgrade_question_source_references(engine)

        columns = {column["name"] for column in inspect(engine).get_columns("questions")}
        assert "source_references" in columns
        with engine.connect() as connection:
            existing = connection.execute(
                text("SELECT id, question_text, source_references FROM questions WHERE id = 1")
            ).one()
        assert existing.id == 1
        assert existing.question_text == "Existing question?"
        assert existing.source_references is None
    finally:
        engine.dispose()
