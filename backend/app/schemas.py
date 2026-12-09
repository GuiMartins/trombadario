from datetime import date, datetime
from typing import Literal

from pydantic import (
    AliasChoices,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)

from app.models import (
    Kind,
    Role,
)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    role: Role
    is_active: bool
    # Nulo enquanto o pai não cadastrar. Só a do filho tem efeito - é o app
    # dele que vira tela de aniversário no dia (ver routers/birthday.py).
    birth_date: date | None
    created_at: datetime


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    role: Role = Role.CHILD
    birth_date: date | None = None


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    is_active: bool | None = None
    # Aqui nulo **apaga** a data, ao contrário de `password`, onde nulo é
    # "mantém a que está". A rota usa `exclude_unset`, então quem não quer
    # mexer no aniversário simplesmente não manda o campo - mandar nulo é uma
    # escolha, e a única forma de desfazer um cadastro errado.
    birth_date: date | None = None


class BirthdayOut(BaseModel):
    """Se hoje é o aniversário de quem está perguntando.

    Quem responde é o servidor, não o celular: o dia local é conta dele
    (`app/periodo.py`), do mesmo jeito que a chave do período de uma tarefa e o
    sorteio da frase de abertura. Um app que decidisse isso pelo próprio
    relógio faria aniversário todo dia com dois toques em Data e hora."""

    is_birthday: bool
    display_name: str
    birth_date: date | None
    # Quantos anos faz hoje. Nulo fora do aniversário - a idade nos outros dias
    # não é pergunta que este endpoint responde.
    age: int | None = None


class SetupRequest(BaseModel):
    """First-run wizard: creates the one account that owns the app."""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)


