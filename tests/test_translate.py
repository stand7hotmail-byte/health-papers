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
    # DeepL API が正常に動作するようにモックする
    monkeypatch.setenv("DEEPL_API_KEY", "test-key")
    monkeypatch.setattr(
        fetch_papers,
        "_deep_translate",
        lambda prompt: "翻訳テスト",
    )

    assert fetch_papers.translate_to_japanese("test text") == "翻訳テスト"
    assert fetch_papers.translate_to_japanese(None) is None
    assert fetch_papers.translate_to_japanese("") is None


def test_translate_without_api_key(monkeypatch):
    # DEEPL_API_KEY が設定されていない場合
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    # No key: show no summary
    assert fetch_papers.translate_to_japanese("test text") is None


def test_translate_api_error(monkeypatch):
    # DeepL API がエラーを起こす場合（_deep_translate が None を返す）
    monkeypatch.setenv("DEEPL_API_KEY", "test-key")
    monkeypatch.setattr(fetch_papers, "_deep_translate", lambda prompt: None)
    # API error: show no summary
    assert fetch_papers.translate_to_japanese("test text") is None


def test_groq_generate_no_key(monkeypatch):
    # GROQ_API_KEY が設定されていない場合は None
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    result = fetch_papers._groq_generate("test prompt")
    assert result is None
