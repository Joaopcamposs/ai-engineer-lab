# AGENTS.md

Trilha de estudo AI Engineer: assistente de RH (Lana) construído por fases (`PLANO.md`), repo público, dados fictícios, só Gemini. Progresso em `README.md`; decisões e aprendizados em `DIARIO.md`. Código simples e direto; sem abstração antes da hora.

## Documentação

`README.md`, `PLANO.md` (marcar a fase) e `DIARIO.md` fazem parte da entrega. Endpoint novo, variável de ambiente nova ou fase concluída atualizam a doc no mesmo passo. Doc desatualizada é bug.

## Regras de código

- **Simplicidade primeiro:** sem `Protocol`, interfaces abstratas ou camadas extras até a complexidade pedir. Mudança mínima e focada; não refatore o que não foi pedido.
- **Nomes em inglês; docstrings e comentários em português.** Vale para identificadores, rotas, campos da API e JS do front. Textos que o usuário final vê (prompts da Lana, UI) ficam em português. Todo arquivo tem docstring de módulo; toda função/classe tem docstring que explica o propósito ou os limites, sem repetir o nome (`ruff` `D1` barra ausência). Dockerfile, compose e Makefile têm comentários equivalentes.
- **Estrutura:** `src/lab/routers/` (só HTTP), `services/` (casos de uso e integrações, como o `LLM`), `schemas.py` (contratos Pydantic), `settings.py`, `errors.py`, `deps.py`, `prompts.py`, `web/` (front estático). Router só traduz HTTP; regra e SDK ficam nos serviços.
- **Tipagem:** tudo tipado, sintaxe moderna do Python 3.14 (`list[X]`, `X | None`). Sem `Any` implícito nem `dict` solto onde um modelo cabe.
- **Parâmetros:** sem `*` nas assinaturas (nada de `*,`, `*args` nem `**kwargs`) e sem `**` para espalhar dict ou `asdict(...)` em chamadas e construtores: parâmetros explícitos e tipados. Para converter dataclass em schema use `Model.model_validate(obj)` (`from_attributes`) ou campos explícitos. Quem chama pode usar nome por clareza.
- **Classes com dependências injetadas:** comportamento com estado ou dependências vive em classe (`LLM(client, model)`). Sem estado global mutável em módulo; função livre só para lógica pura. Nada é criado no import: `create_app()` é uma fábrica (uvicorn `--factory`) e o `LLM` fica em `app.state`, entregue aos routers por `Depends`.
- Valores fixos de domínio em `StrEnum` ou value object, não em string solta.
- Erros: o provedor falhando vira 502 com mensagem segura (`{"error": ...}`), detalhe só no log; nunca vazar segredo, chave nem corpo bruto. No streaming, erro vira evento SSE.
- Sem código morto, sem `print`; log com `logging`.
- Swagger: toda rota tem `summary` e `description`, e o router tem `tags`.
- **Front:** HTML/JS/CSS puros em `src/lab/web/`, sem build. Dado do usuário ou do modelo entra na página escapado (o renderer de markdown escapa antes). Mudou o JS/CSS: suba a versão em `?v=` no `index.html`.
- **Segredos:** `.env` nunca é commitado nem impresso; `GOOGLE_API_KEY` só no `.env`. Nada de material de empresa, e-mail pessoal ou nome de cliente no repo (é público).

## Testes

- Todo código novo ou alterado leva teste. Unitários usam um SDK falso na fronteira externa (`tests/conftest.py`), sem rede; chamada real ao Gemini é `@pytest.mark.integration` (`make test-int`, custa tokens).
- Rode só o teste relacionado: `make test T=tests/test_api.py` (`pytest -x --tb=short -q`). Nunca a suíte inteira por padrão.
- Máximo 2 tentativas no mesmo teste que falha; se continuar, pare e explique.
- Só testes que protegem comportamento real (validação, erros 4xx/5xx, contratos, isolamento). Sem testes que espelham a implementação nem `assert_called*` em mock interno.
- Bug achado vira teste de regressão onde ocorreu.

## Fluxo de trabalho

- Uma fase do plano por vez; cada fase fecha com tag `fase-NN`.
- Antes de dar uma tarefa como pronta: `make check` (ruff + ty) limpo, testes relacionados passando e o fluxo exercitado de verdade (a imagem Docker tem uma cópia de `src/`: `make up` para ver mudança).
- **Conventional Commits** em português e no imperativo curto (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `ci:`). Commits com o e-mail noreply do GitHub.
- Commit livre; **nunca faça push sem o humano autorizar**.
- Git sem pager; não use `ls -R` (use `find . -maxdepth 2` ou `tree -L 2`).
