# Diário

## Fase 1: LLM básico
- SDK oficial `google-genai` direto, sem LangChain: a ideia é ver o que os frameworks escondem.
- Três formas de chamar: texto (`perguntar`), JSON validado por Pydantic (`perguntar_estruturado`), streaming (`perguntar_stream`).
- Cada resposta traz tokens de entrada, saída e raciocínio (modelos "thinking" cobram o raciocínio como saída) e a latência.
- Custo: função `estimar_custo_usd` recebe os preços por parâmetro. Não fixei valores no código porque mudam; conferir a tabela oficial.
- Testes: unitários com cliente falso (grátis, rodam no CI); um teste de integração opt-in (`make test-int`).
- Observado: o modelo às vezes junta palavras ("horasextras"), então saída de LLM sempre pode ter ruído. Vale lembrar nas evals da fase 9.
