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

    # Fetch abstracts in batch to avoid rate limits
    abstracts = {}
    if id_list:
        efetch_params = {
            "db": "pubmed",
            "id": ",".join(id_list),
            "retmode": "xml"
        }
        efetch_resp = requests.get(efetch_url, params=efetch_params, timeout=10)
        efetch_resp.raise_for_status()
        efetch_root = ET.fromstring(efetch_resp.text)
        # Parse each PubmedArticle separately so each PMID gets its own abstract
        for article in efetch_root.findall(".//PubmedArticle"):
            pmid_elem = article.find(".//MedlineCitation/PMID")
            if pmid_elem is None or pmid_elem.text is None:
                continue
            pmid = pmid_elem.text
            abstract_texts = article.findall(".//AbstractText")
            texts = [t.text for t in abstract_texts if t.text]
            abstracts[pmid] = "\n".join(texts) if texts else None

    for paper in papers:
        paper["abstract"] = abstracts.get(paper["pmid"])

    # Skip records with no usable publication date per spec
    papers = [p for p in papers if p["pub_date"]]

    def sort_key(p):
        return p["pub_date"].split()[0] if p["pub_date"] else ""

    papers.sort(key=sort_key, reverse=True)
    return papers


def translate_to_japanese(text: str | None) -> str | None:
    """Translate text to Japanese.
    
    DeepL API キーが設定・有効な場合は DeepL で翻訳し、
    無い・失敗した場合は None を返す（日本語なしよりマシ）。
    """
    if not text:
        return None
    
    api_key = os.environ.get("DEEPL_API_KEY", "").strip()
    if not api_key:
        return text  # No key: keep English
    
    if api_key.endswith(":fx"):
        url = "https://api-free.deepl.com/v2/translate"
    else:
        url = "https://api.deepl.com/v2/translate"
    
    try:
        resp = requests.post(
            url,
            data={"text": text, "target_lang": "JA"},
            headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["translations"][0]["text"]
    except requests.HTTPError as e:
        detail = ""
        try:
            detail = e.response.text[:200]
        except Exception:
            pass
        if not getattr(translate_to_japanese, "_warned", False):
            translate_to_japanese._warned = True
            print(
                f"WARNING: DeepL translation failed ({url}) "
                f"[key length={len(api_key)}, ends={api_key[-3:]!r}]: "
                f"{e} body={detail}",
                file=sys.stderr,
            )
        return None  # Failed: show no summary
    except Exception as e:
        if not getattr(translate_to_japanese, "_warned", False):
            translate_to_japanese._warned = True
            print(f"WARNING: DeepL translation failed ({url}): {e}", file=sys.stderr)
        return None  # Failed: show no summary


def _make_explanation(paper: dict) -> str:
    """論文の「解説」用に平易な日本語の説明文を作成する。

    - abstractがある場合は最初の2〜3文を抽出し、一般人向けに解説文を構成
    - abstractがない場合はタイトルから簡単に見当をつける
    """
    abstract = paper.get("abstract")
    if abstract:
        # 日本語の句点で文を分割し、空白を除去
        sentences = [s.strip() for s in abstract.split("。") if s.strip()]
        # 最初の2〜3文を抽出して1段落（3〜5文）の解説にする
        explanation_sentences = sentences[:3]
        explanation = "。".join(explanation_sentences)
        if not explanation.endswith("。"):
            explanation += "。"
        return explanation
    # abstractがない場合はタイトルから簡易見出し
    title = paper.get("title", "")
    if title:
        return title[:30] + "…についての研究です。"
    return "概要は利用できません。"


def generate_explanation(paper: dict) -> str:
    """Gemini API を使って2〜3文の自然な日本語解説を生成する。

    abstract があればそれを使い、なければタイトルから生成する。
    API が利用できない場合は _make_explanation にフォールバックする。
    """
    abstract = paper.get("abstract")
    if abstract:
        prompt = f"以下の日本語の要約を2〜3文で自然に説明してください:\n{abstract}"
    else:
        title = paper.get("title", "")
        prompt = f"以下のタイトルについて2〜3文で自然に説明してください:\n{title}"

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _make_explanation(paper)

    url = f"https://generativelanguage.googleapis.com/v1beta2/models/gemini-1.5-flash:generateText?key={api_key}"
    try:
        resp = requests.post(url, json={"prompt": prompt, "temperature": 0.0}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return _make_explanation(paper)
        explanation = candidates[0].get("content", "")
        explanation = explanation.strip()
        if explanation:
            return explanation
    except Exception:
        pass
    return _make_explanation(paper)


def generate_html(papers: list[dict]) -> str:
    """Generate complete HTML document with paper list.

    Each paper is a card with:
    - h2 title
    - small authors/journal/date
    - p abstract (or "要約なし" if None)
    - p 解説 (簡単な平易な説明)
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
        "    .explanation { margin-top: 0.5rem; font-size: 0.85rem; color: #555; }",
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
            explanation = generate_explanation(paper)
            html_parts.append(f"    <p class=\"explanation\">{html.escape(explanation)}</p>")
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
        print("WARNING: DEEPL_API_KEY not set, abstracts will be shown in English.", file=sys.stderr)
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not gemini_api_key:
        print("WARNING: GEMINI_API_KEY not set, explanation will fallback to simple", file=sys.stderr)

    try:
        papers = fetch_papers()
    except Exception as e:
        print(f"WARNING: PubMed fetch failed ({e}), publishing empty list.", file=sys.stderr)
        papers = []

    for paper in papers:
        paper["abstract"] = translate_to_japanese(paper.get("abstract"))

    html = generate_html(papers)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated index.html with {len(papers)} papers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
