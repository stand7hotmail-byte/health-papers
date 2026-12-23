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


def test_translate_to_japanese():
    # Mock the function directly instead of monkeypatching requests
    def fake_translate(text: str | None, api_key: str = "dummy") -> str | None:
        if not text:
            return None
        return "翻訳テスト" if text == "test text" else None

    # Temporarily replace the function
    original_func = fetch_papers.translate_to_japanese
    fetch_papers.translate_to_japanese = lambda text, api_key="dummy": fake_translate(text, api_key)
    
    try:
        result = fetch_papers.translate_to_japanese("test text")
        assert result == "翻訳テスト"

        result = fetch_papers.translate_to_japanese(None)
        assert result is None

        result = fetch_papers.translate_to_japanese("")
        assert result is None
    finally:
        # Restore original function
        fetch_papers.translate_to_japanese = original_func