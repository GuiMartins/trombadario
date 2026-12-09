"""Carrega os Combinados de um arquivo JSON: tipos, regra de tela e prêmios gerais.

    python -m app.importar_combinados combinados.json

É o caminho de entrada da folha que a casa já tinha impresso, rodado uma vez à
mão (`docker exec`). **Não é migration de propósito**: migration que decide as
regras de uma casa estaria decidindo pela casa dos outros.

Rodar de novo é seguro: tipo com o mesmo nome é atualizado (e reativado), não
duplicado; os prêmios gerais são trocados pela lista do arquivo; a regra de tela
do filho é sobrescrita. Com `"desativar_outros": true`, os tipos que não estão
no arquivo são **desativados**, nunca apagados - anotação antiga continua
nomeada pelo tipo dela.

Formato:

    {
      "filho": "paulo",                       # username ou nome de exibição
      "tela": {"phone_minutes": 120, "game_minutes": 120, "deduct_order": "game",
               "carry_over": true, "carry_max_days": 3,
               "weekend_bonus_cap": 180, "since": "2026-11-18"},
      "tipos": [{"name": "Mentir", "first_minutes": 120, "step_minutes": 60,
                 "steps": 3, "cap_minutes": 240, "reset_days": 7,
                 "reward_weeks": 2, "reward_minutes": 0,
                 "reward_text": "Escolhe o iFood"}],
      "premios_gerais": [{"weeks": 1, "minutes": 60, "text": ""}],
      "desativar_outros": true
    }
"""

import json
import sys
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import GeneralReward, Role, ScreenRules, TrombadiceCategory, User
from app.periodo import hoje_local
from app.schemas import GeneralRewardCreate, ScreenRulesIn, TrombadiceCategoryCreate


class Arquivo(BaseModel):
    filho: str
    tela: ScreenRulesIn
    tipos: list[TrombadiceCategoryCreate]
    premios_gerais: list[GeneralRewardCreate] = []
    desativar_outros: bool = False


CAMPOS_DO_TIPO = (
    "first_minutes", "step_minutes", "steps", "cap_minutes", "reset_days",
    "reward_weeks", "reward_minutes", "reward_text",
)  # fmt: skip


def importar(db: Session, dados: Arquivo) -> list[str]:
    """Aplica o arquivo e devolve o que foi feito, uma linha por ação."""
    feito: list[str] = []
    filho = db.scalar(
        select(User).where(
            User.role == Role.CHILD,
            or_(
                func.lower(User.username) == dados.filho.lower(),
                func.lower(User.display_name) == dados.filho.lower(),
            ),
        )
    )
    if filho is None:
        raise SystemExit(f"Filho '{dados.filho}' não encontrado")

    for tipo in dados.tipos:
        if tipo.first_minutes and tipo.cap_minutes and tipo.cap_minutes < tipo.first_minutes:
            raise SystemExit(f"{tipo.name}: o teto é menor que a 1ª vez")

    nomes = set()
    for posicao, tipo in enumerate(dados.tipos):
        nome = tipo.name.strip()
        nomes.add(nome.lower())
        linha = db.scalar(
            select(TrombadiceCategory).where(func.lower(TrombadiceCategory.name) == nome.lower())
        )
        if linha is None:
            linha = TrombadiceCategory(name=nome)
            db.add(linha)
            feito.append(f"criado: {nome}")
        else:
            feito.append(f"atualizado: {nome}")
        linha.position = posicao
        if linha.is_active is False:
            linha.active_since = hoje_local()
        linha.is_active = True
        for campo in CAMPOS_DO_TIPO:
            setattr(linha, campo, getattr(tipo, campo))
        linha.reward_text = tipo.reward_text.strip()

    if dados.desativar_outros:
        # Os que saem vão para depois dos do arquivo: com as posições antigas
        # eles ficariam intercalados com os novos na lista do pai.
        fora = [
            linha
            for linha in db.scalars(
                select(TrombadiceCategory).order_by(
                    TrombadiceCategory.position, TrombadiceCategory.name
                )
            )
            if linha.name.lower() not in nomes
        ]
        for deslocamento, linha in enumerate(fora):
            linha.position = len(dados.tipos) + deslocamento
            if linha.is_active:
                linha.is_active = False
                feito.append(f"desativado: {linha.name}")

    regras = db.get(ScreenRules, filho.id)
    if regras is None:
        regras = ScreenRules(child_id=filho.id)
        db.add(regras)
    for campo, valor in dados.tela.model_dump().items():
        setattr(regras, campo, valor)
    regras.since = dados.tela.since or hoje_local()
    feito.append(f"regra de tela: {filho.display_name}")

    db.execute(delete(GeneralReward))
    for posicao, premio in enumerate(dados.premios_gerais):
        db.add(
            GeneralReward(
                weeks=premio.weeks, minutes=premio.minutes, text=premio.text.strip(),
                position=posicao,
            )
        )
    feito.append(f"prêmios gerais: {len(dados.premios_gerais)}")

    db.commit()
    return feito


def main(argv: list[str]) -> None:
    if len(argv) != 2:
        raise SystemExit("uso: python -m app.importar_combinados arquivo.json")
    dados = Arquivo.model_validate(json.loads(Path(argv[1]).read_text(encoding="utf-8")))
    with SessionLocal() as db:
        for linha in importar(db, dados):
            print(linha)


if __name__ == "__main__":
    main(sys.argv)
