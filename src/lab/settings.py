"""Configuração lida do ambiente (`.env`), centralizada e imutável."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-2.5-flash"


@dataclass(frozen=True, slots=True)
class Settings:
    """Valores de configuração da aplicação.

    A chave pode ficar vazia aqui; quem precisa dela (o cliente do LLM) é que reclama.
    Assim os testes e o `/docs` não exigem uma chave real.
    """

    google_api_key: str
    model: str

    @classmethod
    def from_env(cls) -> Settings:
        """Carrega o `.env` (se existir) e monta a configuração a partir das variáveis."""
        load_dotenv()
        return cls(
            google_api_key=os.getenv("GOOGLE_API_KEY", ""),
            model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        )
