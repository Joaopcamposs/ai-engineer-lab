"""Configuração lida do ambiente (.env)."""

import os

from dotenv import load_dotenv

load_dotenv()

MODELO_PADRAO = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def obter_api_key() -> str:
    chave = os.getenv("GOOGLE_API_KEY", "")
    if not chave:
        raise RuntimeError("GOOGLE_API_KEY ausente. Copie .env.example para .env e preencha.")
    return chave
