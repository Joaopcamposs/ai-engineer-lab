# Diário

## Fase 1: LLM básico
- SDK oficial `google-genai` direto, sem LangChain: a ideia é ver o que os frameworks escondem.
- Três formas de chamar: texto (`perguntar`), JSON validado por Pydantic (`perguntar_estruturado`), streaming (`perguntar_stream`).
- Cada resposta traz tokens de entrada, saída e raciocínio (modelos "thinking" cobram o raciocínio como saída) e a latência.
- Custo: função `estimar_custo_usd` recebe os preços por parâmetro. Não fixei valores no código porque mudam; conferir a tabela oficial.
- Testes: unitários com cliente falso (grátis, rodam no CI); um teste de integração opt-in (`make test-int`).
- Observado: o modelo às vezes junta palavras ("horasextras"), então saída de LLM sempre pode ter ruído. Vale lembrar nas evals da fase 9.

## Fase 1.1: API e Docker
- Decisão: em vez de script de demonstração, a fase 1 já é uma API FastAPI (`/v1/perguntar`, `/v1/extrair-ferias`, `/v1/perguntar/stream`). Isso antecipa parte da fase 3; lá o foco passa a ser camadas, erros e CORS.
- Endpoints síncronos (`def`): o SDK do Gemini usado é bloqueante, então o FastAPI os roda em threadpool e não trava o event loop.
- Erro do provedor vira 502 com mensagem genérica (sem vazar detalhe interno); no stream vira um evento SSE `erro`.
- Docker: imagem slim com uv, camada de dependências separada (cache), usuário não-root, healthcheck. A chave vem do `.env` via `env_file` e não entra na imagem (`.dockerignore`).
- Testes da API usam `dependency_overrides` com cliente falso.
