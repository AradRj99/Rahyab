import sqlite3, sys, types
from pathlib import Path
import numpy as np, cv2, pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from konkur.web import routes_video as rv, face_db as fd


def _ff(*args):
    import subprocess
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)

@pytest.fixture(scope="session", autouse=True)
def fixtures(tmp_path_factory):
    """Tiny test videos made with ffmpeg; the face is scikit-image's sample astronaut photo."""
    from skimage import data
    global HERE
    HERE = tmp_path_factory.mktemp("videos")
    cv2.imwrite(str(HERE / "face.jpg"), cv2.cvtColor(data.astronaut(), cv2.COLOR_RGB2BGR))
    _ff("-loop", "1", "-i", str(HERE/"face.jpg"), "-f", "lavfi", "-i", "sine=frequency=300:duration=4", "-t", "4", "-r", "10",
        "-vf", "scale=640:-2", "-c:v", "libvpx", "-c:a", "libopus", "-shortest", str(HERE/"face.webm"))
    _ff("-f", "lavfi", "-i", "color=c=gray:s=640x480:d=3", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "3",
        "-c:v", "libvpx", "-c:a", "libopus", str(HERE/"noface_silent.webm"))
    _ff("-f", "lavfi", "-i", "color=c=gray:s=640x480:d=2", "-t", "2", "-c:v", "libvpx", str(HERE/"video_only.webm"))
    (HERE / "bad.webm").write_bytes(b"garbage")

@pytest.fixture()
def client(tmp_path, monkeypatch):
    db = tmp_path / "t.db"
    c = sqlite3.connect(db); c.execute("create table majors(id text, name_fa text)")
    c.executemany("insert into majors values(?,?)", [("ce","مهندسی کامپیوتر"),("arch","معماری"),("ie","مهندسی صنایع")]); c.commit(); c.close()
    app = FastAPI()
    def get_conn():
        conn = sqlite3.connect(db, check_same_thread=False); conn.row_factory = sqlite3.Row
        try: yield conn
        finally: conn.close()
    app.state.get_conn = get_conn
    app.state.face_db = []
    monkeypatch.setenv("KONKUR_FACE_DB", str(tmp_path / "none.npz"))
    rv.register(app)
    return app, TestClient(app)

def post(cl, name):
    return cl.post("/api/video/analyze", files={"video": (name, (HERE/name).read_bytes(), "video/webm")})

def test_normalize():
    n = rv.normalize_persian
    assert n("مي كنم") == "می\u200cکنم"
    assert n("من می کنم") == "من می\u200cکنم"
    assert n("نمی دانم ?") == "نمی\u200cدانم؟"
    assert n("کتاب ها و بزرگ ترین") == "کتاب\u200cها و بزرگ ترین".replace("بزرگ ترین","بزرگ\u200cترین")
    assert n("سال 2024 و ٣") == "سال ۲۰۲۴ و ۳"
    assert n("سلام ، خوبی") == "سلام، خوبی"
    assert n("می" ) == "می"
    assert n("دارم می") == "دارم می"

def test_status(client):
    app, cl = client
    j = cl.get("/api/video/status").json()
    assert j["face_ready"] is False and "max_seconds" in j

def test_bad_file(client):
    _, cl = client
    r = post(cl, "bad.webm"); assert r.status_code == 422, r.text

def test_empty_and_big(client, monkeypatch):
    _, cl = client
    assert cl.post("/api/video/analyze", files={"video": ("a.webm", b"", "video/webm")}).status_code == 400
    monkeypatch.setattr(rv, "MAX_UPLOAD_BYTES", 10)
    assert cl.post("/api/video/analyze", files={"video": ("a.webm", b"x"*100, "video/webm")}).status_code == 413

def test_silent_noface(client):
    _, cl = client
    r = post(cl, "noface_silent.webm"); j = r.json()
    assert r.status_code == 200
    assert j["transcript_error"] == rv.ERR_SILENT
    assert j["face_error"] == rv.ERR_NO_FACE_DB   # no db yet
    assert r.headers["cache-control"] == "no-store"

def test_video_only_no_audio(client):
    _, cl = client
    j = post(cl, "video_only.webm").json()
    assert j["transcript_error"] == rv.ERR_NO_AUDIO

def test_transcribe_stub(client, monkeypatch):
    _, cl = client
    monkeypatch.setattr(rv, "stt_available", lambda: True)
    monkeypatch.setattr(rv, "transcribe_persian", lambda p: ("سلام من علاقه دارم", [{"start":0,"end":1,"text":"سلام"}]))
    j = post(cl, "face.webm").json()   # sine tone is loud enough
    assert j["transcript"] == "سلام من علاقه دارم" and j["transcript_error"] is None
    assert j["duration_s"] > 3

