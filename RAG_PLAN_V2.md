# RAG implementation plan for OpenCode

Build a local app that answers questions about English PDFs and shows the passages behind each answer. Start with the synthetic DBMS example in phase 2. The same pipeline can later search research papers.

**Demo goal** — Upload two PDFs, ask a question in your own words, check the cited page, and demonstrate what happens when the answer is missing. Show measured results comparing search with and without re-ranking.

## Start in the existing Windows repository

The repository is already initialized. Save this revision as `RAG_PLAN_V2.md` in the repository root. If you downloaded it to the default Downloads folder, run these commands in PowerShell. Skip the copy if the file is already in the project.

```powershell
Set-Location -LiteralPath '<repository-root>' -ErrorAction Stop
Copy-Item -LiteralPath "$HOME\Downloads\RAG_PLAN_V2.md" -Destination . -ErrorAction Stop
git rev-parse --show-toplevel
py -3.11 --version
opencode
```

Confirm the repository root and Python version before implementation. Your review reports Python 3.11.9 through the launcher and Python 3.10 through plain `python`. Keep the global installation untouched. OpenCode's coding model is independent of the app's answer model.

### Paste into OpenCode in Build mode

```text
Read RAG_PLAN_V2.md in the current repository. Follow this revision.
Implement phase 1 only. Verify the interpreter before installing anything.
Preserve existing work. Run the tests, check the live endpoint, then
verify the pinned dependencies in a second clean environment. Show the
actual outputs, explain the files and update PROGRESS.md. Report any
skipped checks. Stop before phase 2. Do not commit or push.
```

### Reuse this prompt for each later phase

Replace N with the phase number. Use Plan first if you want to review the proposed changes.

```text
Read RAG_PLAN_V2.md and PROGRESS.md. Implement phase N only.
Preserve working features. Run the previous tests and the new checks.
Show one real example with its output and explain how the data changed.
Update PROGRESS.md with files changed, commands, results and skipped
checks. Stop after this phase. Do not invent results or push to GitHub.
```

If a check fails, paste this in the same session.

```text
Reproduce the failure, explain the cause in plain language, make the
smallest fix and rerun the failing check plus the earlier tests. Keep
the original acceptance criteria. Show any remaining blocker.
```

## Design choices

| Component | Starting choice | Responsibility |
|---|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn, pytest, HTTPX | Serve the API and test each step |
| PDF parser | pypdf | Extract text separately for each PDF page |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 | Turn questions and passages into comparable vectors |
| Local vector store | Chroma PersistentClient | Keep chunks, vectors and page metadata across restarts |
| Re-ranker | cross-encoder/ms-marco-MiniLM-L6-v2 | Score the question paired with each candidate passage |
| Answer model | Configurable provider in phase 5 | Write a short answer using the selected evidence |
| Interface | React, TypeScript, Vite | Upload, select documents, ask and inspect sources |

**Memory budget** — The reported 0.61 GB free was one snapshot on an 8 GB laptop. Check available memory in Task Manager before model loads. Close unused apps, use one server process, small batches and one request at a time. CPU is the starting point for retrieval. Check the installed PyTorch build inside the project before assuming RTX acceleration. Keep models lazy-loaded and avoid a second server during evaluation. No Ollama, API key or generation model is needed through phase 4.

**Scope** — Single user on localhost, text-based PDFs, one question at a time. Leave OCR, authentication, agents, cloud deployment and conversation memory for later. Use synthetic or public material for development. Keep private PDFs and extracted text out of OpenCode prompts, logs and Git.

## Phase 1 • Make the backend run | Day 1

### 1. Verify Python before installing packages

Check `git status --short` and preserve existing work. Inspect any existing environment before reusing it. If it uses 3.10 or contains unrelated packages, leave it intact and substitute a fresh `.venv311` for `.venv` throughout the commands and README. Stop on any failed command.

```powershell
py -3.11 --version
if (-not (Test-Path .\.venv)) { py -3.11 -m venv .venv }
$python = '.\.venv\Scripts\python.exe'
& $python --version
& $python -c "import sys; print(sys.executable); assert sys.version_info[:2] == (3, 11) and sys.prefix != sys.base_prefix"
```

