import io
import re
from pathlib import Path
from typing import Union, BinaryIO
import pymupdf
import docx


class ResumeParserService:
    """
    Extracts text from candidate resumes in PDF, DOCX, and TXT formats.
    Operates strictly on candidate resumes (candidates never upload technical knowledge material).
    """

    @classmethod
    def clean_text(cls, text: str) -> str:
        """Sanitizes extracted document text, normalizing whitespace and line breaks."""
        if not text:
            return ""
        # Replace non-breaking spaces and carriage returns
        text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
        # Remove consecutive empty lines (more than 2)
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Normalize multiple spaces into single space
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        return "\n".join(lines).strip()

    @classmethod
    def extract_text_from_pdf(cls, file_source: Union[bytes, BinaryIO, Path, str]) -> str:
        """Extracts text from PDF document using PyMuPDF."""
        try:
            if isinstance(file_source, bytes):
                doc = pymupdf.open(stream=file_source, filetype="pdf")
            elif hasattr(file_source, "read"):
                content = file_source.read()
                doc = pymupdf.open(stream=content, filetype="pdf")
            else:
                doc = pymupdf.open(str(file_source))

            pages_text = []
            for page in doc:
                text = page.get_text("text")
                if text:
                    pages_text.append(text)
            doc.close()
            return cls.clean_text("\n\n".join(pages_text))
        except Exception as e:
            raise ValueError(f"Failed to parse PDF resume: {str(e)}")

    @classmethod
    def extract_text_from_docx(cls, file_source: Union[bytes, BinaryIO, Path, str]) -> str:
        """Extracts text from DOCX document using python-docx."""
        try:
            if isinstance(file_source, bytes):
                doc_file = io.BytesIO(file_source)
                doc = docx.Document(doc_file)
            elif hasattr(file_source, "read"):
                content = file_source.read()
                doc = docx.Document(io.BytesIO(content))
            else:
                doc = docx.Document(str(file_source))

            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # Also extract text from any tables in the docx
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)

            return cls.clean_text("\n".join(paragraphs))
        except Exception as e:
            raise ValueError(f"Failed to parse DOCX resume: {str(e)}")

    @classmethod
    def extract_text_from_txt(cls, file_source: Union[bytes, BinaryIO, Path, str]) -> str:
        """Extracts text from plain text document."""
        try:
            if isinstance(file_source, bytes):
                raw = file_source
            elif hasattr(file_source, "read"):
                raw = file_source.read()
            else:
                raw = Path(file_source).read_bytes()

            # Try utf-8 first, fallback to latin-1
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("latin-1", errors="ignore")

            return cls.clean_text(text)
        except Exception as e:
            raise ValueError(f"Failed to parse text resume: {str(e)}")

    @classmethod
    def extract_text(cls, file_content: bytes, filename: str) -> str:
        """Routes file content to appropriate extractor based on extension."""
        lower_name = filename.lower()
        if lower_name.endswith(".pdf"):
            return cls.extract_text_from_pdf(file_content)
        elif lower_name.endswith(".docx"):
            return cls.extract_text_from_docx(file_content)
        elif lower_name.endswith(".txt"):
            return cls.extract_text_from_txt(file_content)
        else:
            raise ValueError(f"Unsupported resume format '{filename}'. Allowed formats: .pdf, .docx, .txt")
