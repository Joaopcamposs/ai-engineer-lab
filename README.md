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

Sem Docker: `make install && make run`. Testes: `make test` (unitários, sem rede), `make test-int` (chama o Gemini de verdade, custa tokens), `make check` (ruff + ty).

## Front e identidade visual

Chat em HTML/CSS/JS puros (`src/lab/web/`), servido pelo próprio FastAPI na raiz. Tema escuro por padrão e claro conforme o sistema, streaming ou resposta completa (mostra tokens e latência), ajustes de temperatura e system prompt. Identidade: **Lana**, balão de conversa com um "L" e uma faísca, em coral. Logo em `src/lab/web/brand/logo.svg`; os PNGs saem dele com `rsvg-convert`.

## Endpoints

| Método | Rota | O que faz |
|---|---|---|
| GET | `/health` | status e modelo |
| POST | `/v1/ask` | texto livre + tokens + latência |
| POST | `/v1/extract-vacation` | texto livre -> JSON validado (Pydantic) |
| POST | `/v1/ask/stream` | resposta em SSE |
| POST | `/v1/chat` | conversa com memória (sem `session_id` abre uma sessão) |
| POST | `/v1/chat/stream` | idem, em SSE (`session`, pedaços, `done`, `error`) |
| GET | `/v1/chat/{id}` | histórico, resumo e uso do contexto |
| DELETE | `/v1/chat/{id}` | apaga a conversa |

```bash
curl -X POST localhost:8000/v1/ask -H 'Content-Type: application/json' \
  -d '{"question": "O que é banco de horas?", "temperature": 0.2}'
```

## Progresso

- [x] Fase 0: setup (uv, ruff, pytest, CI)
- [x] Fase 1: LLM básico (texto, saída estruturada, streaming), já como API em Docker
- [x] Fase 2: chat com memória (histórico por sessão, janela de contexto e resumo)
- [x] Fase 3: API em camadas (erro único, CORS, request id)
- [ ] Fase 4: dados de RH em SQLite

## Licença

MIT
