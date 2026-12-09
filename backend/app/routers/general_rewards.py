"""Prêmios gerais: semanas sem **nenhuma** besteira ("1 semana sem nenhuma
besteira: +1h"). Lista da casa toda, como os tipos: ler é dos dois papéis, mexer
é do pai."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.deps import AdminUser, CurrentUser, DbSession
from app.models import GeneralReward
from app.schemas import GeneralRewardCreate, GeneralRewardOut, GeneralRewardUpdate

router = APIRouter(prefix="/api/general-rewards", tags=["general-rewards"])

ORDEM = (GeneralReward.position, GeneralReward.weeks, GeneralReward.id)


def _sem_conteudo(minutos: int, texto: str) -> None:
    """Prêmio sem minutos e sem texto não premia nada - seria uma linha vazia na
    folha impressa."""
    if minutos <= 0 and not texto.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Diga o que ele ganha: minutos de tela, um texto ou os dois",
        )


def _get_or_404(db: DbSession, reward_id: int) -> GeneralReward:
    premio = db.get(GeneralReward, reward_id)
    if premio is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prêmio não encontrado")
    return premio


@router.get("", response_model=list[GeneralRewardOut])
def list_general_rewards(current_user: CurrentUser, db: DbSession) -> list[GeneralReward]:
    return list(db.scalars(select(GeneralReward).order_by(*ORDEM)))


@router.post("", response_model=GeneralRewardOut, status_code=status.HTTP_201_CREATED)
def create_general_reward(
    payload: GeneralRewardCreate, admin: AdminUser, db: DbSession
) -> GeneralReward:
    _sem_conteudo(payload.minutes, payload.text)
    posicao = payload.position
    if posicao is None:
        ultima = db.scalar(select(func.max(GeneralReward.position)))
        posicao = 0 if ultima is None else ultima + 1
    premio = GeneralReward(
        weeks=payload.weeks, minutes=payload.minutes, text=payload.text.strip(), position=posicao
    )
    db.add(premio)
    db.commit()
    db.refresh(premio)
    return premio


@router.patch("/{reward_id}", response_model=GeneralRewardOut)
def update_general_reward(
    reward_id: int, payload: GeneralRewardUpdate, admin: AdminUser, db: DbSession
) -> GeneralReward:
    premio = _get_or_404(db, reward_id)
    data = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None}
    if "text" in data:
        data["text"] = data["text"].strip()
    _sem_conteudo(data.get("minutes", premio.minutes), data.get("text", premio.text))
    for campo, valor in data.items():
        setattr(premio, campo, valor)
    db.commit()
    db.refresh(premio)
    return premio


@router.delete("/{reward_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_general_reward(reward_id: int, admin: AdminUser, db: DbSession) -> None:
    db.delete(_get_or_404(db, reward_id))
    db.commit()
