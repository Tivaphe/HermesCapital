from hermes_capital.core.logging import configure_logging, redact


def test_redact_masks_sensitive_mapping_keys() -> None:
    payload = {"token": "secret-value", "nested": {"password": "hidden", "safe": "ok"}}

    assert redact(payload) == {
        "token": "[REDACTED]",
        "nested": {"password": "[REDACTED]", "safe": "ok"},
    }


def test_configure_logging_is_repeatable(tmp_path) -> None:
    logger = configure_logging(tmp_path, logger_name="hermes_capital.test")
    logger.info("hello", extra={"token": "secret"})
    configure_logging(tmp_path, logger_name="hermes_capital.test")

    assert len(logger.handlers) == 2
    for handler in logger.handlers:
        handler.close()
        logger.removeHandler(handler)
