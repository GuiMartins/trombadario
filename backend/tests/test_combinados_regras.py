"""Os Combinados no cadastro: a escada de minutos e o prêmio no tipo, a regra de
tela do filho, os prêmios gerais e o import da folha que a casa já tinha."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.combinados import como_funciona, escada, fmt_minutos, minutos_da_vez
from app.importar_combinados import Arquivo, importar
from app.models import GeneralReward, ScreenRules, TrombadiceCategory, User
from tests.conftest import as_admin, as_child


def _tipo(**campos) -> TrombadiceCategory:
    base = {
        "name": "Mentir", "first_minutes": 120, "step_minutes": 60, "steps": 3,
        "cap_minutes": 240, "reset_days": 7, "reward_weeks": 0, "reward_minutes": 0,
        "reward_text": "",
    }  # fmt: skip
    return TrombadiceCategory(**{**base, **campos})


# --------------------------------------------------------------------------
# A escada
# --------------------------------------------------------------------------


def test_escada_da_folha() -> None:
    assert escada(_tipo()) == [120, 180, 240]
    assert escada(_tipo(first_minutes=90)) == [90, 150, 210]
    assert escada(_tipo(first_minutes=30, step_minutes=30)) == [30, 60, 90]


def test_a_partir_do_ultimo_degrau_para_de_crescer() -> None:
    tipo = _tipo(first_minutes=60)
    assert minutos_da_vez(tipo, 3) == 180
    assert minutos_da_vez(tipo, 9) == 180


def test_teto_corta_o_degrau() -> None:
    assert escada(_tipo(first_minutes=180)) == [180, 240, 240]


def test_sem_teto_e_zero() -> None:
    assert escada(_tipo(first_minutes=200, cap_minutes=0)) == [200, 260, 320]


def test_tipo_sem_minutos_nao_desconta() -> None:
    assert escada(_tipo(first_minutes=0)) == []
    assert minutos_da_vez(_tipo(first_minutes=0), 2) == 0


@pytest.mark.parametrize(
    ("minutos", "texto"), [(30, "30min"), (60, "1h"), (90, "1h30"), (210, "3h30")]
)
def test_formato_curto(minutos: int, texto: str) -> None:
    assert fmt_minutos(minutos) == texto


def test_como_funciona_da_folha_impressa() -> None:
    """O texto que a folha de 06/12 imprimiu, refeito das regras cadastradas."""
    tipos = [
        _tipo(name="Roubar comida", first_minutes=60),
        _tipo(name="Mentir"),
        _tipo(name="Infernizar a noite", first_minutes=30, step_minutes=30),
        _tipo(name="Perturbar os gatos", first_minutes=30, step_minutes=30),
    ]
    regras = ScreenRules(
        phone_minutes=120, game_minutes=120, deduct_order="game", carry_over=True,
        carry_max_days=3, weekend_bonus_cap=180,
    )  # fmt: skip

    assert como_funciona(tipos, regras) == [
        "Cada vez que repetir, o castigo aumenta 1h, até no máximo 4h. A contagem zera "
        "depois de 1 semana sem repetir. Em Infernizar a noite e Perturbar os gatos, o "
        "castigo aumenta 30min.",
        "O castigo sai primeiro do videogame; quando acabar, do celular.",
        "Se o castigo for maior que o tempo que sobrou no dia, o resto sai do dia seguinte "
        "(no máximo 3 dias seguidos sem tela).",
        "O tempo ganho vale no fim de semana, até +3h por dia; o que não couber fica pro"
        " fim de semana seguinte.",
    ]


# --------------------------------------------------------------------------
# Os campos no tipo, pela API
# --------------------------------------------------------------------------


def test_tipo_com_escada_e_premio(client: TestClient, admin: User) -> None:
    resposta = client.post(
        "/api/trombadice-categories",
        headers=as_admin(client),
        json={
            "name": "Perturbar os gatos", "first_minutes": 30, "step_minutes": 30,
            "steps": 3, "cap_minutes": 240, "reward_weeks": 1, "reward_minutes": 30,
        },  # fmt: skip
    )

    assert resposta.status_code == 201, resposta.text
    corpo = resposta.json()
    assert corpo["ladder"] == [30, 60, 90]
    assert corpo["reward_weeks"] == 1
    assert corpo["reward_minutes"] == 30


def test_teto_menor_que_a_primeira_vez_e_recusado(client: TestClient, admin: User) -> None:
    resposta = client.post(
        "/api/trombadice-categories",
        headers=as_admin(client),
        json={"name": "Birra", "first_minutes": 120, "cap_minutes": 60},
    )
    assert resposta.status_code == 400


def test_corrigir_so_o_teto_confere_contra_a_primeira_vez(client: TestClient, admin: User) -> None:
    criado = client.post(
        "/api/trombadice-categories",
        headers=as_admin(client),
        json={"name": "Birra", "first_minutes": 120},
    ).json()

    resposta = client.patch(
        f"/api/trombadice-categories/{criado['id']}",
        headers=as_admin(client),
        json={"cap_minutes": 60},
    )
    assert resposta.status_code == 400


def test_filho_nao_cadastra_regra(client: TestClient, admin: User, child: User) -> None:
    resposta = client.post(
        "/api/trombadice-categories",
        headers=as_child(client),
        json={"name": "Nada", "first_minutes": 0},
    )
    assert resposta.status_code == 403


# --------------------------------------------------------------------------
# Regra de tela do filho
# --------------------------------------------------------------------------

REGRA = {
    "phone_minutes": 120, "game_minutes": 120, "deduct_order": "game", "carry_over": True,
    "carry_max_days": 3, "weekend_bonus_cap": 180, "since": "2026-11-18",
}  # fmt: skip


def test_regra_nao_cadastrada_vem_vazia(client: TestClient, admin: User, child: User) -> None:
    corpo = client.get(f"/api/screen-rules/{child.id}", headers=as_admin(client)).json()
    assert corpo["configured"] is False
    assert corpo["phone_minutes"] == 0


def test_pai_grava_e_le_a_regra(client: TestClient, admin: User, child: User) -> None:
    resposta = client.put(f"/api/screen-rules/{child.id}", headers=as_admin(client), json=REGRA)
    assert resposta.status_code == 200, resposta.text

    corpo = client.get(f"/api/screen-rules/{child.id}", headers=as_admin(client)).json()
    assert corpo["configured"] is True
    assert corpo["game_minutes"] == 120
    assert corpo["since"] == "2026-11-18"


def test_filho_le_a_propria_regra_e_nao_a_do_irmao(
    client: TestClient, admin: User, child: User, other_child: User
) -> None:
    client.put(f"/api/screen-rules/{child.id}", headers=as_admin(client), json=REGRA)
    client.put(f"/api/screen-rules/{other_child.id}", headers=as_admin(client), json=REGRA)

    assert client.get(f"/api/screen-rules/{child.id}", headers=as_child(client)).status_code == 200
    irmao = client.get(f"/api/screen-rules/{other_child.id}", headers=as_child(client))
    assert irmao.status_code == 404


def test_filho_nao_muda_a_propria_regra(client: TestClient, admin: User, child: User) -> None:
    resposta = client.put(
        f"/api/screen-rules/{child.id}", headers=as_child(client), json={**REGRA, "game_minutes": 999}
    )
    assert resposta.status_code == 403


def test_regra_so_existe_pra_conta_de_filho(client: TestClient, admin: User) -> None:
    resposta = client.put(f"/api/screen-rules/{admin.id}", headers=as_admin(client), json=REGRA)
    assert resposta.status_code == 404


# --------------------------------------------------------------------------
# Prêmios gerais
# --------------------------------------------------------------------------


def test_premio_geral_crud(client: TestClient, admin: User, child: User) -> None:
    criado = client.post(
        "/api/general-rewards", headers=as_admin(client), json={"weeks": 1, "minutes": 60}
    )
    assert criado.status_code == 201, criado.text
    premio_id = criado.json()["id"]

    # O filho lê (é o que ele está perseguindo), não mexe.
    assert len(client.get("/api/general-rewards", headers=as_child(client)).json()) == 1
    assert (
        client.patch(
            f"/api/general-rewards/{premio_id}", headers=as_child(client), json={"minutes": 999}
        ).status_code
        == 403
    )

    corrigido = client.patch(
        f"/api/general-rewards/{premio_id}", headers=as_admin(client), json={"weeks": 2}
    )
    assert corrigido.json()["weeks"] == 2

    apagado = client.delete(f"/api/general-rewards/{premio_id}", headers=as_admin(client))
    assert apagado.status_code == 204


def test_premio_geral_vazio_e_recusado(client: TestClient, admin: User) -> None:
    resposta = client.post(
        "/api/general-rewards", headers=as_admin(client), json={"weeks": 1, "minutes": 0}
    )
    assert resposta.status_code == 400


# --------------------------------------------------------------------------
# Import
# --------------------------------------------------------------------------

ARQUIVO = {
    "filho": "Joao",
    "tela": REGRA,
    "tipos": [
        {"name": "Mentir", "first_minutes": 120, "step_minutes": 60, "steps": 3,
         "cap_minutes": 240, "reward_weeks": 2, "reward_text": "Escolhe o iFood"},
        {"name": "Perturbar os gatos", "first_minutes": 30, "step_minutes": 30, "steps": 3,
         "cap_minutes": 240, "reward_weeks": 1, "reward_minutes": 30},
    ],
    "premios_gerais": [{"weeks": 1, "minutes": 60}],
    "desativar_outros": True,
}  # fmt: skip


def test_import_cria_tipos_regra_e_premios(db: Session, admin: User, child: User) -> None:
    antigos = list(db.scalars(select(TrombadiceCategory.name)))

    importar(db, Arquivo.model_validate(ARQUIVO))

    ativos = list(
        db.scalars(
            select(TrombadiceCategory.name)
            .where(TrombadiceCategory.is_active)
            .order_by(TrombadiceCategory.position)
        )
    )
    assert ativos == ["Mentir", "Perturbar os gatos"]
    # Os antigos continuam lá, desativados: anotação velha segue nomeada.
    for nome in antigos:
        assert db.scalar(select(TrombadiceCategory).where(TrombadiceCategory.name == nome))
    regra = db.get(ScreenRules, child.id)
    assert regra is not None and regra.since == date(2026, 11, 18)
    assert [p.minutes for p in db.scalars(select(GeneralReward))] == [60]


def test_import_de_novo_nao_duplica(db: Session, admin: User, child: User) -> None:
    importar(db, Arquivo.model_validate(ARQUIVO))
    importar(db, Arquivo.model_validate(ARQUIVO))

    nomes = list(db.scalars(select(TrombadiceCategory.name).where(TrombadiceCategory.is_active)))
    assert sorted(nomes) == ["Mentir", "Perturbar os gatos"]
    assert len(list(db.scalars(select(GeneralReward)))) == 1


def test_import_recusa_filho_que_nao_existe(db: Session, admin: User) -> None:
    with pytest.raises(SystemExit):
        importar(db, Arquivo.model_validate({**ARQUIVO, "filho": "ninguem"}))


def test_painel_mostra_combinados_e_folha(client: TestClient, db: Session, admin: User, child: User) -> None:
    importar(db, Arquivo.model_validate(ARQUIVO))
    client.post("/login", data={"username": "pai", "password": "senha-do-pai"})

    pagina = client.get("/combinados")
    assert pagina.status_code == 200
    assert "Perturbar os gatos" in pagina.text

    folha = client.get(f"/combinados/folha?child_id={child.id}")
    assert folha.status_code == 200
    assert "Combinados do Joao" in folha.text
    assert "−30min" in folha.text
    assert "Escolhe o iFood" in folha.text
