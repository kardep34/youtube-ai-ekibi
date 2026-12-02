from io import BytesIO
import json
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

import pytest

from free_delivery import prepare_delivery, install_delivery, restore_delivery, show_delivery


def test_result_survives_render_directory_and_failed_next_attempt(tmp_path):
    video = tmp_path / "render.mp4"
    video.write_bytes(b"video payload")
    result = prepare_delivery(video)
    video.unlink()
    assert result.read_video() == b"video payload"
    state = {"vortex_free_result": result}
    with pytest.raises(ValueError):
        install_delivery(state, lambda: prepare_delivery(video))
    assert state["vortex_free_result"] is result
    assert result.read_video() == b"video payload"


def test_downloads_are_lazy_and_do_not_rerun(tmp_path):
    video = tmp_path / "x.mp4"
    video.write_bytes(b"video payload")
    result = prepare_delivery(video)
    st = Mock()
    show_delivery(st, result)
    assert not (result.root / "vortex360-paket.zip").exists()
    calls = st.download_button.call_args_list
    assert len(calls) == 2
    assert all(call.kwargs["on_click"] == "ignore" for call in calls)
    assert all(callable(call.args[1]) for call in calls)
    assert calls[0].args[1]() == b"video payload"


def test_zip_recovers_completed_video_without_generation(tmp_path):
    video = tmp_path / "x.mp4"
    video.write_bytes(b"video payload")
    project = {"topic": "example"}
    delivery = prepare_delivery(video, project=project, credits="credit")
    package = delivery.read_package()
    validator = Mock(return_value={"technical_check_passed": True})
    restored = restore_delivery(package, "backup.zip", validator, json.loads)
    validator.assert_called_once()
    assert restored.read_video() == b"video payload"
    assert json.loads((restored.root / "proje.json").read_text()) == project
    assert (restored.root / "kaynaklar.txt").read_text() == "credit"


def test_restore_never_extracts_archive_paths(tmp_path):
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        archive.writestr("../../outside", b"bad")
        archive.writestr("vortex360.mp4", b"video")
    result = restore_delivery(raw.getvalue(), "backup.zip", Mock(return_value={}), json.loads)
    assert result.read_video() == b"video"
    assert not (result.root.parent / "outside").exists()


def test_restore_rejects_oversized_member_before_decoding(monkeypatch):
    monkeypatch.setattr("free_delivery.MAX_VIDEO_BYTES", 4)
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        archive.writestr("vortex360.mp4", b"too large")
    validator = Mock()
    with pytest.raises(ValueError):
        restore_delivery(raw.getvalue(), "backup.zip", validator, json.loads)
    validator.assert_not_called()


def test_generated_algenib_bytesio_can_render_and_failed_retry_keeps_result():
    from streamlit.testing.v1 import AppTest
    import hashlib
    media = BytesIO(b"image")
    media.name = "frame.png"
    voice = b"generated narration"

    def uploader(label, *args, **kwargs):
        return [media] if label == "Sahne dosyaları" else None

    def fake_render(rows, files, output_dir, **kwargs):
        output_dir.mkdir(parents=True)
        out = output_dir / "video.mp4"
        out.write_bytes(b"rendered video")
        srt = output_dir / "text.srt"
        srt.write_text("subtitles")
        assert kwargs["narration"].read_bytes() == voice
        return out, srt

    at = AppTest.from_string("from free_studio import render_free_studio\nrender_free_studio()", default_timeout=20)
    at.session_state["vortex_task_audio"] = (voice, 1.0)
    at.session_state["vortex_free_use_generated"] = True
    at.session_state["vortex_free_voice_ok_" + hashlib.sha256(voice).hexdigest()[:16]] = True
    with patch("free_studio.st.file_uploader", side_effect=uploader), patch("free_studio.duration", return_value=1.0), \
         patch("free_studio.render", side_effect=fake_render), patch("free_studio.validate_output", return_value={}):
        at.run()
        next(c for c in at.checkbox if c.label.startswith("Yüklediğim dosyaların")).check().run()
        next(b for b in at.button if b.label == "Ücretsiz MP4 oluştur").click().run()
        assert not at.exception
        result = at.session_state["vortex_free_result"]
        assert result.read_video() == b"rendered video"
        with patch("free_studio.render", side_effect=ValueError("test render failed")):
            next(b for b in at.button if b.label == "Ücretsiz MP4 oluştur").click().run()
        assert not at.exception
        assert at.session_state["vortex_free_result"].token == result.token
        assert result.read_video() == b"rendered video"
