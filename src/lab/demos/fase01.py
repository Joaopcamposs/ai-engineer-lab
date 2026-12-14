"""Demonstração da fase 1. Rode: uv run python -m lab.demos.fase01"""

from pydantic import BaseModel, Field

from lab.llm import perguntar, perguntar_estruturado, perguntar_stream


class PedidoFerias(BaseModel):
    nome: str
    dias: int = Field(description="Quantidade de dias de férias solicitados")
    inicio: str = Field(description="Data de início no formato AAAA-MM-DD")


def main() -> None:
    print("== 1. Texto livre, com system prompt")
    r = perguntar(
        "Explique banco de horas em duas frases.",
        system="Você é a Lana, assistente de RH. Responda em português, de forma objetiva.",
        temperatura=0.2,
    )
    print(r.texto)
    print(
        f"[{r.modelo}] entrada={r.tokens_entrada} saída={r.tokens_saida} "
        f"raciocínio={r.tokens_raciocinio} latência={r.latencia_s:.2f}s\n"
    )

    print("== 2. Saída estruturada (Pydantic)")
    pedido = perguntar_estruturado(
        "Oi, aqui é a Ana Souza. Quero tirar 10 dias de férias a partir de 15 de março de 2027.",
        PedidoFerias,
    )
    print(pedido, "\n")

    print("== 3. Streaming")
    for pedaco in perguntar_stream("Dê 3 dicas curtas para um bom 1:1 entre gestor e funcionário."):
        print(pedaco, end="", flush=True)
    print()


if __name__ == "__main__":
    main()
