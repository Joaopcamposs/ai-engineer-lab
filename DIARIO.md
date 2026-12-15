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
- Lição: resposta vazia com status 200 é silenciosa. Sempre expor o motivo de parada, e lembrar do bug nas evals da fase 9. (A extração de férias inventando dados foi corrigida depois: ver "Ajustes pós-fase 4".)

## Fase 1.2: front de chat e identidade visual
- Front em HTML/CSS/JS puros, servido pelo FastAPI via `StaticFiles` montado em `/` **por último**, para não esconder `/docs`, `/health` e `/v1/*`. Está em `src/lab/web/` (dentro do pacote, então a imagem Docker já o leva).
- Estilo: mesma linguagem dos apps irmãos (variáveis CSS, escuro por padrão, claro pelo sistema, raio 14px, fonte arredondada, glow no topo). Cor própria: coral, e logo próprio (balão com "L" e faísca).
- Render de markdown mínimo e seguro: escapa HTML antes de aplicar negrito, código e listas (testado com `<script>`).
- A UI avisa que a fase 1 não tem memória; a fase 2 resolve isso.
- Verificação: testes da API para o front e os estáticos, screenshots headless nos dois temas, parser de SSE do front testado contra a API real. Depois, com a extensão conectada, testei no Chrome de verdade (ver abaixo).

## Fase 1.3: teste no navegador real
- Testado no Chrome: carga da página, sugestão clicável, digitação + Enter, streaming com lista em markdown, **Parar** no meio da resposta (texto congela, bolha parcial fica, botão volta), diálogo de ajustes, streaming desligado (linha `modelo · tokens · latência · motivo`), ajustes persistidos, console sem erros.
- Bug achado: títulos (`###`), separadores (`---`) e itálico apareciam literais. Corrigido no render de markdown, com teste de XSS mantido.
- Pegadinha de Docker: editei o código e o navegador continuou com o JS antigo, porque a imagem tem uma **cópia** de `src/`. É preciso `make up` (rebuild) a cada mudança no front. Idéia para depois: volume em dev ou `make run` (uvicorn com reload) para iterar sem rebuild.
- Abortar logo no início remove a bolha vazia (ainda só com o "digitando"), por design.

## Refatoração: padrões de código (antes da fase 2)
- Esqueci de passar as convenções dos meus outros projetos; trouxe as regras dos `AGENTS.md` do repertorio e do kontas e as registrei no `AGENTS.md` deste repo.
- **Código em inglês, docstrings e comentários em português.** Isso valeu também para o contrato da API (`question`, `text`, `input_tokens`, `stop_reason`...), as rotas (`/v1/ask`, `/v1/extract-vacation`) e o JS do front. Textos que o usuário vê (prompt da Lana, UI) seguem em português.
- Comportamento com dependência virou classe com injeção: `LLM(client, model)` em vez de funções que criam o cliente. O `LLM` fica em `app.state` e os routers o recebem por `Depends`; nos testes injeto um LLM sobre um SDK falso, sem `dependency_overrides` nem `lru_cache` global.
- `create_app()` é uma fábrica e o uvicorn sobe com `--factory`: nada é criado no import, então importar o módulo não exige a chave.
- Estrutura em camadas: `routers/` (HTTP), `services/` (LLM), `schemas.py`, `settings.py` (dataclass imutável), `errors.py`, `deps.py`.
- Rigor: Python 3.14, ruff com `D1` (docstring em tudo), `ty` para tipos (`make check`), `StrEnum` para os eventos SSE, `logging` no lugar de silêncio nos erros do provedor.
- Decisão registrada: sem `Protocol` nem camadas extras até a complexidade pedir (regra do repertorio).

## Fase 2: chat com memória
- O LLM não tem estado: quem lembra é o nosso código, que guarda o histórico por sessão e o reenvia a cada turno. Sessões em memória (`SessionStore`, com descarte da menos usada): reiniciar o servidor apaga tudo, e o front avisa e recomeça se a sessão sumir.
- Janela de contexto: estimativa de ~4 caracteres por token. Passou de `CONTEXT_LIMIT_TOKENS`, as mensagens antigas viram um resumo (LLM com temperatura 0) que entra no system prompt; ficam as últimas `KEEP_MESSAGES`, sempre começando por uma fala do usuário. Se o resumo falhar, segue sem resumir.
- Um turno por vez por sessão (`threading.Lock` não bloqueante, 409 se ocupada). Se o turno falha, é abortado ou volta vazio, a fala do usuário sai do histórico para não deixar pergunta sem resposta.
- A sessão é aberta já na chamada de `reply_stream` (não no primeiro `next`), para 404/409 virarem erro HTTP antes do stream começar.
- **Bug achado no Chrome:** apertar Parar e mandar outra mensagem dava 409 para sempre. O Starlette não fecha o gerador síncrono quando o cliente desconecta, então o `finally` que solta a trava nunca rodava. Correção: o router usa um gerador assíncrono que chama `next` em thread e fecha o gerador no `finally`. Ressalva: um gerador que nunca chegou a iniciar não executa o `finally` ao ser fechado.
- Front: `session_id` no `sessionStorage`, histórico restaurado ao recarregar, indicador de contexto (mensagens, tokens estimados, selo de resumo ativo).
- Estimar por caracteres é grosseiro; a fase 10 pode trocar por contagem real de tokens.