class TrombadiceCategoryOut(BaseModel):
    """Um tipo de trombadice da lista do pai."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    position: int
    is_active: bool
    created_at: datetime
    # Os Combinados: a escada de minutos de tela e o prêmio (ver
    # models.TrombadiceCategory). `ladder` é a escada já calculada, um número por
    # degrau, para nenhum cliente refazer a conta - nem errar o teto.
    first_minutes: int = 0
    step_minutes: int = 0
    steps: int = 3
    cap_minutes: int = 0
    reset_days: int = 7
    reward_weeks: int = 0
    reward_minutes: int = 0
    reward_text: str = ""
    ladder: list[int] = []
    # Quantas anotações apontam para este tipo. Vai junto porque é o que decide
    # se dá para apagar: com uso, a rota devolve 409 e a tela precisa dizer isso
    # **antes** do toque, não depois do erro.
    em_uso: int = 0
    # O que uma anotação deste tipo custaria **agora**, para o filho que a tela
    # perguntou: minutos de tela e que vez seria. Só vem quando quem lista passa
    # `child_id`; nulo diz "não perguntei", não "custa zero".
    #
    # Viaja na própria lista de tipos, e não numa rota de previsão à parte,
    # porque é a requisição que o formulário de anotação já faz - e porque
    # contar a vez é conta de servidor, como toda data aqui.
    previsao_minutos: int | None = None
    previsao_vez: int | None = None


class _ConfiguracaoDeCastigo(BaseModel):
    """O que o pai define uma vez por tipo: a escada e o prêmio.

    Zero desliga cada um (nada de coluna nula - ver models.TrombadiceCategory).
    Os dias de castigo antigos continuam no banco e saíram daqui: nada mais gera
    castigo em dias.
    """

    # Minutos de tela. O teto de um dia inteiro (1440) é sanidade de dedo torto.
    first_minutes: int = Field(default=0, ge=0, le=1440)
    step_minutes: int = Field(default=0, ge=0, le=1440)
    steps: int = Field(default=3, ge=1, le=10)
    cap_minutes: int = Field(default=0, ge=0, le=1440)
    reset_days: int = Field(default=7, ge=0, le=365)
    reward_weeks: int = Field(default=0, ge=0, le=52)
    reward_minutes: int = Field(default=0, ge=0, le=1440)
    reward_text: str = Field(default="", max_length=120)


class TrombadiceCategoryCreate(_ConfiguracaoDeCastigo):
    name: str = Field(min_length=1, max_length=60)
    # Nulo = vai para o fim da lista. Quem cadastra o décimo tipo não quer ter
    # que saber que ele é o décimo.
    position: int | None = Field(default=None, ge=0, le=999)


class TrombadiceCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    position: int | None = Field(default=None, ge=0, le=999)
    is_active: bool | None = None
    first_minutes: int | None = Field(default=None, ge=0, le=1440)
    step_minutes: int | None = Field(default=None, ge=0, le=1440)
    steps: int | None = Field(default=None, ge=1, le=10)
    cap_minutes: int | None = Field(default=None, ge=0, le=1440)
    reset_days: int | None = Field(default=None, ge=0, le=365)
    reward_weeks: int | None = Field(default=None, ge=0, le=52)
    reward_minutes: int | None = Field(default=None, ge=0, le=1440)
    reward_text: str | None = Field(default=None, max_length=120)


class ScreenRulesOut(BaseModel):
    """A regra de tela de um filho (ver models.ScreenRules).

    `configured` falso = o pai ainda não preencheu; os números vêm zerados em
    vez de 404, para a tela de edição abrir com o formulário vazio e não com um
    erro."""

    model_config = ConfigDict(from_attributes=True)

    child_id: int
    configured: bool = True
    phone_minutes: int = 0
    game_minutes: int = 0
    deduct_order: str = "game"
    carry_over: bool = True
    carry_max_days: int = 0
    weekend_bonus_cap: int = 0
    since: date | None = None


class ScreenRulesIn(BaseModel):
    """Grava a regra inteira de uma vez (PUT): é um formulário só, e campo
    faltando aqui seria mais provavelmente esquecimento do que "não mexe"."""

    phone_minutes: int = Field(ge=0, le=1440)
    game_minutes: int = Field(ge=0, le=1440)
    deduct_order: Literal["game", "phone"] = "game"
    carry_over: bool = True
    carry_max_days: int = Field(default=0, ge=0, le=30)
    weekend_bonus_cap: int = Field(default=0, ge=0, le=1440)
    since: date | None = None


class GeneralRewardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    weeks: int
    minutes: int
    text: str
    position: int


class GeneralRewardCreate(BaseModel):
    weeks: int = Field(ge=1, le=52)
    minutes: int = Field(default=0, ge=0, le=1440)
    text: str = Field(default="", max_length=120)
    position: int | None = Field(default=None, ge=0, le=999)


class GeneralRewardUpdate(BaseModel):
    weeks: int | None = Field(default=None, ge=1, le=52)
    minutes: int | None = Field(default=None, ge=0, le=1440)
    text: str | None = Field(default=None, max_length=120)
    position: int | None = Field(default=None, ge=0, le=999)


class TrombadiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    # O título de tela, não a coluna: desde que o tipo virou lista do pai
    # ninguém digita título, então ele vem do tipo escolhido. Ver
    # `Trombadice.display_title` - `title` continua na lista de nomes para quem
    # monta o objeto por dicionário, e para o que foi escrito à mão antes.
    title: str = Field(validation_alias=AliasChoices("display_title", "title"))
    description: str
    # Sempre "trombadice": conquista saiu do app (o que já foi registrado fica
    # no banco e não é listado). Mandado ainda pro APK antigo, que o exige.
    kind: Kind
    category_id: int | None = None
    # O nome do tipo, junto do id: sem ele o app precisaria da lista inteira em
    # mãos só para escrever uma etiqueta, e o filho veria "categoria 3".
    category_name: str | None = None
    # O desconto de tela que ela gerou (ver `Trombadice.penalty_minutes`), pra
    # lista mostrar o custo de cada uma sem uma chamada por linha.
    penalty_minutes: int | None = None
    occurred_at: datetime
    child_id: int
    author_id: int
    seen_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TrombadiceCreate(BaseModel):
    # Opcional, e na prática sempre vazio: nenhuma das duas telas pede título
    # desde que o tipo virou lista do pai. Continua no corpo porque a coluna
    # continua existindo e aceita texto livre - o que a API não faz mais é
    # exigir.
    title: str = Field(default="", max_length=200)
    description: str = ""
    # O tipo, obrigatório: é ele que diz o que aconteceu, e o que custa. Quem
    # confere se existe (e se está ativo) é a rota, que tem o banco na mão.
    category_id: int
    # AwareDatetime, not datetime: a naive value would be ambiguous and the
    # storage layer rejects it anyway (see app/types.py). Better a 422 than a
    # 500, and better an explicit offset than a silent 3-hour shift.
    occurred_at: AwareDatetime
    child_id: int


class TrombadiceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category_id: int | None = None
    occurred_at: AwareDatetime | None = None


class SplashMessageRandom(BaseModel):
    """Resposta do sorteio. `text` nulo quando o pai não cadastrou nenhuma frase
    que se aplique - o app pula a tela e vai direto pro conteúdo."""

    text: str | None = None


class Contagem(BaseModel):
    """Um rótulo e quantas vezes. Serve para dia, semana, mês, categoria e
    filho - todos são a mesma pergunta com um agrupamento diferente."""

    rotulo: str
    total: int


class Report(BaseModel):
    """O que dá para dizer olhando os dados, sem inventar.

    Todas as datas são **locais** (fuso do servidor), não UTC: o pai pergunta
    "quantas ontem", e ontem é o dia dele, não o do meridiano de Greenwich."""

    de: date
    ate: date
    total: int

    por_dia: list[Contagem]
    por_semana: list[Contagem]
    por_mes: list[Contagem]
    por_categoria: list[Contagem]
    por_filho: list[Contagem]

    dias_com_registro: int
    media_por_dia_com_registro: float
    dia_mais_pesado: Contagem | None

    descontos_no_periodo: int = 0
    minutos_descontados: int = 0
    # Prêmios atingidos no período (os anulados não contam).
    premios_no_periodo: int = 0
    maior_sequencia_limpa: int
    nao_vistas: int


class DatasComRegistro(BaseModel):
    """Os dias que têm alguma coisa, para o calendário só deixar clicar neles."""

    datas: list[date]


class Health(BaseModel):
    app: str
    server_id: str
    setup_required: bool


class UnseenCounts(BaseModel):
    """O que o filho ainda não viu, sem marcar nada como visto - ver
    `routers/unseen.py`. Pro pai vem tudo zerado: nada aqui é dele.

    Um campo por canal de notificação, porque o som no Android é propriedade do
    canal - cada tipo precisa da própria contagem pra saber em qual avisar."""

    trombadices_novas: int = 0
    # Desconto de tela de hoje que o filho ainda não viu. Canal próprio
    # (`desconto_v1`), como todo tipo.
    descontos_novos: int = 0
    # Prêmio atingido que o filho ainda não viu. Canal próprio (`premio_v1`).
    premios_novos: int = 0


class SplashMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    child_id: int | None
    is_active: bool
    created_at: datetime


class SplashMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    # None = vale pra todos os filhos.
    child_id: int | None = None


class SplashMessageUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    child_id: int | None = None
    is_active: bool | None = None


class ScreenPenaltyOut(BaseModel):
    """Um desconto de tela, já com o que a tela precisa para nomeá-lo."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    child_id: int
    trombadice_id: int
    minutes: int
    occurrence: int
    day: date
    forgiven_at: datetime | None
    seen_at: datetime | None
    created_at: datetime
    # O título da anotação que causou o desconto ("Mentir"), pra lista não
    # precisar de um GET por desconto.
    title: str = ""


