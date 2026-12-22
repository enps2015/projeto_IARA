"""Configuração centralizada e logging seguro do Projeto IARA.

Este pacote não importa ``streamlit`` diretamente, mantendo compatibilidade
com pipelines CLI, testes unitários e serviços independentes da interface web.
"""

from .settings import (
    DEFAULT_ENV_API_KEY,
    DEFAULT_LOG_LEVEL,
    SecretRedactingFilter,
    Settings,
    configure_logging,
    get_settings,
    resolve_project_root,
)

__all__ = [
    "DEFAULT_ENV_API_KEY",
    "DEFAULT_LOG_LEVEL",
    "SecretRedactingFilter",
    "Settings",
    "configure_logging",
    "get_settings",
    "resolve_project_root",
]
