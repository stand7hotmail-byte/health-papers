from unittest import mock

import fetch_papers


def test_main_writes_index_html(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake_papers = [{"pmid": "1", "title": "T", "authors": "A", "journal": "J", "pub_date": "D", "abstract": "Abs"}]

    with mock.patch("fetch_papers.fetch_papers", return_value=fake_papers), \
         mock.patch("fetch_papers.translate_to_japanese", side_effect=lambda t: "訳: " + t if t else None):
        fetch_papers.main()

    html_file = tmp_path / "index.html"
    assert html_file.exists()
    content = html_file.read_text(encoding="utf-8")
    assert "訳: Abs" in content
    assert "T" in content


def test_main_empty_papers(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with mock.patch("fetch_papers.fetch_papers", return_value=[]), \
         mock.patch("fetch_papers.translate_to_japanese", side_effect=lambda t: None):
        fetch_papers.main()

    html_file = tmp_path / "index.html"
    assert html_file.exists()
    content = html_file.read_text(encoding="utf-8")
    assert "最新の論文が見つかりません" in content