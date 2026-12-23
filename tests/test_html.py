import fetch_papers


def test_generate_html_empty():
    html = fetch_papers.generate_html([])
    assert html
    # Should be minimal valid HTML
    assert "<!DOCTYPE html>" in html
    assert "<html" in html
    assert "</html>" in html


def test_generate_html_single_paper():
    papers = [{
        "pmid": "1",
        "title": "テスト論文",
        "authors": "著者A, 著者B",
        "journal": "テスト誌",
        "pub_date": "2026 Jan 15",
        "abstract": "これは翻訳された要約です。",
    }]
    html = fetch_papers.generate_html(papers)
    assert "テスト論文" in html
    assert "これは翻訳された要約です。" in html
    assert "pubmed.ncbi.nlm.nih.gov/1" in html


def test_generate_html_no_abstract():
    papers = [{
        "pmid": "1",
        "title": "テスト論文",
        "authors": "著者A",
        "journal": "テスト誌",
        "pub_date": "2026 Jan 15",
        "abstract": None,
    }]
    html = fetch_papers.generate_html(papers)
    assert "テスト論文" in html
    assert "(要約なし)" in html  # placeholder for no abstract
    assert "pubmed.ncbi.nlm.nih.gov/1" in html