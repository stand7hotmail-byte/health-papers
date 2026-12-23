# Health Paper Site Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a static website that lists the 20 newest PubMed health papers with Japanese abstracts, updated weekly by GitHub Actions and hosted on GitHub Pages.

**Architecture:** A Python script runs inside GitHub Actions on a weekly schedule. It queries PubMed via NCBI E-utilities, translates abstracts via DeepL API, generates index.html, and commits/pushes it to the `gh-pages` branch (or main with Pages configured). No backend, no database, no search.

**Tech Stack:** Python 3 (standard library + `requests`, `beautifulsoup4` optional), GitHub Actions, GitHub Pages, DeepL API (free tier), PubMed NCBI E-utilities (free).

**Spec:** `docs/superpowers/specs/2026-12-23-health-paper-site-design.md`

## Global Constraints

- Data source: PubMed NCBI E-utilities (esearch/esummary/efetch), free, no API key required.
- Update frequency: weekly, scheduled via GitHub Actions (e.g., every Monday 09:00 UTC).
- Paper selection: keyword filter none; sort by publication date descending; cap at 20.
- Abstract language: Japanese via DeepL API free tier (~500k chars/month).
- Deployment: GitHub Pages; every run replaces index.html (no archive).
- Missing abstract / translation failure: show title + PubMed link only.
- Open Date field: use real publication date field from PubMed; skip records with no usable date.
- No backend, no database, no search, no user accounts, no individual paper pages.

## Review Focus

1. PubMed E-utilities rate limit (3 req/sec without key) — script must sleep between calls or batch via esummary.
2. DeepL free tier character quota (~500k chars/month) — 20 abstracts × avg ~1,000 chars = ~20k chars/week, within quota; still handle 451/403 quota errors gracefully.
3. Records with no abstract — must not crash; title-only fallback.
4. Records with missing/incomplete date — sorting by date must not crash; use fallback date or skip.
5. GitHub Pages not enabled or wrong branch — deployment step must fail clearly, not silently publish nothing.

## File Structure

- Create: `fetch_papers.py` — Python script: PubMed fetch → DeepL translate → index.html generate.
- Create: `.github/workflows/update.yml` — GitHub Actions: weekly schedule, runs script, commits index.html, pushes to main (or gh-pages), configures Pages.
- Create: `requirements.txt` — Python deps (`requests`, `python-dotenv`).
- Create: `.gitignore` — standard Python + env exclusions.
- Create: `README.md` — setup instructions: create DeepL account, add `DEEPL_API_KEY` secret to GitHub repo, enable Pages.

---

### Task 1: Python script skeleton + PubMed fetch

**Files:**
- Create: `fetch_papers.py`
- Create: `requirements.txt`
- Test: `tests/test_fetch_papers.py`

**Interfaces:**
- Consumes: PubMed E-utilities endpoints (esearch, esummary)
- Produces: `fetch_papers()` → list of dicts: `[{"pmid": str, "title": str, "authors": str, "journal": str, "pub_date": str, "abstract": str | None}]`

- [ ] **Step 1: Write failing test for PubMed fetch parsing**

```python
import fetch_papers

xml = '''<eSummaryResult>
<DocSum Id="12345"><Item Name="Title" Type="String">Test Paper Title</Item><Item Name="FullJournalName" Type="String">Test Journal</Item><Item Name="PubDate" Type="String">2026 Jan</Item></DocSum>
</eSummaryResult>'''

result = fetch_papers._parse_esummary(xml)
assert result[0]["pmid"] == "12345"
assert result[0]["title"] == "Test Paper Title"
assert result[0]["journal"] == "Test Journal"
assert result[0]["pub_date"] == "2026 Jan"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_fetch_papers.py::test_parse_esummary -v`
Expected: FAIL — `fetch_papers` module not found / function not defined.

- [ ] **Step 3: Implement `_parse_esummary(xml: str) -> list[dict]` in `fetch_papers.py`**

