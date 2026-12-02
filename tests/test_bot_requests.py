from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize("code", ["429", "503"])
def test_failed_bot_request_is_not_automatically_retried(code):
    client = Mock()
    client.models.generate_content.side_effect = RuntimeError(code)
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20)
    at.secrets["PANEL_PASSWORD"] = "test"
    at.secrets["GEMINI_API_KEY"] = "fake-test-key"
    at.session_state["giris"] = True
    with patch("free_policy.require_free_generation", return_value="test-project"), \
         patch("google.genai.Client", return_value=client) as factory:
        at.run()
        next(b for b in at.button if b.label == "🤖 Seçili Botu Çalıştır").click().run()
        assert not at.exception
        assert client.models.generate_content.call_count == 1
        assert factory.call_args.kwargs["http_options"].retry_options.attempts == 1
        prompt = client.models.generate_content.call_args.kwargs["contents"]
        assert "Onaylı anlatım varsa" in prompt
        assert "Görmediğin videoyu izledim" in prompt
