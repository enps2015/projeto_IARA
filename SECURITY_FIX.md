# Segurança da integração com a API Gemini

## Histórico da correção

Uma chave de API foi publicada indevidamente em um arquivo deste repositório. As chaves afetadas foram excluídas/revogadas no provedor. A credencial não deve ser reutilizada nem incluída novamente no código, em documentação, exemplos ou histórico de commits.

> Este documento registra o incidente sem reproduzir a credencial exposta.

## Configuração segura

### Desenvolvimento local

1. Copie o modelo de configuração:
   ```bash
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```
2. Preencha a chave válida apenas no arquivo local, que deve permanecer fora do controle de versão.

### Deploy no Streamlit Community Cloud

Cadastre a variável secreta no painel de configuração da aplicação. Não a inclua no README, nos arquivos Python, nos logs ou em capturas de tela.

### Uso no código

Leia a chave a partir do gerenciador de segredos do ambiente (por exemplo, `st.secrets["GEMINI_API_KEY"]`) e trate a ausência de configuração como um estado explícito. A aplicação deve continuar funcionando em modo limitado quando a integração com IA não estiver configurada, sem imprimir o valor do segredo.

## Decisões aprovadas (Etapa 03 / Onda 1)

- **Credencial revogada:** A credencial de API Google anteriormente identificada no histórico Git foi confirmada como revogada pelo responsável pelo projeto.
- **Histórico Git preservado integralmente:** Por decisão expressa do mantenedor, não será realizada reescrita de histórico (`git filter-repo`, BFG ou *force push*). A mitigação contínua ocorre por bloqueio preventivo de novos vazamentos via **Gitleaks** em `.github/workflows/security.yml` (varredura incremental sobre diffs de PR/push, com `--redact`).
- **Auditoria de dependências:** `.github/workflows/security.yml` também executa `pip-audit` sobre `requirements.txt` (separado de `requirements-dev.txt`).
- **Configuração centralizada:** `src/iara/config/` resolve `GEMINI_API_KEY` priorizando variáveis de ambiente (`os.environ`), com suporte opcional/lazy a `st.secrets` e filtro de redação de segredos em logs.

## Checklist de resposta ao incidente

- [x] Chaves expostas excluídas/revogadas no provedor, conforme confirmação do mantenedor.
- [x] Removido o valor da credencial da versão atual deste documento.
- [x] Decisão formal registrada: histórico Git preservado integralmente (sem reescrita destrutiva).
- [x] Secret scanning incremental (Gitleaks sem reescrever histórico) configurado no CI (`.github/workflows/security.yml`).
- [ ] Validar a primeira execução do workflow `security.yml` no GitHub Actions após push/PR autorizado.
- [ ] Confirmar/arquivar revisão de logs de uso e faturamento do provedor durante a janela de exposição.
