"""fetch_papers.py — PubMed E-utilities fetch and parse."""

import datetime
import html
import os
import sys
import time
import xml.etree.ElementTree as ET
import requests


def _parse_esummary(xml: str) -> list[dict]:
    """Parse a PubMed ESummary XML response into a list of paper dicts.

    Each dict has keys: pmid, title, authors, journal, pub_date, abstract.
    Missing fields become "" or None.
    """
    root = ET.fromstring(xml)
    result = []

    for docsum in root.findall(".//DocSum"):
        pmid = docsum.get("Id", "")
        item = {"pmid": pmid}
        for item_elem in docsum.findall(".//Item"):
            name = item_elem.get("Name", "")
            value = (item_elem.text or "").strip()
            if name == "PMID":
                item["pmid"] = value
            elif name == "Title":
                item["title"] = value
            elif name == "FullJournalName":
                item["journal"] = value
            elif name == "PubDate":
                item["pub_date"] = value
            elif name == "Authors":
                item["authors"] = value
            elif name == "Abstract":
                item["abstract"] = value
        for key in ("pmid", "title", "authors", "journal", "pub_date", "abstract"):
            item.setdefault(key, "" if key != "abstract" else None)
        result.append(item)

    return result


def fetch_papers(esearch_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                 esummary_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
                 efetch_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                 retmax: int = 20) -> list[dict]:
    """Fetch the 20 newest PubMed records by publication date.

    Uses esearch (sort=pub_date, retmax=20, 7-day window via mindate/maxdate)
    then esummary + efetch for abstracts, and returns a list of dicts sorted newest-first.
    """
    today = datetime.date.today()
    start = today - datetime.timedelta(days=6)
    search_params = {
        "db": "pubmed",
        "term": "all[sb]",
        "sort": "pub_date",
        "retmax": retmax,
        "usehistory": "n",
        "mindate": start.isoformat(),
        "maxdate": today.isoformat(),
    }
    search_resp = requests.get(esearch_url, params=search_params, timeout=10)
    search_resp.raise_for_status()
    search_root = ET.fromstring(search_resp.text)
    id_list = [id_elem.text for id_elem in search_root.findall(".//Id")]

    if not id_list:
        return []

    summary_params = {"db": "pubmed", "id": ",".join(id_list), "retmode": "json"}
    summary_resp = requests.get(esummary_url, params=summary_params, timeout=10)
    summary_resp.raise_for_status()
    summary_data = summary_resp.json()
    result = summary_data.get("result", {})

    papers = []
    for pmid in id_list:
        doc = result.get(pmid, {})
        authors_str = ", ".join(a.get("name", "") for a in doc.get("authors", []))
        papers.append({
            "pmid": pmid,
            "title": doc.get("title", ""),
            "authors": authors_str,
            "journal": doc.get("source", ""),
            "pub_date": doc.get("pubdate", ""),
            "abstract": doc.get("abstract", None),
        })

    # Fetch abstracts via efetch (xml) for each PMID, with rate limit delay
    abstracts = {}
    for pmid in id_list:
        efetch_params = {"db": "pubmed", "id": pmid, "retmode": "xml"}
        efetch_resp = requests.get(efetch_url, params=efetch_params, timeout=10)
        efetch_resp.raise_for_status()
        efetch_root = ET.fromstring(efetch_resp.text)
        abstract_texts = efetch_root.findall(".//AbstractText")
        if not abstract_texts:
            abstract_text = None
        else:
            texts = [t.text for t in abstract_texts if t.text]
            abstract_text = "\n".join(texts) if texts else None
        abstracts[pmid] = abstract_text
        time.sleep(0.4)  # Respect NCBI rate limit (3 req/sec)

    for paper in papers:
        paper["abstract"] = abstracts.get(paper["pmid"])

    # Skip records with no usable publication date per spec
    papers = [p for p in papers if p["pub_date"]]

    def sort_key(p):
        return p["pub_date"].split()[0] if p["pub_date"] else ""

    papers.sort(key=sort_key, reverse=True)
    return papers