Expect `Python 3.11.9` on this laptop. Report any patch difference. The project targets Python 3.11.x. If the launcher cannot find it, run `py -0p` and locate the installed interpreter. Use the verified virtual environment executable in all phases. Never install globally.

### 2. Protect local data

Merge these patterns into `.gitignore`. Store every extracted text or JSON cache under the ignored directories. Leave shareable evaluation labels and source JSON trackable.

```gitignore
.venv/
.venv311/
.venv-check*/
__pycache__/
*.py[cod]
.pytest_cache/
.cache/
.env
.env.*
!.env.example
data/
storage/
.chroma/
extracted/
*.pdf
*.extracted.txt
*.extracted.json
frontend/node_modules/
frontend/dist/
```

Verify with `git check-ignore -v --no-index data/example.json storage/example.txt sample.pdf .env frontend/dist/index.html`. Review tracked paths with `git ls-files`. Ignore rules cannot remove tracked files or control what OpenCode reads. Keep private documents outside the repo and agent context. Never expose secrets or private text in logs, screenshots or prompts.

### 3. Build and test the API

- Install only the four direct dependencies below and their dependencies.
- Add `backend/__init__.py`, `backend/main.py` and `tests/test_health.py`. Create a FastAPI application named `app`. Use `fastapi.testclient.TestClient` to assert HTTP 200 and exactly `{"status":"ok"}` from `GET /health`.
- Create `README.md` and `PROGRESS.md`. Document Python 3.11, the actual patch, installation from pins, startup, tests and unresolved issues.

