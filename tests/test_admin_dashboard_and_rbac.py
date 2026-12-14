import os
import sys
import uuid
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import pytest
from fastapi.testclient import TestClient

from main import app
from database import init_db
from app.core.database import SessionLocal, get_db
from app.models.user import User
from app.core.security import hash_password, create_access_token
from app.services.auth_service import AuthService

client = TestClient(app)

admin_user_id = None
candidate_user_id = None

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    global admin_user_id, candidate_user_id
    init_db()
    db = SessionLocal()

    # Ensure clean test users
    for u in db.query(User).filter(User.email.in_(["admin_test@test.com", "candidate_test@test.com", "newadmin@test.com"])).all():
        db.delete(u)
    db.commit()

    # Seed Admin
    admin_user = User(
        name="Admin Test",
        email="admin_test@test.com",
        hashed_password=hash_password("AdminPass123!"),
        role="admin",
    )
    # Seed Candidate
    candidate_user = User(
        name="Candidate Test",
        email="candidate_test@test.com",
        hashed_password=hash_password("CandidatePass123!"),
        role="candidate",
    )
    db.add(admin_user)
    db.add(candidate_user)
    db.commit()
    db.refresh(admin_user)
    db.refresh(candidate_user)

    admin_user_id = admin_user.id
    candidate_user_id = candidate_user.id
    db.close()

    yield

    db = SessionLocal()
    for u in db.query(User).filter(User.email.in_(["admin_test@test.com", "candidate_test@test.com", "newadmin@test.com"])).all():
        db.delete(u)
    db.commit()
    db.close()


def get_token_for(user_id: int, email: str, role: str) -> str:
    return create_access_token(subject=user_id, extra_claims={"email": email, "role": role})


def test_admin_creation_and_seed_service():
    db = SessionLocal()
    user = AuthService.create_or_update_admin(
        db=db,
        email="newadmin@test.com",
        password="NewAdminPass123!",
        name="Super Admin"
    )
    assert user.role == "admin"
    assert user.email == "newadmin@test.com"
    db.close()


def test_auth_login_admin_and_candidate():
    # Admin login via JSON
    res_admin = client.post("/auth/login", json={"email": "admin_test@test.com", "password": "AdminPass123!"})
    assert res_admin.status_code == 200
    admin_data = res_admin.json()
    assert admin_data["user"]["role"] == "admin"
    assert "access_token" in admin_data

    # Candidate login via JSON
    res_cand = client.post("/auth/login", json={"email": "candidate_test@test.com", "password": "CandidatePass123!"})
    assert res_cand.status_code == 200
    cand_data = res_cand.json()
    assert cand_data["user"]["role"] == "candidate"
    assert "access_token" in cand_data


def test_candidate_forbidden_from_admin_endpoints():
    cand_token = get_token_for(candidate_user_id, "candidate_test@test.com", "candidate")
    headers = {"Authorization": f"Bearer {cand_token}"}

    # Test /admin/overview
    res = client.get("/admin/overview", headers=headers)
    assert res.status_code == 403
    assert "Admin privileges required" in res.json()["detail"]

    # Test /admin/users
    res = client.get("/admin/users", headers=headers)
    assert res.status_code == 403

    # Test /admin/analytics/weak-topics
    res = client.get("/admin/analytics/weak-topics", headers=headers)
    assert res.status_code == 403

    # Test /admin/rag/status
    res = client.get("/admin/rag/status", headers=headers)
    assert res.status_code == 403

    configured = client.post(
        f"/admin/users/{candidate_user_id}/interviews",
        headers=headers,
        json={"mode": "text", "subject": "ALL", "resume_practice": False},
    )
    assert configured.status_code == 403

    # Test /admin/rag/rebuild/CN
    res = client.post("/admin/rag/rebuild/CN", headers=headers)
    assert res.status_code == 403

    res = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": "Database Systems", "code": "DBMS"},
    )
    assert res.status_code == 403
    res = client.post(
        "/rag/retrieve",
        headers=headers,
        json={"query": "database transactions", "subject": "DBMS"},
    )
    assert res.status_code == 403
    assert client.post("/rag/ingest", headers=headers).status_code == 403


