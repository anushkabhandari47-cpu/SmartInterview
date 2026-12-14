import time
import zipfile
import os
import shutil
import subprocess
import re
from collections import Counter
import math
from pathlib import Path
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
import pymupdf

from app.core.config import KNOWLEDGE_BASE_DIR
from app.models.subject import Subject
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.services.knowledge_scanner import KnowledgeScanner
from app.services.resume_parser import ResumeParserService
from app.rag.chunker import SemanticChunker
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import SubjectVectorStore, extract_source_unit


class DocumentTextExtractionError(ValueError):
    """An uploaded knowledge document cannot be read as its declared file type."""


MAX_PDF_PAGES = 100
MAX_OCR_PAGES = 40
MAX_OCR_PAGE_SECONDS = 20
MAX_OCR_DOCUMENT_SECONDS = 180
OCR_DPI = 200
MAX_OCR_PIXELS = 12_000_000
MIN_MEANINGFUL_TEXT = 30
OCR_LANGUAGE = "eng"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


class KnowledgeIngester:
    """
    Ingestion engine for SmartInterview's internal technical knowledge base.
    
    Extracts text from PDFs, DOCX, and text materials in knowledge_base/{SUBJECT}/,
    creates semantic chunks with topic tags, generates all-MiniLM-L6-v2 embeddings on CPU,
    and indexes them into subject-partitioned FAISS vector stores and SQLite.
    """

    def __init__(self, db: Session, vector_store: Optional[SubjectVectorStore] = None):
        self.db = db
        self.vector_store = vector_store or SubjectVectorStore()
        self.chunker = SemanticChunker(target_chunk_size=500, chunk_overlap=80)
        self.embedder = EmbeddingService.get_instance()

    def extract_file_content(self, file_path: Path) -> str:
        """Extracts text content based on file suffix."""
        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            try:
                # Open from memory so MuPDF cannot keep a Windows file handle
                # on the staging file while the upload replaces or removes it.
                pdf_bytes = file_path.read_bytes()
                with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
                    if document.needs_pass:
                        raise DocumentTextExtractionError(
                            "This PDF is password-protected. Remove its password and upload it again."
                        )
                    if document.page_count > MAX_PDF_PAGES:
                        raise DocumentTextExtractionError(
                            f"This PDF has {document.page_count} pages; the upload limit is {MAX_PDF_PAGES} pages."
                        )
                    pages = list(document)
                    page_texts = [ResumeParserService.clean_text(page.get_text("text")) for page in pages]
                    page_has_images = [bool(page.get_images(full=True)) for page in pages]
                    return self._extract_pdf_text_with_ocr(pages, page_texts, page_has_images)
            except DocumentTextExtractionError:
                raise
            except Exception as exc:
                raise DocumentTextExtractionError(
                    f"The PDF is malformed or unreadable: {exc}"
                ) from exc

        if suffix == ".docx":
            try:
                if not zipfile.is_zipfile(file_path):
                    signature = file_path.read_bytes()[:8]
                    if signature.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
                        raise DocumentTextExtractionError(
                            "This DOCX appears to be password-protected. Remove its password and upload it again."
                        )
                    raise DocumentTextExtractionError(
                        "This DOCX is malformed or unreadable. Re-save it as a valid .docx file and try again."
                    )
                text = ResumeParserService.extract_text_from_docx(file_path)
            except DocumentTextExtractionError:
                raise
            except Exception as exc:
                raise DocumentTextExtractionError(
                    f"The DOCX is malformed or unreadable: {exc}"
                ) from exc
            if not text:
                raise DocumentTextExtractionError("This DOCX is empty or contains no extractable text.")
            return text

        if suffix in {".txt", ".md"}:
            try:
                raw = file_path.read_bytes()
                if not raw:
                    raise DocumentTextExtractionError("This text document is empty.")
                if b"\x00" in raw:
                    raise DocumentTextExtractionError(
                        "This file contains binary data and cannot be read as TXT or MD text."
                    )
                text = ResumeParserService.extract_text_from_txt(raw)
            except DocumentTextExtractionError:
                raise
            except Exception as exc:
                raise DocumentTextExtractionError(f"The text document is unreadable: {exc}") from exc
            if not text:
                raise DocumentTextExtractionError("This text document is empty.")
            return text

        raise DocumentTextExtractionError(
            "Unsupported document format. Supported formats are PDF, DOCX, TXT, and MD."
        )

    @staticmethod
    def _tesseract_command() -> tuple[str, Optional[str]]:
        """Locate Tesseract and verify the required English language data is installed."""
        executable = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
        if not executable:
            raise DocumentTextExtractionError(
                "OCR is required for this scanned PDF, but Tesseract OCR is not installed or not on PATH. "
                "Install Tesseract 5 with English (eng.traineddata), add its folder to PATH, and restart SmartInterview."
            )

        tessdata = None
        configured_tessdata = os.getenv("TESSDATA_PREFIX")
        if configured_tessdata:
            configured_path = Path(configured_tessdata)
            if (configured_path / "eng.traineddata").is_file():
                tessdata = str(configured_path)
            elif (configured_path / "tessdata" / "eng.traineddata").is_file():
                tessdata = str(configured_path / "tessdata")
            else:
                tessdata = configured_tessdata
        args = [executable, "--list-langs"]
        if tessdata:
            args.extend(["--tessdata-dir", tessdata])
        try:
            check = subprocess.run(
                args,
                capture_output=True,
                timeout=10,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DocumentTextExtractionError("Tesseract did not respond while checking OCR language data.") from exc
        except OSError as exc:
            raise DocumentTextExtractionError(f"Tesseract could not be started: {exc}") from exc
        output = (check.stdout + check.stderr).decode("utf-8", errors="replace")
        if check.returncode != 0:
            raise DocumentTextExtractionError(
                "Tesseract could not load its language data. Install eng.traineddata or set TESSDATA_PREFIX."
            )
        languages = {line.strip() for line in output.splitlines()}
        if OCR_LANGUAGE not in languages:
            raise DocumentTextExtractionError(
                "Tesseract is installed but English OCR data (eng.traineddata) is missing. "
                "Install the English language pack or set TESSDATA_PREFIX to its tessdata folder."
            )
        return executable, tessdata

    @staticmethod
    def _ocr_pdf_page(
        page: pymupdf.Page,
        page_number: int,
        executable: str,
        tessdata: Optional[str],
        timeout: float,
    ) -> str:
        """OCR one rendered PDF page without writing page images to disk."""
        width = page.rect.width * OCR_DPI / 72
        height = page.rect.height * OCR_DPI / 72
        if width <= 0 or height <= 0 or width * height > MAX_OCR_PIXELS:
            raise DocumentTextExtractionError(
                f"PDF page {page_number} is too large to OCR safely at {OCR_DPI} DPI."
            )

        try:
            image_bytes = page.get_pixmap(dpi=OCR_DPI, alpha=False).tobytes("png")
            command = [executable, "stdin", "stdout", "-l", OCR_LANGUAGE, "--psm", "3"]
            if tessdata:
                command.extend(["--tessdata-dir", tessdata])
            environment = os.environ.copy()
            environment.setdefault("OMP_THREAD_LIMIT", "1")
            result = subprocess.run(
                command,
                input=image_bytes,
                capture_output=True,
                timeout=timeout,
                check=False,
                env=environment,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DocumentTextExtractionError(
                f"OCR timed out on PDF page {page_number}; the document was not indexed."
            ) from exc
        except DocumentTextExtractionError:
            raise
        except Exception as exc:
            raise DocumentTextExtractionError(f"OCR failed on PDF page {page_number}: {exc}") from exc

        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            if len(detail) > 300:
                detail = detail[:300] + "..."
            raise DocumentTextExtractionError(
                f"OCR failed on PDF page {page_number}"
                + (f": {detail}" if detail else ".")
            )
        return result.stdout.decode("utf-8", errors="replace").strip()

    def _extract_pdf_text_with_ocr(
        self,
        pages: List[pymupdf.Page],
        page_texts: List[str],
        page_has_images: List[bool],
    ) -> str:
        page_texts = self._remove_repeated_pdf_noise(page_texts)
        native_text = "\n\n".join(text for text in page_texts if text)
        needs_full_scan_ocr = len(native_text.strip()) < MIN_MEANINGFUL_TEXT
        ocr_page_numbers = [
            i for i, (text, has_images) in enumerate(zip(page_texts, page_has_images))
            if (
                needs_full_scan_ocr and (text or has_images or pages[i].get_drawings())
                or has_images
                and len(text.strip()) < 1000
                and (len(text.strip()) < MIN_MEANINGFUL_TEXT or self._page_has_large_image(pages[i]))
            )
        ]
        if not ocr_page_numbers:
            if not native_text.strip():
                raise DocumentTextExtractionError("This PDF is empty or contains no extractable text.")
            return ResumeParserService.clean_text(native_text)
        if len(ocr_page_numbers) > MAX_OCR_PAGES:
            raise DocumentTextExtractionError(
                f"This PDF needs OCR on {len(ocr_page_numbers)} pages; the OCR limit is {MAX_OCR_PAGES} pages per upload."
            )

        executable, tessdata = self._tesseract_command()
        started = time.monotonic()
        result_pages = list(page_texts)
        ocr_pages_with_content = 0
        for index in ocr_page_numbers:
            remaining = MAX_OCR_DOCUMENT_SECONDS - (time.monotonic() - started)
            if remaining <= 0:
                raise DocumentTextExtractionError(
                    f"OCR exceeded the {MAX_OCR_DOCUMENT_SECONDS}-second document limit; the PDF was not indexed."
                )
            timeout = min(MAX_OCR_PAGE_SECONDS, remaining)
            ocr_text = self._ocr_pdf_page(pages[index], index + 1, executable, tessdata, timeout)
            if ocr_text:
                ocr_pages_with_content += 1
                result_pages[index] = self._merge_page_text(page_texts[index], ocr_text)

        combined = ResumeParserService.clean_text("\n\n".join(text for text in result_pages if text))
        if not ocr_pages_with_content or not self._has_meaningful_ocr_text(combined):
            raise DocumentTextExtractionError(
                "OCR could not read meaningful text from the scanned pages. The scan may be blank, blurry, or unreadable."
            )
        if len(combined.strip()) < MIN_MEANINGFUL_TEXT:
            raise DocumentTextExtractionError(
                f"The PDF contains only {len(combined.strip())} extractable characters; "
                f"at least {MIN_MEANINGFUL_TEXT} are needed to index it."
            )
        return combined

    @staticmethod
    def _remove_repeated_pdf_noise(page_texts: List[str]) -> List[str]:
        """Drop obvious page numbers and repeated running headers/footers, preserving page layout."""
        if not page_texts:
            return page_texts
        per_page = []
        frequencies = Counter()
        for page_text in page_texts:
            lines = [line.strip() for line in page_text.splitlines() if line.strip()]
            normalized = {" ".join(line.casefold().split()) for line in lines}
            frequencies.update(normalized)
            per_page.append(lines)

        repeated_limit = max(2, math.ceil(len(page_texts) * 0.5))
        repeated_lines = {line for line, count in frequencies.items() if count >= repeated_limit}
        cleaned_pages = []
        for lines in per_page:
            cleaned = []
            for line in lines:
                normalized = " ".join(line.casefold().split())
                page_number = re.fullmatch(r"(?:page\s*)?\d+(?:\s+of\s+\d+)?", normalized)
                labeled_page_number = re.search(r"\bpage\s*(?:no\.?|number)?\s*[:#-]?\s*\d+\b", normalized)
                if page_number or labeled_page_number:
                    continue
                if normalized in repeated_lines:
                    continue
                # Replace known broken glyph placeholders while retaining the readable words around them.
                line = re.sub(r"[\ufffd\uf000-\uf8ff]", " ", line)
                cleaned.append(line)
            cleaned_pages.append(ResumeParserService.clean_text("\n".join(cleaned)))
        return cleaned_pages

    @staticmethod
    def _has_meaningful_ocr_text(text: str) -> bool:
        words = re.findall(r"[^\W\d_]{2,}", text, flags=re.UNICODE)
        letter_count = sum(character.isalpha() for character in text)
        return len(words) >= 4 and letter_count >= 20

    @staticmethod
    def _page_has_large_image(page: pymupdf.Page) -> bool:
        page_area = max(page.rect.width * page.rect.height, 1)
        for image in page.get_images(full=True):
            for rect in page.get_image_rects(image[0]):
                if rect.width * rect.height / page_area >= 0.15:
                    return True
        return False

    @staticmethod
    def _merge_page_text(native_text: str, ocr_text: str) -> str:
        """Append OCR-only lines while avoiding exact duplicates from mixed-content pages."""
        native_lines = [line.strip() for line in native_text.splitlines() if line.strip()]
        normalized_native = {" ".join(line.casefold().split()) for line in native_lines}
        for line in ocr_text.splitlines():
            clean = line.strip()
            normalized = " ".join(clean.casefold().split())
            if normalized and normalized not in normalized_native:
                native_lines.append(clean)
                normalized_native.add(normalized)
        return ResumeParserService.clean_text("\n".join(native_lines))

    def ingest_all_subjects(self, max_files_per_subject: Optional[int] = None) -> Dict[str, Any]:
        start_time = time.time()
        synced_subjects = KnowledgeScanner.sync_subjects_with_db(self.db)
        kb_path = Path(KNOWLEDGE_BASE_DIR)

        total_docs_processed = 0
        total_chunks_processed = 0
        subject_summaries = {}

        for subject in synced_subjects:
            subject_folder = None
            for entry in kb_path.iterdir():
                if entry.is_dir() and entry.name.lower() == subject.code.lower():
                    subject_folder = entry
                    break

            if not subject_folder or not subject_folder.exists():
                continue

            summary = self.ingest_subject(
                subject=subject,
                folder_path=subject_folder,
                max_files=max_files_per_subject
            )
            subject_summaries[subject.name] = summary
            total_docs_processed += summary["documents_indexed"]
            total_chunks_processed += summary["chunks_created"]

        duration = round(time.time() - start_time, 2)
        return {
            "status": "success",
            "total_subjects": len(subject_summaries),
            "total_documents": total_docs_processed,
            "total_chunks": total_chunks_processed,
            "duration_seconds": duration,
            "subjects": subject_summaries,
        }

    def ingest_subject(
        self,
        subject: Subject,
        folder_path: Path,
        max_files: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Ingests curriculum documents (.pdf, .docx, .txt) for a subject domain.
        Excludes fullstack source code directories to guarantee instant, high-speed ingestion.
        """
        valid_extensions = {".pdf", ".docx", ".txt", ".md"}
        excluded_dir_names = {
            "node_modules", ".git", "__pycache__", "dist", "build", "public",
            "bootstrap", "assets", "img", "images", "tests", "test",
            "backend", "frontend", "solution", "src",
        }
        all_files = []

        # 1. Direct educational files in the subject root (reference material only).
        #    Root-level source-code artifacts (.js/.json/.md) are intentionally excluded.
        for f in sorted(folder_path.iterdir()):
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in valid_extensions:
                all_files.append(f)

        # 2. Educational documents that live in subfolders (student guides, notes).
        #    Never descend into dependency, build, asset, or project/source directories.
        for f in sorted(folder_path.rglob("*")):
            if not f.is_file() or f.name.startswith("."):
                continue
            rel_parts = f.relative_to(folder_path).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            rel_dirs = {part.lower() for part in rel_parts[:-1]}
            if rel_dirs & excluded_dir_names:
                continue
            if f.suffix.lower() in valid_extensions and f not in all_files:
                all_files.append(f)

        if subject.code.lower() == "wt":
            all_files = [
                f for f in all_files
                if not self._is_task_guide(f.name)
            ]
            self.cleanup_stale_wt_documents(self.db)

        if max_files:
            all_files = all_files[:max_files]

        subject_chunks: List[Dict[str, Any]] = []
        docs_indexed = 0

        for file_path in all_files:
            text = self.extract_file_content(file_path)
            if not text or len(text.strip()) < 50:
                continue

            db_doc = self.db.query(KnowledgeDocument).filter(
                KnowledgeDocument.subject_id == subject.id,
                KnowledgeDocument.filename == file_path.name
            ).first()

            if not db_doc:
                db_doc = KnowledgeDocument(
                    subject_id=subject.id,
                    filename=file_path.name,
                    file_path=str(file_path.resolve()),
                    file_type=file_path.suffix.lstrip(".").lower(),
                    total_chunks=0,
                    unit_number=extract_source_unit(file_path.relative_to(folder_path).as_posix()),
                    ingestion_status="processing",
                )
                self.db.add(db_doc)
                self.db.commit()
                self.db.refresh(db_doc)

            chunks = self.chunker.chunk_document(
                text=text,
                subject_code=subject.code,
                document_id=db_doc.id,
                source_name=file_path.relative_to(folder_path).as_posix(),
                unit_number=db_doc.unit_number or extract_source_unit(file_path.relative_to(folder_path).as_posix()),
            )

            if not chunks:
                continue

            self.db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == db_doc.id).delete()
            self.db.commit()

            for chunk_data in chunks:
                db_chunk = KnowledgeChunk(
                    document_id=db_doc.id,
                    subject_id=subject.id,
                    topic=chunk_data["topic"],
                    chunk_index=chunk_data["chunk_index"],
                    content=chunk_data["content"],
                    chunk_metadata=chunk_data["metadata"]
                )
                self.db.add(db_chunk)

            db_doc.total_chunks = len(chunks)
            db_doc.unit_number = db_doc.unit_number or extract_source_unit(file_path.relative_to(folder_path).as_posix())
            db_doc.ingestion_status = "indexed"
            db_doc.ingestion_error = None
            self.db.commit()

            subject_chunks.extend(chunks)
            docs_indexed += 1

        chunk_texts = [c["content"] for c in subject_chunks]
        embeddings = self.embedder.embed_texts(chunk_texts)
        chunks_indexed = self.vector_store.replace_chunks(
            subject_code=subject.code,
            embeddings=embeddings,
            chunks=subject_chunks
        )

        return {
            "subject_name": subject.name,
            "subject_code": subject.code,
            "documents_indexed": docs_indexed,
            "chunks_created": chunks_indexed,
        }

    def ingest_document(
        self,
        subject: Subject,
        document: KnowledgeDocument,
        file_path: Path,
        unit_number: Optional[int] = None,
        extracted_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Index only one uploaded document while preserving vectors for its subject's other sources."""
        text = extracted_text if extracted_text is not None else self.extract_file_content(file_path)
        if not text or len(text.strip()) < 30:
            count = len(text.strip()) if text else 0
            raise DocumentTextExtractionError(
                f"This document contains only {count} extractable characters; at least 30 are needed to index it."
            )

        resolved_unit = unit_number if unit_number is not None else extract_source_unit(document.filename)
        chunks = self.chunker.chunk_document(
            text=text,
            subject_code=subject.code,
            document_id=document.id,
            source_name=document.filename,
            unit_number=resolved_unit,
        )
        if not chunks:
            raise ValueError("No indexable text chunks were produced for this document.")

        embeddings = self.embedder.embed_texts([chunk["content"] for chunk in chunks])
        indexed_count = self.vector_store.replace_document_chunks(
            subject_code=subject.code,
            source_id=document.id,
            embeddings=embeddings,
            chunks=chunks,
        )

        self.db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == document.id).delete()
        for chunk_data in chunks:
            self.db.add(KnowledgeChunk(
                document_id=document.id,
                subject_id=subject.id,
                topic=chunk_data["topic"],
                chunk_index=chunk_data["chunk_index"],
                content=chunk_data["content"],
                chunk_metadata=chunk_data["metadata"],
            ))
        document.total_chunks = indexed_count
        document.unit_number = resolved_unit
        document.ingestion_status = "indexed"
        document.ingestion_error = None
        self.db.commit()
        return {
            "subject_code": subject.code.upper(),
            "document_id": document.id,
            "documents_indexed": 1,
            "chunks_created": indexed_count,
            "unit_number": resolved_unit,
        }

    @staticmethod
    def _is_task_guide(filename: str) -> bool:
        normalized = filename.casefold().replace("_", " ").replace("-", " ")
        return "student guide" in normalized or "programming tasks" in normalized

    @staticmethod
    def cleanup_stale_wt_documents(db: Session) -> int:
        """Remove WT database chunks for deleted files and excluded task guides."""
        subject = db.query(Subject).filter(Subject.code.ilike("wt")).first()
        if subject is None:
            return 0

        wt_folder = Path(KNOWLEDGE_BASE_DIR) / "WT"
        existing_sources = {
            path.name.casefold()
            for path in wt_folder.rglob("*")
            if path.is_file()
        } if wt_folder.is_dir() else set()

        removed_count = 0
        documents = db.query(KnowledgeDocument).filter(
            KnowledgeDocument.subject_id == subject.id
        ).all()
        for document in documents:
            if (
                document.filename.casefold() in existing_sources
                and not KnowledgeIngester._is_task_guide(document.filename)
            ):
                continue
            db.query(KnowledgeChunk).filter(
                KnowledgeChunk.document_id == document.id
            ).delete(synchronize_session=False)
            db.delete(document)
            removed_count += 1
        if removed_count:
            db.commit()
        return removed_count
