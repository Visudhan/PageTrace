"""Generate the frozen four-PDF evaluation corpus and its manifest.

The PDFs are self-written, deterministic (fixed metadata date), and isolated
from user data under evaluation/pdfs/. Run `python -m evaluation.generate_pdfs`
to regenerate or `--check` to verify the existing files against questions.jsonl.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

from backend import chunking, config, embeddings, ingest
from evaluation.corpus_content import CORPUS

EVAL_DIR = Path(__file__).resolve().parent
PDF_DIR = EVAL_DIR / "pdfs"
QUESTIONS_PATH = EVAL_DIR / "questions.jsonl"
MANIFEST_PATH = EVAL_DIR / "manifest.json"
DATASET_VERSION = "phase4-eval-v1"
FIXED_CREATION_DATE = datetime(2024, 1, 1, 0, 0, 0)
MAX_LINE_CHARS = 95


def load_questions() -> list[dict]:
    return [
        json.loads(line)
        for line in QUESTIONS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def make_pdf(pages: list[list[str]]) -> bytes:
    """Render one sentence per PDF line so extracted text keeps exact evidence."""
    for page_number, sentences in enumerate(pages, start=1):
        for sentence in sentences:
            if len(sentence) > MAX_LINE_CHARS:
                raise ValueError(
                    f"Page {page_number} sentence exceeds {MAX_LINE_CHARS} chars: {sentence}"
                )
    pdf = FPDF()
    pdf.set_creation_date(FIXED_CREATION_DATE)
    pdf.set_auto_page_break(auto=False)
    for sentences in pages:
        pdf.add_page()
        pdf.set_margins(15, 15, 15)
        pdf.set_font("Helvetica", size=9)
        for sentence in sentences:
            pdf.multi_cell(
                0,
                6,
                text=sentence,
                align="L",
                new_x="LMARGIN",
                new_y="NEXT",
            )
    return pdf.output()


def build_manifest() -> dict:
    """Verify extracted pages, chunk counts and every expected evidence label."""
    questions = load_questions()
    split_counts = Counter(
        (q["split"], q["answerable"]) for q in questions
    )
    expected_splits = {
        ("dev", True): 5,
        ("dev", False): 2,
        ("heldout", True): 15,
        ("heldout", False): 3,
    }
    if dict(split_counts) != expected_splits:
        raise ValueError(
            f"Frozen split mismatch: got {dict(split_counts)}, expected {expected_splits}"
        )
    paraphrases: dict[str, set[str]] = {}
    for q in questions:
        paraphrases.setdefault(q["paraphrase_group"], set()).add(q["split"])
    if any(len(splits) > 1 for splits in paraphrases.values()):
        raise ValueError("Paraphrase group leaks across splits.")

    tokenizer = chunking.get_tokenizer()
    filename_to_id: dict[str, str] = {}
    pdf_records = []
    for filename, pages in CORPUS.items():
        path = PDF_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing evaluation PDF: {path}")
        content = path.read_bytes()
        page_texts = ingest.extract_pages(content)
        if len(page_texts) != len(pages):
            raise ValueError(f"{filename}: expected {len(pages)} pages, got {len(page_texts)}")
        document_id = hashlib.sha256(content).hexdigest()
        filename_to_id[filename] = document_id
        chunk_count = 0
        for page_number, page_text in enumerate(page_texts, start=1):
            token_count = len(tokenizer.encode(page_text, add_special_tokens=False).ids)
            if token_count > config.CHUNK_SIZE_TOKENS:
                raise ValueError(
                    f"{filename} page {page_number} has {token_count} tokens; "
                    f"exceeds {config.CHUNK_SIZE_TOKENS} and would create extra chunks."
                )
            chunks, _ = chunking.chunk_pages([page_text], document_id, filename)
            chunk_count += len(chunks)
        pdf_records.append(
            {
                "filename": filename,
                "sha256": document_id,
                "document_id": document_id,
                "size_bytes": len(content),
                "page_count": len(page_texts),
                "chunk_count": chunk_count,
            }
        )

    if sum(record["chunk_count"] for record in pdf_records) < 30:
        raise ValueError("Evaluation corpus has fewer than 30 chunks.")

    for q in questions:
        if not q["answerable"]:
            continue
        if len(q["expected_document_ids"]) != 1 or len(q["expected_pages"]) != 1:
            raise ValueError(f"{q['question_id']}: expected one document and one page.")
        doc_id = q["expected_document_ids"][0]
        page = q["expected_pages"][0]
        id_to_filename = {value: key for key, value in filename_to_id.items()}
        if doc_id not in id_to_filename:
            raise ValueError(f"{q['question_id']}: unknown document ID {doc_id}")
        filename = id_to_filename[doc_id]
        path = PDF_DIR / filename
        extracted = ingest.extract_pages(path.read_bytes())
        evidence = q["expected_evidence"]
        if evidence not in extracted[page - 1]:
            raise ValueError(
                f"{q['question_id']}: expected evidence is not on {filename} page {page}"
            )
        chunks, _ = chunking.chunk_pages([extracted[page - 1]], doc_id, filename)
        if not any(evidence in str(c["text"]) for c in chunks):
            raise ValueError(
                f"{q['question_id']}: evidence is missing from the indexed chunk"
            )

    return {
        "dataset_version": DATASET_VERSION,
        "split_counts": {
            "dev": {"answerable": 5, "unanswerable": 2},
            "heldout": {"answerable": 15, "unanswerable": 3},
        },
        "total_questions": len(questions),
        "total_chunks": sum(record["chunk_count"] for record in pdf_records),
        "question_sha256": hashlib.sha256(QUESTIONS_PATH.read_bytes()).hexdigest(),
        "chunking": {
            "chunk_size_tokens": config.CHUNK_SIZE_TOKENS,
            "chunk_overlap_tokens": config.CHUNK_OVERLAP_TOKENS,
            "embedding_model_id": config.EMBEDDING_MODEL_ID,
            "embedding_model_revision": embeddings.get_model_revision(),
        },
        "pdfs": pdf_records,
        "document_id_to_filename": {value: key for key, value in filename_to_id.items()},
        "evidence_verified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Verify existing PDFs without rewriting"
    )
    args = parser.parse_args()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    if not args.check:
        for filename, pages in CORPUS.items():
            content = make_pdf(pages)
            (PDF_DIR / filename).write_bytes(content)
            print(f"wrote {filename}: {len(content)} bytes")
    manifest = build_manifest()
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"manifest verified: {manifest['total_chunks']} chunks, "
        f"{manifest['total_questions']} questions, "
        f"{sum(r['size_bytes'] for r in manifest['pdfs'])} PDF bytes"
    )


if __name__ == "__main__":
    main()
