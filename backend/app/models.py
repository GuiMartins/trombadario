import enum
import secrets
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    Column,
    Date,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.types import UtcDateTime


class Role(str, enum.Enum):
    ADMIN = "admin"
    CHILD = "child"


class Kind(str, enum.Enum):
    """Trombadice (o que fez de errado) ou conquista (o que fez de bom).

    O registro é o mesmo: quem, quando, o quê, de que tipo. O que muda é o
    sinal. Duas tabelas separadas obrigariam a duplicar filtro, calendário,
    edição e relatório - e a responder duas vezes "o que aconteceu no dia 5"."""

    TROMBADICE = "trombadice"
    CONQUISTA = "conquista"


class ConquistaCategory(str, enum.Enum):
    """Que tipo de coisa boa foi. Lista fechada, e só para conquista.

    A lista de **trombadice** deixou de ser um enum: quem cadastra os tipos é o
    pai, na tabela `trombadice_categories`. Aqui continua fechada de propósito -
    conquista é o pai reconhecendo algo, não uma taxonomia que ele mantém, e
    ninguém pediu para cadastrar essas.

    Ordem importa: é a ordem em que aparecem na tela.
    """

    AJUDOU = "ajudou"
    RESPONSABILIDADE = "responsabilidade"
    ESTUDOU = "estudou"
    GENTILEZA = "gentileza"
    INICIATIVA = "iniciativa"
    SUPEROU = "superou"
    CUIDOU = "cuidou"
    OUTRA_BOA = "outra_boa"


# Quando ninguém escolhe, é "outra coisa boa" - a única que não afirma nada
# específico sobre o que aconteceu.
CONQUISTA_PADRAO = ConquistaCategory.OUTRA_BOA

# Como cada uma se chama na tela. Ficaria melhor na camada de apresentação, e
# ficava - até o título deixar de ser digitado: sem texto escrito à mão, o
# nome do tipo **é** o título do registro (ver `Trombadice.display_title`), e
# isso é resposta de API, não decoração de página. O painel web importa daqui
# em vez de manter a segunda cópia que ele mantinha.
ROTULO_DA_CONQUISTA: dict["ConquistaCategory", str] = {
    ConquistaCategory.AJUDOU: "Ajudou sem pedir",
    ConquistaCategory.RESPONSABILIDADE: "Foi responsável",
    ConquistaCategory.ESTUDOU: "Mandou bem na escola",
    ConquistaCategory.GENTILEZA: "Foi gentil",
    ConquistaCategory.INICIATIVA: "Teve iniciativa",
    ConquistaCategory.SUPEROU: "Superou uma dificuldade",
    ConquistaCategory.CUIDOU: "Cuidou bem das coisas",
    ConquistaCategory.OUTRA_BOA: "Outra coisa boa",
}


