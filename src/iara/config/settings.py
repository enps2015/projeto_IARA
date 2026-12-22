"""Resolução segura de configurações e logging sem acoplamento ao Streamlit."""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_ENV_API_KEY = "GEMINI_API_KEY"
DEFAULT_LOG_LEVEL_ENV = "IARA_LOG_LEVEL"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOGGER_NAME = "iara"
_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s - %(message)s"
_GOOGLE_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")
_REDACTED = "[REDACTED]"


def _normalize_secret(value: Any) -> str | None:
    """Converte valor candidato em segredo não vazio ou ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def resolve_project_root(start: Path | None = None) -> Path:
    """Resolve o diretório raiz do repositório a partir da localização do módulo."""
    if start is not None:
        return start.resolve()
    return Path(__file__).resolve().parents[3]


def _load_streamlit_secrets() -> Mapping[str, Any] | None:
    """Tenta carregar ``st.secrets`` via import lazy, sem acoplamento obrigatório."""
    try:
        import streamlit as st  # noqa: PLC0415
    except ImportError:
        return None

    try:
        secrets = st.secrets
        return secrets if isinstance(secrets, Mapping) or hasattr(secrets, "get") else None
    except Exception:
        return None


@dataclass(frozen=True)
class Settings:
    """Configurações imutáveis da aplicação com proteção contra vazamento em ``repr``."""

    project_root: Path
    log_level: str = DEFAULT_LOG_LEVEL
    gemini_api_key: str | None = field(default=None, repr=False)
    gemini_api_key_source: str = "missing"

    @property
    def has_gemini_api_key(self) -> bool:
        """Indica se há uma chave de API configurada sem expor seu valor."""
        return self.gemini_api_key is not None


class SecretRedactingFilter(logging.Filter):
    """Mascara padrões de chaves Google API e segredos conhecidos em logs."""

    def __init__(self, extra_secrets: tuple[str, ...] = ()) -> None:
        super().__init__()
        self._extra_secrets = tuple(s for s in extra_secrets if s)

    def _redact(self, text: str) -> str:
        sanitized = _GOOGLE_API_KEY_PATTERN.sub(_REDACTED, text)
        for secret in self._extra_secrets:
            if secret in sanitized:
                sanitized = sanitized.replace(secret, _REDACTED)
        return sanitized

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: self._redact(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def _resolve_api_key(
    env: Mapping[str, str],
    env_var_name: str,
    secret_provider: Callable[[], Mapping[str, Any] | None] | None,
    use_streamlit_secrets: bool,
) -> tuple[str | None, str]:
    """Resolve chave com precedência: ambiente -> provedor injetado -> st.secrets (opcional)."""
    env_value = _normalize_secret(env.get(env_var_name))
    if env_value is not None:
        return env_value, "env"

    if secret_provider is not None:
        try:
            provided = secret_provider()
        except Exception:
            provided = None
        if provided is not None:
            provider_value = _normalize_secret(provided.get(env_var_name))
            if provider_value is not None:
                return provider_value, "secret_provider"

    if use_streamlit_secrets:
        st_secrets = _load_streamlit_secrets()
        if st_secrets is not None:
            try:
                st_value = _normalize_secret(st_secrets.get(env_var_name))
            except Exception:
                st_value = None
            if st_value is not None:
                return st_value, "streamlit_secrets"

    return None, "missing"


def get_settings(
    *,
    environ: Mapping[str, str] | None = None,
    secret_provider: Callable[[], Mapping[str, Any] | None] | None = None,
    use_streamlit_secrets: bool = False,
    project_root: Path | None = None,
    env_api_key_name: str = DEFAULT_ENV_API_KEY,
) -> Settings:
    """Constrói objeto ``Settings`` sem acoplamento obrigatório ao Streamlit."""
    env = os.environ if environ is None else environ
    api_key, source = _resolve_api_key(
        env=env,
        env_var_name=env_api_key_name,
        secret_provider=secret_provider,
        use_streamlit_secrets=use_streamlit_secrets,
    )
    raw_level = _normalize_secret(env.get(DEFAULT_LOG_LEVEL_ENV))
    log_level = raw_level.upper() if raw_level is not None else DEFAULT_LOG_LEVEL

    return Settings(
        project_root=resolve_project_root(project_root),
        log_level=log_level,
        gemini_api_key=api_key,
        gemini_api_key_source=source,
    )


def _resolve_log_level(level: str | int | None) -> int:
    if isinstance(level, int):
        return level
    candidate = (level or os.environ.get(DEFAULT_LOG_LEVEL_ENV) or DEFAULT_LOG_LEVEL).upper()
    resolved = getattr(logging, candidate, None)
    return resolved if isinstance(resolved, int) else logging.INFO


def configure_logging(
    level: str | int | None = None,
    *,
    logger_name: str = DEFAULT_LOGGER_NAME,
    extra_secrets: tuple[str, ...] = (),
) -> logging.Logger:
    """Configura logging estruturado e idempotente com redação de segredos."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(_resolve_log_level(level))

    redacting_filter = SecretRedactingFilter(extra_secrets=extra_secrets)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(_LOG_FORMAT))
        handler.addFilter(redacting_filter)
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            handler.filters = [
                f for f in handler.filters if not isinstance(f, SecretRedactingFilter)
            ]
            handler.addFilter(redacting_filter)

    return logger