def test_admin_configures_candidate_interview_through_owner_scoped_service(monkeypatch):
    from types import SimpleNamespace
    from app.services.interview_service import InterviewService

    seen = {}

    def fake_create_session(self, user_id, request):
        seen["user_id"] = user_id
        seen["request"] = request
        session = SimpleNamespace(id=73, title="Multi-Subject Technical Interview", status="in_progress")
        question = SimpleNamespace(subject=SimpleNamespace(code="CN"), question_text="Example question")
        return session, object(), question

    monkeypatch.setattr(InterviewService, "create_session", fake_create_session)
    token = get_token_for(admin_user_id, "admin_test@test.com", "admin")
    response = client.post(
        f"/admin/users/{candidate_user_id}/interviews",
        headers={"Authorization": f"Bearer {token}"},
        json={"mode": "voice", "subjects": ["CN", "DAA"], "total_questions": 8},
    )

    assert response.status_code == 201
    assert response.json()["session_id"] == 73
    assert seen["user_id"] == candidate_user_id
    assert seen["request"].subjects == ["CN", "DAA"]
    assert seen["request"].mode == "voice"
    assert seen["request"].total_questions == 8

def test_admin_access_allowed():
    admin_token = get_token_for(admin_user_id, "admin_test@test.com", "admin")
    headers = {"Authorization": f"Bearer {admin_token}"}

    res_overview = client.get("/admin/overview", headers=headers)
    assert res_overview.status_code == 200
    data = res_overview.json()
    assert "total_candidates" in data
    assert "total_interviews" in data
    assert "average_score" in data
    assert "subject_stats" in data

    res_users = client.get("/admin/users", headers=headers)
    assert res_users.status_code == 200
    assert isinstance(res_users.json(), list)

    res_weak = client.get("/admin/analytics/weak-topics", headers=headers)
    assert res_weak.status_code == 200
    assert isinstance(res_weak.json(), list)

    res_rag = client.get("/admin/rag/status", headers=headers)
    assert res_rag.status_code == 200
    rag_data = res_rag.json()
    subject_codes = [s["subject_code"] for s in rag_data]
    for subj in ["CN", "DAA", "SE", "WT"]:
        assert subj in subject_codes


def test_admin_creates_subject_folder_without_indexing(monkeypatch, tmp_path):
    from app.models.subject import Subject
    from app.rag.ingester import KnowledgeIngester
    import app.routers.admin as admin_router

    admin_token = get_token_for(admin_user_id, "admin_test@test.com", "admin")
    headers = {"Authorization": f"Bearer {admin_token}"}
    monkeypatch.setattr(admin_router, "KNOWLEDGE_BASE_DIR", tmp_path)
    monkeypatch.setattr(
        KnowledgeIngester,
        "ingest_subject",
        lambda *args, **kwargs: pytest.fail("Subject creation must not ingest or rebuild indexes"),
    )

    unique = uuid.uuid4().hex[:12]
    payload = {
        "name": f"Dynamic Subject {unique}",
        "code": f"Test-{unique}",
        "description": "Created by the admin test",
    }
    response = client.post("/admin/subjects", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["code"] == payload["code"].upper()
    assert Path(result["folder_path"]).is_dir()
    assert list(Path(result["folder_path"]).iterdir()) == []
    assert result["status"] == "created"
    rag_status = client.get("/admin/rag/status", headers=headers)
    assert rag_status.status_code == 200
    assert result["code"] in {subject["subject_code"] for subject in rag_status.json()}

    duplicate_code = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": "Another Name", "code": payload["code"].upper()},
    )
    assert duplicate_code.status_code == 409
    duplicate_name = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": payload["name"].upper(), "code": f"other-{unique}"},
    )
    assert duplicate_name.status_code == 409
    unicode_name = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": f"ÄI Subject {unique}", "code": f"unicode-{unique}"},
    )
    assert unicode_name.status_code == 201
    duplicate_unicode_name = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": f"äi subject {unique}", "code": f"unicode-duplicate-{unique}"},
    )
    assert duplicate_unicode_name.status_code == 409
    unicode_db = SessionLocal()
    try:
        unicode_subject = unicode_db.query(Subject).filter_by(code=f"unicode-{unique}").one()
        unicode_db.delete(unicode_subject)
        unicode_db.commit()
    finally:
        unicode_db.close()
    invalid_code = client.post(
        "/admin/subjects",
        headers=headers,
        json={"name": "Invalid Path", "code": "../outside"},
    )
    assert invalid_code.status_code == 422

    db = SessionLocal()
    try:
        subject = db.query(Subject).filter_by(code=payload["code"].lower()).one()
        assert subject.name == payload["name"]
        db.delete(subject)
        db.commit()
    finally:
        db.close()


