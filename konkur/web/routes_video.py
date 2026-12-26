"""Video analysis route: Persian speech transcription + face-similarity "lookalike major" (for fun).

Privacy: the uploaded video lives only in a temporary folder that is deleted when the request ends.
Nothing from it (video, audio, frames, face vectors, transcript) is saved or logged.

Settings (environment variables, all optional)
    KONKUR_STT              vosk | whisper           (default: vosk if KONKUR_VOSK_MODEL is set, else whisper)
    KONKUR_VOSK_MODEL       folder of an unzipped Vosk Persian model, e.g. C:\\models\\vosk-model-small-fa-0.42
    KONKUR_WHISPER_MODEL    faster-whisper model     (default: large-v3-turbo; use "medium" or "small" on weak PCs)
    KONKUR_WHISPER_DEVICE   cpu / cuda / auto        (default: auto)
    KONKUR_WHISPER_COMPUTE  int8 / float16 / auto    (default: auto)
    KONKUR_MAX_VIDEO_SECONDS                          (default: 90)
"""
from __future__ import annotations

import asyncio
import os
import re
import sqlite3
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool

from konkur.web import face_db as faces

MAX_UPLOAD_BYTES = 40 * 1024 * 1024  # 40 MB
MAX_VIDEO_SECONDS = int(os.environ.get("KONKUR_MAX_VIDEO_SECONDS", "90"))
MAX_FACE_FRAMES = 8
MIN_SPEECH_RMS = 0.003  # below this the audio is treated as silence (avoids Whisper "hallucinations")
MAX_WAITING_JOBS = 4
VIDEO_SUFFIXES = {".webm", ".mp4", ".mov", ".m4v", ".mkv", ".ogv", ".3gp"}

DISCLAIMER = (
    "شباهت چهره فقط یک بازی سرگرم‌کننده است. چهره‌ی کسی چیزی دربارهٔ استعداد یا علاقه‌اش به یک رشته "
    "نشان نمی‌دهد و در پیشنهاد رشته‌ها هیچ نقشی ندارد."
)

ERR_EMPTY = "فایل ویدیویی خالی است."
ERR_TOO_BIG = "حجم ویدیو بیش از حد مجاز است (حداکثر ۴۰ مگابایت). ویدیوی کوتاه‌تری ضبط کن."
ERR_UNREADABLE = "فایل ویدیو خوانده نشد. دوباره ضبط کن یا فایل دیگری انتخاب کن."
ERR_BUSY = "سرور الان مشغول پردازش ویدیوهای دیگر است؛ چند لحظهٔ دیگر دوباره امتحان کن."
ERR_NO_AUDIO = "در این ویدیو صدایی پیدا نشد. میکروفون را بررسی کن."
ERR_SILENT = "صدا خیلی ضعیف بود و گفتاری تشخیص داده نشد. نزدیک‌تر به میکروفون و واضح‌تر صحبت کن."
ERR_STT_MISSING = "تبدیل گفتار به متن روی سرور آماده نیست (بسته یا مدل آن نصب نیست)."
ERR_STT_FAILED = "تبدیل صدا به متن انجام نشد."
ERR_NO_FACE = "چهره‌ی واضحی در ویدیو پیدا نشد. رو به دوربین، با نور کافی و بدون ماسک یا دست جلوی صورت ضبط کن."
ERR_FACE_MISSING = "بستهٔ تشخیص چهره (deepface) روی سرور نصب نیست."
ERR_NO_FACE_DB = "بانک چهره‌ی رشته‌ها هنوز ساخته نشده است، پس مقایسه‌ی چهره فعلاً ممکن نیست."


# ----------------------------------------------------------------------------- Persian text

_ZWNJ = "\u200c"
_FA_DIGITS = str.maketrans("0123456789٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸۹")


