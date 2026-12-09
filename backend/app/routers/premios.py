"""Os prêmios dos Combinados: o progresso de cada um e os já ganhos.

Ler é do pai e do próprio filho - é o "faltam N dias" que motiva, então ele
precisa ver. Entregar e anular é do pai.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import AdminUser, CurrentUser, DbSession
from app.models import EarnedReward
from app.periodo import hoje_local
from app.premios import registrar_premios
from app.routers.screen_penalties import _de_quem
from app.schemas import EarnedRewardOut, EarnedRewardUpdate, PremioProgressoOut, PremiosOut
from app.visto import marcar_visto

router = APIRouter(tags=["premios"])

RECENTES = 20


@router.get("/api/premios", response_model=PremiosOut)
def premios(current_user: CurrentUser, db: DbSession, child_id: int | None = None) -> PremiosOut:
    filho = _de_quem(db, current_user, child_id)
    progresso = registrar_premios(db, filho, hoje_local())
    ganhos = list(
        db.scalars(
            select(EarnedReward)
            .where(EarnedReward.child_id == filho)
            .order_by(EarnedReward.reached_on.desc(), EarnedReward.id.desc())
            .limit(RECENTES)
        )
    )
    # Os de texto ainda não entregues entram mesmo que tenham saído dos
    # recentes: esquecer o iFood porque ele ficou velho seria calote.
    pendentes = db.scalars(
        select(EarnedReward).where(
            EarnedReward.child_id == filho,
            EarnedReward.text != "",
            EarnedReward.delivered_at.is_(None),
            EarnedReward.canceled_at.is_(None),
            EarnedReward.id.not_in([g.id for g in ganhos] or [0]),
        )
    )
    ganhos += list(pendentes)
    # Carimba todos os não vistos, e não só os que couberam na lista: o visto
    # do prêmio só serve pra notificação, e um prêmio velho fora da lista
    # ficaria "novo" pra sempre - ele abriu a tela de prêmios, viu o que há.
    marcar_visto(
        db,
        list(
            db.scalars(
                select(EarnedReward).where(
                    EarnedReward.child_id == filho, EarnedReward.seen_at.is_(None)
                )
            )
        ),
        current_user,
    )
    return PremiosOut(
        child_id=filho,
        progress=[
            PremioProgressoOut(
                origin=p.meta.origin,
                name=p.meta.name,
                weeks=p.meta.weeks,
                minutes=p.meta.minutes,
                text=p.meta.text,
                clean_since=p.clean_since,
                next_on=p.next_on,
                days_clean=p.days_clean,
                days_left=p.days_left,
            )
            for p in progresso
        ],
        earned=[EarnedRewardOut.model_validate(g) for g in ganhos],
    )


def _get_or_404(db: DbSession, reward_id: int) -> EarnedReward:
    premio = db.get(EarnedReward, reward_id)
    if premio is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prêmio não encontrado")
    return premio


@router.patch("/api/earned-rewards/{reward_id}", response_model=EarnedRewardOut)
def update_earned(
    reward_id: int, payload: EarnedRewardUpdate, admin: AdminUser, db: DbSession
) -> EarnedRewardOut:
    premio = _get_or_404(db, reward_id)
    agora = datetime.now(UTC)
    if payload.delivered is not None:
        premio.delivered_at = (premio.delivered_at or agora) if payload.delivered else None
    if payload.canceled is not None:
        premio.canceled_at = (premio.canceled_at or agora) if payload.canceled else None
    db.commit()
    db.refresh(premio)
    return EarnedRewardOut.model_validate(premio)