def test_new_subject_upload_to_interview_is_source_grounded_end_to_end(monkeypatch, tmp_path):
    import numpy as np
    from app.rag.embeddings import EmbeddingService
    from app.rag.vector_store import SubjectVectorStore
    from app.routers import admin as admin_router
    from app.services import interview_service as interview_service_module
    from app.agents import knowledge_agent as knowledge_agent_module

    admin_headers = {"Authorization": f"Bearer {get_token_for(admin_user_id, 'admin_test@test.com', 'admin')}"}
    knowledge_root = tmp_path / "knowledge"
    store = SubjectVectorStore(tmp_path / "indexes")
    monkeypatch.setattr(admin_router, "KNOWLEDGE_BASE_DIR", knowledge_root)
    monkeypatch.setattr(admin_router, "get_shared_vector_store", lambda: store)
    monkeypatch.setattr(interview_service_module, "get_cached_vector_store", lambda: store)
    monkeypatch.setattr(knowledge_agent_module, "get_shared_vector_store", lambda: store)

    class DeterministicEmbedder:
        @staticmethod
        def _vector():
            vector = np.zeros(384, dtype=np.float32)
            vector[0] = 1.0
            return vector

        def embed_text(self, _text):
            return self._vector()

        def embed_texts(self, texts):
            return np.tile(self._vector(), (len(texts), 1))

    embedder = DeterministicEmbedder()
    monkeypatch.setattr(EmbeddingService, "get_instance", classmethod(lambda cls: embedder))

    unique = uuid.uuid4().hex[:10]
    code = f"vxq-{unique}"
    name = f"Virellium {unique}"
    created = client.post("/admin/subjects", headers=admin_headers, json={"name": name, "code": code})
    assert created.status_code == 201, created.text
    source = (
        "Velvet Quasar Scheduler. The Saffron Window groups sensor bursts into three-second batches. "
        "The HelioLatch releases each batch when the drift threshold reaches 0.8 millilux."
    )
    uploaded = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=admin_headers,
        files={"file": ("quasar_notes.txt", source.encode(), "text/plain")},
    )
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["ingestion_status"] == "indexed"
    assert uploaded.json()["chunks_created"] > 0

    registration = client.post(
        "/auth/register",
        json={"name": "RAG Candidate", "email": f"rag_{unique}@example.com", "password": "Password@123"},
    )
    assert registration.status_code == 201, registration.text
    candidate_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    started = client.post(
        "/interviews",
        headers=candidate_headers,
        json={"subject": code, "difficulty": "beginner", "question_type": "conceptual", "total_questions": 1},
    )
    assert started.status_code == 201, started.text
    question = started.json()["question"]
    assert question["subject"] == code.upper()
    assert question["topic"] == "Velvet Quasar Scheduler"
    assert "Saffron Window" in question["question_text"] or "HelioLatch" in question["question_text"]
    assert question["question_text"].endswith("?")
    references = question["source_references"]
    assert references
    reference = references[0]
    assert reference["source_filename"] == "quasar_notes.txt"
    assert reference["subject_id"] > 0
    assert reference["document_id"] > 0
    assert reference["topic"].rstrip(".") == "Velvet Quasar Scheduler"
    assert reference["chunk_id"] > 0
    assert " ".join(reference["supporting_passage"].split()) == source
    assert reference["retrieval_score"] is not None

    session_id = started.json()["session"]["id"]
    interaction_id = question["interaction_id"]
    evaluation = client.post(
        f"/interviews/{session_id}/interactions/{interaction_id}/answer",
        headers=candidate_headers,
        json={
            "answer": (
                "The Saffron Window groups sensor bursts into three-second batches, and the "
                "HelioLatch releases each batch when the drift threshold reaches 0.8 millilux."
            ),
        },
    )
    assert evaluation.status_code == 204, evaluation.text
    evaluated = client.get(
        f"/interviews/{session_id}/interactions/{interaction_id}/evaluation",
        headers=candidate_headers,
    )
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["source_references"] == references
    history = client.get(f"/interviews/{session_id}", headers=candidate_headers)
    assert history.status_code == 200, history.text
    assert history.json()["interactions"][0]["source_references"] == references


