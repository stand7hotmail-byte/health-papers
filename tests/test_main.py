from unittest import mock

import fetch_papers
import pytest


def _make_fake_generate(return_value: str):
    """_gemini_generate のモックを返す."""
    def fake(prompt):
        return return_value
    return fake


def test_main_writes_index_html(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake_papers = [{"pmid": "1", "title": "T", "authors": "A", "journal": "J", "pub_date": "D", "abstract": "Abs"}]

    # GEMINI_API_KEY を設定して _gemini_generate をモック
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(fetch_papers, "_gemini_generate", _make_fake_generate("訳: Abs"))

    with mock.patch("fetch_papers.fetch_papers", return_value=fake_papers):
        fetch_papers.main()

    html_file = tmp_path / "index.html"
    assert html_file.exists()
    content = html_file.read_text(encoding="utf-8")
    # 解説に "訳: Abs" が含まれること
    assert "訳: Abs" in content
    assert "T" in content


def test_main_empty_papers(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    # GEMINI_API_KEY を設定して _gemini_generate をモック（None を返す）
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(fetch_papers, "_gemini_generate", _make_fake_generate(None))

    with mock.patch("fetch_papers.fetch_papers", return_value=[]):
        fetch_papers.main()

    html_file = tmp_path / "index.html"
    assert html_file.exists()
    content = html_file.read_text(encoding="utf-8")
    assert "最新の論文が見つかりません" in content