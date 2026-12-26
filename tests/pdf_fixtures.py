"""Lightweight synthetic PDF builders used only by tests and demos."""

from __future__ import annotations

import io

from fpdf import FPDF
from fpdf.enums import EncryptionMethod
from PIL import Image

DBMS_PAGES = [
    "A primary key uniquely identifies each row in a table. "
    "A foreign key links a row to a related table.",
    "Atomicity means all operations in a transaction succeed together or all are undone. "
    "Durability means committed changes survive a system failure.",
]

# One distinct concept per page so each page becomes its own searchable chunk.
DBMS_CONCEPT_PAGES = [
    "A primary key uniquely identifies every row in a relational table. "
    "Its values must be non-null and distinct, so the database can address a single row unambiguously.",
    "A foreign key is a column that references the primary key of another table. "
    "Referential integrity prevents orphan rows and rejects a link to a missing parent record.",
    "Atomicity is the ACID property that treats a transaction as one indivisible unit. "
    "If any operation inside the transaction fails, the entire transaction is rolled back.",
    "Consistency ensures that a transaction moves the database from one valid state to another. "
    "Declared constraints, triggers and data types must still hold after the transaction commits.",
    "Isolation controls how concurrent transactions observe each other's uncommitted work. "
    "Serializable scheduling prevents dirty reads, non-repeatable reads and phantom rows.",
    "Durability guarantees that once a transaction commits, its changes survive a crash. "
    "Write-ahead logging records the change on stable storage before acknowledging the commit.",
    "A B-tree index keeps keys sorted in balanced pages for fast range scans and equality lookups. "
    "Leaf pages link together so an index can walk an ordered range without revisiting the root.",
    "A hash index maps a key through a hash function directly to a bucket of row pointers. "
    "It is very fast for exact equality matches but cannot support ordered range queries.",
    "Normalization to third normal form removes transitive dependencies between non-key columns. "
    "Splitting a table this way reduces update anomalies and duplicate data across rows.",
    "A deadlock occurs when two transactions each hold a lock the other one needs to continue. "
    "The database detects the cycle and aborts one transaction to release its locks.",
    "Two-phase locking requires transactions to acquire all needed locks before releasing any. "
    "The growing phase only obtains locks and the shrinking phase only releases them.",
    "A query optimizer compares candidate execution plans using estimated row counts and costs. "
    "It may choose an index scan, a sequential scan or a join order before running the query.",
]

DISTRACTOR_PAGES = [
    "Sailing on a crisp autumn morning requires checking the wind direction and the tide. "
    "The crew hoists the mainsail, trims the sheets and steers clear of the rocky harbour entrance.",
    "A sourdough starter thrives on a steady feeding schedule of flour and water. "
    "Long, slow fermentation develops a tangy flavour and an open crumb in the finished loaf.",
    "A refractor telescope bends incoming starlight through a curved glass objective lens. "
    "A wide aperture gathers more light, while a steady mount keeps faint planets sharp.",
]

DBMS_CORPUS_PAGES = DBMS_CONCEPT_PAGES + DISTRACTOR_PAGES


def make_text_pdf(pages: list[str]) -> bytes:
    """Create a text-based PDF with one physical page per string in `pages`."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=False)
    pdf.set_font("Helvetica", size=9)
    for text in pages:
        pdf.add_page()
        pdf.set_xy(10, 12)
        pdf.multi_cell(0, 5, text=text if text else " ")
    return bytes(pdf.output())


def make_encrypted_pdf() -> bytes:
    """Create a password-protected PDF."""
    pdf = FPDF()
    pdf.set_encryption(
        owner_password="owner-password",
        user_password="user-password",
        encryption_method=EncryptionMethod.RC4,
    )
    pdf.set_auto_page_break(auto=False)
    pdf.set_font("Helvetica", size=11)
    pdf.add_page()
    pdf.cell(0, 8, text="Protected document", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_scanned_pdf() -> bytes:
    """Create an image-only PDF (no extractable text), simulating a scanned page."""
    image = Image.new("RGB", (180, 60), color="white")
    for x in range(10, 170, 4):
        image.putpixel((x, 30), (0, 0, 0))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    pdf.image(io.BytesIO(buffer.getvalue()), x=20, y=30, w=160)
    return bytes(pdf.output())


def make_invalid_pdf() -> bytes:
    return b"This is plain text, not a PDF file."


def make_corrupt_pdf() -> bytes:
    return b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>>>>> broken <<<\n%%EOF"


def make_oversized_pdf() -> bytes:
    """A small valid PDF padded with a PDF comment past the 10 MB limit."""
    return make_text_pdf(["Oversized test"]) + b"%" + b"x" * (10 * 1024 * 1024)
