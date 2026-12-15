"""Contratos da API (entrada e saída)."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    """Pergunta única ao modelo, sem memória (a memória chega na fase 2)."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"question": "O que é banco de horas?", "temperature": 0.2}]
        }
    )

    question: str = Field(min_length=1, max_length=4000)
    system: str | None = Field(default=None, max_length=2000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
        description="Limite da resposta. Muito baixo corta o texto (stop_reason=MAX_TOKENS).",
    )


class AskResponse(BaseModel):
    """Resposta do modelo com o consumo e a latência da chamada."""

    model_config = ConfigDict(from_attributes=True)

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    total_tokens: int
    latency_s: float
    stop_reason: str = Field(
        description="STOP = terminou normalmente; MAX_TOKENS = cortada pelo max_tokens"
    )


class ExtractionRequest(BaseModel):
    """Texto livre do qual se quer extrair um pedido de férias."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"text": "Oi, sou a Ana Souza e quero 10 dias de férias a partir de 15/03/2027"}
            ]
        }
    )

    text: str = Field(min_length=1, max_length=4000)


class VacationRequest(BaseModel):
    """Pedido de férias extraído de texto livre (saída estruturada)."""

    name: str
    days: int = Field(description="Quantidade de dias de férias solicitados")
    start_date: str = Field(description="Data de início no formato AAAA-MM-DD")


class VacationDraft(BaseModel):
    """Rascunho da extração: campo `null` quando o texto não informa o dado (não inventar)."""

    name: str | None = Field(description="Nome de quem pede; null se o texto não disser")
    days: int | None = Field(description="Dias de férias pedidos; null se o texto não disser")
    start_date: str | None = Field(
        description="Data de início no formato AAAA-MM-DD; null se o texto não disser"
    )


class HealthResponse(BaseModel):
    """Estado do serviço."""

    status: str
    model: str


class FieldError(BaseModel):
    """Um campo inválido da requisição."""

    field: str = Field(description="Caminho do campo, ex.: `body.question`")
    message: str


class ErrorResponse(BaseModel):
    """Corpo padrão de erro, sem detalhes internos. `details` só aparece em erros de validação."""

    error: str
    details: list[FieldError] | None = None


class ChatRequest(BaseModel):
    """Mensagem de uma conversa com memória; sem `session_id` abre uma conversa nova."""

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"message": "Meu nome é Carla.", "temperature": 0.3}]}
    )

    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=64)
    system: str | None = Field(default=None, max_length=2000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    employee_id: str | None = Field(
        default=None,
        max_length=64,
        description="Sobre quem é a pergunta. Sem ele, é sobre o próprio usuário.",
    )


class ContextOut(BaseModel):
    """Uso da janela de contexto: quando passa do limite, as mensagens antigas viram resumo."""

    model_config = ConfigDict(from_attributes=True)

    messages: int
    estimated_tokens: int
    limit_tokens: int
    summary_active: bool
    summaries_done: int


class ChatResponse(BaseModel):
    """Resposta de um turno, com a sessão para continuar a conversa."""

    session_id: str
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    total_tokens: int
    latency_s: float
    stop_reason: str
    context: ContextOut


class MessageOut(BaseModel):
    """Uma fala do histórico."""

    role: str
    text: str


class HistoryResponse(BaseModel):
    """Histórico e estado da conversa, usado para restaurar a tela."""

    session_id: str
    messages: list[MessageOut]
    summary: str
    context: ContextOut


class DemoUserOut(BaseModel):
    """Usuário do seletor de login simulado (somente demo)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    role: str


class EmployeeOut(BaseModel):
    """Dados cadastrais de um funcionário."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    department: str
    job_title: str
    role: str
    manager_id: str | None
    hired_on: date


class HourBankOut(BaseModel):
    """Banco de horas de um período, em minutos (formatado só na exibição)."""

    period_start: date
    period_end: date
    worked_minutes: int
    expected_minutes: int
    balance_minutes: int
    absences: list[date]
    incomplete_days: list[date]


class VacationOut(BaseModel):
    """Um período aquisitivo de férias."""

    model_config = ConfigDict(from_attributes=True)

    accrual_start: date
    accrual_end: date
    days_entitled: int
    days_taken: int
    days_left: int


class EmployeeDetail(BaseModel):
    """Funcionário com o resumo de banco de horas e férias."""

    employee: EmployeeOut
    manager_name: str | None
    hour_bank: HourBankOut
    vacations: list[VacationOut]
