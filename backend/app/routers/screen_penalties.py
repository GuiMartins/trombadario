"""Os descontos de tela e o saldo do dia.

Escrever (corrigir, perdoar, apagar) é do pai. Ler é do pai e do próprio filho,
e **o filho só vê o de hoje**: mesma regra do castigo (`_so_o_de_agora`), pelo
mesmo motivo - reler o que já passou só serve pra remoer, e ele tem o APK na mão,
então quem corta é aqui. Pedir por data não pode ser a porta dos fundos.
"""

from datetime import UTC, date, datetime

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.deps import AdminUser, CurrentUser, DbSession
from app.desconto import saldo_do_dia
from app.models import Role, ScreenPenalty, User
from app.periodo import hoje_local
from app.premios import registrar_premios
from app.schemas import HojeOut, ScreenPenaltyOut, ScreenPenaltyUpdate
from app.visto import marcar_visto

router = APIRouter(tags=["screen-penalties"])

NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Desconto não encontrado")


def saida(p: ScreenPenalty) -> ScreenPenaltyOut:
    return ScreenPenaltyOut.model_validate(p).model_copy(
        update={"title": p.trombadice.display_title}
    )


def _de_quem(db: DbSession, current_user: User, child_id: int | None) -> int:
    """O filho de quem se pergunta. O filho é sempre ele mesmo; o pai precisa
    dizer - saldo é de uma criança, não da casa."""
    if current_user.role is not Role.ADMIN:
        return current_user.id
    filho = db.get(User, child_id) if child_id is not None else None
    if filho is None or filho.role is not Role.CHILD:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filho inválido")
    return filho.id


@router.get("/api/hoje", response_model=HojeOut)
def hoje(
    current_user: CurrentUser,
    db: DbSession,
    child_id: int | None = None,
    dia: date | None = None,
) -> HojeOut:
    """O saldo de tela do dia. O pai escolhe o dia; o filho, não - pra ele é
    sempre hoje, e quem decide o que é hoje é o relógio do servidor."""
    filho = _de_quem(db, current_user, child_id)
    if current_user.role is not Role.ADMIN or dia is None:
        dia = hoje_local()
    # O bônus do fim de semana sai dos prêmios gravados: grava os de hoje antes.
    registrar_premios(db, filho, hoje_local())
    saldo = saldo_do_dia(db, filho, dia)
    if current_user.role is not Role.ADMIN:
        saldo.penalties = [p for p in saldo.penalties if p.counts]
    # Escrita dentro do GET, como toda leitura do filho (ver `app/visto.py`): o
    # desconto aparece nesta tela, então é aqui que ele foi visto.
    marcar_visto(db, saldo.penalties, current_user)
    return HojeOut(
        child_id=filho,
        day=saldo.day,
        configured=saldo.configured,
        game_base=saldo.game_base,
        phone_base=saldo.phone_base,
        bonus=saldo.bonus,
        deducted_today=saldo.deducted_today,
        carried_in=saldo.carried_in,
        carried_out=saldo.carried_out,
        lost=saldo.lost,
        game_left=saldo.game_left,
        phone_left=saldo.phone_left,
        bonus_left=saldo.bonus_left,
        total_left=saldo.total_left,
        penalties=[saida(p) for p in saldo.penalties],
    )


@router.get("/api/screen-penalties", response_model=list[ScreenPenaltyOut])
def list_penalties(
    current_user: CurrentUser,
    db: DbSession,
    child_id: int | None = None,
    de: date | None = None,
    ate: date | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[ScreenPenaltyOut]:
    """A lista do pai, mais recente primeiro. Pro filho, só os de hoje que
    valem - e um APK que pedisse outra data recebe os de hoje do mesmo jeito."""
    query = select(ScreenPenalty).order_by(ScreenPenalty.day.desc(), ScreenPenalty.id.desc())
    if current_user.role is Role.ADMIN:
        if child_id is not None:
            query = query.where(ScreenPenalty.child_id == child_id)
        if de is not None:
            query = query.where(ScreenPenalty.day >= de)
        if ate is not None:
            query = query.where(ScreenPenalty.day <= ate)
    else:
        query = query.where(
            ScreenPenalty.child_id == current_user.id,
            ScreenPenalty.day == hoje_local(),
            ScreenPenalty.forgiven_at.is_(None),
        )
    descontos = list(db.scalars(query.limit(limit).offset(offset)))
    marcar_visto(db, descontos, current_user)
    return [saida(p) for p in descontos]


def _get_or_404(db: DbSession, penalty_id: int) -> ScreenPenalty:
    desconto = db.get(ScreenPenalty, penalty_id)
    if desconto is None:
        raise NOT_FOUND
    return desconto


@router.patch("/api/screen-penalties/{penalty_id}", response_model=ScreenPenaltyOut)
def update_penalty(
    penalty_id: int, payload: ScreenPenaltyUpdate, admin: AdminUser, db: DbSession
) -> ScreenPenaltyOut:
    """Corrigir (minutos, dia) e perdoar. `forgiven: false` desfaz o perdão: um
    toque errado não pode perdoar pra sempre, o mesmo que Reabrir é pro
    castigo. Perdoar de novo o que já estava perdoado não reescreve a hora."""
    desconto = _get_or_404(db, penalty_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("minutes") is not None:
        desconto.minutes = data["minutes"]
    if data.get("day") is not None:
        desconto.day = data["day"]
    if (perdoado := data.get("forgiven")) is not None:
        if not perdoado:
            desconto.forgiven_at = None
        elif desconto.forgiven_at is None:
            desconto.forgiven_at = datetime.now(UTC)
    db.commit()
    db.refresh(desconto)
    return saida(desconto)


@router.delete("/api/screen-penalties/{penalty_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_penalty(penalty_id: int, admin: AdminUser, db: DbSession) -> None:
    """Pro desconto que não devia existir. O que valeu e foi perdoado é
    Perdoar, que deixa o rastro."""
    db.delete(_get_or_404(db, penalty_id))
    db.commit()
