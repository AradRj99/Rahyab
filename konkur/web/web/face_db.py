"""Face embeddings and the reference face database used by the "lookalike major" feature.

How it works
------------
* ``face_refs/<major_id>/*.jpg`` holds reference photos, one folder per major
  (folder names are the major ids in the ``majors`` table, e.g. ``ce``, ``arch``).
  Only use photos you have the right to use and the consent of the people in them.
* ``python -m konkur.web.face_db build`` turns that folder into one ``face_refs.npz`` file
  (embeddings only, the photos themselves are not copied anywhere).
* The server loads the ``.npz`` lazily and compares the user's face with it.

The same embedding function is used for building the database and for the user's video,
so the two are always comparable.

Settings (environment variables, all optional)
    KONKUR_FACE_DB        path of the .npz file          (default: <package>/face_refs.npz)
    KONKUR_FACE_DETECTOR  DeepFace detector backend       (default: opencv; yunet / retinaface are
                                                           more accurate but download a model)
    KONKUR_FACE_MODEL     DeepFace recognition model      (default: Facenet512)
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import numpy as np

PACKAGE_DIR = Path(__file__).parent
DEFAULT_DB_PATH = PACKAGE_DIR / "face_refs.npz"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

MIN_FACE_PX = 80  # smaller faces give noisy embeddings
MIN_FACE_CONFIDENCE = 0.85
MIN_REFS_PER_MAJOR = 3  # a major with fewer reference faces is ignored (one photo = noise)
TOP_N_PER_MAJOR = 3  # a major's score = mean of its best N matches, so big folders don't win by size


def face_model_name() -> str:
    return os.environ.get("KONKUR_FACE_MODEL", "Facenet512")


def face_detector_name() -> str:
    return os.environ.get("KONKUR_FACE_DETECTOR", "opencv")


def face_db_path() -> Path:
    return Path(os.environ.get("KONKUR_FACE_DB", str(DEFAULT_DB_PATH)))


def deepface_available() -> bool:
    try:
        import deepface  # type: ignore  # noqa: F401

        return True
    except Exception:
        return False


def get_face_embedding(frame_bgr: np.ndarray) -> np.ndarray | None:
    """Return the L2-normalised embedding of the largest clear face in the frame, or None.

    Unlike ``enforce_detection=False`` this never "finds" a face in a wall or a blank frame:
    if no face is detected (or it is too small / low confidence) the frame is skipped.
    """
    try:
        from deepface import DeepFace  # type: ignore

        reps = DeepFace.represent(
            img_path=frame_bgr,
            model_name=face_model_name(),
            detector_backend=face_detector_name(),
            enforce_detection=True,
            align=True,
        )
    except Exception:
        return None  # FaceNotDetected, model missing, bad frame ...

    candidates = []
    for rep in reps or []:
        area = rep.get("facial_area", {})
        w, h = int(area.get("w", 0)), int(area.get("h", 0))
        conf = rep.get("face_confidence")
        if min(w, h) < MIN_FACE_PX:
            continue
        if conf is not None and float(conf) < MIN_FACE_CONFIDENCE:
            continue
        candidates.append((w * h, rep))
    if not candidates:
        return None
    best = max(candidates, key=lambda c: c[0])[1]
    vec = np.asarray(best["embedding"], dtype=np.float32)
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 0 else None


# ----------------------------------------------------------------------------- database


def build_face_db(photos_dir: Path, embed=get_face_embedding) -> list[dict[str, Any]]:
    """Embed every photo in ``photos_dir/<major_id>/``. Photos without a clear face are reported and skipped."""
    import cv2

    entries: list[dict[str, Any]] = []
    for major_dir in sorted(p for p in photos_dir.iterdir() if p.is_dir()):
        used = skipped = 0
        for photo in sorted(major_dir.iterdir()):
            if photo.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            img = cv2.imread(str(photo))
            vec = embed(img) if img is not None else None
            if vec is None:
                skipped += 1
                print(f"  skipped (no clear face): {photo}")
                continue
            entries.append({"major_id": major_dir.name, "embedding": vec, "file": photo.name})
            used += 1
        print(f"{major_dir.name}: {used} used, {skipped} skipped")
    return entries


def save_face_db(entries: list[dict[str, Any]], path: Path) -> None:
    # Only ids + vectors are stored: no photos, no file names that could identify a person.
    np.savez_compressed(
        path,
        major_ids=np.array([e["major_id"] for e in entries]),
        embeddings=np.stack([e["embedding"] for e in entries]).astype(np.float32),
        model=np.array(face_model_name()),
    )


def load_face_db(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = np.load(path, allow_pickle=False)
    return [
        {"major_id": str(mid), "embedding": vec}
        for mid, vec in zip(data["major_ids"], data["embeddings"])
    ]


# ----------------------------------------------------------------------------- scoring


def rank_majors(
    user_vec: np.ndarray,
    refs: list[dict[str, Any]],
    major_names: dict[str, str],
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Rank majors by how close the user's face is to that major's reference faces.

    ``similarity_pct`` is the plain cosine similarity (0-100). Two different people usually land
    around 10-35, the same person above ~70, so values are honest-but-low; the *order* is what matters.
    """
    user = user_vec / (np.linalg.norm(user_vec) or 1.0)
    by_major: dict[str, list[float]] = {}
    for item in refs:
        mid = item.get("major_id")
        if mid not in major_names:
            continue
        ref = np.asarray(item["embedding"], dtype=np.float32)
        norm = float(np.linalg.norm(ref))
        if norm == 0:
            continue
        by_major.setdefault(mid, []).append(float(np.dot(user, ref / norm)))

    ranked = []
    for mid, sims in by_major.items():
        if len(sims) < MIN_REFS_PER_MAJOR:
            continue
        best = sorted(sims, reverse=True)[:TOP_N_PER_MAJOR]
        score = float(np.mean(best))
        ranked.append(
            {
                "major_id": mid,
                "name_fa": major_names[mid],
                "similarity_pct": round(max(0.0, min(1.0, score)) * 100, 1),
            }
        )
    ranked.sort(key=lambda r: r["similarity_pct"], reverse=True)
    for i, row in enumerate(ranked[:top_k], start=1):
        row["rank"] = i
    return ranked[:top_k]


# ----------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m konkur.web.face_db")
    sub = parser.add_subparsers(dest="cmd", required=True)
    build = sub.add_parser("build", help="embed face_refs/<major_id>/*.jpg into one .npz file")
    build.add_argument("--photos", type=Path, default=Path("face_refs"))
    build.add_argument("--out", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args(argv)

    if not args.photos.is_dir():
        parser.error(f"photo folder not found: {args.photos}")
    entries = build_face_db(args.photos)
    if not entries:
        parser.error("no usable faces found; nothing written")
    save_face_db(entries, args.out)
    print(f"wrote {len(entries)} face vectors to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
