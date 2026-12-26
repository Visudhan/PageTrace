# Phase 6.1 — PageTrace UI/UX refinement

## Changes

### Search and homepage
- Reduced the input to one initial row; retained multiline input with Shift+Enter and bounded resizing.
- Accessible labels, visible focus styles, native keyboard controls, and IME-safe Enter handling.
- Results use “Matching passages” instead of repeating the submitted question.
- Centered welcome and search layout; prominent keyboard-accessible upload/drop area shares upload handling with the dialog.
- Suggested searches appear when the library has documents.

### Results and sources
- Clear document heading, page and rank; matching whole query terms are rendered as React text/mark elements, never injected HTML.
- Readable passage line spacing, Expand/Collapse controls, Copy Passage with success/error feedback.
- Copy always preserves the original extracted passage, including formatting artifacts.
- Selected result gets a border, ring, and text label. Rank movement indicators remain.
- Source panel prioritizes document details and full source text. Retrieval Details is collapsed by default, with an optional default-open preference.
- Available cosine distance, cross-encoder score, candidate count, rank and latency metrics remain accessible. Unavailable score/candidate cards and score columns are omitted.
- Empty source panel removed. Close and reopen via the result heading; narrow screens use a full-height dialog, with one vertical source scroll area.
- Focus returns to the result after closing its dialog/panel; navigation drawer closure restores focus to its opener.

### Notifications and visual styling
- Info/success banners expire after approximately four seconds without resetting their timer on ordinary rerenders.
- Errors and indexing warnings remain manually dismissible. Starting a new search clears stale workspace banners.
- Refined light-background/card separation and borders; dark palette retained.
- Consistent card spacing, restrained transitions and reduced-motion support.
- Fixed collapsed sidebar header crowding and mobile drawer spacing.
- No new dependencies.

## PDF formatting investigation

Read-only inspection of the local stored chunks found 135 passages with 893 line breaks. Private-use glyph counts were:

| Glyph | Occurrences | Source evidence |
|---|---:|---|
| U+F097 | 225 | OpenSymbol list marker before prose |
| U+F0A1 | 76 | OpenSymbol list marker before prose |
| U+F0F7 | 13 | OpenSymbol nested list marker |
| U+F0E6 | 1 | OpenSymbol nested explanation marker |

`pypdf` text visitors associated these isolated glyph runs with the PDF's OpenSymbol font. Passage context confirmed list usage. The UI maps these four glyphs to a spaced bullet **only at line starts**, retaining indentation.

`src/lib/passage.ts` additionally joins a hard newline only when the preceding line has a letter followed by an extraction-style trailing space, the next line starts with a lowercase English word, and neither line contains numbers, mathematical symbols or common code/operator syntax. Blank lines, headings, indentation, ambiguous wraps and hyphenation remain intact.

This is deliberately conservative: it is not a general PDF repair algorithm. Unknown private-use glyphs, Unicode letters, punctuation, mathematical symbols and technical expressions are retained. No blanket Unicode compatibility normalization or dehyphenation is performed.

Normalization happens only while rendering. Stored chunks, embeddings, API responses and evaluation data are unchanged. The source panel's **Show original extracted passage** toggle and Copy Passage provide access to the exact original.

## Automated verification

| Check | Result |
|---|---|
| `npm test -- --run` | 46 passed, 7 files |
| `npm run typecheck` | Passed |
| `npm run build` | Passed; also runs TypeScript |
| Backend `python -m pytest -q` | 52 passed, 2 skipped |

Regression coverage includes upload/duplicates/errors/limits, document filtering, request contracts, re-ranking/fallback, source inspection, backend unavailability, history, theme switching and keyboard search focus.

New/updated interaction coverage includes formatting preservation, safe highlights, expansion, original text view/copy, clipboard denial, automatic/manual dismissal, stale-banner cleanup, homepage drop upload followed by suggestions, hidden empty panels, collapsible metrics, reopen behavior and mobile/tablet source dialogs.

Production gzip sizes: **168.44 kB main JS**, **0.95 kB lazy inspection JS**, **8.62 kB CSS**.

## Browser verification

Used the installed Microsoft Edge in headless mode through its DevTools protocol, without installing Playwright or downloading a browser. API responses were synthetic fixtures injected into this isolated browser profile; this check assessed rendering and interaction rather than live retrieval.

| Width | Themes | Layout checks |
|---|---|---|
| 375px | Light + dark | Wrapped controls, 16px input, cards, full-width source dialog, navigation drawer |
| 768px | Light + dark | Centered search, two-column suggestions, source drawer, navigation |
| 1366px | Light + dark | Sidebar, results, optional 360px source panel |
| 1920px | Light + dark | Bounded reading width, sidebar, optional 400px source panel |

Captured **45 screenshots** across empty homepage, uploaded homepage, results, selected source, expanded retrieval details, navigation drawers, and an expanded result. Automated geometry checks detected **no horizontal overflow** in the root, main workspace or source/navigation dialogs. Representative screenshots were opened and visually reviewed for hierarchy, contrast, clipping, typography and spacing.

Real browser keyboard events verified Enter to open a source, Escape to close, restoration of result focus, Tab to Expand, and Enter to expand.

Local artifacts (temporary, not committed): browser report JSON, 45 PNG screenshots, and the DevTools review script were kept outside the repository in a temporary folder.

Unverified: physical-device touch/virtual keyboards, Safari/Firefox, screen-reader announcements and OS-native file-picker dialogs. Unit tests cover clipboard success/failure; browser clipboard permission UX was not manually reviewed.

Cloud generation remains disabled. No retrieval/re-ranking algorithms, embeddings or backend contracts changed; no held-out evaluation or Phase 7 work was performed.
