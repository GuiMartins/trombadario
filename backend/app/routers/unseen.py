"""O que ainda não foi visto, sem gastar o "não visto" de ninguém.

`app/visto.py` marca `seen_at` como efeito colateral de um GET normal
(`trombadices.py`, `screen_penalties.py`, `premios.py`) - de propósito, é o
padrão do projeto. Mas um poller em segundo plano não pode chamar essas
rotas: ele precisa perguntar "tem algo novo?" sem consumir o "não visto" antes
da pessoa abrir a tela de verdade. Por isso este router só conta - nunca
importa nada de `app/visto.py`.
"""

from fastapi import APIRouter
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession
from app.models import EarnedReward, Kind, Role, ScreenPenalty, Trombadice
from app.periodo import hoje_local
from app.schemas import UnseenCounts

router = APIRouter(prefix="/api/unseen", tags=["unseen"])


@router.get("", response_model=UnseenCounts)
def unseen(current_user: CurrentUser, db: DbSession) -> UnseenCounts:
    if current_user.role is Role.ADMIN:
        return UnseenCounts()

    trombadices_novas = db.scalar(
        select(func.count())
        .select_from(Trombadice)
        .where(
            Trombadice.child_id == current_user.id,
            Trombadice.seen_at.is_(None),
            Trombadice.kind == Kind.TROMBADICE,
        )
    )
    # Só os de hoje, que são os únicos que a tela dele mostra: avisar de um
    # desconto que ele não tem onde abrir seria notificação sem tela.
    descontos_novos = db.scalar(
        select(func.count())
        .select_from(ScreenPenalty)
        .where(
            ScreenPenalty.child_id == current_user.id,
            ScreenPenalty.day == hoje_local(),
            ScreenPenalty.forgiven_at.is_(None),
            ScreenPenalty.seen_at.is_(None),
        )
    )
    # Só conta o que já foi gravado: o poller não grava prêmio (não escreve
    # nada), então o aviso sai na passada seguinte a alguém abrir a tela - ou
    # o pai abrir o Hoje dele.
    premios_novos = db.scalar(
        select(func.count())
        .select_from(EarnedReward)
        .where(
            EarnedReward.child_id == current_user.id,
            EarnedReward.seen_at.is_(None),
            EarnedReward.canceled_at.is_(None),
        )
    )
    return UnseenCounts(
        trombadices_novas=trombadices_novas or 0,
        descontos_novos=descontos_novos or 0,
        premios_novos=premios_novos or 0,
    )
