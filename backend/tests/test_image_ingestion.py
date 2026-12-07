from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from PIL import Image

from app.core.config import Settings
from app.services.ingestion import image
from app.services.ingestion.loader import LoadError, MarkdownLoader


@pytest.fixture
def screenshot(tmp_path):
    path = tmp_path / "screenshot.png"
    Image.new("RGB", (100, 50), "white").save(path)
    return path


@pytest.fixture
def vision(monkeypatch):
    model = Mock()
    model.bind.return_value.invoke.return_value = AIMessage(content="# Estimate\n\nTotal: $125.00")
    monkeypatch.setattr(image.llm, "chat_model", lambda settings: model)
    return model


def settings():
    return Settings(
        azure_openai_base_url="https://example.com/openai/v1/", azure_openai_api_key="test"
    )


def test_png_becomes_searchable_text_with_source_metadata(screenshot, vision):
    [doc] = MarkdownLoader(screenshot, {"document_id": 17}, settings=settings()).load()
    assert doc.page_content == "# Estimate\n\nTotal: $125.00"
    assert doc.metadata == {"source": "screenshot.png", "document_id": 17}
    messages = vision.bind.return_value.invoke.call_args.args[0]
    payload = messages[1].content[1]["image_url"]
    assert payload["url"].startswith("data:image/png;base64,")
    assert payload["detail"] == "high"


def test_invalid_png_fails_before_calling_vision(tmp_path: Path, vision):
    path = tmp_path / "broken.png"
    path.write_bytes(b"not a PNG")
    with pytest.raises(LoadError, match="image is damaged"):
        MarkdownLoader(path, settings=settings()).load()
    vision.bind.assert_not_called()


@pytest.mark.parametrize("text", ["", "[NO_READABLE_TEXT]"])
def test_images_without_text_have_a_clear_error(screenshot, vision, text):
    vision.bind.return_value.invoke.return_value = AIMessage(content=text)
    with pytest.raises(LoadError, match="no readable text found"):
        MarkdownLoader(screenshot, settings=settings()).load()


def test_service_errors_do_not_expose_provider_details(screenshot, vision):
    vision.bind.return_value.invoke.side_effect = RuntimeError("private provider detail")
    with pytest.raises(LoadError, match="image text extraction failed") as error:
        MarkdownLoader(screenshot, settings=settings()).load()
    assert "private provider detail" not in str(error.value)


def test_truncated_transcriptions_are_not_indexed(screenshot, vision):
    vision.bind.return_value.invoke.return_value = AIMessage(
        content="Partial text", response_metadata={"finish_reason": "length"}
    )
    with pytest.raises(LoadError, match="split it into smaller images"):
        MarkdownLoader(screenshot, settings=settings()).load()


def test_image_requires_azure_configuration(screenshot, vision):
    with pytest.raises(LoadError, match="Image text extraction is not set up"):
        MarkdownLoader(screenshot, settings=Settings(azure_openai_base_url="")).load()
    vision.bind.assert_not_called()