```powershell
& $python -m pip install fastapi uvicorn pytest httpx
& $python -m pip check
& $python -m pytest -q
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window run `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health | Select-Object StatusCode,Content`. Verify [API docs](http://127.0.0.1:8000/docs). Stop only the test server you started, then continue in the original terminal.

### 4. Verify reproducibility

After the tests pass, review any existing requirements before editing. Pin direct and transitive versions from the project environment. Exclude machine-specific paths and credentials. Confirm a clean install on Windows.

```powershell
$pins = & $python -m pip freeze
if ($LASTEXITCODE -ne 0 -or -not $pins) { throw 'Freeze failed' }
$pins | Set-Content -Encoding ascii requirements.txt
$check = ".venv-check-$([guid]::NewGuid().ToString('N'))"
py -3.11 -m venv $check
$verify = Join-Path $check 'Scripts\python.exe'
& $verify -m pip install -r requirements.txt
& $verify -m pip check
& $verify -m pytest -q
```

**Completion check** — Record interpreter version, package checks, test counts in both environments, live status and body, and ignore verification. Mark phase 1 complete only after these checks pass. Refresh the pins after each dependency change.

## Phase 2 • Read PDFs and keep page numbers | Days 2–3

- Add pypdf, python-multipart, a lightweight test PDF generator and the standalone Hugging Face `tokenizers` package. Load only MiniLM's `tokenizer.json` from the cache or download that file alone. Use token offsets for original excerpts. Defer PyTorch and model weights until phase 3.
- Implement `backend/ingest.py` and `backend/chunking.py`. Add `POST /documents` for a multipart PDF and `GET /documents` for the local library.
- Start with a 10 MB upload limit. Check file contents, use a generated storage ID, keep the original name for display and detect duplicates by file content. Store the manifest and chunks locally in a simple format such as JSON.
- Count physical PDF pages from 1. Skip empty pages with a warning. Explain when a scanned PDF needs OCR. Handle malformed and password-protected files cleanly.
- Count content tokens with special tokens disabled. Start at 200 content tokens per chunk with 30 tokens of overlap. Keep every chunk on one page. Preserve the original excerpt and store document ID, filename, page, position and stable chunk ID. Index each final fragment once.
- Generate a tiny two-page test PDF from the following original text using a test fixture. Add a separate long-page test for overlap and the final fragment.

| Page | Text |
|---|---|
| 1 | A primary key uniquely identifies each row in a table. A foreign key links a row to a related table. |
| 2 | Atomicity means all operations in a transaction succeed together or all are undone. Durability means committed changes survive a system failure. |

**Check** — Upload the fixture through the API docs. Inspect the two chunks. The atomicity excerpt must carry page 2. Uploading identical bytes twice must leave the count unchanged.

## Phase 3 • Search before generating answers | Days 4–5

- Resolve compatible Windows Python 3.11 builds of CPU PyTorch, sentence-transformers, transformers and chromadb together in the project environment. Check imports, run one embedding and test persistent Chroma before freezing versions. Record any required wheel source in the README. Ignore global 3.10 package versions.
- Implement `backend/retrieval.py`. Encode chunks and questions with the same MiniLM model and store explicit embeddings in a local Chroma collection using cosine distance. Store model and tokenizer revisions, metric, chunk size, overlap and schema version with the collection. Use cosine distance = 1 − cosine similarity.
- Derive the document ID from file bytes and the chunk ID from a stable serialization of document ID, page, position and text. Upsert batches by chunk ID. Expose only completed documents. Retry after a simulated interruption and verify unchanged IDs and counts. Provide a rebuild command for phase 2 data and configuration changes. Build a fresh collection, verify counts and switch over only after success.
- Add `POST /search` with a nonempty question, optional document IDs and a bounded result count. Return ordered excerpts with filenames, page numbers, chunk IDs and distances. Smaller cosine distance means a closer match.
- In the API docs try the example below. Start with one document. Add a second PDF with similar vocabulary and verify the document filter.

```json
{"question":"If one operation fails, what happens to the rest of the transaction?","k":3}
```

**Check** — The expected evidence is the sentence about atomicity on page 2. Inspect the actual rank. If it is missing, inspect extracted text, chunk boundaries, model selection and filters. Restart the backend and repeat the search without uploading again.

## Phase 4 • Measure and re-rank search results | Days 6–8

Score small batches on CPU. Cap the combined question, passage and special tokens at the smaller of 512 and the re-ranker’s supported limit. Preserve the question by truncating the passage first. Handle questions that exceed the budget with an explicit validation message. Test both limits.

Use three to five public or self-written PDFs with enough similar content to make search meaningful. Aim for at least 30 chunks. A two-page fixture only checks plumbing.

1. Create `evaluation/questions.jsonl` with 20 answerable questions and 5 whose answers are absent. Write questions in different words from the PDFs. Verify every expected page yourself before running comparisons. Record expected evidence and the document set.
2. Set aside 5 answerable and 2 unanswered examples for debugging. Keep the other 15 answerable and 3 unanswered examples for the final comparison. Freeze the split, documents and labels before tuning. Keep test labels out of the search index.
3. Implement `evaluation/run.py`. Retrieve up to 10 candidates once per question. For the baseline, take the first 3. For the second run, score the **same candidates** with the cross-encoder, sort by descending score and take 3. Expose a re-ranking toggle in search.
4. Save per-question ranks, comparable timings after warm-up and aggregate results. Use the same machine and corpus for both runs. Compute the following on answerable questions only. A hit requires the correct document and page, with supporting text verified during review.

| Metric | How to calculate it |
|---|---|
| Hit@3 | Fraction of questions with relevant evidence in the first three results |
| MRR@3 | Average of 1, 1/2, 1/3 or 0 for the first relevant result at rank 1, 2, 3 or missing |
| Median retrieval time | Middle elapsed time across questions, including re-ranking when enabled |

**Example** — Moving a relevant passage from third to first leaves Hit@3 unchanged and raises that question's reciprocal rank from 0.33 to 1. If the evidence is missing from the first 10 candidates, the re-ranker cannot recover it.

**Check** — Unit-test the metrics with known ranks. Use the debugging examples to inspect at least one failure. Keep the final set untouched until phase 7. Do not assume re-ranking helps.

## Phase 5 • Answer with verifiable sources | Days 9–10

- Implement `backend/answers.py` and `POST /ask`. Run retrieval first, independently of the answer provider. Start with a test double for automated checks. Support a retrieval-only setting and one real provider for the demo. Keep API keys in backend environment variables.
- **Hosted option for limited memory** — Enable a hosted provider only after choosing one and approving the data transfer. Use public or synthetic documents for the demo. Send just the question and three selected excerpts with short IDs. Disable automatic cloud fallback.
- **Local option** — Before downloading, check available memory and disk and close unused apps. If using [Ollama for Windows](https://ollama.com/download/windows), try `ollama pull qwen2.5:3b` and test a short request. Start with `num_ctx` of 2048 and reserve room for the answer. Use `stream: false` and pass a Pydantic JSON schema as `format`. Check `ollama ps` for GPU placement. If resources run low, keep search available and unload the answer model.
- Treat text inside PDFs strictly as evidence. Ignore embedded instructions. Require structured JSON from the selected provider and validate the response with Pydantic. Require a nonempty list of source IDs for each claim or an explicit insufficient-evidence response.
- Map IDs to real metadata in Python. Never accept model-generated page numbers. Reject unknown IDs and unsupported response formats. A valid ID alone does not prove the claim.
- Use a clear fallback such as “I couldn't find that in the selected PDFs.” Test difficult near-misses as well as unrelated questions. Use only the debugging split when adjusting the prompt or any score threshold.
- If the provider times out or is offline, display an availability error and return passages separately. Keep that failure distinct from insufficient evidence.

**Check** — The fixture should support an atomicity answer citing page 2. Ask “How many seconds does a rollback take?” The fixture contains no duration. Expect the fallback. Also test a fabricated source ID, a document containing misleading instructions, invalid JSON and an offline provider. Record real model checks separately from mocked tests.

## Phase 6 • Build the interface | Days 11–12

- Use React with TypeScript and Vite under `frontend/`. Verify reported Node 22.21.0 against the selected Vite release and commit the frontend lockfile when publishing. Bind Vite to 127.0.0.1. Proxy `/api` to `http://127.0.0.1:8000`, stripping the prefix so `/api/health` reaches `/health`. Test that route and document startup.
- Show the uploaded PDFs, indexing state, document selector, question box and answer. Expand each citation to reveal the filename, page and original passage.
- Add a search inspection view showing the initial and final ranks. Include empty, loading, duplicate upload, unreadable PDF, unavailable model and insufficient evidence states.

