# ai-engineer-lab

Trilha de estudo para AI Engineer: um assistente de RH construído em fases, do "hello world" com um LLM
até RAG, evals, observabilidade, MCP e multi-agente. Todos os dados são **fictícios**.

O roteiro completo está em [PLANO.md](PLANO.md). Cada fase vira uma tag (`fase-00`, `fase-01`, ...).

## Rodando

```bash
cp .env.example .env   # preencha GOOGLE_API_KEY quando chegar a fase 1
make install
make test       # unitários, sem rede
make test-int   # chama o Gemini de verdade (custa tokens)
make lint
make demo-1     # demo da fase 1
```

## Progresso

- [x] Fase 0: setup (uv, ruff, pytest, CI)
- [x] Fase 1: LLM básico (texto, saída estruturada, streaming) - `make demo-1`
- [ ] Fase 2: chat no terminal com memória

## Licença

MIT