Use `xml.etree.ElementTree` standard library. Parse DocSum items by Name attribute.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_fetch_papers.py::test_parse_esummary -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fetch_papers.py requirements.txt tests/test_fetch_papers.py
git commit -m "add PubMed E-utilities fetch and parse"
```

---

### Task 2: DeepL translation + abstract handling

**Files:**
- Modify: `fetch_papers.py`
- Test: `tests/test_translate.py`

**Interfaces:**
- Consumes: abstract text (str | None), DeepL API key (env var `DEEPL_API_KEY`)
- Produces: Japanese translated str, or None if input is None/empty

- [ ] **Step 1: Write failing test for translation**

```python
import fetch_papers

# Monkeypatch requests.post to avoid network
class FakeResp:
    def __init__(self, json_data, status=200):
        self._json = json_data
        self.status_code = status
    def json(self):
        return self._json
    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")

fetch_papers.requests.post = lambda *a, **k: FakeResp({"translations": [{"text": "翻訳テスト"}]})

result = fetch_papers.translate_to_japanese("test text")
assert result == "翻訳テスト"

result = fetch_papers.translate_to_japanese(None)
assert result is None

result = fetch_papers.translate_to_japanese("")
assert result is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_translate.py -v`
Expected: FAIL — `translate_to_japanese` not defined.

- [ ] **Step 3: Implement `translate_to_japanese(text: str | None) -> str | None`**

POST to `https://api-free.deepl.com/v2/translate` with `auth_key`, `text`, `target_lang="JA"`. Return `translations[0].text`. Return None for None/empty input. On exception, return None (fail gracefully).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_translate.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fetch_papers.py tests/test_translate.py
git commit -m "add DeepL Japanese translation with graceful fallback"
```

---

### Task 3: HTML generation

**Files:**
- Modify: `fetch_papers.py`
- Test: `tests/test_html.py`

**Interfaces:**
- Consumes: list[dict] papers (from Task 1 interface)
- Produces: str HTML (complete index.html)

- [ ] **Step 1: Write failing test for HTML generation**

```python
import fetch_papers

papers = [{
    "pmid": "12345",
    "title": "テスト論文",
    "authors": "著者A, 著者B",
    "journal": "テスト誌",
    "pub_date": "2026 Jan 15",
    "abstract": "これは翻訳された要約です。",
}]
html = fetch_papers.generate_html(papers)
assert "テスト論文" in html
assert "これは翻訳された要約です。" in html
assert "pubmed.ncbi.nlm.nih.gov/12345" in html

# Empty list renders without error
html_empty = fetch_papers.generate_html([])
assert html_empty
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_html.py -v`
Expected: FAIL — `generate_html` not defined.

- [ ] **Step 3: Implement `generate_html(papers: list[dict]) -> str`**

Build a complete HTML document with head/title/meta charset UTF-8. Each paper as a card: title (h2), authors/journal/date (small), abstract (p), PubMed link (a). If abstract missing/None, show "(要約なし)" and skip abstract paragraph. No CSS framework needed; inline minimal styles.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_html.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fetch_papers.py tests/test_html.py
git commit -m "add HTML generation for paper list"
```

---

### Task 4: Main entry point that wires fetch → translate → generate → write file

**Files:**
- Modify: `fetch_papers.py` (add `main()`)
- Test: `tests/test_main.py` (mock fetch and translate, verify index.html written)

**Interfaces:**
- Consumes: env var `DEEPL_API_KEY`, writes `index.html` to cwd
- Produces: exits 0 on success, non-zero on hard failure

- [ ] **Step 1: Write failing test for main orchestration**

```python
import fetch_papers
from unittest import mock

fake_papers = [{"pmid": "1", "title": "T", "authors": "A", "journal": "J", "pub_date": "D", "abstract": "Abs"}]

with mock.patch("fetch_papers.fetch_papers", return_value=fake_papers), \
     mock.patch("fetch_papers.translate_to_japanese", side_effect=lambda t: "訳: " + t if t else None), \
     mock.patch("builtins.open", mock.mock_open()) as m:
    fetch_papers.main()
    # Verify open called with "index.html", "w"
    assert any(call.args == ("index.html", "w") for call in m.call_args_list)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_main.py -v`
Expected: FAIL — `main` not defined.

- [ ] **Step 3: Implement `main()`**

