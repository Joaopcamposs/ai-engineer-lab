# ai-engineer-lab

Trilha de estudo para AI Engineer: um assistente de RH construído em fases, do "hello world" com um LLM
até RAG, evals, observabilidade, MCP e multi-agente. Todos os dados são **fictícios**.

O roteiro completo está em [PLANO.md](PLANO.md). Cada fase vira uma tag (`fase-00`, `fase-01`, ...).

## Rodando

```bash
cp .env.example .env   # preencha GOOGLE_API_KEY quando chegar a fase 1
make install
make test
make lint
```

## Progresso

- [x] Fase 0: setup (uv, ruff, pytest, CI)
- [ ] Fase 1: LLM básico

## Licença

MIT
