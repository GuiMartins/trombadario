from datetime import date, datetime
from typing import Literal

from pydantic import (
    AliasChoices,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models import (
    CONQUISTA_PADRAO,
    ConquistaCategory,
    Kind,
    Periodicity,
    RequestKind,
    RequestStatus,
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
    # Só fazem sentido pro filho, mas mandados sempre - o pai lê os próprios
    # valores como "true" e nunca usa.
    can_request: bool
    can_discuss: bool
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
    can_request: bool | None = None
    can_discuss: bool | None = None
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
    # ninguém digita título, então ele vem do tipo escolhido (ou do nome da
    # tarefa). Ver `Trombadice.display_title` - `title` continua na lista de
    # nomes para quem monta o objeto por dicionário, e para o que foi escrito à
    # mão antes desta mudança.
    title: str = Field(validation_alias=AliasChoices("display_title", "title"))
    description: str
    kind: Kind
    # O tipo cadastrado pelo pai. Nulo em conquista, que usa o enum abaixo.
    category_id: int | None = None
    # O nome do tipo, junto do id: sem ele o app precisaria da lista inteira em
    # mãos só para escrever uma etiqueta, e o filho veria "categoria 3".
    category_name: str | None = None
    conquista_category: ConquistaCategory | None = None
    occurred_at: datetime
    child_id: int
    author_id: int
    task_id: int | None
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
    kind: Kind = Kind.TROMBADICE
    # O tipo, obrigatório em trombadice: é ele que diz o que aconteceu agora
    # que ninguém escreve título. Quem confere se existe (e se está ativo) é a
    # rota, que tem o banco na mão.
    category_id: int | None = None
    # Só de conquista, e nulo cai na padrão - senão quem manda uma conquista
    # sem categoria não teria nenhuma.
    conquista_category: ConquistaCategory | None = None
    # AwareDatetime, not datetime: a naive value would be ambiguous and the
    # storage layer rejects it anyway (see app/types.py). Better a 422 than a
    # 500, and better an explicit offset than a silent 3-hour shift.
    occurred_at: AwareDatetime
    child_id: int
    task_id: int | None = None

    @model_validator(mode="after")
    def coerente(self) -> "TrombadiceCreate":
        if self.kind is Kind.CONQUISTA:
            if self.task_id is not None:
                # Tarefa existe para registrar o que **não** foi cumprido.
                # Conquista atrelada a tarefa diria o contrário do que o vínculo
                # significa.
                raise ValueError("conquista não se atrela a tarefa")
            if self.category_id is not None:
                raise ValueError("conquista não usa a lista de tipos de trombadice")
            self.conquista_category = self.conquista_category or CONQUISTA_PADRAO
        else:
            if self.category_id is None:
                raise ValueError("escolha um tipo de trombadice")
            # A do outro tipo, se veio, é ruído: cada registro guarda uma só.
            self.conquista_category = None
        return self


class TrombadiceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    # `kind` não está aqui e não vai estar: trombadice não vira conquista nem o
    # contrário. Errou, apaga e cadastra de novo - é mais honesto que reescrever
    # o significado de um registro que a criança já pode ter visto. Por isso
    # também cada campo abaixo só vale para o tipo que já está gravado, o que
    # quem confere é a rota.
    category_id: int | None = None
    conquista_category: ConquistaCategory | None = None
    occurred_at: AwareDatetime | None = None
    task_id: int | None = None


class TaskCompletionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    child_id: int
    note: str
    # O período que esta conclusão satisfaz (ver app/periodo.py). Vai junto
    # porque sem ele "feito em 03/08" não responde se o período de agora está
    # cumprido - quem sabe traduzir data em período é o servidor.
    period_key: str
    completed_at: datetime


class TaskCompletionCreate(BaseModel):
    note: str = Field(default="", max_length=500)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    periodicity: Periodicity
    weekdays: list[int]
    day_of_month: int | None
    child_id: int
    author_id: int
    is_active: bool
    created_at: datetime

    # Os três campos abaixo são calculados pelo servidor, como o `is_active` do
    # castigo: o relógio e o calendário do celular não decidem se hoje é dia da
    # tarefa nem se o período de agora já foi cumprido.
    #
    # Vêm junto da tarefa de propósito. Enquanto não vinham, a tela só sabia
    # dizer "feito" depois de um GET por tarefa (N+1 a cada ON_RESUME), e ainda
    # assim não sabia a qual período cada conclusão pertencia.
    due_today: bool = False
    current_completion: TaskCompletionOut | None = None
    recent_completions: list[TaskCompletionOut] = Field(default_factory=list)

    @field_validator("weekdays", mode="before")
    @classmethod
    def split_weekdays(cls, value: object) -> object:
        # Stored as "0,2,4" (see models.Task); the API speaks a real list.
        if isinstance(value, str):
            return [int(day) for day in value.split(",") if day.strip()]
        return value


class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    periodicity: Periodicity = Periodicity.DAILY
    weekdays: list[int] = Field(default_factory=list)
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    child_id: int

    @field_validator("weekdays")
    @classmethod
    def check_weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 0 or day > 6 for day in value):
            raise ValueError("dia da semana precisa estar entre 0 (segunda) e 6 (domingo)")
        return sorted(set(value))


class TaskUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    periodicity: Periodicity | None = None
    weekdays: list[int] | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    is_active: bool | None = None


class PunishmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reason: str
    starts_at: datetime
    ends_at: datetime
    ended_early_at: datetime | None
    seen_at: datetime | None
    # O filho escreve, os dois papéis leem - mesmo padrão de seen_at, mas na
    # direção contrária: o pai nunca grava aqui.
    reaction_text: str | None
    reaction_at: datetime | None
    child_id: int
    author_id: int
    created_at: datetime
    trombadice_ids: list[int] = Field(default_factory=list)
    # As trombadices completas, não só o id: sem isto o filho precisaria de uma
    # segunda busca (e de uma segunda tela de carregamento) só pra saber o
    # título de cada uma - o pai já lê isso de graça porque busca a lista
    # inteira de qualquer forma.
    trombadices: list[TrombadiceOut] = Field(default_factory=list)
    is_active: bool = False
    # Dado, mas ainda não começou - o próximo da fila. Calculado como
    # `is_active`, e pelo mesmo motivo. O filho nunca recebe um destes: castigo
    # agendado é a fila do pai (ver `_so_o_de_agora` em routers/punishments.py).
    is_scheduled: bool = False
    # De onde este castigo veio. Nulo nos dois = cadastrado à mão; preenchidos =
    # gerado pela anotação, no nível de recorrência que estava na conta. É o que
    # deixa a tela dizer "automático, 2ª recorrência" em vez de largar um número
    # de dias sem explicação.
    origin_trombadice_id: int | None = None
    recurrence_level: int | None = None


class PunishmentCreate(BaseModel):
    reason: str = ""
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime
    child_id: int
    # Sem default: castigo é consequência de alguma coisa, e essa coisa já está
    # registrada. Quem recusa a lista vazia é a rota (400, com a mensagem que a
    # tela mostra) - aqui só não existe mais o caminho de omitir o campo.
    trombadice_ids: list[int]


class PunishmentUpdate(BaseModel):
    reason: str | None = None
    # Corrigir quando o castigo começou é corrigir um erro de digitação, não
    # reescrever a história: cadastrado com a data errada, o registro já estava
    # errado - e a única saída antes disto era encerrar, o que deixava no
    # histórico um castigo "cumprido em parte" que nunca existiu.
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    # Castigo aplicado no filho errado também é engano de digitação. Trocar o
    # filho obriga a reconferir as trombadices: as do irmão não valem aqui.
    child_id: int | None = None
    trombadice_ids: list[int] | None = None
    # True encerra agora, preservando o `ends_at` original para o histórico
    # mostrar o que foi dado e o que foi cumprido. False **desfaz** o
    # encerramento: um toque errado em Encerrar não pode marcar o castigo como
    # "encerrado antes" para sempre.
    end_now: bool | None = None


class ProximoInicio(BaseModel):
    """Quando começaria um castigo aplicado agora a este filho.

    `em_fila` é falso quando o filho não está de castigo (começa na hora) e
    verdadeiro quando emenda no fim de um que já existe - é a diferença entre a
    tela dizer "começa agora" e "começa quando o de agora terminar"."""

    starts_at: datetime
    em_fila: bool


class PunishmentReaction(BaseModel):
    """Nulo/vazio apaga a reação - o filho pode mudar de ideia."""

    reaction_text: str | None = Field(default=None, max_length=256)


class SplashMessageRandom(BaseModel):
    """Resposta do sorteio. `text` nulo quando o pai não cadastrou nenhuma frase
    que se aplique - o app pula a tela e vai direto pro conteúdo."""

    text: str | None = None


class Contagem(BaseModel):
    """Um rótulo e quantas vezes. Serve para dia, semana, mês, categoria,
    filho e tarefa - todos são a mesma pergunta com um agrupamento diferente."""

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
    # As tarefas mais descumpridas. Vazio quando nenhuma trombadice foi atrelada
    # a tarefa nenhuma - o que também é uma informação.
    por_tarefa: list[Contagem]

    dias_com_registro: int
    media_por_dia_com_registro: float
    dia_mais_pesado: Contagem | None

    # Os castigos em dias são história: nada novo os cria, mas o relatório de um
    # período antigo continua contando o que foi dado nele.
    castigos_no_periodo: int
    dias_de_castigo: float
    descontos_no_periodo: int = 0
    minutos_descontados: int = 0
    maior_sequencia_limpa: int
    nao_vistas: int

    # Contadas à parte de propósito: somar coisa boa com coisa ruim daria um
    # número que não responde nenhuma das duas perguntas.
    conquistas: int = 0
    conquistas_por_categoria: list[Contagem] = Field(default_factory=list)


class DatasComRegistro(BaseModel):
    """Os dias que têm alguma coisa, para o calendário só deixar clicar neles."""

    datas: list[date]


class Health(BaseModel):
    app: str
    server_id: str
    setup_required: bool


class UnseenCounts(BaseModel):
    """O que ainda não foi visto, sem marcar nada como visto - ver
    `routers/unseen.py`. Os cinco campos sempre vêm juntos; os que não valem
    pro papel de quem pergunta ficam em 0, em vez de uma união discriminada.

    Trombadice e conquista vêm **separadas** mesmo sendo a mesma tabela: o app
    toca um som diferente pra cada uma, e o som no Android é propriedade do
    canal de notificação, então cada uma precisa da própria contagem pra saber
    em qual canal avisar."""

    pedidos_pendentes: int = 0
    trombadices_novas: int = 0
    conquistas_novas: int = 0
    castigos_novos: int = 0
    decisoes_novas: int = 0
    # O único campo que vale pros dois papéis, porque assunto é a única coisa
    # que os dois cadastram. Em cada um ele conta a mesma pergunta a partir do
    # outro lado: "o que o outro trouxe e eu ainda não vi". Um campo por papel
    # não daria informação nova nenhuma - e são notificações do mesmo canal, com
    # o mesmo som, porque é o mesmo fato.
    assuntos_novos: int = 0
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


class PedidoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: RequestKind
    title: str
    justification: str
    category: ConquistaCategory | None
    status: RequestStatus
    decision_note: str
    decided_at: datetime | None
    decided_by_id: int | None
    child_id: int
    created_at: datetime
    seen_by_parent_at: datetime | None
    seen_by_child_at: datetime | None


class PedidoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    justification: str = Field(default="", max_length=1000)


class PropostaConquistaCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    justification: str = Field(default="", max_length=1000)
    # O enum já é só de conquista, então não há combinação errada a recusar: a
    # proposta promove para `Kind.CONQUISTA` na aprovação e a categoria serve
    # como está.
    category: ConquistaCategory


class PedidoDecision(BaseModel):
    # Nunca PENDENTE aqui - decidir é sair de pendente, não voltar pra ele.
    status: Literal[RequestStatus.APROVADO, RequestStatus.NEGADO]
    decision_note: str = Field(default="", max_length=1000)


class AssuntoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    child_id: int
    author_id: int
    talked_at: datetime | None
    talked_by_id: int | None
    talked_note: str
    created_at: datetime
    seen_by_parent_at: datetime | None
    seen_by_child_at: datetime | None
    # Quem trouxe o assunto, resolvido no servidor. O app poderia comparar
    # `author_id` com o id de quem está logado, mas só acertaria pro próprio
    # lado: o filho não conhece o id do pai, e nem toda tela tem a lista de
    # contas na mão pra descobrir.
    by_child: bool = False


class AssuntoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    # Só o pai escolhe de quem é o assunto. Vindo do filho o campo é ignorado,
    # nunca respeitado - mesmo padrão do `child_id` nas listagens dele.
    child_id: int | None = None


class AssuntoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class AssuntoConversa(BaseModel):
    """Marcar (ou desmarcar) que o assunto já foi conversado.

    `talked=False` existe pelo mesmo motivo que desmarcar tarefa existe: um
    toque errado não pode encerrar pra sempre um assunto que ninguém conversou,
    e apagar e recadastrar levaria junto quem trouxe e quando."""

    talked: bool = True
    note: str = Field(default="", max_length=2000)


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