class Periodicity(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ONCE = "once"


class RequestStatus(str, enum.Enum):
    PENDENTE = "pendente"
    APROVADO = "aprovado"
    NEGADO = "negado"


class RequestKind(str, enum.Enum):
    """Pedido é o que o filho está pedindo pra fazer; proposta de conquista é
    o filho relatando algo bom que já fez, pedindo que o pai confirme. Mesma
    tabela e mesmo fluxo de decisão pros dois - a diferença real é só o que
    acontece quando o pai aprova (ver Trombadice criada na aprovação de uma
    proposta, em routers/pedidos.py)."""

    PEDIDO = "pedido"
    CONQUISTA_PROPOSTA = "conquista_proposta"


def _utcnow() -> datetime:
    return datetime.now(UTC)


# A punishment can be caused by several trombadices (requirement 5.3, plural),
# and one trombadice can weigh into more than one punishment over time.
punishment_trombadices = Table(
    "punishment_trombadices",
    Base.metadata,
    Column("punishment_id", Integer, ForeignKey("punishments.id", ondelete="CASCADE"),
           primary_key=True),
    Column("trombadice_id", Integer, ForeignKey("trombadices.id", ondelete="CASCADE"),
           primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False), default=Role.CHILD)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Só o pai liga/desliga, por filho - se o filho pode iniciar um pedido (ou,
    # desde a fase seguinte, propor uma conquista). Inline como is_active, não
    # uma tabela de settings à parte: não existe outro flag por filho no
    # schema que justificasse o padrão.
    can_request: Mapped[bool] = mapped_column(default=True)
    # Irmão do `can_request`, com uma diferença que importa: aquele só barra o
    # filho de **criar** um pedido, este tira a funcionalidade inteira da frente
    # dele - não lista, não cria. Foi o pedido literal ("desabilitar acesso"), e
    # meio acesso seria pior que nenhum: ver os assuntos que o pai cadastrou sem
    # poder responder nada só deixaria uma tela morta na mão da criança.
    can_discuss: Mapped[bool] = mapped_column(default=True)
    # Dia de nascimento, sem hora e sem fuso: `Date` e não `UtcDateTime` como
    # todo o resto do schema. Aniversário não é um instante - ninguém faz anos
    # às 03:00Z. Guardado como datetime, o dia mudaria conforme o fuso de quem
    # perguntasse, que é exatamente o erro que `app/periodo.py` existe pra
    # evitar.
    #
    # Nulo = não cadastrado, e é o estado de toda conta que já existe. Vale pra
    # qualquer papel porque é coluna de pessoa, mas só a do filho tem efeito:
    # é o app dele que vira tela de aniversário no dia (ver `routers/birthday.py`).
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    trombadices_about_me: Mapped[list["Trombadice"]] = relationship(
        back_populates="child",
        foreign_keys="Trombadice.child_id",
        cascade="all, delete-orphan",
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="child",
        foreign_keys="Task.child_id",
        cascade="all, delete-orphan",
    )
    punishments: Mapped[list["Punishment"]] = relationship(
        back_populates="child",
        foreign_keys="Punishment.child_id",
        cascade="all, delete-orphan",
    )


class TrombadiceCategory(Base):
    """Um tipo de trombadice, cadastrado pelo pai.

    Era um enum fechado de oito valores. Virou tabela porque cada casa repete as
    mesmas coisas, e quem sabe quais são é quem convive: a lista útil aqui não é
    a que o app imaginou, é a que o pai escreve. O que a instalação já tinha
    continua valendo - a migration transforma os oito valores antigos nas oito
    primeiras linhas desta tabela, com os mesmos nomes de tela.

    **Ninguém apaga tipo em uso.** A FK de `Trombadice.category_id` é RESTRICT
    e a rota devolve 409: apagar levaria junto o sentido de um registro que a
    criança já leu. Para tirar da frente sem mexer no que passou existe
    `is_active`, mesma ideia da tarefa pausada.

    Conquista não usa esta tabela - ver `ConquistaCategory`. E é o tipo que diz
    quantos dias de castigo a coisa custa - ver `app/castigos.py`.
    """

    __tablename__ = "trombadice_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Único: dois "Mentira" na lista só produziriam relatório partido ao meio.
    name: Mapped[str] = mapped_column(String(60), unique=True)
    # A ordem na tela, do mais comum ao menos - era a ordem do enum e agora é
    # escolha do pai. Empate desempata pelo nome, para a lista não dançar.
    position: Mapped[int] = mapped_column(default=0, index=True)
    is_active: Mapped[bool] = mapped_column(default=True)

    # Quanto este tipo custa de castigo. O pai decide uma vez, aqui, em vez de
    # decidir de novo a cada anotação - era a conta que ele mais fazia, e fazia
    # no olho: a segunda mentira da semana podia sair com o mesmo um dia da
    # primeira ou com cinco, conforme o dia.
    #
    # **Zero é o desligado nos três**, e não nulo. Coluna nula obrigaria o PATCH
    # a distinguir "não mexe" de "apaga" - a dor que fez `birth_date` virar o
    # único campo do app com `@EncodeDefault(ALWAYS)`. Aqui não existe diferença
    # útil entre "sem teto" e "teto nenhum", então o sentinela resolve.
    punishment_days: Mapped[int] = mapped_column(default=0)
    escalation_days: Mapped[int] = mapped_column(default=0)
    max_days: Mapped[int] = mapped_column(default=0)

    # Os Combinados: quanto a besteira custa em **minutos de tela** e o que se
    # ganha por ficar sem ela. Substituem os dias acima, que ficam no banco
    # porque castigo antigo foi dado com eles (ver `app/combinados.py`).
    #
    # A escada é a da folha impressa: a 1ª vez custa `first_minutes`, cada
    # repetição soma `step_minutes` até o degrau `steps`, nunca passando de
    # `cap_minutes`. A contagem de repetições zera depois de `reset_days` sem
    # acontecer. Zero continua sendo o desligado: `first_minutes` zero = não
    # desconta, `cap_minutes` zero = sem teto, `reset_days` zero = nunca zera.
    first_minutes: Mapped[int] = mapped_column(default=0)
    step_minutes: Mapped[int] = mapped_column(default=0)
    steps: Mapped[int] = mapped_column(default=3)
    cap_minutes: Mapped[int] = mapped_column(default=0)
    reset_days: Mapped[int] = mapped_column(default=7)
    # O prêmio por ficar `reward_weeks` semanas sem esta besteira: minutos a
    # mais de tela, um texto ("escolhe o iFood"), ou os dois. Semanas zero = sem
    # prêmio, e aí os outros dois não valem nada.
    reward_weeks: Mapped[int] = mapped_column(default=0)
    reward_minutes: Mapped[int] = mapped_column(default=0)
    reward_text: Mapped[str] = mapped_column(String(120), default="")
    # O dia em que o pai retomou o tipo depois de pausar (`is_active`): o prêmio
    # conta dali. Sem isso, voltar das férias despejaria de uma vez os prêmios
    # de semanas em que a besteira nem valia. Nulo = nunca foi pausado.
    active_since: Mapped[date | None] = mapped_column(Date, nullable=True)

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)


class DeductOrder(str, enum.Enum):
    """De onde o desconto sai primeiro. Texto simples na coluna (não `Enum` do
    SQLAlchemy) de propósito: o `native_enum=False` guarda o NOME do membro, e a
    pegadinha descrita em `tests/test_migrations.py` não precisa de mais um
    lugar para acontecer."""

    GAME = "game"
    PHONE = "phone"


class ScreenRules(Base):
    """A regra de tela de um filho: quanto ele tem por dia e como o desconto anda.

    Uma linha por filho, com o filho como chave. É a parte de "Como funciona" da
    folha dos Combinados que não é de besteira nenhuma: o tempo do dia, de onde o
    desconto sai primeiro, quanto pode passar para o dia seguinte e o teto do
    bônus no fim de semana.

    O Trombadário **calcula** o saldo a partir disto - não mede uso de verdade.
    """

    __tablename__ = "screen_rules"

    child_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    phone_minutes: Mapped[int] = mapped_column(default=0)
    game_minutes: Mapped[int] = mapped_column(default=0)
    deduct_order: Mapped[str] = mapped_column(String(10), default=DeductOrder.GAME.value)
    # Desconto maior que o que sobrou no dia passa para o seguinte, até
    # `carry_max_days` dias seguidos sem tela; o resto cai. Desligado, o que não
    # coube no dia simplesmente se perde.
    carry_over: Mapped[bool] = mapped_column(default=True)
    carry_max_days: Mapped[int] = mapped_column(default=0)
    # Até quanto do tempo ganho em prêmio cabe num dia de fim de semana. Zero =
    # sem teto.
    weekend_bonus_cap: Mapped[int] = mapped_column(default=0)
    # Desde quando os Combinados valem: prêmio conta semana limpa a partir daqui,
    # e anotação de antes não conta repetição. Nulo = desde sempre.
    since: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow, onupdate=_utcnow)