def normalize_persian(text: str) -> str:
    """Clean Whisper's Persian output: Arabic letters/digits -> Persian, punctuation, half-spaces (ZWNJ)."""
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ـ", "")
    text = text.translate(_FA_DIGITS)
    text = text.replace("?", "؟").replace(";", "؛")
    text = re.sub(r"(?<=[\u0600-\u06FF]),", "،", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" +([،؛؟!.:])", r"\1", text)  # no space before punctuation
    # "می کنم" -> "می‌کنم", "نمی دانم" -> "نمی‌دانم"
    text = re.sub(r"(?<![\u0600-\u06FF])(ن?می) (?=[\u0600-\u06FF])", r"\1" + _ZWNJ, text)
    # "کتاب ها" -> "کتاب‌ها", "بزرگ ترین" -> "بزرگ‌ترین"
    text = re.sub(r"(?<=[\u0600-\u06FF]) (ها|های|هایی|ترین)(?![\u0600-\u06FF])", _ZWNJ + r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ----------------------------------------------------------------------------- ffmpeg helpers


class VideoUnreadable(RuntimeError):
    pass


def _run_ffmpeg(args: list[str], timeout: int = 90) -> subprocess.CompletedProcess:
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                          capture_output=True, text=True, timeout=timeout)


def extract_wav_16k_mono(video_path: Path, wav_path: Path) -> bool:
    """Extract at most MAX_VIDEO_SECONDS of 16 kHz mono audio. Returns False if the video has no audio."""
    proc = _run_ffmpeg(["-i", str(video_path), "-t", str(MAX_VIDEO_SECONDS), "-vn", "-ac", "1", "-ar", "16000",
                        "-acodec", "pcm_s16le", str(wav_path)])
    if proc.returncode != 0:
        if "does not contain any stream" in proc.stderr or "matches no streams" in proc.stderr:
            return False
        raise VideoUnreadable(proc.stderr[-300:])
    return wav_path.is_file() and wav_path.stat().st_size > 1000


def read_wav(wav_path: Path) -> tuple[np.ndarray, float]:
    """Return (float samples in -1..1, duration seconds)."""
    with wave.open(str(wav_path), "rb") as w:
        frames = w.readframes(w.getnframes())
        rate = w.getframerate()
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    return samples, len(samples) / float(rate or 16000)


def extract_frames(video_path: Path, out_dir: Path) -> list[np.ndarray]:
    """Grab ~2 frames/second with ffmpeg (works for MediaRecorder .webm files that have no duration
    metadata, where OpenCV seeking is unreliable) and return up to MAX_FACE_FRAMES evenly spaced ones."""
    import cv2

    proc = _run_ffmpeg(["-i", str(video_path), "-t", str(MAX_VIDEO_SECONDS), "-an",
                        "-vf", "fps=2,scale='min(960,iw)':-2", "-q:v", "3", "-frames:v", "120",
                        str(out_dir / "f_%03d.jpg")])
    if proc.returncode != 0:
        return []
    files = sorted(out_dir.glob("f_*.jpg"))
    if not files:
        return []
    picks = sorted(set(np.linspace(0, len(files) - 1, num=min(MAX_FACE_FRAMES, len(files)), dtype=int).tolist()))
    frames = [cv2.imread(str(files[i])) for i in picks]
    return [f for f in frames if f is not None]


# ----------------------------------------------------------------------------- speech to text

_stt_lock = threading.Lock()
_stt_model: Any = None
_vosk_model: Any = None


def stt_backend() -> str:
    choice = os.environ.get("KONKUR_STT", "").strip().lower()
    if choice in {"vosk", "whisper"}:
        return choice
    return "vosk" if os.environ.get("KONKUR_VOSK_MODEL") else "whisper"


def stt_available() -> bool:
    try:
        if stt_backend() == "vosk":
            import vosk  # type: ignore  # noqa: F401

            return Path(os.environ.get("KONKUR_VOSK_MODEL", "")).is_dir()
        import faster_whisper  # type: ignore  # noqa: F401

        return True
    except Exception:
        return False


