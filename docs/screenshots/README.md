# Screenshot capture checklist

No UI screenshots are bundled in this repository. This folder is reserved for portfolio captures taken from a clean local run using **synthetic or public PDFs only**.

Capture the following eight views before adding images to a portfolio page or README:

| # | View | What to show | Suggested filename |
|---|---|---|---|
| 1 | Homepage | Initial centered search, upload drop zone, empty library state | `01-homepage.png` |
| 2 | Document upload | Upload dialog or drop zone with a synthetic PDF and a populated document library | `02-document-upload.png` |
| 3 | Semantic search | Query, result cards with page reference and cosine distance, re-ranking off | `03-semantic-search.png` |
| 4 | Re-ranked search | Same query with re-ranking on; rank movement and cross-encoder score visible | `04-reranked-search.png` |
| 5 | Source inspection | Selected result with original passage first and retrieval details expanded | `05-source-inspection.png` |
| 6 | Compare Retrieval Mode | Side-by-side original/final columns, linked passage highlighting, summary counts | `06-compare-retrieval.png` |
| 7 | Mobile interface | 375px viewport with navigation drawer or accessible comparison tabs | `07-mobile-interface.png` |
| 8 | Light theme | Desktop light theme showing contrast and card hierarchy | `08-light-theme.png` |

## Capture rules

- Use only the four generated synthetic PDFs (`python -m evaluation.generate_pdfs`) or other public/synthetic documents.
- Remove or blur any private filenames, questions, or passages before publishing.
- Prefer a 1366px or 1440px desktop viewport for views 1–6 and 8; use 375px for view 7.
- Record dark/light theme state in the capture notes if both appear.
- Verify PNG files render and are referenced by relative path when added to documentation. Do not leave broken image links.

Previous local verification captured synthetic-fixture screenshots at 375, 768, 1366, and 1920px in light and dark themes using installed headless Edge. Those temporary files are not repository assets; see `frontend/UI_REFINEMENT.md` and `frontend/COMPARE_RETRIEVAL.md` for verification notes.
