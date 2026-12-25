from copilot.config import Settings


def test_unused_question_limit_setting_is_removed() -> None:
    assert "max_question_chars" not in Settings.model_fields