def _load_whisper() -> Any:
    global _stt_model
    with _stt_lock:  # also stops two requests from loading the model at once
        if _stt_model is None:
            from faster_whisper import WhisperModel  # type: ignore

            _stt_model = WhisperModel(
                os.environ.get("KONKUR_WHISPER_MODEL", "large-v3-turbo"),
                device=os.environ.get("KONKUR_WHISPER_DEVICE", "auto"),
                compute_type=os.environ.get("KONKUR_WHISPER_COMPUTE", "auto"),
            )
        return _stt_model


def _load_vosk() -> Any:
    global _vosk_model
    with _stt_lock:
        if _vosk_model is None:
            import vosk  # type: ignore

            vosk.SetLogLevel(-1)
            _vosk_model = vosk.Model(os.environ["KONKUR_VOSK_MODEL"])
        return _vosk_model


def _join(segments: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    return normalize_persian(" ".join(s["text"] for s in segments)), segments


def transcribe_vosk(wav_path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Offline CPU speech-to-text with a Vosk Persian model (its output has no punctuation)."""
    import json

    import vosk  # type: ignore

    rec = vosk.KaldiRecognizer(_load_vosk(), 16000)
    rec.SetWords(True)
    raw: list[dict[str, Any]] = []
    with wave.open(str(wav_path), "rb") as w:
        while True:
            data = w.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                raw.append(json.loads(rec.Result()))
    raw.append(json.loads(rec.FinalResult()))

    segments: list[dict[str, Any]] = []
    for r in raw:
        text = normalize_persian(r.get("text", ""))
        if not text:
            continue
        words = r.get("result") or []
        start = float(words[0]["start"]) if words else 0.0
        end = float(words[-1]["end"]) if words else start
        segments.append({"start": round(start, 1), "end": round(end, 1), "text": text})
    return _join(segments)


def transcribe_whisper(wav_path: Path) -> tuple[str, list[dict[str, Any]]]:
    """faster-whisper: better punctuation, but needs a big model download."""
    model = _load_whisper()
    raw_segments, _info = model.transcribe(
        str(wav_path),
        language="fa",
        task="transcribe",
        beam_size=5,
        vad_filter=True,  # skip silence: far fewer invented sentences
        condition_on_previous_text=False,  # stops repetition loops
    )
    segments: list[dict[str, Any]] = []
    run, last = 0, None
    for seg in raw_segments:
        text = normalize_persian(seg.text)
        if not text:
            continue
        if getattr(seg, "no_speech_prob", 0.0) > 0.6 and getattr(seg, "avg_logprob", 0.0) < -1.0:
            continue  # almost certainly noise
        run = run + 1 if text == last else 1  # Whisper sometimes loops on one sentence: keep at most 2
        last = text
        if run <= 2:
            segments.append({"start": round(float(seg.start), 1), "end": round(float(seg.end), 1), "text": text})
    return _join(segments)


def transcribe_persian(wav_path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Return (full normalised transcript, segments with start/end seconds) using the chosen backend."""
    return transcribe_vosk(wav_path) if stt_backend() == "vosk" else transcribe_whisper(wav_path)


# ----------------------------------------------------------------------------- orchestration


def _get_face_db(app_state: Any) -> list[dict[str, Any]]:
    """The reference faces: whatever is on app.state.face_db, else loaded once from the .npz file."""
    refs = getattr(app_state, "face_db", None)
    if refs:
        return refs
    if not getattr(app_state, "face_db_loaded", False):
        app_state.face_db_loaded = True
        app_state.face_db = faces.load_face_db(faces.face_db_path())
    return app_state.face_db or []


def analyze_video_bytes(payload: bytes, suffix: str, major_names: dict[str, str], app_state: Any) -> dict[str, Any]:
    result: dict[str, Any] = {
        "transcript": "", "segments": [], "transcript_error": None,
        "lookalikes": [], "face_detected": False, "frames_used": 0, "face_error": None,
        "duration_s": 0.0, "disclaimer": DISCLAIMER,
    }
    with tempfile.TemporaryDirectory(prefix="rahyab-video-") as tmp:
        tmp_dir = Path(tmp)
        video_path = tmp_dir / f"input{suffix}"
        wav_path = tmp_dir / "audio.wav"
        frames_dir = tmp_dir / "frames"
        frames_dir.mkdir()
        video_path.write_bytes(payload)

        # ---- audio -> text
        has_audio = extract_wav_16k_mono(video_path, wav_path)  # raises VideoUnreadable for broken files
        if not has_audio:
            result["transcript_error"] = ERR_NO_AUDIO
        else:
            samples, duration = read_wav(wav_path)
            result["duration_s"] = round(duration, 1)
            if samples.size == 0 or float(np.sqrt(np.mean(samples ** 2))) < MIN_SPEECH_RMS:
                result["transcript_error"] = ERR_SILENT
            elif not stt_available():
                result["transcript_error"] = ERR_STT_MISSING
            else:
                try:
                    result["transcript"], result["segments"] = transcribe_persian(wav_path)
                    if not result["transcript"]:
                        result["transcript_error"] = ERR_SILENT
                except Exception:
                    result["transcript_error"] = ERR_STT_FAILED

        # ---- face -> lookalike majors
        refs = _get_face_db(app_state)
        if not refs:
            result["face_error"] = ERR_NO_FACE_DB
        elif not faces.deepface_available():
            result["face_error"] = ERR_FACE_MISSING
        else:
            vectors = [v for v in (faces.get_face_embedding(f) for f in extract_frames(video_path, frames_dir))
                       if v is not None]
            result["frames_used"] = len(vectors)
            if not vectors:
                result["face_error"] = ERR_NO_FACE
            else:
                user_vec = np.mean(vectors, axis=0)
                result["lookalikes"] = faces.rank_majors(user_vec, refs, major_names, top_k=3)
                result["face_detected"] = True
                if not result["lookalikes"]:
                    result["face_error"] = ERR_NO_FACE_DB
    return result


async def _read_limited(upload: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail=ERR_TOO_BIG)
        chunks.append(chunk)
    return b"".join(chunks)


def register(app) -> None:
    get_conn = app.state.get_conn
    app.state.video_sem = asyncio.Semaphore(1)  # one heavy job at a time: the models need a lot of RAM
    app.state.video_waiting = 0

    @app.get("/api/video/status")
    def video_status(response: Response) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        return {
            "stt_ready": stt_available(),
            "face_ready": faces.deepface_available() and bool(_get_face_db(app.state)),
            "max_seconds": MAX_VIDEO_SECONDS,
            "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
        }

    @app.post("/api/video/analyze")
    async def analyze_video(
        request: Request,
        response: Response,
        video: UploadFile = File(...),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        payload = await _read_limited(video)
        if not payload:
            raise HTTPException(status_code=400, detail=ERR_EMPTY)
        suffix = Path(video.filename or "clip.webm").suffix.lower()
        if suffix not in VIDEO_SUFFIXES:
            suffix = ".webm"
        major_names = {row["id"]: row["name_fa"] for row in conn.execute("SELECT id, name_fa FROM majors")}

        if app.state.video_waiting >= MAX_WAITING_JOBS:
            raise HTTPException(status_code=503, detail=ERR_BUSY)
        app.state.video_waiting += 1
        try:
            async with app.state.video_sem:
                try:
                    return await run_in_threadpool(analyze_video_bytes, payload, suffix, major_names, app.state)
                except (VideoUnreadable, subprocess.TimeoutExpired) as exc:
                    raise HTTPException(status_code=422, detail=ERR_UNREADABLE) from exc
        finally:
            app.state.video_waiting -= 1
