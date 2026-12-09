"""O desconto de tela: quanto a besteira custa, quando ele é gravado, e o saldo
do dia que sobra depois dele.

Fica fora dos routers pelo mesmo motivo de `app/castigos.py`: a API e o painel
precisam da **mesma** resposta. E segue o mesmo desenho: a vez da besteira e o
saldo são calculados na leitura; o que se grava é só o retrato do que foi
decidido na hora (os minutos e a vez de cada desconto).
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.combinados import minutos_da_vez
from app.models import (
    DeductOrder,
    EarnedReward,
    Kind,
    ScreenPenalty,
    ScreenRules,
    Trombadice,
    TrombadiceCategory,
    User,
)
from app.periodo import data_local, hoje_local
from app.premios import bonus_do_dia


def vez_da_besteira(
    db: Session,
    child_id: int,
    tipo: TrombadiceCategory,
    dia: date,
    ignorando: int | None = None,
) -> int:
    """Que vez seria uma besteira deste tipo neste dia: 1 na primeira, e a
    contagem volta pra 1 depois de `reset_days` dias sem repetir.

    "Zera depois de 7 dias sem repetir": de segunda a terça da semana seguinte
    são sete dias limpos no meio, então zera; de segunda à segunda seguinte são
    seis, então ainda conta. `reset_days` zero = nunca zera.

    Caminha sobre as anotações e não sobre um contador guardado, pelo mesmo
    motivo de `is_active_at` ser calculado. Anotação de depois de `dia` não
    entra (o que ainda não aconteceu não encarece o de hoje), nem anotação de
    antes do `since` da regra de tela (os Combinados não valiam ainda).

    `ignorando` tira uma anotação da conta: a própria, quando quem pergunta é
    `criar_desconto_automatico` depois de gravá-la. Sem isso a primeira vez já
    sairia como segunda, e a previsão do formulário e o desconto gravado dariam
    números diferentes.
    """
    regras = db.get(ScreenRules, child_id)
    desde = regras.since if regras is not None else None

    anotacoes = db.scalars(
        select(Trombadice)
        .where(
            Trombadice.child_id == child_id,
            Trombadice.category_id == tipo.id,
            Trombadice.kind == Kind.TROMBADICE,
        )
        .order_by(Trombadice.occurred_at, Trombadice.id)
    )

    vez = 0
    anterior: date | None = None
    for t in anotacoes:
        if t.id == ignorando:
            continue
        d = data_local(t.occurred_at)
        if d > dia:
            break
        if desde is not None and d < desde:
            continue
        vez = 1 if _zerou(tipo, anterior, d) else vez + 1
        anterior = d

    return 1 if _zerou(tipo, anterior, dia) else vez + 1


def _zerou(tipo: TrombadiceCategory, anterior: date | None, dia: date) -> bool:
    if anterior is None:
        return True
    limpos = (dia - anterior).days - 1
    return tipo.reset_days > 0 and limpos >= tipo.reset_days


def custo(
    db: Session,
    child_id: int,
    tipo: TrombadiceCategory,
    dia: date,
    ignorando: int | None = None,
) -> tuple[int, int]:
    """`(minutos, vez)` que uma besteira deste tipo custaria neste dia."""
    vez = vez_da_besteira(db, child_id, tipo, dia, ignorando)
    return minutos_da_vez(tipo, vez), vez


def criar_desconto_automatico(
    db: Session, trombadice: Trombadice, autor: User
) -> ScreenPenalty | None:
    """O desconto que a anotação gera. `None` quando não há o que descontar:
    conquista, anotação sem tipo, ou tipo com 1ª vez em zero - que é como toda
    instalação existente começa, até o pai preencher.

    **O desconto cai no dia em que é registrado**, ou no dia da besteira se ela
    for futura. O pai registra depois do fato: se valesse no dia da besteira, uma
    mentira de ontem anotada hoje não custaria nada, porque ontem já passou. É a
    mesma lógica do castigo em dias, que começava agora e não na data da
    anotação. Corrigir muda o dia quando precisa.

    Não faz `commit`: a anotação e o desconto dela são um fato só.
    """
    if trombadice.kind is not Kind.TROMBADICE or trombadice.category is None:
        return None

    dia_da_besteira = data_local(trombadice.occurred_at)
    minutos, vez = custo(
        db, trombadice.child_id, trombadice.category, dia_da_besteira, ignorando=trombadice.id
    )
    if minutos <= 0:
        return None

    desconto = ScreenPenalty(
        child_id=trombadice.child_id,
        trombadice_id=trombadice.id,
        minutes=minutos,
        occurrence=vez,
        day=max(dia_da_besteira, hoje_local()),
        author_id=autor.id,
    )
    db.add(desconto)
    return desconto


@dataclass
class Saldo:
    """O dia de tela de um filho, já com tudo descontado.

    `game_left`/`phone_left`/`bonus_left` é o que sobrou de cada um. O desconto
    sai primeiro de onde a regra manda (videogame ou celular), depois do outro,
    e do bônus por último - bônus é prêmio, e prêmio é a última coisa a ser
    comida.
    """

    day: date
    configured: bool
    game_base: int = 0
    phone_base: int = 0
    bonus: int = 0
    penalties: list[ScreenPenalty] = field(default_factory=list)
    deducted_today: int = 0
    carried_in: int = 0
    carried_out: int = 0
    lost: int = 0
    game_left: int = 0
    phone_left: int = 0
    bonus_left: int = 0

    @property
    def total_left(self) -> int:
        return self.game_left + self.phone_left + self.bonus_left


def saldo_do_dia(db: Session, child_id: int, dia: date) -> Saldo:
    """Quanto de tela o filho tem neste dia, a partir das regras e dos descontos.

    Calculado, nunca medido: não existe integração com o tempo de uso de verdade.

    O que não coube num dia passa pro seguinte (se a regra deixa), até
    `carry_max_days` dias seguidos zerados - o que passar disso cai. Por isso a
    conta caminha desde o primeiro desconto em vez de olhar só o dia: o que veio
    de ontem depende de anteontem. O volume é o de uma casa.

    Sem regra de tela cadastrada, devolve `configured=False` e zero em tudo, com
    os descontos do dia mesmo assim: o pai ainda precisa ver o que foi dado.
    """
    regras = db.get(ScreenRules, child_id)
    todos = list(
        db.scalars(
            select(ScreenPenalty)
            .where(ScreenPenalty.child_id == child_id, ScreenPenalty.day <= dia)
            .order_by(ScreenPenalty.day, ScreenPenalty.id)
        )
    )
    do_dia = [p for p in todos if p.day == dia]
    if regras is None:
        return Saldo(
            day=dia,
            configured=False,
            penalties=do_dia,
            deducted_today=sum(p.minutes for p in do_dia if p.counts),
        )

    por_dia: dict[date, int] = {}
    for p in todos:
        if p.counts and (regras.since is None or p.day >= regras.since):
            por_dia[p.day] = por_dia.get(p.day, 0) + p.minutes

    # Só os prêmios já gravados entram: quem grava é `registrar_premios`, que a
    # tela chama antes de pedir o saldo.
    premios = list(db.scalars(select(EarnedReward).where(EarnedReward.child_id == child_id)))

    veio = 0
    zerados_seguidos = 0
    d = min([dia, *por_dia])
    while True:
        do_bonus = bonus_do_dia(premios, regras, d)
        game, phone, bonus, sobra = _tirar(regras, por_dia.get(d, 0) + veio, bonus=do_bonus)
        zerados_seguidos = zerados_seguidos + 1 if sobra > 0 else 0
        passa = sobra > 0 and regras.carry_over and (
            regras.carry_max_days == 0 or zerados_seguidos < regras.carry_max_days
        )
        if d == dia:
            return Saldo(
                day=dia,
                configured=True,
                game_base=regras.game_minutes,
                phone_base=regras.phone_minutes,
                bonus=do_bonus,
                penalties=do_dia,
                deducted_today=por_dia.get(dia, 0),
                carried_in=veio,
                carried_out=sobra if passa else 0,
                lost=0 if passa else sobra,
                game_left=game,
                phone_left=phone,
                bonus_left=bonus,
            )
        veio = sobra if passa else 0
        d += timedelta(days=1)


def _tirar(regras: ScreenRules, a_tirar: int, bonus: int) -> tuple[int, int, int, int]:
    """Tira `a_tirar` minutos de um dia: primeiro de onde a regra manda, depois do
    outro, e do bônus por último. Devolve `(videogame, celular, bônus, sobra)` -
    a sobra é o que não coube no dia."""
    sobrou = {"game": regras.game_minutes, "phone": regras.phone_minutes, "bonus": bonus}
    ordem = (
        ("game", "phone") if regras.deduct_order == DeductOrder.GAME.value else ("phone", "game")
    )
    for onde in (*ordem, "bonus"):
        tira = min(sobrou[onde], a_tirar)
        sobrou[onde] -= tira
        a_tirar -= tira
    return sobrou["game"], sobrou["phone"], sobrou["bonus"], a_tirar
