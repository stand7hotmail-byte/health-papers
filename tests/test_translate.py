import os

import fetch_papers


class FakeResp:
    def __init__(self, json_data, status=200):
        self._json = json_data
        self.status_code = status

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")


def test_translate_to_japanese(monkeypatch):
    monkeypatch.setenv("DEEPL_API_KEY", "test-key")
    monkeypatch.setattr(
        fetch_papers.requests, "post",
        lambda *a, **k: FakeResp({"translations": [{"text": "翻訳テスト"}]}),
    )

    assert fetch_papers.translate_to_japanese("test text") == "翻訳テスト"
    assert fetch_papers.translate_to_japanese(None) is None
    assert fetch_papers.translate_to_japanese("") is None


def test_translate_without_api_key(monkeypatch):
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)

    # No key: fallback to English
    assert fetch_papers.translate_to_japanese("test text") == "test text"


def test_translate_api_error(monkeypatch):
    monkeypatch.setenv("DEEPL_API_KEY", "test-key")

    def failing_post(*a, **k):
        raise Exception("HTTP 451 quota exceeded")

    monkeypatch.setattr(fetch_papers.requests, "post", failing_post)

    # API error: fallback to English
    assert fetch_papers.translate_to_japanese("test text") == "test text"