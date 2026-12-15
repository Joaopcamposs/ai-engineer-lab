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
| POST | `/v1/extract-vacation` | texto livre -> JSON validado (Pydantic); 422 se o texto não for um pedido de férias completo |
| POST | `/v1/ask/stream` | resposta em SSE |
| GET | `/v1/demo-users` | usuários do login simulado (só demo, some na fase 7) |
| GET | `/v1/me` | usuário atual |
| GET | `/v1/employees` | funcionários que o usuário pode ver |
| GET | `/v1/employees/{id}` | cadastro + banco de horas (30 dias) + férias, com checagem de acesso |
| POST | `/v1/chat` | conversa com memória (sem `session_id` abre uma sessão); `employee_id` opcional = sobre quem |
| POST | `/v1/chat/stream` | idem, em SSE (`session`, pedaços, `done`, `error`) |
| GET | `/v1/chat/{id}` | histórico, resumo e uso do contexto |
| DELETE | `/v1/chat/{id}` | apaga a conversa |

### Dados de RH e acesso (fase 4)

SQLite em `data/hr.db` (tabelas criadas com `create_all`, sem migrações), com 12 pessoas fictícias geradas por `seed`. Papéis: **funcionário** vê só a si; **gestor** vê a si e os liderados diretos; **RH** vê todos. A regra (`can_view`) é checada no servidor antes de qualquer dado chegar ao prompt: 401 sem usuário, 403 sem acesso, 404 se não existe. Cada conversa pertence a quem a abriu.

> **Atenção:** o login é **simulado**. O cabeçalho `X-User-Id` é aceito sem prova de identidade, então qualquer cliente pode fingir ser qualquer pessoa. Serve para estudar autorização; a fase 7 troca por JWT sem mexer nas regras. `/v1/ask` e `/v1/extract-vacation` seguem públicos (não usam dados de RH).

```bash
curl -X POST localhost:8000/v1/ask -H 'Content-Type: application/json' \
  -d '{"question": "O que é banco de horas?", "temperature": 0.2}'
```

## Progresso

- [x] Fase 0: setup (uv, ruff, pytest, CI)
- [x] Fase 1: LLM básico (texto, saída estruturada, streaming), já como API em Docker
- [x] Fase 2: chat com memória (histórico por sessão, janela de contexto e resumo)
- [x] Fase 3: API em camadas (erro único, CORS, request id)
- [x] Fase 4: dados de RH em SQLite (SQLAlchemy), perfis funcionário/gestor/RH e controle de acesso

## Licença

MIT
