"""Testes unitários para configuração centralizada e logging seguro."""

from __future__ import annotations

import logging
import sys
import types
from pathlib import Path

from src.iara.config import (
    DEFAULT_ENV_API_KEY,
    SecretRedactingFilter,
    configure_logging,
    get_settings,
    resolve_project_root,
)


def test_config_does_not_import_streamlit_by_default() -> None:
    """O pacote src.iara.config não deve acoplar-se ao Streamlit em uso padrão."""
    existed_before = "streamlit" in sys.modules
    settings = get_settings(environ={}, use_streamlit_secrets=False)
    assert settings.has_gemini_api_key is False
    assert settings.gemini_api_key_source == "missing"
    if not existed_before:
        assert "streamlit" not in sys.modules


def test_env_var_takes_precedence_over_secret_provider() -> None:
    """Variável de ambiente deve ter precedência sobre provedor injetado."""
    env_key = "fake-env-key-for-test-only"
    provider_key = "fake-provider-key-for-test-only"
    settings = get_settings(
        environ={DEFAULT_ENV_API_KEY: env_key, "IARA_LOG_LEVEL": "debug"},
        secret_provider=lambda: {DEFAULT_ENV_API_KEY: provider_key},
    )
    assert settings.has_gemini_api_key is True
    assert settings.gemini_api_key == env_key
    assert settings.gemini_api_key_source == "env"
    assert settings.log_level == "DEBUG"


def test_whitespace_env_falls_back_to_secret_provider() -> None:
    """Valor vazio ou só com espaços na env var deve cair para o provedor."""
    provider_key = "fake-provider-fallback-key"
    settings = get_settings(
        environ={DEFAULT_ENV_API_KEY: "   "},
        secret_provider=lambda: {DEFAULT_ENV_API_KEY: provider_key},
    )
    assert settings.gemini_api_key == provider_key
    assert settings.gemini_api_key_source == "secret_provider"


def test_secret_provider_error_fails_gracefully_without_crashing() -> None:
    """Erro no provedor de segredos não deve expor exceção nem valor sensível."""

    def broken_provider() -> dict[str, str]:
        raise RuntimeError("secret source unavailable")

    settings = get_settings(environ={}, secret_provider=broken_provider)
    assert settings.has_gemini_api_key is False
    assert settings.gemini_api_key_source == "missing"


def test_optional_lazy_streamlit_secrets_fallback(monkeypatch) -> None:
    """Fallback lazy para st.secrets só ocorre quando explicitamente habilitado."""
    fake_key = "fake-st-secret-value"
    fake_st = types.SimpleNamespace(secrets={DEFAULT_ENV_API_KEY: fake_key})
    monkeypatch.setitem(sys.modules, "streamlit", fake_st)

    disabled = get_settings(environ={}, use_streamlit_secrets=False)
    assert disabled.has_gemini_api_key is False

    enabled = get_settings(environ={}, use_streamlit_secrets=True)
    assert enabled.gemini_api_key == fake_key
    assert enabled.gemini_api_key_source == "streamlit_secrets"


def test_settings_repr_does_not_leak_secret() -> None:
    """repr() e str() de Settings não devem vazar a chave configurada."""
    fake_secret = "SUPER_SECRET_TEST_VALUE_12345"
    settings = get_settings(environ={DEFAULT_ENV_API_KEY: fake_secret})
    assert fake_secret not in repr(settings)
    assert fake_secret not in str(settings)


def test_resolve_project_root_points_to_repo() -> None:
    """A raiz padrão deve apontar para o diretório que contém app.py e data/."""
    root = resolve_project_root()
    assert isinstance(root, Path)
    assert (root / "app.py").exists()
    assert (root / "data").is_dir()


def test_configure_logging_is_idempotent_and_redacts_secrets(caplog) -> None:
    """configure_logging não deve duplicar handlers e deve redigir segredos."""
    logger_name = "iara.test.redaction"
    custom_secret = "custom-token-never-print-98765"
    fake_google_pattern = "AIza" + "X" * 35

    logger = configure_logging("INFO", logger_name=logger_name, extra_secrets=(custom_secret,))
    initial_handlers = len(logger.handlers)
    logger = configure_logging("DEBUG", logger_name=logger_name, extra_secrets=(custom_secret,))
    assert len(logger.handlers) == initial_handlers
    assert logger.level == logging.DEBUG

    flt = SecretRedactingFilter(extra_secrets=(custom_secret,))
    record = logging.LogRecord(
        name=logger_name,
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="leak=%s g=%s",
        args=(custom_secret, fake_google_pattern),
        exc_info=None,
    )
    assert flt.filter(record) is True
    rendered = record.getMessage()
    assert custom_secret not in rendered
    assert fake_google_pattern not in rendered
    assert "[REDACTED]" in rendered

    with caplog.at_level(logging.INFO, logger=logger_name):
        logger.info("configured source=%s", "missing")
    assert "configured source=missing" in caplog.text
