"""Os prêmios dos Combinados: quanto falta pra cada um, quando foi atingido e
quanto de bônus ele vale no fim de semana.

O progresso é calculado na leitura, a partir das anotações - nada de contador.
O prêmio **atingido** é gravado (`EarnedReward`) na primeira leitura que o vê,
porque o que já foi dado não se recalcula: uma besteira anotada depois, com data
antiga, não pode tirar de volta o prêmio que ele já viu na tela.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.combinados import premios_gerais_validos, tem_premio
from app.models import (
    EarnedReward,
    GeneralReward,
    Kind,
    ScreenRules,
    Trombadice,
    TrombadiceCategory,
)
from app.periodo import data_local

SABADO, DOMINGO = 5, 6


@dataclass
class Meta:
    """Um prêmio possível: de um tipo ou geral."""

    origin: str
    name: str
    weeks: int
    minutes: int
    text: str
    category_id: int | None
    # Desde quando o tipo vale de novo, se foi pausado. Ver `active_since`.
    active_since: date | None = None


@dataclass
class Progresso:
    meta: Meta
    clean_since: date
    next_on: date
    days_clean: int
    days_left: int
    reached: list[date]


def _metas(db: Session) -> list[Meta]:
    tipos = db.scalars(
        select(TrombadiceCategory)
        .where(TrombadiceCategory.is_active)
        .order_by(TrombadiceCategory.position, TrombadiceCategory.name)
    )
    gerais = db.scalars(select(GeneralReward).order_by(GeneralReward.position, GeneralReward.id))
    return [
        *(
            Meta(
                f"tipo:{t.id}",
                t.name,
                t.reward_weeks,
                t.reward_minutes,
                t.reward_text,
                t.id,
                t.active_since,
            )
            for t in tipos
            if tem_premio(t)
        ),
        *(
            Meta(f"geral:{g.id}", "", g.weeks, g.minutes, g.text, None)
            for g in premios_gerais_validos(list(gerais))
            if g.weeks > 0
        ),
    ]


def progresso(db: Session, child_id: int, hoje: date) -> list[Progresso]:
    """Quanto falta pra cada prêmio, e os blocos de semanas limpas já completos.

    Conta dias limpos desde o dia seguinte à última vez (daquele tipo, ou de
    qualquer besteira no prêmio geral), nunca antes do `since` da regra de tela
    nem do dia em que o tipo foi retomado depois de pausado. Tipo pausado não
    entra na lista: não tem progresso nem ganha nada.
    Os trechos limpos entre uma vez e outra também valem.
    Cada bloco de `weeks` semanas limpas completo é um prêmio atingido, no dia
    em que o bloco fecha: com uma semana, limpo desde segunda é prêmio na
    segunda seguinte.

    Sem regra de tela não há de onde contar, e a lista sai vazia.
    """
    regras = db.get(ScreenRules, child_id)
    if regras is None or regras.since is None:
        return []

    datas = [
        (t.category_id, data_local(t.occurred_at))
        for t in db.scalars(
            select(Trombadice).where(
                Trombadice.child_id == child_id, Trombadice.kind == Kind.TROMBADICE
            )
        )
    ]
    resultado = []
    for meta in _metas(db):
        bloco = meta.weeks * 7
        desde = max(regras.since, meta.active_since or regras.since)
        vezes = sorted(
            {d for c, d in datas if desde <= d <= hoje and meta.category_id in (None, c)}
        )
        # Os blocos completos de cada trecho limpo, e não só do último: um
        # prêmio que fechou antes da última besteira continua ganho mesmo que
        # ninguém tenha aberto o app no dia (ou o servidor estivesse fora).
        inicio = desde
        atingidos: list[date] = []
        for fim in [*vezes, hoje]:
            completos = max(0, (fim - inicio).days) // bloco
            atingidos += [inicio + timedelta(days=bloco * k) for k in range(1, completos + 1)]
            if fim in vezes:
                inicio = max(inicio, fim + timedelta(days=1))
        limpos = max(0, (hoje - inicio).days)
        proximo = inicio + timedelta(days=bloco * (limpos // bloco + 1))
        resultado.append(
            Progresso(
                meta=meta,
                clean_since=inicio,
                next_on=proximo,
                days_clean=limpos,
                days_left=(proximo - hoje).days,
                reached=atingidos,
            )
        )
    return resultado


def registrar_premios(db: Session, child_id: int, hoje: date) -> list[Progresso]:
    """Grava os prêmios atingidos que ainda não estavam gravados, e devolve o
    progresso. Escrita dentro de uma leitura, como o `visto`: é idempotente
    (a chave única do banco segura duas leituras ao mesmo tempo) e a alternativa
    - algo rodando pra gravar - ficaria errada no intervalo entre execuções.
    """
    lista = progresso(db, child_id, hoje)
    existentes = {
        (p.origin, p.reached_on)
        for p in db.scalars(select(EarnedReward).where(EarnedReward.child_id == child_id))
    }
    novos = [
        EarnedReward(
            child_id=child_id,
            origin=p.meta.origin,
            name=p.meta.name,
            reached_on=dia,
            weeks=p.meta.weeks,
            minutes=p.meta.minutes,
            text=p.meta.text.strip(),
        )
        for p in lista
        for dia in p.reached
        if (p.meta.origin, dia) not in existentes
    ]
    if novos:
        db.add_all(novos)
        try:
            db.commit()
        except IntegrityError:
            # Outra leitura gravou os mesmos ao mesmo tempo: o resultado é o
            # mesmo, só não foi esta que escreveu.
            db.rollback()
    return lista


def sabado_do_premio(dia: date) -> date:
    """O sábado do 1º fim de semana a partir do dia em que o prêmio foi ganho.
    Ganho no domingo, vale aquele domingo - o sábado dele já passou."""
    if dia.weekday() == DOMINGO:
        return dia - timedelta(days=1)
    return dia + timedelta(days=(SABADO - dia.weekday()) % 7)


def bonus_do_dia(premios: list[EarnedReward], regras: ScreenRules, dia: date) -> int:
    """Quanto de tela os prêmios dão neste dia.

    Só no fim de semana, a partir do primeiro depois de ganho, até
    `weekend_bonus_cap` por dia (zero = sem teto), sábado primeiro. **Nada se
    perde**: o que não coube no sábado vai pro domingo, e o que não coube no fim
    de semana vai pro seguinte, até acabar. Prêmio ganho no domingo começa
    naquele domingo.

    Caminha os fins de semana desde o primeiro prêmio, porque o que cabe hoje
    depende do que já foi dado nos anteriores. Anular um prêmio refaz a conta.
    """
    if dia.weekday() not in (SABADO, DOMINGO):
        return 0
    validos = sorted(
        (p.reached_on, p.minutes) for p in premios if p.counts and p.minutes > 0
    )
    if not validos:
        return 0
    teto = regras.weekend_bonus_cap or None
    dado = 0
    d = sabado_do_premio(validos[0][0])
    while d <= dia:
        ganho_ate_aqui = sum(m for quando, m in validos if quando <= d)
        resta = ganho_ate_aqui - dado
        hoje = resta if teto is None else min(teto, resta)
        if d == dia:
            return max(0, hoje)
        dado += max(0, hoje)
        d += timedelta(days=1) if d.weekday() == SABADO else timedelta(days=6)
    return 0
