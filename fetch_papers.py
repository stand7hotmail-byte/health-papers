"""fetch_papers.py — PubMed E-utilities fetch and parse."""

import os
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


def translate_to_japanese(text: str | None) -> str | None:
    """Translate text to Japanese via DeepL API.

    Returns None for None/empty input or on any error (graceful fallback).
    Requires `DEEPL_API_KEY` env var.
    """
    if not text:
        return None

    api_key = os.environ.get("DEEPL_API_KEY")
    if not api_key:
        return None

    try:
        resp = requests.post(
            "https://api-free.deepl.com/v2/translate",
            data={"auth_key": api_key, "text": text, "target_lang": "JA"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["translations"][0]["text"]
    except Exception:
        return None
