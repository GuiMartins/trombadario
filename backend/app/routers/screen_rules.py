"""A regra de tela de cada filho: quanto ele tem por dia e como o desconto anda.

Escrever é do pai. Ler é do pai e do próprio filho - é a regra que vai na tela
"Hoje" dele -, nunca a do irmão: o filho tem o APK na mão, então quem corta é
aqui, não a UI.
"""

from fastapi import APIRouter, HTTPException, status

from app.deps import AdminUser, CurrentUser, DbSession
from app.models import Role, ScreenRules, User
from app.periodo import hoje_local
from app.schemas import ScreenRulesIn, ScreenRulesOut

router = APIRouter(prefix="/api/screen-rules", tags=["screen-rules"])


def _filho_ou_404(db: DbSession, child_id: int) -> User:
    filho = db.get(User, child_id)
    if filho is None or filho.role is not Role.CHILD:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Filho não encontrado")
    return filho


def saida(child_id: int, regras: ScreenRules | None) -> ScreenRulesOut:
    if regras is None:
        return ScreenRulesOut(child_id=child_id, configured=False)
    return ScreenRulesOut.model_validate(regras)


@router.get("/{child_id}", response_model=ScreenRulesOut)
def get_screen_rules(child_id: int, current_user: CurrentUser, db: DbSession) -> ScreenRulesOut:
    if current_user.role is not Role.ADMIN and current_user.id != child_id:
        # 404 e não 403: dizer "proibido" confirmaria que o id é de alguém.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Filho não encontrado")
    _filho_ou_404(db, child_id)
    return saida(child_id, db.get(ScreenRules, child_id))


@router.put("/{child_id}", response_model=ScreenRulesOut)
def put_screen_rules(
    child_id: int, payload: ScreenRulesIn, admin: AdminUser, db: DbSession
) -> ScreenRulesOut:
    _filho_ou_404(db, child_id)
    regras = db.get(ScreenRules, child_id)
    if regras is None:
        regras = ScreenRules(child_id=child_id)
        db.add(regras)
    for campo, valor in payload.model_dump().items():
        setattr(regras, campo, valor)
    # Em branco vale a partir de hoje, e não "desde sempre": o prêmio conta
    # semanas limpas a partir daqui, e sem um começo não haveria de onde contar
    # - ou contaria desde a criação da conta e despejaria meses de prêmio.
    regras.since = payload.since or hoje_local()
    db.commit()
    db.refresh(regras)
    return saida(child_id, regras)
