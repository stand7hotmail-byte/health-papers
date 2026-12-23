"""fetch_papers.py — PubMed E-utilities fetch and parse."""

import xml.etree.ElementTree as ET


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
