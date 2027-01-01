"""Tests for logging configuration and Uvicorn startup error handling."""

import logging.config
from types import SimpleNamespace
from unittest.mock import Mock

import fastapi_vue.logging as vue_logging
import pytest
from fastapi_vue.logging import patch_log_config
from uvicorn.config import Config
from uvicorn.main import STARTUP_FAILURE


def test_empty_dict_overlays_uvicorn_defaults() -> None:
    """An empty dict is a partial config: merged over uvicorn's defaults."""
    config = patch_log_config({})
    assert config["version"] == 1
    assert config["disable_existing_loggers"] is False
    assert config["root"]["handlers"] == ["default"]
    assert "uvicorn" in config["loggers"]
    logging.config.dictConfig(config)  # must be a valid, complete config


def test_partial_logger_customization() -> None:
    """The documented use case: only the customization, no boilerplate."""
    config = patch_log_config({"loggers": {"kanta": {"level": "DEBUG"}}})
    assert config["loggers"]["kanta"] == {"level": "DEBUG"}
    assert config["loggers"]["uvicorn"]["handlers"] == ["default"]
    assert config["loggers"]["watchfiles.main"]["level"] == "WARNING"
    logging.config.dictConfig(config)
    assert logging.getLogger("kanta").level == logging.DEBUG


def test_overlay_root_level_wins() -> None:
    """User-supplied root level is kept; our handler wiring still applies."""
    config = patch_log_config({"root": {"level": "ERROR"}})
    assert config["root"]["level"] == "ERROR"
    assert config["root"]["handlers"] == ["default"]
    logging.config.dictConfig(config)
    assert logging.getLogger().level == logging.ERROR


def test_overlay_formatter_customization_keeps_stock_siblings() -> None:
    """A user formatter replaces ours; the access formatter still works."""
    config = patch_log_config({"formatters": {"default": {"fmt": "%(name)s %(message)s"}}})
    assert config["formatters"]["default"] == {
        "()": "uvicorn.logging.DefaultFormatter",  # stock class, user's fmt
        "fmt": "%(name)s %(message)s",
        "use_colors": None,
    }
    assert "access" in config["formatters"]
    logging.config.dictConfig(config)


def test_full_config_used_as_is() -> None:
    """A dict with version is complete: no uvicorn loggers appear."""
    config = patch_log_config({"version": 1})
    assert "uvicorn" not in config.get("loggers", {})
    # No "default" handler exists, so root must not reference one.
    assert "handlers" not in config["root"]
    logging.config.dictConfig(config)


def test_non_dict_passes_through() -> None:
    """Non-dict configs (e.g. an ini file path) are returned untouched."""
    assert patch_log_config("logging.ini") == "logging.ini"


def test_formatter_suppresses_uvicorn_importer_frames(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Application import tracebacks start after Uvicorn's importer frame."""
    load_suppressions = Mock()
    monkeypatch.setattr(vue_logging.tracerite, "load", Mock())
    monkeypatch.setattr(vue_logging.tracerite, "load_suppressions", load_suppressions)

    vue_logging.Formatter(install=False)

    load_suppressions.assert_called_once()
    assert load_suppressions.call_args.kwargs["extra"]["uvicorn.importer"] == "until"


def test_config_load_errors_log_application_context(monkeypatch: pytest.MonkeyPatch) -> None:
    """Import errors log their context and exit without multiprocessing's raw traceback."""
    original_load = Config.load
    original_patched = vue_logging._config_load_errors_patched  # noqa: SLF001
    logger = Mock()
    message = "controlled startup failure"

    def fail_load(_self: object) -> None:
        raise SyntaxError(message)

    monkeypatch.setattr(Config, "load", fail_load)
    monkeypatch.setattr(vue_logging, "logger", logger)
    try:
        vue_logging._config_load_errors_patched = False  # noqa: SLF001
        vue_logging.patch_config_load_errors()

        with pytest.raises(SystemExit) as caught:
            Config.load(SimpleNamespace(app="mediahive.server:app"))

        assert caught.value.code == STARTUP_FAILURE
        logger.exception.assert_called_once_with("Unable to load %s", "mediahive.server:app")
    finally:
        Config.load = original_load
        vue_logging._config_load_errors_patched = original_patched  # noqa: SLF001
