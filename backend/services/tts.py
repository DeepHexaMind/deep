# backend/services/tts.py
import os
import subprocess
import shutil
import threading
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

_TTS_MODEL = os.getenv("TTS_MODEL", "tts_models/en/ljspeech/tacotron2-DDC")
_tts = None
_backend = None  # "coqui" or "pyttsx3"
_tts_lock = threading.Lock()


def _load():
    global _tts, _backend
    if _tts is not None:
        return
    with _tts_lock:
        if _tts is not None:
            return
        print("[TTS] Loading model...")
        try:
            from TTS.api import TTS as CoquiTTS
            _tts = CoquiTTS(model_name=_TTS_MODEL, progress_bar=False)
            _backend = "coqui"
            print("[TTS] Model ready.")
        except Exception:
            import pyttsx3
            _tts = pyttsx3.init()
            _backend = "pyttsx3"
            print("[TTS] Using pyttsx3 fallback.")


def generate_audio(text: str, output_path: str) -> str:
    """Generate audio from text, save to output_path. Returns actual saved path."""
    _load()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if _backend == "coqui":
        wav_path = output_path.replace(".mp3", ".wav")
        _tts.tts_to_file(text=text, file_path=wav_path)
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-y", "-i", wav_path, output_path],
                           check=True, capture_output=True)
            os.remove(wav_path)
            return output_path
        return wav_path
    else:
        # pyttsx3 fallback — saves as wav
        wav_path = output_path.replace(".mp3", ".wav")
        _tts.save_to_file(text, wav_path)
        _tts.runAndWait()
        return wav_path
