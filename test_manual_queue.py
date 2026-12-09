from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from google.genai.errors import ClientError
from streamlit.testing.v1 import AppTest

from task_inbox import create_narration, parse_task_packet


@pytest.fixture(autouse=True)
def legacy_provider_mocks_only():
    """Legacy provider routing is tested under mocks; production remains blocked."""
    with patch('free_policy.require_free_generation'), patch('task_inbox.require_free_generation'):
        yield


def button(at, label):
    return next(b for b in at.button if b.label == label)


@pytest.mark.parametrize("raw", ['{}', '{"title":"t","brief":"b","command":"x"}', '{"title":" ","brief":"b"}'])
def test_rejects_invalid_packets(raw):
    with pytest.raises(ValueError):
        parse_task_packet(raw)


def test_login_and_manual_queue_dedup_and_retry():
    app_path = str(Path(__file__).resolve().with_name("app.py"))
    at = AppTest.from_file(app_path, default_timeout=15)
    at.secrets["PANEL_PASSWORD"] = "test-password"
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.run()
    assert not any("Panelden çalıştırılan görevler" in h.value for h in at.subheader)
    at.session_state["giris"] = True
    at.run()
    packet = next(t for t in at.text_area if t.label == "Görev paketi (JSON)")
    packet.set_value('{"title":"Kara Delik","brief":"Türkçe belgesel"}')
    button(at, "Oturum kuyruğuna ekle").click().run()
    button(at, "Oturum kuyruğuna ekle").click().run()
    jobs = at.session_state["vortex_task_manual_jobs"]
    assert len(jobs) == 1
    with patch("google.genai.Client") as client:
        synth = client.return_value.models.generate_content
        synth.side_effect = [RuntimeError("robot failed")] + [SimpleNamespace(text="sonuç")] * 4
        button(at, "Kuyruk görevini çalıştır").click().run()
        job = next(iter(jobs.values()))
        assert job["status"] == "Kısmen tamamlandı" and len(job["outputs"]) == 4
        contexts = [call.kwargs["contents"] for call in synth.call_args_list]
        assert "Önceki ekip çıktıları" not in contexts[1]
        assert "Önceki ekip çıktıları" in contexts[2]
        assert job["errors"]
        synth.side_effect = None
        synth.return_value = SimpleNamespace(text="yeniden deneme")
        button(at, "Başarısız robotları yeniden çalıştır").click().run()
        assert synth.call_count == 6
    assert job["status"] == "Tamamlandı" and len(job["outputs"]) == 5
    assert not at.exception


def test_queue_quota_error_preserves_success_and_stops_remaining_requests():
    at = AppTest.from_file(str(Path(__file__).resolve().with_name("app.py")), default_timeout=15)
    at.secrets["PANEL_PASSWORD"] = "test-password"
    at.secrets["GEMINI_API_KEY"] = "test-key"
    at.session_state["giris"] = True
    at.run()
    next(t for t in at.text_area if t.label == "Görev paketi (JSON)").set_value(
        '{"title":"Deneme","brief":"Onaylı metin"}')
    button(at, "Oturum kuyruğuna ekle").click().run()
    error = RuntimeError("private detail")
    error.status_code = 429
    with patch("google.genai.Client") as client:
        synth = client.return_value.models.generate_content
        synth.side_effect = [SimpleNamespace(text="Korunan senaryo"), error]
        button(at, "Kuyruk görevini çalıştır").click().run()
        assert synth.call_count == 2
    job = next(iter(at.session_state["vortex_task_manual_jobs"].values()))
    assert len(job["outputs"]) == 1 and len(job["failed"]) == 4
    assert any("HTTP 429" in w.value for w in at.warning)
    assert all("private detail" not in w.value for w in at.warning)
    assert not at.exception


def test_missing_interactions_model_falls_back_to_flash_preview():
    client = Mock()
    error = RuntimeError("not found")
    error.status_code = 404
    client.interactions.create.side_effect = error
    client.models.generate_content.return_value = SimpleNamespace(
        parts=[SimpleNamespace(inline_data=SimpleNamespace(
            data=bytes(48000), mime_type="audio/L16;rate=24000"
        ))]
    )
    wav, duration = create_narration(client, "Deneme")
    assert wav.startswith(b"RIFF") and duration == 1
    assert client.models.generate_content.call_args.kwargs["model"] == "gemini-2.5-flash-preview-tts"


@pytest.mark.parametrize("status", [401, 403, 429])
def test_voice_access_or_quota_error_stops_fallback_requests(status):
    client = Mock()
    error = RuntimeError("private provider detail")
    error.status_code = status
    client.interactions.create.side_effect = error
    diagnostics = []
    with pytest.raises(RuntimeError):
        create_narration(client, "Deneme", diagnostics, voice="Algenib")
    assert client.interactions.create.call_count == 1
    client.models.generate_content.assert_not_called()
    assert "private provider detail" not in str(diagnostics)


def test_legacy_tts_request_and_safe_errors():
    def error(code, status, message):
        exc = RuntimeError("never display raw exceptions")
        exc.status_code = code
        exc.body = {"error": {"message": message, "status": status}}
        return exc

    client = Mock()
    client.interactions.create.side_effect = error(
        404, "NOT_FOUND", "Model not found for API version, secret example-not-for-display"
    )
    client.models.generate_content.side_effect = ClientError(400, {"error": {
        "status": "INVALID_ARGUMENT",
        "message": 'Invalid JSON payload received. Unknown name "speechConfig"; authorization: hidden',
    }})
    diagnostics = []
    with pytest.raises(ClientError):
        create_narration(client, "Türkçe örnek.", diagnostics, voice="Algenib")
    request = client.models.generate_content.call_args.kwargs
    assert request["model"] == "gemini-2.5-flash-preview-tts"
    assert request["contents"].endswith("Türkçe örnek.")
    assert request["config"].response_modalities == ["AUDIO"]
    speech = request["config"].http_options.extra_body["generationConfig"]["speechConfig"]
    assert speech == {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Algenib"}}}
    assert client.interactions.create.call_args.kwargs["generation_config"]["speech_config"] == [{"voice": "Algenib"}]
    report = str(diagnostics)
    assert "HTTP 404" in report and "HTTP 400" in report
    assert "NOT_FOUND" in report and "INVALID_ARGUMENT" in report
    assert "Reddedilen alan: speechConfig" in report
    assert "example-not-for-display" not in report and "authorization" not in report


def test_algenib_timeout_falls_back_to_annotated_lite_tts():
    from base64 import b64encode

    client = Mock()
    response = SimpleNamespace(output_audio=SimpleNamespace(
        data=b64encode(b"\x01\x00" * 24000).decode(), mime_type="audio/l16"
    ))
    client.interactions.create.side_effect = [TimeoutError("private text"), response]
    diagnostics = []
    wav, duration = create_narration(client, "Uzayın derinliklerindesin.", diagnostics, voice="Algenib")
    assert wav.startswith(b"RIFF") and duration == 1
    first, second = [call.kwargs for call in client.interactions.create.call_args_list]
    assert first["timeout"] == second["timeout"] == 22
    assert second["model"] == "gemini-3.8-flash-lite-tts"
    assert second["generation_config"]["speech_config"] == [{"voice": "Algenib"}]
    part = second["input"][0]["content"][0]
    assert part["text"] == "Uzayın derinliklerindesin."
    assert part["annotations"][0]["type"] == "speech_metadata"
    assert diagnostics[0][1] == "Zaman aşımı · HTTP yanıtı alınamadı."
    client.models.generate_content.assert_not_called()