class ScreenPenaltyUpdate(BaseModel):
    """Corrigir (minutos, dia) e perdoar/desfazer o perdão (`forgiven`)."""

    minutes: int | None = Field(default=None, ge=1, le=1440)
    day: date | None = None
    forgiven: bool | None = None


class HojeOut(BaseModel):
    """O saldo de tela de um filho num dia (ver `app/desconto.Saldo`)."""

    child_id: int
    day: date
    configured: bool
    game_base: int
    phone_base: int
    bonus: int
    deducted_today: int
    carried_in: int
    carried_out: int
    lost: int
    game_left: int
    phone_left: int
    bonus_left: int
    total_left: int
    penalties: list[ScreenPenaltyOut]


class EarnedRewardOut(BaseModel):
    """Um prêmio que o filho ganhou (ver `models.EarnedReward`)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    child_id: int
    origin: str
    name: str
    reached_on: date
    weeks: int
    minutes: int
    text: str
    delivered_at: datetime | None
    canceled_at: datetime | None
    seen_at: datetime | None
    is_general: bool


class EarnedRewardUpdate(BaseModel):
    """Entregar e anular, com volta nos dois: toque errado não é pra sempre."""

    delivered: bool | None = None
    canceled: bool | None = None


class PremioProgressoOut(BaseModel):
    """Quanto falta pra um prêmio. `name` vazio = o prêmio geral."""

    origin: str
    name: str
    weeks: int
    minutes: int
    text: str
    clean_since: date
    next_on: date
    days_clean: int
    days_left: int


class PremiosOut(BaseModel):
    child_id: int
    progress: list[PremioProgressoOut]
    # Os mais recentes primeiro. Os de texto ainda não entregues vêm sempre,
    # por mais antigos que sejam: são dívida do pai.
    earned: list[EarnedRewardOut]
