"""Session-scoped delivery, with lazy downloads and a recoverable ZIP.

No external service, credentials or permanent-hosting promise. A result owns its
temporary directory for as long as the session (or a download callback) owns it.
"""
from dataclasses import dataclass, field
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
from threading import RLock
from uuid import uuid4
from zipfile import ZipFile, BadZipFile

MAX_VIDEO_BYTES = 180_000_000
MAX_PACKAGE_BYTES = 200_000_000
MAX_TEXT_BYTES = 500_000


@dataclass
class VideoDelivery:
    _directory: object = field(repr=False)
    token: str = field(default_factory=lambda: uuid4().hex)
    _lock: object = field(default_factory=RLock, repr=False)

    @property
    def root(self):
        return Path(self._directory.name)

    @property
    def video_path(self):
        return self.root / "vortex360.mp4"

    def read_video(self):
        # Called by Streamlit only when the download is requested.
        return self.video_path.read_bytes()

    def read_package(self):
        with self._lock:
            path = self.root / "vortex360-paket.zip"
            if not path.exists():
                staged = self.root / "package.partial"
                try:
                    with ZipFile(staged, "w") as archive:
                        for name in ("vortex360.mp4", "vortex360.srt", "proje.json",
                                     "kaynaklar.txt", "teknik-kontrol.json"):
                            file = self.root / name
                            if file.exists():
                                archive.write(file, name)
                    staged.replace(path)
                finally:
                    staged.unlink(missing_ok=True)
            return path.read_bytes()


def prepare_delivery(video, srt=None, project=None, credits="", report=None):
    video = Path(video)
    if not video.is_file() or not 0 < video.stat().st_size <= MAX_VIDEO_BYTES:
        raise ValueError("MP4 dosyası boş veya 180 MB sınırını aşıyor. Önizleme seçeneğiyle daha küçük bir çıktı oluşturun.")
    directory = tempfile.TemporaryDirectory(prefix="vortex_delivery_")
    result = VideoDelivery(directory)
    try:
        shutil.copyfile(video, result.video_path)
        if srt is not None:
            shutil.copyfile(srt, result.root / "vortex360.srt")
        if project is not None:
            (result.root / "proje.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
        (result.root / "kaynaklar.txt").write_text(credits, encoding="utf-8")
        if report is not None:
            (result.root / "teknik-kontrol.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
    except Exception:
        directory.cleanup()
        raise


def install_delivery(state, producer):
    """Publish only after *all* production/validation succeeds."""
    candidate = producer()
    state["vortex_free_result"] = candidate
    return candidate


def restore_delivery(raw, filename, validate_video, validate_project):
    """Recover a completed output without another render or provider request."""
    if not 0 < len(raw) <= MAX_PACKAGE_BYTES:
        raise ValueError("Kurtarma dosyası boş veya 200 MB sınırını aşıyor.")
    with tempfile.TemporaryDirectory(prefix="vortex_restore_") as temp:
        root = Path(temp)
        video = root / "vortex360.mp4"
        project, credits, srt = None, "", None
        if Path(filename).suffix.lower() == ".mp4":
            if len(raw) > MAX_VIDEO_BYTES:
                raise ValueError("MP4 en fazla 180 MB olabilir.")
            video.write_bytes(raw)
        elif Path(filename).suffix.lower() == ".zip":
            try:
                with ZipFile(BytesIO(raw)) as archive:
                    if len(archive.infolist()) > 20:
                        raise ValueError("Paket çok fazla dosya içeriyor.")
                    allowed = {"vortex360.mp4": MAX_VIDEO_BYTES, "proje.json": MAX_TEXT_BYTES,
                               "vortex360.srt": MAX_TEXT_BYTES, "kaynaklar.txt": MAX_TEXT_BYTES}
                    for name, limit in allowed.items():
                        matches = [i for i in archive.infolist() if i.filename == name]
                        if len(matches) > 1:
                            raise ValueError("Paket aynı dosyayı birden fazla içeriyor.")
                        if not matches:
                            continue
                        info = matches[0]
                        if info.is_dir() or info.flag_bits & 1 or info.file_size > limit:
                            raise ValueError("Paket dosyası geçersiz veya çok büyük.")
                        # Never extract archive paths. Only copy exact known names.
                        with archive.open(info) as source, (root / name).open("wb") as target:
                            copied = 0
                            while chunk := source.read(1024 * 1024):
                                copied += len(chunk)
                                if copied > limit:
                                    raise ValueError("Paket boyut sınırını aşıyor.")
                                target.write(chunk)
                    if not video.is_file():
                        raise ValueError("Pakette vortex360.mp4 bulunamadı.")
                    if (root / "proje.json").exists():
                        project = validate_project((root / "proje.json").read_bytes())
                    if (root / "kaynaklar.txt").exists():
                        credits = (root / "kaynaklar.txt").read_text(encoding="utf-8")
                    if (root / "vortex360.srt").exists():
                        srt = root / "vortex360.srt"
            except (BadZipFile, UnicodeError, KeyError) as exc:
                raise ValueError("Kurtarma paketi açılamadı.") from exc
        else:
            raise ValueError("MP4 veya stüdyodan indirilmiş ZIP paketi seçin.")
        report = validate_video(video)
        return prepare_delivery(video, srt, project, credits, report)


def show_delivery(st, result):
    st.video(str(result.video_path))
    st.caption(f"MP4 · {result.video_path.stat().st_size / 1_000_000:.1f} MB. "
               "Sunucu yeniden başlatılırsa bu oturumun dosyaları silinebilir. "
               "MP4'ü veya kurtarma paketini cihazınıza kaydedin.")
    st.download_button("MP4 videoyu indir", result.read_video, "vortex360.mp4", "video/mp4",
                       key=f"vortex_mp4_{result.token}", on_click="ignore", type="primary")
    st.download_button("Video ve kurtarma paketini indir", result.read_package, "vortex360-paket.zip", "application/zip",
                       key=f"vortex_zip_{result.token}", on_click="ignore")
