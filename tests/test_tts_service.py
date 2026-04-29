# tests/test_tts_service.py
from unittest.mock import patch, MagicMock
import backend.services.tts as svc


def test_generate_audio_coqui_without_ffmpeg(tmp_path):
    output = str(tmp_path / "test.mp3")
    mock_tts = MagicMock()

    with patch.object(svc, "_load"):
        svc._tts = mock_tts
        svc._backend = "coqui"
        with patch("backend.services.tts.shutil.which", return_value=None):
            result = svc.generate_audio("a blue cotton shirt", output)

    mock_tts.tts_to_file.assert_called_once()
    assert result.endswith(".wav")


def test_generate_audio_pyttsx3_fallback(tmp_path):
    output = str(tmp_path / "test.mp3")
    mock_tts = MagicMock()

    with patch.object(svc, "_load"):
        svc._tts = mock_tts
        svc._backend = "pyttsx3"
        result = svc.generate_audio("slim fit blazer", output)

    mock_tts.save_to_file.assert_called_once_with("slim fit blazer", output.replace(".mp3", ".wav"))
    mock_tts.runAndWait.assert_called_once()
    assert result.endswith(".wav")


def test_generate_audio_creates_parent_dir(tmp_path):
    nested_output = str(tmp_path / "products" / "abc123" / "audio.mp3")
    mock_tts = MagicMock()

    with patch.object(svc, "_load"):
        svc._tts = mock_tts
        svc._backend = "pyttsx3"
        svc.generate_audio("test text", nested_output)

    import os
    assert os.path.isdir(str(tmp_path / "products" / "abc123"))