**Check** — Upload two files from the browser. Ask a question, open its cited excerpt, switch the selected file and ask again. Verify that excluded documents never appear.

## Phase 7 • Document the measured result | Days 13–14

- Run the full test suite and frontend production build. Run both retrieval variants on the held-out questions. Save the corpus version, configuration, model names, machine details, raw rankings and results.
- For the 15 held-out answerable questions, manually check each generated answer against its citations. Count fully supported correct answers, unsupported answers, other incorrect answers and unnecessary abstentions separately. For the 3 absent answers, report correct abstentions as a count out of 3. Report any service errors separately.
- Put actual results, one failure analysis, setup steps, limitations, a simple architecture diagram, a screenshot and a timed demo script in the README. Use synthetic or redistribution-approved material. Share a script to generate the example PDFs. Check rights before sharing any MCA notes. A small evaluation is a demonstration of the method. Avoid broad claims about general accuracy.
- Rehearse a 90-second demo. Spend 15 seconds on upload, 20 on semantic search, 20 on ranking comparison, 20 on a cited answer and 15 on a missing-answer case. Explain whether the measured quality change was worth the latency.

**Done when** — Another person can start the app from the README, reproduce the search comparison on shareable data and verify an answer against the original page.

## Technical references

- [Windows Python launcher](https://docs.python.org/3.11/using/windows.html) and [pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)
- [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) and [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
- [OpenCode agents](https://opencode.ai/docs/agents) and [project instructions](https://opencode.ai/docs/instructions)
- [MiniLM embedding model and input limit](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [Chroma local persistence](https://docs.trychroma.com/docs/run-chroma/clients)
- [Cross-encoder model and scoring example](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)
- [Ollama chat API](https://docs.ollama.com/api/chat) and [local answer model](https://ollama.com/library/qwen2.5:3b)
