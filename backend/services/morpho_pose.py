# backend/services/morpho_pose.py
"""
MediaPipe Tasks-based body keypoint extraction (mediapipe >= 0.10).

How it works:
  1. Decode the uploaded image from base64.
  2. Download Google's BlazePose Lite model (~3 MB) once to
     static/morpho/pose_landmarker_lite.task  (cached after first run).
  3. Run the PoseLandmarker Tasks API — outputs 33 body keypoints.
  4. Measure pixel-distances between key landmarks:
       shoulder_width  = dist(left_shoulder  ↔ right_shoulder)
       hip_width       = dist(left_hip        ↔ right_hip)
       waist_width     = dist(mid-torso-left  ↔ mid-torso-right)
       torso_len       = dist(shoulder_mid    ↔ hip_mid)
       leg_len         = 2 × dist(hip_mid     ↔ knee_mid)
  5. Return raw measurements; classification is done in morpho_model.py.
"""

from __future__ import annotations

import base64
import io
import logging
import os
import urllib.request
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model download
# ---------------------------------------------------------------------------

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "pose_landmarker/pose_landmarker_lite/float16/1/"
    "pose_landmarker_lite.task"
)

# Store alongside the static folder that already exists in the project
_HERE = Path(__file__).resolve().parent.parent  # backend/
MODEL_DIR  = _HERE.parent / "static" / "morpho"
MODEL_PATH = MODEL_DIR / "pose_landmarker_lite.task"


def _ensure_model() -> Path:
    """Download the pose landmarker model once; return its local path."""
    if MODEL_PATH.exists():
        return MODEL_PATH
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    log.info("Downloading MediaPipe pose model to %s …", MODEL_PATH)
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        log.info("Model downloaded successfully.")
    except Exception as exc:
        log.error("Could not download pose model: %s", exc)
        raise
    return MODEL_PATH


# ---------------------------------------------------------------------------
# Image decoding
# ---------------------------------------------------------------------------

def decode_image(image_b64: str) -> Image.Image:
    """Accept raw base64 or data-URL prefix."""
    if "," in image_b64:
        image_b64 = image_b64.split(",", 1)[1]
    img_bytes = base64.b64decode(image_b64)
    return Image.open(io.BytesIO(img_bytes)).convert("RGB")


# ---------------------------------------------------------------------------
# Pose landmark indices (same as classic COCO/BlazePose numbering)
# ---------------------------------------------------------------------------
L_SHOULDER = 11
R_SHOULDER = 12
L_HIP      = 23
R_HIP      = 24
L_KNEE     = 25
R_KNEE     = 26


def _extract_with_mediapipe(img: Image.Image) -> Optional[dict]:
    """Run MediaPipe PoseLandmarker (Tasks API) and return measurements."""
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision
    except ImportError:
        log.info("mediapipe not installed — skipping pose extraction")
        return None

    try:
        model_path = _ensure_model()
    except Exception:
        return None

    try:
        base_options = mp_python.BaseOptions(
            model_asset_path=str(model_path)
        )
        options = mp_vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=0.4,
            min_pose_presence_confidence=0.4,
            min_tracking_confidence=0.4,
        )
        landmarker = mp_vision.PoseLandmarker.create_from_options(options)

        img_np  = np.array(img, dtype=np.uint8)
        mp_img  = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_np)
        result  = landmarker.detect(mp_img)
        landmarker.close()

        if not result.pose_landmarks or len(result.pose_landmarks) == 0:
            log.info("MediaPipe detected no landmarks")
            return None

        lm = result.pose_landmarks[0]

        def pt(idx):
            return np.array([lm[idx].x, lm[idx].y], dtype=np.float32)

        L_SH = pt(L_SHOULDER)
        R_SH = pt(R_SHOULDER)
        L_HP = pt(L_HIP)
        R_HP = pt(R_HIP)
        L_KN = pt(L_KNEE)
        R_KN = pt(R_KNEE)

        shoulder_width = float(np.linalg.norm(L_SH - R_SH))
        hip_width      = float(np.linalg.norm(L_HP - R_HP))

        L_WA = (L_SH + L_HP) / 2.0
        R_WA = (R_SH + R_HP) / 2.0
        waist_width = float(np.linalg.norm(L_WA - R_WA))

        sh_mid = (L_SH + R_SH) / 2.0
        hp_mid = (L_HP + R_HP) / 2.0
        kn_mid = (L_KN + R_KN) / 2.0

        torso_len = float(np.linalg.norm(sh_mid - hp_mid))
        leg_len   = float(np.linalg.norm(hp_mid - kn_mid)) * 2

        if hip_width < 1e-5:
            return None

        return {
            "shoulder_width": shoulder_width,
            "hip_width":      hip_width,
            "waist_width":    waist_width,
            "torso_len":      torso_len,
            "leg_len":        max(leg_len, 1e-5),
            "source":         "mediapipe",
        }

    except Exception as exc:
        log.warning("MediaPipe processing error: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_measurements(image_b64: str) -> Optional[dict]:
    """Decode image and run MediaPipe pose extraction."""
    try:
        img = decode_image(image_b64)
    except Exception as exc:
        log.warning("Could not decode image: %s", exc)
        return None
    return _extract_with_mediapipe(img)


def measurements_to_ratios(m: dict) -> dict:
    """Convert raw measurements → normalised ratios fed into the classifier."""
    sw = m["shoulder_width"]
    hw = m["hip_width"]
    ww = m["waist_width"]
    tl = m["torso_len"]
    ll = m["leg_len"]
    return {
        "shoulder_hip": sw / hw,
        "waist_hip":    ww / hw,
        "torso_leg":    tl / ll,
    }