def test_faces_end_to_end(client):
    app, cl = client
    img = cv2.imread(str(HERE/"face.jpg"))
    me = fd.get_face_embedding(img); assert me is not None
    rng = np.random.default_rng(0)
    refs = []
    for _ in range(3): refs.append({"major_id":"ce","embedding": me + rng.normal(0,0.01,512).astype(np.float32)})
    for mid in ("arch","ie"):
        for _ in range(3):
            v = rng.normal(size=512).astype(np.float32); refs.append({"major_id":mid,"embedding":v/np.linalg.norm(v)})
    refs.append({"major_id":"zzz","embedding":me})                      # unknown major ignored
    app.state.face_db = refs
    j = post(cl, "face.webm").json()
    assert j["face_detected"] and j["frames_used"] >= 1, j
    assert j["lookalikes"][0]["major_id"] == "ce" and j["lookalikes"][0]["similarity_pct"] > 90
    assert [x["rank"] for x in j["lookalikes"]] == [1,2,3]

def test_blank_frame_never_matches(client):
    app, cl = client
    rng = np.random.default_rng(1)
    app.state.face_db = [{"major_id":"ce","embedding":rng.normal(size=512).astype(np.float32)} for _ in range(3)]
    j = post(cl, "noface_silent.webm").json()
    assert j["face_detected"] is False and j["face_error"] == rv.ERR_NO_FACE

def test_min_refs():
    v = np.ones(4, np.float32)
    refs = [{"major_id":"a","embedding":v},{"major_id":"a","embedding":v}]
    assert fd.rank_majors(v, refs, {"a":"A"}) == []

def test_db_roundtrip(tmp_path):
    entries = [{"major_id":"ce","embedding":np.ones(512,np.float32)/np.sqrt(512)}]*3
    fd.save_face_db(entries, tmp_path/"x.npz")
    back = fd.load_face_db(tmp_path/"x.npz")
    assert len(back)==3 and back[0]["major_id"]=="ce"


# ---------------------------------------------------------------- Vosk backend (fake vosk module, no model needed)

def _fake_vosk(monkeypatch):
    import json, types
    fake = types.ModuleType("vosk")
    fake.SetLogLevel = lambda *_: None
    fake.Model = lambda path: object()

    class Rec:
        def __init__(self, model, rate): self.n = 0
        def SetWords(self, flag): pass
        def AcceptWaveform(self, data):
            self.n += 1
            return self.n == 1
        def Result(self):
            return json.dumps({"text": "سلام من می كنم", "result": [{"start": 0.5, "end": 0.9, "word": "x"}, {"start": 1.0, "end": 2.2, "word": "y"}]})
        def FinalResult(self):
            return json.dumps({"text": "ادامه ?"})
    fake.KaldiRecognizer = Rec
    monkeypatch.setitem(sys.modules, "vosk", fake)
    monkeypatch.setattr(rv, "_vosk_model", None)


def test_vosk_backend_selection(monkeypatch, tmp_path):
    monkeypatch.delenv("KONKUR_STT", raising=False)
    monkeypatch.delenv("KONKUR_VOSK_MODEL", raising=False)
    assert rv.stt_backend() == "whisper"
    monkeypatch.setenv("KONKUR_VOSK_MODEL", str(tmp_path))
    assert rv.stt_backend() == "vosk"
    monkeypatch.setenv("KONKUR_STT", "whisper")
    assert rv.stt_backend() == "whisper"


def test_vosk_transcribe(monkeypatch, tmp_path, fixtures):
    _fake_vosk(monkeypatch)
    monkeypatch.setenv("KONKUR_STT", "vosk")
    monkeypatch.setenv("KONKUR_VOSK_MODEL", str(tmp_path))
    wav = tmp_path / "a.wav"
    assert rv.extract_wav_16k_mono(HERE / "face.webm", wav)
    text, segs = rv.transcribe_persian(wav)
    assert segs[0] == {"start": 0.5, "end": 2.2, "text": "سلام من می\u200cکنم"}
    assert text == "سلام من می\u200cکنم ادامه؟"
    assert rv.stt_available() is True


def test_vosk_missing_model_dir(monkeypatch, tmp_path):
    _fake_vosk(monkeypatch)
    monkeypatch.setenv("KONKUR_STT", "vosk")
    monkeypatch.setenv("KONKUR_VOSK_MODEL", str(tmp_path / "nope"))
    assert rv.stt_available() is False