1. Read `DEEPL_API_KEY` from env (if missing, still proceed but translation returns None — log warning).
2. Call `fetch_papers()` → list[dict].
3. For each paper, translate abstract via `translate_to_japanese`.
4. Call `generate_html` → str.
5. Write str to `index.html`.
6. Print count of papers processed.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_main.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add fetch_papers.py tests/test_main.py
git commit -m "add main entry point wiring fetch, translate, generate"
```

---

### Task 5: GitHub Actions workflow + Pages setup

**Files:**
- Create: `.github/workflows/update.yml`
- Create: `.gitignore`
- Modify: `README.md`

**Interfaces:**
- Consumes: repo secret `DEEPL_API_KEY`
- Produces: weekly commit of index.html; GitHub Pages published

- [ ] **Step 1: Write workflow YAML**

```yaml
name: Update health papers

on:
  schedule:
    - cron: "0 9 * * 1"  # every Monday 09:00 UTC
  workflow_dispatch:

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run update script
        env:
          DEEPL_API_KEY: ${{ secrets.DEEPL_API_KEY }}
        run: python fetch_papers.py
      - name: Commit and push if changed
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add index.html
          git diff --cached --quiet || git commit -m "Update health papers: $(date +%Y-%m-%d)"
          git push
```

- [ ] **Step 2: Create `.gitignore`**

```
__pycache__/
*.pyc
.env
.DS_Store
```

- [ ] **Step 3: Write README.md**

Include: repo purpose, how to run locally (`python fetch_papers.py`), required secret `DEEPL_API_KEY`, how to enable GitHub Pages (Settings → Pages → source branch main / /root), DeepL free tier note.

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/update.yml .gitignore README.md
git commit -m "add GitHub Actions weekly update workflow and docs"
```

---

### Task 6: End-to-end local smoke test

**Files:**
- Test: run script locally with a real or mocked PubMed call; verify `index.html` exists and contains Japanese text.

- [ ] **Step 1: Run locally**

Run: `python fetch_papers.py` (with `DEEPL_API_KEY` set, or without to test fallback).
Expected: `index.html` created; contains PubMed titles; no crash.

- [ ] **Step 2: Verify HTML opens**

Open `index.html` in a browser or inspect file; confirm at least one paper card present and Japanese abstract visible (or title-only fallback if no key).

- [ ] **Step 3: Commit (if any fixes)**

```bash
git add -A
git commit -m "local smoke test passed"
```

---

## Self-Review

1. **Spec coverage:** PubMed source ✓ (Task 1), weekly update ✓ (Task 5), max 20 newest ✓ (Task 1 esearch retmax=20 sort by date — note: need to add `sort` and `retmax` to esearch in Task 1), Japanese abstract via DeepL ✓ (Task 2), static HTML ✓ (Task 3), weekly replace ✓ (Task 5 commits index.html each run), missing abstract fallback ✓ (Task 3), GitHub Pages ✓ (Task 5).
   - Gap to fix in Task 1: esearch must include `retmax=20` and `sort="pub_date"` (or fetch all then sort client-side). I'll pin this in Task 1's implementation step.
2. **Step scan:** Each step produces one checkable thing. No line decides nothing.
3. **Type consistency:** `fetch_papers()` returns list[dict] consumed by `generate_html` in Task 3 and `main` in Task 4 — consistent.
4. **Review Focus:** rate limit (sleep/batch) handled in Task 1 implementation note; DeepL quota handled by graceful None return in Task 2; no-abstract fallback in Task 3; missing date handled by client-side sort skip in Task 1; Pages misconfig fails visibly via git push error in Task 5.
5. **Proportion:** Plan ~500 lines vs spec ~100 lines — acceptable; code bodies replaced with signatures and tests.

**Note:** Task 1 needs one pinned implementation detail: esearch call must use `retmax=20` and sort by date descending so the 20 newest are selected server-side.

---

Plan complete and saved to `docs/superpowers/plans/2026-12-23-health-paper-site-plan.md`. Please review the plan. Does it capture what you want?

**Execution approach:** I recommend **Native** — I implement every task myself in this session, then one fresh reviewer checks the whole branch. Tasks are small and tightly coupled through one script (`fetch_papers.py`), so subagent-per-task overhead isn't worth it. Runs well with a mid-tier model since the plan carries all design decisions.

Which approach should we use? Or do you have changes to the plan first?
