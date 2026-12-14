# ai-engineer-lab

Trilha de estudo para AI Engineer: um assistente de RH construído em fases, do "hello world" com um LLM
até RAG, evals, observabilidade, MCP e multi-agente. Todos os dados são **fictícios**.

O roteiro completo está em [PLANO.md](PLANO.md). Cada fase vira uma tag (`fase-00`, `fase-01`, ...).

## Rodando

```bash
cp .env.example .env   # preencha GOOGLE_API_KEY
make up                # sobe tudo em Docker
                       #   chat:  http://localhost:8000
                       #   docs:  http://localhost:8000/docs
make logs              # acompanha os logs
make down              # para
```

Sem Docker: `make install && make run`. Testes: `make test` (unitários, sem rede), `make test-int` (chama o Gemini de verdade, custa tokens), `make lint`.

## Front e identidade visual

Chat em HTML/CSS/JS puros (`src/lab/web/`), servido pelo próprio FastAPI na raiz. Tema escuro por padrão e claro conforme o sistema, streaming ou resposta completa (mostra tokens e latência), ajustes de temperatura e system prompt. Identidade: **Lana**, balão de conversa com um "L" e uma faísca, em coral. Logo em `src/lab/web/brand/logo.svg`; os PNGs saem dele com `rsvg-convert`.

## Endpoints (fase 1)

| Método | Rota | O que faz |
|---|---|---|
| GET | `/health` | status e modelo |
| POST | `/v1/perguntar` | texto livre + tokens + latência |
| POST | `/v1/extrair-ferias` | texto livre -> JSON validado (Pydantic) |
| POST | `/v1/perguntar/stream` | resposta em SSE |

```bash
curl -X POST localhost:8000/v1/perguntar -H 'Content-Type: application/json' \
  -d '{"pergunta": "O que é banco de horas?", "temperatura": 0.2}'
```

## Progresso

- [x] Fase 0: setup (uv, ruff, pytest, CI)
- [x] Fase 1: LLM básico (texto, saída estruturada, streaming), já como API em Docker
- [ ] Fase 2: chat no terminal com memória

## Licença

MIT