def translate_to_japanese(text: str | None) -> str | None:
    """Translate text to Japanese via DeepL API.

    Returns None for None/empty input or on any error (graceful fallback).
    Requires `DEEPL_API_KEY` env var.
    """
    if not text:
        print(f"DEBUG: translate_to_japanese called with empty text: {text!r}", file=sys.stderr)
        return None

    api_key = os.environ.get("DEEPL_API_KEY")
    print(f"DEBUG: DEEPL_API_KEY present: {bool(api_key)}", file=sys.stderr)
    if not api_key:
        print("WARNING: DEEPL_API_KEY not set, abstracts will be omitted.", file=sys.stderr)
        return None

    try:
        resp = requests.post(
            "https://api-free.deepl.com/v2/translate",
            data={"auth_key": api_key, "text": text, "target_lang": "JA"},
            timeout=10,
        )
        print(f"DEBUG: DeepL response status: {resp.status_code}", file=sys.stderr)
        resp.raise_for_status()
        data = resp.json()
        translated = data["translations"][0]["text"]
        print(f"DEBUG: Translated: {translated[:50]}...", file=sys.stderr)
        return translated
    except Exception as e:
        print(f"DEBUG: DeepL translation error: {e}", file=sys.stderr)
        return None


def generate_html(papers: list[dict]) -> str:
    """Generate complete HTML document with paper list.

    Each paper is a card with:
    - h2 title
    - small authors/journal/date
    - p abstract (or "要約なし" if None)
    - a PubMed link
    """
    html_parts = [
        "<!DOCTYPE html>",
        "<html lang=\"ja\">",
        "<head>",
        "  <meta charset=\"UTF-8\">",
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">",
        "  <title>Health Papers</title>",
        "  <style>",
        "    body { font-family: sans-serif; margin: 2rem; }",
        "    .card { margin-bottom: 1.5rem; padding: 1rem; border: 1px solid #ddd; border-radius: 4px; }",
        "    .title { font-size: 1.5rem; margin: 0; }",
        "    .meta { font-size: 0.9rem; color: #666; }",
        "    .abstract { margin-top: 0.5rem; }",
        "    .pubmed-link { display: inline-block; margin-top: 0.5rem; color: #0066cc; text-decoration: none; }",
        "  </style>",
        "</head>",
        "<body>",
        "  <h1>最新健康論文</h1>",
    ]

    if not papers:
        html_parts.append("  <p>最新の論文が見つかりません。</p>")
    else:
        for paper in papers:
            html_parts.append("  <div class=\"card\">")
            html_parts.append(f"    <h2 class=\"title\">{html.escape(paper['title'])}</h2>")
            html_parts.append(f"    <div class=\"meta\">")
            html_parts.append(f"      <strong>著者:</strong> {html.escape(paper['authors'])}")
            html_parts.append(f"      <br><strong>雑誌:</strong> {html.escape(paper['journal'])}")
            html_parts.append(f"      <br><strong>公開日:</strong> {html.escape(paper['pub_date'])}")
            html_parts.append("    </div>")
            if paper.get("abstract"):
                html_parts.append(f"    <p class=\"abstract\">{html.escape(paper['abstract'])}</p>")
            else:
                html_parts.append("    <p class=\"abstract\">(要約なし)</p>")
            html_parts.append(f"    <a class=\"pubmed-link\" href=\"https://pubmed.ncbi.nlm.nih.gov/{paper['pmid']}\">PubMed</a>")
            html_parts.append("  </div>")

    html_parts.append("</body>")
    html_parts.append("</html>")

    return "\n".join(html_parts)


def main() -> int:
    """Main entry point: fetch papers, translate abstracts, write index.html.
    
    Returns 0 on success, non-zero on hard failure.
    """
    if not os.environ.get("DEEPL_API_KEY"):
        print("WARNING: DEEPL_API_KEY not set, abstracts will be omitted.", file=sys.stderr)

    try:
        papers = fetch_papers()
    except Exception as e:
        print(f"WARNING: PubMed fetch failed ({e}), publishing empty list.", file=sys.stderr)
        papers = []

    for paper in papers:
        orig = paper.get("abstract")
        paper["abstract"] = translate_to_japanese(paper.get("abstract"))
        print(f"DEBUG: PMID {paper['pmid']} abstract before: {orig is not None}, after: {paper['abstract'] is not None}", file=sys.stderr)

    html = generate_html(papers)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated index.html with {len(papers)} papers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
