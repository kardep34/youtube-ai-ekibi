import json
from pathlib import Path
import shutil
import subprocess

import pytest

from free_render import render, probe, validate_output

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg not installed")


@pytest.mark.parametrize("burn", [True, False])
def test_mixed_stills_and_clips_keep_exact_frame_timeline(tmp_path, burn):
    still, clip = tmp_path / "still.png", tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90",
                    "-frames:v", "1", "-threads", "1", str(still)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=128x128:d=0.5:r=30",
                    "-threads", "1", str(clip)], check=True)
    rows = [{"media": name, "seconds": .26, "caption": "Örnek"}
            for name in ["still.png", "clip.mp4", "still.png", "clip.mp4"]]
    output, _ = render(rows, {"still.png": still, "clip.mp4": clip}, tmp_path / "result", burn_subtitles=burn)
    report = validate_output(output, expected_frames=25)
    assert report["technical_check_passed"] and report["decoded_frames"] == 25
    timestamps = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(output)], text=True)
    values = [float(line.strip().strip(',')) for line in timestamps.splitlines() if line.strip().strip(',')]
    assert len(values) == 25
    assert all(abs(values[i] - i / 24) < .00001 for i in range(len(values)))


def test_short_clip_is_not_silently_looped(tmp_path):
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=128x128:d=0.25",
                    "-threads", "1", str(clip)], check=True)
    with pytest.raises(ValueError, match="kısa"):
        render([{"media": "clip.mp4", "seconds": 1}], {"clip.mp4": clip}, tmp_path / "result")


def test_unreadable_captions_block_export_before_ffmpeg(tmp_path):
    with pytest.raises(ValueError, match="altyazısı çok uzun veya hızlı"):
        render([{"media": "x.png", "seconds": .25, "caption": "Okunamayacak kadar hızlı bir altyazı"}],
               {"x.png": tmp_path / "x.png"}, tmp_path / "result")


def test_technical_gate_rejects_audio_video_drift(tmp_path):
    bad = tmp_path / "drift.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=128x128:d=2:r=24",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264",
                    "-threads", "1", "-c:a", "aac", str(bad)], check=True)
    with pytest.raises(ValueError, match="süreleri uyuşmuyor"):
        validate_output(bad)