## Fase 3: API em camadas (enxuta)
- As camadas já existiam desde a refatoração; a fase ficou com o que faltava: **formato único de erro**, **CORS** e **id de requisição**.
- Erro: tudo é `{"error": ...}`. Validação (422) acrescenta `details` com campo e mensagem, **sem devolver o valor enviado** (o handler padrão do FastAPI ecoa a entrada). Rotas inexistentes também seguem o formato.
- CORS: só liga com `CORS_ORIGINS` (lista separada por vírgula). Vazio = nenhum header CORS; o front embutido é mesma origem e não precisa. Métodos e headers liberados são só os usados.
- `X-Request-ID`: aproveita o do cliente ou gera um, devolve no header e entra no log de falhas 5xx.
- Detalhe: `GET /v1/ask` dá 404 e não 405, porque o `StaticFiles` montado em `/` casa antes do 405; não vale um teste para isso.

## Fase 4: dados de RH, perfis e acesso
- SQLAlchemy 2 com `create_all` (banco de demonstração, descartável; migração com Alembic fica para a fase 14). Camadas: `domain/` (regras puras), `db/` (tabelas, seed), `repositories/`, `services/hr.py`.
- **Login simulado** por `X-User-Id`: confia no cliente de propósito. Autorização é separada da autenticação (`can_view`), então a fase 7 troca só a identidade por JWT. `/v1/demo-users` é público e só existe para o seletor do front.
- Acesso: RH vê todos, gestor vê liderados **diretos** (não a cadeia), cada um vê a si. Exige o papel de gestor: ter `manager_id` apontando para alguém não basta. A checagem roda antes de abrir a sessão e antes de montar o prompt.
- 403 (existe, sem acesso) vs 404 (não existe) deixa descobrir quais ids existem. Aceitável numa demo; em produção, avaliar devolver 404 para os dois.
- Conversas têm dono (`owner_id`): a sessão de outro usuário é 404 e o DELETE dele é no-op.
- **Grounding:** os dados do funcionário entram no system prompt a cada turno, num bloco `<dados_rh>`, e **não** ficam no histórico. Custo: o contexto cresce em toda mensagem. Superfície de ataque: texto vindo de dados dentro do prompt pode tentar dar instruções (prompt injection); a instrução diz que o bloco é dado, mas isso não é garantia. Fica para a fase 7.
- **Conta no código, não no LLM:** o saldo do banco de horas (período de 30 dias até ontem) é calculado por `compute_hour_bank` e o modelo só lê o resultado. Faltas e marcações incompletas são listadas à parte e ficam fora do saldo.
- A primeira versão do prompt dizia "use somente os dados do bloco" e a Lana passou a responder "Ana Souza" para qualquer pergunta, até para fatos da conversa. Reescrevi: a regra vale só para perguntas sobre o funcionário; conceitos gerais e a conversa seguem normais. O teste de integração de memória agora usa um fato que não é de RH.
- Verificado no Chrome: seletores "Você é" / "Perguntar sobre" (gestor só vê seus liderados), troca de usuário abre conversa nova, resposta do Gemini com o saldo e as faltas da Carla, console sem erros. O caminho 403 na UI (mensagem de acesso negado) não foi exercitado no navegador, só por teste de API.

## Ajustes pós-fase 4
- **`/v1/extract-vacation` não inventa mais:** o modelo preenche um `VacationDraft` (campos anuláveis, prompt "o que faltar fica null"); faltou nome, dias ou data, a rota responde 422 `{"error": ...}`. Antes, "Qual o horário do almoço?" voltava com nome, dias e data inventados. Regressão coberta em `tests/test_api.py` e conferida com o Gemini real. Lição para a fase 9: saída estruturada obriga o modelo a preencher o schema, então o schema precisa ter uma saída honesta ("não sei").
- **Vector store da fase 8: pgvector.** Motivo: a fase 14 já pede Postgres, uma base só serve a relacional e a vetorial, e a busca por palavra-chave (BM25 do degrau 3) sai do full-text do próprio Postgres. Custo: o Postgres entra no Docker já na fase 8 (o SQLite segue para os dados de RH até a fase 14). Reversível: o acesso fica atrás de uma classe, trocar por Qdrant/Chroma não mexe no resto.
- **Tags `fase-02` e `fase-03`** foram movidas para os commits após os refactors de padrão de código (sem `*` nas assinaturas e sem `**`), para a tag refletir o código que segue as regras atuais.
