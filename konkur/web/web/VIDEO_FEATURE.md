# Video step: Persian transcription + "lookalike major" (fun)

## Install
    pip install fastapi uvicorn python-multipart opencv-python-headless numpy faster-whisper deepface tf-keras
    # ffmpeg must be on PATH.  Dev/tests: pip install pytest httpx scikit-image

First use downloads models (Whisper ~1.6 GB, Facenet512 ~95 MB). Pre-download once:
    python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo')"

## Speech-to-text backends
Vosk (offline, CPU, small download, no Hugging Face): `pip install vosk`, download a Persian model
from the Vosk models page (alphacephei.com/vosk/models, "vosk-model-small-fa-..."), unzip it, then
    set KONKUR_STT=vosk
    set KONKUR_VOSK_MODEL=C:\models\vosk-model-small-fa-0.42   (use the real folder name)
Whisper (needs a large model download): set KONKUR_STT=whisper plus the KONKUR_WHISPER_* settings below.
If KONKUR_STT is not set, Vosk is used when KONKUR_VOSK_MODEL is set, otherwise Whisper.
Vosk output has no punctuation.

## Face reference database (needed for the lookalike part)
    face_refs/<major_id>/photo1.jpg ...   # ids = majors.id (ce, ee, arch ...), >= 3 clear faces per major
    python -m konkur.web.face_db build --photos face_refs --out konkur/web/face_refs.npz
Only use photos you have the right to use, of people who agreed. Only vectors are stored in the .npz.
Without this file the transcription still works and the face box says the database is not built.

## Settings (env vars)
KONKUR_WHISPER_MODEL (large-v3-turbo | medium | small), KONKUR_WHISPER_DEVICE, KONKUR_WHISPER_COMPUTE,
KONKUR_MAX_VIDEO_SECONDS, KONKUR_FACE_DB, KONKUR_FACE_DETECTOR (opencv | yunet | retinaface), KONKUR_FACE_MODEL.

## Endpoints
GET  /api/video/status    -> {stt_ready, face_ready, max_seconds, max_upload_mb}
POST /api/video/analyze   (multipart "video") -> transcript, segments, lookalikes, errors per part

## Tests
    pytest web/tests/test_video.py
