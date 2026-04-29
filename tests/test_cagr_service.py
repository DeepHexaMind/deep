# tests/test_cagr_service.py
import pytest
import torch
from unittest.mock import patch, MagicMock
from PIL import Image


def test_generate_description_returns_string(tmp_path):
    img = Image.new("RGB", (224, 224), color=(128, 64, 32))
    img_path = str(tmp_path / "test.jpg")
    img.save(img_path)

    import backend.services.cagr as svc

    mock_model = MagicMock()
    mock_vocab = MagicMock()
    mock_model.generate.return_value = [[3, 4, 5, 2]]
    mock_vocab.decode.return_value = "a blue cotton shirt"

    with patch.object(svc, "_load"):
        svc._model = mock_model
        svc._vocab = mock_vocab
        result = svc.generate_description(img_path)

    assert isinstance(result, str)
    assert result == "a blue cotton shirt"
    mock_model.generate.assert_called_once()


def test_generate_description_calls_ecommerce_goal(tmp_path):
    img = Image.new("RGB", (224, 224))
    img_path = str(tmp_path / "test2.jpg")
    img.save(img_path)

    import backend.services.cagr as svc

    mock_model = MagicMock()
    mock_vocab = MagicMock()
    mock_vocab.decode.return_value = "slim fit blazer"
    mock_model.generate.return_value = [[1, 2, 3]]

    with patch.object(svc, "_load"):
        svc._model = mock_model
        svc._vocab = mock_vocab
        svc.generate_description(img_path)

    call_args = mock_model.generate.call_args
    goal_tensor = call_args[0][1]
    assert goal_tensor.item() == 2  # index of 'ecommerce' in GOALS list
