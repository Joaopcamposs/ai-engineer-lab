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

## Bug encontrado testando no /docs
- Sintoma: `/v1/perguntar` devolvia `texto: ""` com status 200.
- Causa: o Swagger pré-preenche campos opcionais com valores de exemplo (`"system": "string"`, `"max_tokens": 1`). Com `max_tokens=1` o Gemini corta a resposta e devolve texto vazio com `finish_reason=MAX_TOKENS`.
- Correção: a API agora devolve `motivo_parada` (STOP ou MAX_TOKENS) e o `/docs` traz exemplos realistas.
- Lição: resposta vazia com status 200 é silenciosa. Sempre expor o motivo de parada, e lembrar do bug nas evals da fase 9. Pendente: a extração de férias devolve dados inventados quando o texto não é um pedido de férias.

## Fase 1.2: front de chat e identidade visual
- Front em HTML/CSS/JS puros, servido pelo FastAPI via `StaticFiles` montado em `/` **por último**, para não esconder `/docs`, `/health` e `/v1/*`. Está em `src/lab/web/` (dentro do pacote, então a imagem Docker já o leva).
- Estilo: mesma linguagem dos apps irmãos (variáveis CSS, escuro por padrão, claro pelo sistema, raio 14px, fonte arredondada, glow no topo). Cor própria: coral, e logo próprio (balão com "L" e faísca).
- Render de markdown mínimo e seguro: escapa HTML antes de aplicar negrito, código e listas (testado com `<script>`).
- A UI avisa que a fase 1 não tem memória; a fase 2 resolve isso.
- Verificação: testes da API para o front e os estáticos, screenshots headless nos dois temas, parser de SSE do front testado contra a API real. **Não** foi feito clique no navegador (a extensão não estava conectada).