class GeneralReward(Base):
    """Prêmio por semanas sem **nenhuma** besteira ("1 semana sem nenhuma
    besteira: +1h"). Vale para a casa toda, como a lista de tipos."""

    __tablename__ = "general_rewards"

    id: Mapped[int] = mapped_column(primary_key=True)
    weeks: Mapped[int] = mapped_column()
    minutes: Mapped[int] = mapped_column(default=0)
    text: Mapped[str] = mapped_column(String(120), default="")
    position: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)


class Trombadice(Base):
    """O que a criança fez - de errado **ou** de bom, conforme o `kind`.

    O nome da tabela ficou de quando só havia trombadice. Renomear de novo (já
    houve um `events` → `trombadices`) custaria mais do que explica: são as
    mesmas colunas, os mesmos filtros e o mesmo calendário, com um campo a mais
    dizendo o sinal.

    Continua distinta de Task (o que era pra fazer) e de Punishment (o que veio
    depois)."""

    __tablename__ = "trombadices"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")

    kind: Mapped[Kind] = mapped_column(
        Enum(Kind, native_enum=False), default=Kind.TROMBADICE, index=True
    )

    # Duas colunas para a mesma pergunta ("que tipo de coisa foi") porque as
    # duas respostas vêm de lugares diferentes: trombadice aponta a lista que o
    # pai cadastrou, conquista continua no enum fechado. Cada registro preenche
    # exatamente uma - quem garante é a rota, e as duas são nuláveis porque
    # nenhuma vale para o outro tipo. Mesmo padrão de campo-só-de-um-caso já
    # usado em `Task.weekdays`/`day_of_month`.
    #
    # RESTRICT e não SET NULL: sem tipo, uma trombadice não diz mais o que
    # aconteceu. Apagar um tipo em uso é 409, com `is_active` como saída.
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("trombadice_categories.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    conquista_category: Mapped[ConquistaCategory | None] = mapped_column(
        Enum(ConquistaCategory, native_enum=False), nullable=True, index=True
    )

    # Quando o filho abriu o detalhe desta trombadice. NULL = ainda não viu.
    #
    # É o instante e não um booleano porque "viu" sem "quando" não responde a
    # pergunta que o pai realmente faz, que é se ele viu antes ou depois de
    # alguma coisa. Marcado ao abrir o detalhe, não ao aparecer na lista: rolar
    # o feed não é ler.
    seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # Separate from created_at on purpose: the parent registers things after the
    # fact, so when it happened is editable and what the feed sorts by.
    occurred_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)

    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # No cascade: deleting the parent account must never wipe the history.
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    # Optional link to the task that wasn't done. SET NULL rather than CASCADE:
    # removing a task must not erase the record of what happened because of it.
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow, onupdate=_utcnow)

    child: Mapped[User] = relationship(
        back_populates="trombadices_about_me", foreign_keys=[child_id]
    )
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    task: Mapped["Task | None"] = relationship(back_populates="trombadices")
    category: Mapped["TrombadiceCategory | None"] = relationship()
    # Só leitura: quem cria e apaga o desconto é `app/desconto.py` (e o CASCADE
    # do banco). Aqui é pra lista dizer quanto cada anotação custou.
    penalties: Mapped[list["ScreenPenalty"]] = relationship(viewonly=True)

    @property
    def penalty_minutes(self) -> int | None:
        """Quanto de tela esta anotação tirou: a soma do que não foi perdoado.
        Zero = teve desconto e foi perdoado; nulo = não gerou desconto."""
        if not self.penalties:
            return None
        return sum(p.minutes for p in self.penalties if p.forgiven_at is None)

    @property
    def category_name(self) -> str | None:
        """O nome do tipo, para a resposta da API não obrigar quem lê a ter a
        lista inteira em mãos só para escrever uma etiqueta."""
        return self.category.name if self.category is not None else None

    @property
    def display_title(self) -> str:
        """O que a tela mostra como título.

        Derivado na leitura, e não gravado na coluna, porque desde que o tipo
        virou lista do pai ninguém digita título: a tela pede o tipo e, se
        quiser, os detalhes. Gravado, o título continuaria dizendo "Mentira"
        depois de o pai corrigir o tipo para "Birra".

        `title` continua existindo e ainda vence quando tem texto: é o que está
        gravado no que foi cadastrado antes desta mudança, escrito à mão."""
        if self.title.strip():
            return self.title
        if self.task is not None:
            return self.task.name
        if self.category is not None:
            return self.category.name
        if self.conquista_category is not None:
            return ROTULO_DA_CONQUISTA[self.conquista_category]
        return ""


