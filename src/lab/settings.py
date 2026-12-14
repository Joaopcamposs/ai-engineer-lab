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

    google_api_key: str = ""
    model: str = DEFAULT_MODEL
    # Janela de contexto da conversa. Valores pequenos de propósito, para o resumo aparecer
    # em poucos turnos; em produção seriam bem maiores.
    context_limit_tokens: int = 1500
    keep_messages: int = 4
    max_sessions: int = 200
    # Origens liberadas no CORS (vazio = mesma origem apenas, que é o caso do front embutido).
    cors_origins: tuple[str, ...] = ()
    # Banco de RH (SQLite). `sqlite://` = em memória, usado nos testes.
    database_url: str = "sqlite:///data/hr.db"
    seed_demo_data: bool = True

    @classmethod
    def from_env(cls) -> Settings:
        """Carrega o `.env` (se existir) e monta a configuração a partir das variáveis."""
        load_dotenv()
        return cls(
            google_api_key=os.getenv("GOOGLE_API_KEY", ""),
            model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
            context_limit_tokens=int(os.getenv("CONTEXT_LIMIT_TOKENS", "1500")),
            keep_messages=int(os.getenv("KEEP_MESSAGES", "4")),
            max_sessions=int(os.getenv("MAX_SESSIONS", "200")),
            database_url=os.getenv("DATABASE_URL", "sqlite:///data/hr.db"),
            seed_demo_data=os.getenv("SEED_DEMO_DATA", "1") == "1",
            cors_origins=tuple(
                origin.strip()
                for origin in os.getenv("CORS_ORIGINS", "").split(",")
                if origin.strip()
            ),
        )