def test_admin_upload_ingestion_status_and_failure_preserve_existing_source(monkeypatch, tmp_path):
    import numpy as np
    from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
    from app.models.question import Question
    from app.models.subject import Subject
    from app.rag.ingester import DocumentTextExtractionError, KnowledgeIngester
    from app.rag.embeddings import EmbeddingService
    from app.rag.vector_store import SubjectVectorStore
    from app.services.knowledge_scanner import KnowledgeScanner
    import app.routers.admin as admin_router

    admin_token = get_token_for(admin_user_id, "admin_test@test.com", "admin")
    headers = {"Authorization": f"Bearer {admin_token}"}
    knowledge_root = tmp_path / "knowledge_base"
    store = SubjectVectorStore(tmp_path / "indexes")
    monkeypatch.setattr(admin_router, "KNOWLEDGE_BASE_DIR", knowledge_root)
    monkeypatch.setattr(admin_router, "get_shared_vector_store", lambda: store)
    monkeypatch.setattr(
        KnowledgeScanner,
        "sync_subjects_with_db",
        lambda db: db.query(Subject).filter(Subject.is_active.is_(True)).all(),
    )

    class FakeEmbedder:
        def embed_texts(self, texts):
            vectors = np.zeros((len(texts), 384), dtype=np.float32)
            for index, text in enumerate(texts):
                vectors[index, sum(text.encode("utf-8")) % 384] = 1.0
            return vectors

    embedder = FakeEmbedder()
    monkeypatch.setattr(EmbeddingService, "get_instance", classmethod(lambda cls: embedder))

    unique = uuid.uuid4().hex[:12]
    code = f"upload-{unique}"
    name = f"Upload Subject {unique}"
    created = client.post("/admin/subjects", headers=headers, json={"name": name, "code": code})
    assert created.status_code == 201, created.text
    subject_id = created.json()["id"]
    snapshot_answer = "Reference answer captured when the question was generated."
    db = SessionLocal()
    snapshot = Question(
        subject_id=subject_id,
        topic="Database Transactions",
        difficulty="easy",
        question_type="conceptual",
        question_text="Explain transaction durability.",
        reference_answer=snapshot_answer,
        expected_concepts=["durability"],
        is_active=True,
    )
    db.add(snapshot)
    db.commit()
    snapshot_id = snapshot.id
    db.close()
    sentinel_vector = np.zeros((1, 384), dtype=np.float32)
    sentinel_vector[0, 0] = 1.0
    store.add_chunks(code, sentinel_vector, [{
        "chunk_index": 0,
        "content": "preserved neighboring source",
        "topic": "Existing Source",
        "metadata": {"document_id": 999999, "source_id": 999999, "source": "neighbor.pdf"},
    }])

    with monkeypatch.context() as size_patch:
        size_patch.setattr(admin_router, "MAX_UPLOAD_BYTES", 16)
        oversized = client.post(
            f"/admin/syllabus/{code}/upload",
            headers=headers,
            files={"file": ("oversized.txt", b"x" * 17, "text/plain")},
        )
    assert oversized.status_code == 413
    assert "maximum document size" in oversized.json()["detail"]

    malformed_pdf = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        files={"file": ("damaged.pdf", b"not a PDF", "application/pdf")},
    )
    assert malformed_pdf.status_code == 422
    assert "PDF is malformed or unreadable" in malformed_pdf.json()["detail"]
    assert not (knowledge_root / code.upper() / "damaged.pdf").exists()
    empty_text = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        files={"file": ("empty.txt", b"   \n", "text/plain")},
    )
    assert empty_text.status_code == 422
    assert "text document is empty" in empty_text.json()["detail"]
    unsupported = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        files={"file": ("slides.pptx", b"unsupported", "application/octet-stream")},
    )
    assert unsupported.status_code == 415
    assert "Supported document formats" in unsupported.json()["detail"]
    _, metadata = store.get_or_load_index(code)
    assert {item["source_id"] for item in metadata} == {999999}

    filename = "Module_4_Notes.md"
    original_content = (
        "Database systems organize structured information using relational tables. "
        "Transactions preserve consistency through atomicity, consistency, isolation, and durability."
    )
    response = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        data={"unit_number": "4"},
        files={"file": (filename, original_content.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 200, response.text
    uploaded = response.json()
    assert uploaded["ingestion_status"] == "indexed"
    assert uploaded["source_id"] == uploaded["document_id"]
    assert uploaded["unit_number"] == 4
    assert uploaded["chunks_created"] > 0
    _, metadata = store.get_or_load_index(code)
    assert 999999 in {item["source_id"] for item in metadata}
    assert uploaded["source_id"] in {item["source_id"] for item in metadata}
    assert all(item["unit_number"] == 4 for item in metadata if item["source_id"] == uploaded["source_id"])

    revised_content = (
        "Database transactions coordinate concurrent operations across persistent storage. "
        "Recovery systems use logs and checkpoints to restore committed changes after failures."
    )
    revised = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        data={"unit_number": "4"},
        files={"file": (filename, revised_content.encode("utf-8"), "text/markdown")},
    )
    assert revised.status_code == 200, revised.text
    assert revised.json()["source_id"] == uploaded["source_id"]
    assert (knowledge_root / code.upper() / filename).read_text(encoding="utf-8") == revised_content
    _, metadata = store.get_or_load_index(code)
    assert any(item["source_id"] == uploaded["source_id"] and "Recovery systems" in item["content"] for item in metadata)

    import pymupdf
    pdf_path = tmp_path / "unit-2-handout.pdf"
    pdf_doc = pymupdf.open()
    pdf_doc.new_page().insert_text(
        (72, 72),
        "Database indexing improves query performance. B-tree indexes organize keys for efficient lookup and updates.",
    )
    pdf_doc.save(pdf_path)
    pdf_doc.close()
    with pdf_path.open("rb") as pdf_file:
        pdf_upload = client.post(
            f"/admin/syllabus/{code}/upload",
            headers=headers,
            files={"file": (pdf_path.name, pdf_file, "application/pdf")},
        )
    assert pdf_upload.status_code == 200, pdf_upload.text
    assert pdf_upload.json()["chunks_created"] > 0
    pdf_source_id = pdf_upload.json()["source_id"]
    assert (knowledge_root / code.upper() / pdf_path.name).exists()

    previous_vectors_before_ocr = store.get_or_load_index(code)[0].ntotal
    scanned_path = tmp_path / "unreadable-handout.pdf"
    scanned_doc = pymupdf.open()
    scanned_page = scanned_doc.new_page()
    scanned_page.insert_image(
        pymupdf.Rect(72, 72, 200, 200),
        pixmap=pymupdf.Pixmap(pymupdf.csRGB, 1, 1, b"\xff\xff\xff", 0),
    )
    scanned_doc.save(scanned_path)
    scanned_doc.close()

    def fail_ocr_setup():
        raise DocumentTextExtractionError("simulated OCR setup failure")

    with monkeypatch.context() as ocr_patch:
        ocr_patch.setattr(KnowledgeIngester, "_tesseract_command", staticmethod(fail_ocr_setup))
        with scanned_path.open("rb") as scanned_file:
            failed_ocr = client.post(
                f"/admin/syllabus/{code}/upload",
                headers=headers,
                files={"file": (scanned_path.name, scanned_file, "application/pdf")},
            )
    assert failed_ocr.status_code == 422
    assert "simulated OCR setup failure" in failed_ocr.json()["detail"]
    assert not (knowledge_root / code.upper() / scanned_path.name).exists()
    assert (knowledge_root / code.upper() / filename).read_text(encoding="utf-8") == revised_content
    assert store.get_or_load_index(code)[0].ntotal == previous_vectors_before_ocr

    db = SessionLocal()
    try:
        assert db.query(Question).filter_by(id=snapshot_id).one().reference_answer == snapshot_answer
    finally:
        db.close()

    previous_vectors = store.get_or_load_index(code)[0].ntotal
    failed_content = (
        "trigger-failure Replacing this content must fail during embedding while the old document remains. "
        "This text is deliberately long enough to pass document extraction validation."
    )
    original_embed = embedder.embed_texts

    def fail_selected_embedding(texts):
        if any("trigger-failure" in text for text in texts):
            raise RuntimeError("simulated embedding outage")
        return original_embed(texts)

    monkeypatch.setattr(embedder, "embed_texts", fail_selected_embedding)
    failed = client.post(
        f"/admin/syllabus/{code}/upload",
        headers=headers,
        data={"unit_number": "4"},
        files={"file": (filename, failed_content.encode("utf-8"), "text/markdown")},
    )
    assert failed.status_code == 422
    assert "simulated embedding outage" in failed.json()["detail"]
    assert (knowledge_root / code.upper() / filename).read_text(encoding="utf-8") == revised_content
    assert store.get_or_load_index(code)[0].ntotal == previous_vectors

    status_response = client.get("/admin/rag/status", headers=headers)
    assert status_response.status_code == 200
    subject_status = next(item for item in status_response.json() if item["subject_code"] == code.upper())
    document_status = next(item for item in subject_status["files"] if item["document_id"] == uploaded["document_id"])
    assert document_status["ingestion_status"] == "failed"
    assert "simulated embedding outage" in document_status["ingestion_error"]
    assert document_status["chunks_count"] == revised.json()["chunks_created"]

    deleted = client.delete(
        f"/admin/syllabus/{code}/documents/{filename}",
        headers=headers,
    )
    assert deleted.status_code == 200, deleted.text
    assert not (knowledge_root / code.upper() / filename).exists()
    assert (knowledge_root / code.upper() / pdf_path.name).exists()
    _, metadata = store.get_or_load_index(code)
    assert {item["source_id"] for item in metadata} == {999999, pdf_source_id}

    db = SessionLocal()
    try:
        db.query(Question).filter_by(id=snapshot_id).delete()
        db.query(KnowledgeChunk).filter(KnowledgeChunk.subject_id == subject_id).delete()
        db.query(KnowledgeDocument).filter(KnowledgeDocument.subject_id == subject_id).delete()
        db.query(Subject).filter(Subject.id == subject_id).delete()
        db.commit()
    finally:
        db.close()