class Task(Base):
    """What the child is supposed to do, and how often."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")

    periodicity: Mapped[Periodicity] = mapped_column(
        Enum(Periodicity, native_enum=False), default=Periodicity.DAILY
    )
    # Only meaningful for WEEKLY: comma-separated Python weekday numbers
    # (0 = Monday). Stored as text because SQLite has no array type and a join
    # table for at most seven small integers would cost more than it explains.
    weekdays: Mapped[str] = mapped_column(String(20), default="")
    # Only meaningful for MONTHLY.
    day_of_month: Mapped[int | None] = mapped_column(nullable=True)

    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow, onupdate=_utcnow)

    child: Mapped[User] = relationship(back_populates="tasks", foreign_keys=[child_id])
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    trombadices: Mapped[list[Trombadice]] = relationship(back_populates="task")
    completions: Mapped[list["TaskCompletion"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class TaskCompletion(Base):
    """O filho marcando que fez a tarefa, uma vez por período.

    `ondelete="CASCADE"` no `task_id`, e não `SET NULL` como
    `Trombadice.task_id` - lá o `SET NULL` existe porque apagar a tarefa não
    pode apagar o registro do que aconteceu por causa dela. Aqui é o
    contrário: uma conclusão não tem sentido nenhum sem a tarefa que ela
    completa, então apagar a tarefa apaga as conclusões junto.
    """

    __tablename__ = "task_completions"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    note: Mapped[str] = mapped_column(Text, default="")
    # A chave do período que esta conclusão satisfaz (ver app/periodo.py). É o
    # que a UniqueConstraint trava - "uma vez por período" é regra do banco,
    # não só da rota.
    period_key: Mapped[str] = mapped_column(String(10), index=True)
    completed_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    task: Mapped[Task] = relationship(back_populates="completions")
    child: Mapped[User] = relationship(foreign_keys=[child_id])

    __table_args__ = (UniqueConstraint("task_id", "period_key", name="uq_task_completion_period"),)


class Punishment(Base):
    __tablename__ = "punishments"

    id: Mapped[int] = mapped_column(primary_key=True)
    reason: Mapped[str] = mapped_column(Text, default="")

    starts_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow, index=True)
    ends_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)
    # Set when the parent lets them off early; keeps the original ends_at intact
    # so the history still shows what was handed down versus what was served.
    ended_early_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    # Quando o filho abriu a tela de castigo e viu este castigo. Mesma ideia do
    # seen_at da trombadice.
    seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    # A primeira coluna gravável pelo filho no schema inteiro - texto livre (o
    # teclado já tem seletor de emoji) ou um dos emojis prontos da tela. O pai
    # nunca escreve aqui, só lê.
    reaction_text: Mapped[str | None] = mapped_column(String(256), nullable=True)
    reaction_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    # A anotação que gerou este castigo, quando ele nasceu do automático. Nulo =
    # cadastrado à mão. É o vínculo que diz "nasceu daqui", diferente do N:N de
    # `trombadices`, que o pai pode editar depois pra incluir outras causas.
    #
    # **Sem FK de propósito**, e o motivo é o SQLite. Alembic não faz ALTER de
    # constraint nele, então acrescentar uma coluna com FK exige o modo batch,
    # que recria a tabela - e o `DROP TABLE punishments` do meio do caminho,
    # com `PRAGMA foreign_keys=ON` (ver app/database.py), dispara o ON DELETE
    # CASCADE de `punishment_trombadices` e **apaga todos os vínculos de causa**
    # da instalação. Perda de dado real, pega por tests/test_migrations.py.
    #
    # O comportamento de SET NULL está em `apagar_castigos_sem_causa`, que já
    # decidia o caso difícil de qualquer forma: só apaga o castigo que ficaria
    # sem causa nenhuma, e zera este campo no que sobreviver. Um CASCADE de
    # banco não saberia fazer essa distinção.
    origin_trombadice_id: Mapped[int | None] = mapped_column(nullable=True, index=True)
    # Quantas recorrências estavam na conta quando o castigo foi calculado
    # (0 = primeira vez). Nulo no castigo cadastrado à mão.
    #
    # Gravado, e não recalculado na leitura, porque a configuração do tipo pode
    # mudar depois: é o retrato de como aquele número foi decidido, mesmo motivo
    # de `ends_at` sobreviver a Encerrar.
    recurrence_level: Mapped[int | None] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    child: Mapped[User] = relationship(back_populates="punishments", foreign_keys=[child_id])
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    trombadices: Mapped[list[Trombadice]] = relationship(secondary=punishment_trombadices)

    def is_active_at(self, moment: datetime) -> bool:
        """Computed, never stored: a boolean column would need something running
        to flip it, and would be wrong in between runs."""
        if self.ended_early_at is not None and self.ended_early_at <= moment:
            return False
        return self.starts_at <= moment < self.ends_at

    def is_scheduled_at(self, moment: datetime) -> bool:
        """Já foi dado, mas ainda não começou - o próximo da fila.

        Calculado pelo mesmo motivo que `is_active_at`: uma coluna de status
        precisaria de algo rodando pra virar na hora certa e ficaria errada no
        meio do caminho. **Isto é informação do pai**: o filho só vê o castigo
        que está valendo agora, nunca o que vem depois.
        """
        return self.ended_early_at is None and moment < self.starts_at

    @property
    def effective_end(self) -> datetime:
        """Quando o castigo acabou de verdade - o prazo dado, ou a hora em que
        o pai soltou antes dele.

        `ends_at` sozinho não responde isso, e não é pra responder: ele fica
        preservado de propósito quando o castigo termina antes, pra história
        mostrar o que foi dado além do que foi cumprido. Quem precisa do fim de
        verdade é o calendário (em que dias houve castigo) e a fila (onde
        emenda o próximo).
        """
        if self.ended_early_at is not None and self.ended_early_at < self.ends_at:
            return self.ended_early_at
        return self.ends_at


class ScreenPenalty(Base):
    """O desconto de tela que uma besteira custou - o castigo dos Combinados.

    Gravado na hora em que a anotação é registrada, com os minutos e a vez já
    decididos: mudar a escada do tipo depois só vale daqui pra frente, porque o
    que já foi dado não se recalcula (mesmo espírito de `Punishment`). Quem
    conserta um número errado é Corrigir.

    **Perdoar** é `forgiven_at`, e não apagar: o desconto valeu e foi tirado,
    e o histórico mostra os dois - o mesmo que Encerrar é pro castigo. Apagar é
    pro desconto que não devia existir.

    `trombadice_id` é CASCADE: sem a anotação o desconto seria um castigo solto,
    que "castigo sem trombadice não existe" proíbe. A tabela é nova, então a FK
    nasce no `create_table` e não esbarra na armadilha do modo batch descrita em
    `Punishment.origin_trombadice_id`. **Mas a armadilha passa a valer pela
    `trombadices`**: uma migration em modo batch nela dispararia este CASCADE e
    apagaria todos os descontos.
    """

    __tablename__ = "screen_penalties"

    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    trombadice_id: Mapped[int] = mapped_column(
        ForeignKey("trombadices.id", ondelete="CASCADE"), index=True
    )
    minutes: Mapped[int] = mapped_column()
    # A vez daquela besteira (1ª, 2ª...) no momento em que foi registrada.
    occurrence: Mapped[int] = mapped_column(default=1)
    # O dia em que o desconto sai do saldo. Dia e não instante, pelo mesmo motivo
    # de `User.birth_date`: saldo de tela é do dia.
    day: Mapped[date] = mapped_column(Date, index=True)
    forgiven_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    trombadice: Mapped["Trombadice"] = relationship()

    @property
    def counts(self) -> bool:
        return self.forgiven_at is None


class EarnedReward(Base):
    """Um prêmio que o filho ganhou: N semanas sem uma besteira (ou sem nenhuma).

    O progresso é calculado (`app/premios.py`); o prêmio **atingido** é gravado,
    na primeira leitura que o vê, com os minutos e o texto daquele momento. Mesma
    regra de sempre: o que já foi dado não se recalcula. Uma besteira anotada
    depois com data antiga não tira de volta o prêmio que ele já viu, e mudar o
    prêmio do tipo só vale pro próximo.

    `origin` diz de onde veio (`tipo:<id>` ou `geral:<id>`) e, com `reached_on`,
    é a chave que torna a gravação idempotente - duas leituras ao mesmo tempo
    não dão o prêmio duas vezes. `name` é o retrato do nome ("Mentir", ou vazio
    no geral), pelo mesmo motivo do `reason` do castigo automático: renomear o
    tipo depois não reescreve o que foi ganho.

    Sem FK pro tipo de propósito: a origem é texto, e um prêmio ganho continua
    existindo mesmo que o tipo seja apagado.
    """

    __tablename__ = "earned_rewards"
    __table_args__ = (UniqueConstraint("child_id", "origin", "reached_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    origin: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(60), default="")
    reached_on: Mapped[date] = mapped_column(Date)
    weeks: Mapped[int] = mapped_column()
    minutes: Mapped[int] = mapped_column(default=0)
    text: Mapped[str] = mapped_column(String(120), default="")
    # Prêmio que não é tela (o iFood) é entregue pelo pai, fora do app; este é o
    # carimbo de que foi. Prêmio só de minutos não precisa: ele entra sozinho no
    # saldo do fim de semana.
    delivered_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # Anulado pelo pai: semanas "limpas" que só foram limpas porque ninguém
    # registrou nada. Anular e não apagar, porque apagado ele seria gravado de
    # novo na próxima leitura - a conta continuaria dizendo que foi ganho. Não
    # entra no bônus nem na lista de "a entregar".
    canceled_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    seen_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    @property
    def counts(self) -> bool:
        return self.canceled_at is None

    @property
    def is_general(self) -> bool:
        return self.origin.startswith("geral:")


class ServerIdentity(Base):
    """Single row. The UUID is what the app pairs with on first setup, so that
    "the server answered" can't be satisfied by some unrelated service that
    happens to sit on the same host:port of a foreign network.

    Also holds the JWT signing key, generated on first boot. It lives here
    rather than in the environment so the app can be installed from the CasaOS
    store and just work - nobody is going to write a .env over SSH."""

    __tablename__ = "server_identity"

    id: Mapped[int] = mapped_column(primary_key=True)
    server_id: Mapped[str] = mapped_column(String(36), default=lambda: str(uuid.uuid4()))
    secret_key: Mapped[str] = mapped_column(
        String(128), default=lambda: secrets.token_urlsafe(48)
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, server_default=func.now())


class SplashMessage(Base):
    """A phrase the parent writes, shown to the child as the loading screen when
    they open the app."""

    __tablename__ = "splash_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(300))

    # NULL means "for every child". Targeting one child is per-phrase, so the
    # same list holds "bom dia" and "arruma essa cama, João".
    child_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    child: Mapped["User | None"] = relationship(foreign_keys=[child_id])
    author: Mapped[User] = relationship(foreign_keys=[author_id])


class Pedido(Base):
    """O filho pede, o pai aprova ou nega - com justificativa dos dois lados.

    Duas colunas de "visto" em vez de reaproveitar `app/visto.py` como está:
    aquele helper só cobre "o filho vê o que o pai cadastrou". Pedido precisa
    das duas direções - o pai precisa saber que chegou um pedido novo, o
    filho precisa saber que saiu uma decisão - e são fatos genuinamente
    diferentes, não um único `seen_at` bidirecional.
    """

    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[RequestKind] = mapped_column(
        Enum(RequestKind, native_enum=False), default=RequestKind.PEDIDO, index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    justification: Mapped[str] = mapped_column(Text, default="")
    # Só relevante pra CONQUISTA_PROPOSTA - mesmo padrão de campo-só-de-um-caso
    # já usado em Task.weekdays/day_of_month.
    category: Mapped[ConquistaCategory | None] = mapped_column(
        Enum(ConquistaCategory, native_enum=False), nullable=True
    )
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, native_enum=False), default=RequestStatus.PENDENTE, index=True
    )
    # Escrito pelo pai, só quando decide. Vazio enquanto pendente.
    decision_note: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    decided_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    seen_by_parent_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    seen_by_child_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    child: Mapped[User] = relationship(foreign_keys=[child_id])
    decided_by: Mapped["User | None"] = relationship(foreign_keys=[decided_by_id])


class Assunto(Base):
    """Um assunto que alguém quer conversar pessoalmente, cara a cara.

    A única coisa do app que os dois lados escrevem em pé de igualdade: pai e
    filho cadastram, com os mesmos campos e na mesma lista. Trombadice, tarefa
    e castigo são o pai falando; pedido e proposta são o filho pedindo. Aqui
    ninguém está pedindo licença pro outro - é uma pauta.

    **Não guarda a conversa, só a pauta.** O texto é o assunto a ser tratado,
    não o que foi dito - a conversa acontece na sala, que é o ponto da
    funcionalidade. Por isso não existe thread de resposta: um chat aqui viraria
    o substituto da conversa em vez do lembrete dela.

    "Já conversamos" é `talked_at`, nulo enquanto pendente - mesmo espírito de
    `Punishment.is_active_at`: nada de coluna de status que precisaria de algo
    rodando pra ficar certa, e o instante responde "quando", que um booleano não
    responde.
    """

    __tablename__ = "assuntos"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")

    # De quem é a conversa. Quando o filho cadastra, é ele mesmo; quando o pai
    # cadastra, ele escolhe. Comparar com `author_id` é o que diz quem trouxe o
    # assunto - não existe coluna repetindo isso.
    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    # Nulo = ainda não conversaram. Quem marca é só o pai: o filho riscar da
    # lista um assunto que o pai levantou seria apagar a pauta do outro.
    talked_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    talked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    # O que ficou decidido, em uma linha. Opcional - conversa boa nem sempre
    # tem conclusão pra anotar.
    talked_note: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_utcnow)

    # Dois carimbos como em `Pedido`, mas com regra própria: **quem vê é sempre
    # quem não escreveu**. O assunto que o filho trouxe é o pai que precisa ver
    # chegar; o que o pai trouxe é o filho. Um `seen_at` só não distinguiria os
    # dois, e aqui os dois acontecem na mesma tabela.
    seen_by_parent_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    seen_by_child_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    child: Mapped[User] = relationship(foreign_keys=[child_id])
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    talked_by: Mapped["User | None"] = relationship(foreign_keys=[talked_by_id])

    @property
    def by_child(self) -> bool:
        """Quem trouxe o assunto. Derivado do papel do autor, não de uma coluna
        própria: duas fontes para o mesmo fato dariam duas respostas no dia em
        que uma delas fosse escrita errado."""
        return self.author.role is Role.CHILD
