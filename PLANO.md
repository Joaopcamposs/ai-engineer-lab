# Trilha AI Engineer: assistente de RH, do "hello world" ao multi-agente

Projeto de estudo. Domínio: assistente de RH ("Lana 2") com dados **fictícios**.
Cada fase = 1 branch/tag (`fase-00` ... `fase-15`), com objetivo, entregável, conceito e verificação.
Regra: só avança quando a verificação da fase passa. Gabaritos: `rh-copilot` (fases 1-7) e `chatbot-ai-assistant` (fases 6-11).

## Premissas
- Python 3.14 + uv + ruff + ty + pytest; código e identificadores em inglês, docstrings e comentários em português (ver `AGENTS.md`). Gemini como LLM padrão (já há chave); código atrás de uma interface fina para trocar de provedor.
- Sem nome de empresa real, sem dados reais, licença MIT desde o commit 1.
- Fontes de pesquisa são blogs de 2026: **confirmar versões e APIs na documentação oficial** antes de fixar dependências.

## Mapa das fases

| # | Fase | Entregável | Conceitos |
|---|------|-----------|-----------|
| 0 | Setup | repo, uv, ruff, pytest, Makefile, CI mínima | higiene de projeto |
| 1 | LLM básico | script que chama o modelo | prompt, temperatura, tokens, custo, saída estruturada (Pydantic), streaming |
| 2 | Chat com memória | sessões em memória, histórico reenviado a cada turno | system prompt, janela de contexto, truncar/resumir histórico |
| 3 | API em camadas | evoluir a API da fase 1 (já existe, com SSE e Docker) | separar camadas, erros padronizados, CORS, app factory |
| 4 | Dados de RH ✅ | SQLite (SQLAlchemy) + seed fictício + repositório, perfis e acesso | grounding simples (dados no prompt), camadas, autorização no servidor |
| 5 | Tool calling cru | 1 tool chamada "na mão" (sem framework) | JSON schema de tool, loop de chamada, entender o que o framework esconde |
| 6 | Agente LangGraph | 4-5 tools, loop ReAct, estado, checkpointer | StateGraph, memória por sessão, human-in-the-loop para ações sensíveis |
| 7 | Segurança | JWT, perfis (funcionário/gestor/RH), autorização **dentro das tools** | prompt injection, least privilege, filtro de saída, LGPD (apagar histórico) |
| 8 | **RAG** | base de políticas de RH (PDF/MD fictícios) com citações | chunking, embeddings, vector store (**pgvector**, decidido no `DIARIO.md`), **busca híbrida BM25+vetor**, **reranking**, contextual retrieval, RAG como tool; depois **agentic RAG** (avalia, reescreve consulta, tenta de novo) |
| 9 | **Evals** | dataset dourado + suíte rodando no CI | faltou RAG? medir: faithfulness, answer relevancy, context precision/recall (Ragas); acurácia de tool-call; LLM-as-judge; testes de regressão e de injeção |
| 10 | **Observabilidade** | tracing de cada run | Langfuse/Phoenix ou OpenTelemetry: trace, latência, tokens, custo por usuário, alertas |
| 11 | Text-to-SQL seguro | consulta livre somente leitura (como a Lana) | engine read-only, allowlist de tabelas, validação de SQL, limite de linhas, auditoria |
| 12 | **MCP** | servidor MCP expondo as tools/recursos de RH + agente consumindo MCP | tools vs resources vs prompts, transporte stdio e streamable HTTP, autorização/OAuth, riscos (over-permissioning), testar também no Claude Desktop/Code |
| 13 | **Multi-agente (CrewAI)** | "crew" de RH: analista de ponto, especialista em política (RAG), redator de relatório | roles/tasks/crew, delegação, quando multi-agente vale a pena. Comparar com supervisor em LangGraph e decidir com métricas da fase 9 |
| 14 | Produção | Docker, Postgres+pgvector, fila, cache, rate limit | retries/fallback de modelo, prompt caching, controle de custo, timeouts, CI/CD, deploy de teste |
| 15 | Capstone | frontend Next.js com streaming, citações e trace das tools | UX de agente, "mostrar o raciocínio" sem vazar dados, demo gravada, README/ADR |

## Detalhe das fases novas (o que o chatbot-ai-assistant não tinha)

### Fase 8: RAG (em 4 degraus)
1. **Ingestão:** 8-10 documentos fictícios (política de férias, banco de horas, home office, código de conduta). Chunking por seção, metadados (documento, página, vigência).
2. **Vetorial básico:** embeddings + vector store local, top-k, resposta com citação da fonte.
3. **Qualidade:** busca híbrida (BM25 + vetor), reranker cross-encoder nos top 20-50, filtros por metadado, contextual retrieval (cada chunk ganha uma frase de contexto antes de embedar).
4. **Agentic RAG:** o agente decide se precisa buscar, avalia se o contexto basta, reescreve a consulta e responde "não sei" quando não há base.
- Verificação: antes/depois de cada degrau medido na fase 9 (mesmo dataset). Sem número, sem "melhorou".

### Fase 9: Evals (a que mais diferencia, segundo as fontes)
- Dataset dourado com ~40 perguntas: respondíveis pelos dados, pelas políticas, ambíguas, fora de escopo e tentativas de injeção.
- Métricas: faithfulness, relevância, precisão/recall de contexto (RAG); tool certa com argumentos certos (agente); taxa de recusa correta (segurança).
- Roda no CI a cada mudança de prompt/modelo; falha se cair abaixo de um limiar.

### Fase 12: MCP
- Servidor MCP em Python expondo: tools (consultar funcionário, saldo de banco de horas), resources (políticas de RH), prompts (modelos de relatório).
- Dois consumidores: o agente LangGraph (via adaptador MCP) e um cliente MCP externo (Claude Desktop/Code).
- Segurança: escopo mínimo por token, nada de tool que escreva sem confirmação, teste de "tool poisoning"/injeção via resultado de tool.
- Atenção: a spec e o SDK Python mudaram em 2026 (spec 2026-07-28 mais "stateless", SDK 2.0 renomeou `FastMCP` para `MCPServer`). Ler o guia de migração e fixar versões.

### Fase 13: CrewAI
- Mesmo problema resolvido de duas formas (crew vs. supervisor LangGraph) e comparado em custo, latência, acurácia e facilidade de depurar.
- Critério de saída: um parágrafo no ADR dizendo quando você usaria cada um. Multi-agente nem sempre ganha de um agente único com boas tools.

## Opcionais (depois do capstone)
- Memória de longo prazo do usuário; roteamento de modelos (barato/caro); Batch API; voz; fine-tuning leve; outros frameworks (OpenAI Agents SDK, Pydantic AI, Google ADK) só para comparar; protocolo A2A (verificar maturidade).

## Rituais por fase
1. Escrever o teste/verificação **antes** (ou junto).
2. Commit pequeno + tag `fase-NN`.
3. Anotar no `DIARIO.md`: o que aprendi, o que quebrou, custo em tokens.
4. Se algo for decisão de arquitetura, abrir um ADR curto.

## Ordem sugerida e estimativa
Fases 0-4: base (curto). 5-7: agente seguro (médio). **8-10: RAG + evals + observabilidade (o núcleo do mercado).** 11-13: complexidade (MCP, multi-agente). 14-15: entrega.
