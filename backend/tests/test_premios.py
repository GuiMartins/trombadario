"""Os prêmios dos Combinados: progresso, prêmio gravado e bônus no fim de semana.

As contas de calendário puras (`sabado_do_premio`, `bonus_do_dia`) usam datas
fixas de propósito - o dia da semana é o que se testa. O resto é relativo a
hoje, pra não ficar vermelho na virada do mês.
"""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.desconto import saldo_do_dia
from app.models import EarnedReward, ScreenPenalty, ScreenRules, Trombadice, User
from app.periodo import hoje_local
from app.premios import bonus_do_dia, progresso, registrar_premios, sabado_do_premio
from tests.conftest import as_admin, as_child

HOJE = hoje_local()


def tipo(client: TestClient, nome: str = "Roubar comida", **premio) -> int:
    corpo = {"name": nome, "first_minutes": 60, "reward_weeks": 1, "reward_minutes": 60, **premio}
    resposta = client.post("/api/trombadice-categories", headers=as_admin(client), json=corpo)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def regra(db: Session, child: User, since: date, **campos) -> ScreenRules:
    regras = ScreenRules(
        child_id=child.id,
        game_minutes=120,
        phone_minutes=120,
        weekend_bonus_cap=180,
        since=since,
        **campos,
    )
    db.add(regras)
    db.commit()
    return regras


def besteira(db: Session, admin: User, child: User, category_id: int | None, dia: date) -> None:
    db.add(
        Trombadice(
            title="x",
            child_id=child.id,
            author_id=admin.id,
            category_id=category_id,
            occurred_at=datetime(dia.year, dia.month, dia.day, 15, tzinfo=UTC),
        )
    )
    db.commit()


def premio(minutos: int, dia: date) -> EarnedReward:
    return EarnedReward(child_id=1, origin="tipo:1", reached_on=dia, weeks=1, minutes=minutos)


# --------------------------------------------------------------------------
# Progresso.
# --------------------------------------------------------------------------


def test_uma_semana_limpa_e_um_premio(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client)
    regra(db, child, since=HOJE - timedelta(days=10))

    (p,) = progresso(db, child.id, HOJE)

    assert p.reached == [HOJE - timedelta(days=3)]
    assert p.next_on == HOJE + timedelta(days=4)
    assert (p.days_clean, p.days_left) == (10, 4)


def test_fazer_de_novo_zera_o_progresso(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=30))
    besteira(db, admin, child, id_tipo, HOJE - timedelta(days=3))

    (p,) = progresso(db, child.id, HOJE)

    assert p.clean_since == HOJE - timedelta(days=2)
    assert p.days_left == 5


def test_semana_limpa_antes_da_ultima_vez_continua_valendo(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """Ninguém abriu o app na semana limpa e depois veio a besteira: o prêmio
    daquela semana foi ganho do mesmo jeito."""
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=20))
    besteira(db, admin, child, id_tipo, HOJE - timedelta(days=10))

    (p,) = progresso(db, child.id, HOJE)

    assert p.reached == [HOJE - timedelta(days=13), HOJE - timedelta(days=2)]
    assert p.clean_since == HOJE - timedelta(days=9)
    assert p.days_left == 5


def test_tipo_pausado_nao_tem_progresso_nem_ganha(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    # Férias: "Aprontar na escola" pausado não pode render prêmio de graça.
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=30))
    pausa = client.patch(
        f"/api/trombadice-categories/{id_tipo}", headers=as_admin(client), json={"is_active": False}
    )
    assert pausa.status_code == 200

    assert progresso(db, child.id, HOJE) == []
    assert registrar_premios(db, child.id, HOJE) == []


def test_retomar_recomeca_a_contagem_do_dia_da_volta(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    # Voltar das férias não despeja os prêmios das semanas pausadas.
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=30))
    for ativo in (False, True):
        client.patch(
            f"/api/trombadice-categories/{id_tipo}",
            headers=as_admin(client),
            json={"is_active": ativo},
        )

    (p,) = progresso(db, child.id, HOJE)

    assert p.clean_since == hoje_local()
    assert p.reached == []
    assert p.days_left == 7


def test_mexer_no_tipo_ativo_nao_reinicia_a_contagem(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=10))
    client.patch(
        f"/api/trombadice-categories/{id_tipo}",
        headers=as_admin(client),
        json={"is_active": True, "reward_minutes": 90},
    )

    (p,) = progresso(db, child.id, HOJE)

    assert p.reached == [HOJE - timedelta(days=3)]


def test_besteira_hoje_nao_conta_hoje_como_limpo(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=3))
    besteira(db, admin, child, id_tipo, HOJE)

    (p,) = progresso(db, child.id, HOJE)

    assert (p.clean_since, p.days_clean, p.days_left) == (HOJE + timedelta(days=1), 0, 8)
    assert p.reached == []


def test_premio_geral_conta_qualquer_besteira(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client)
    outro = tipo(client, "Malcriação", reward_weeks=0, reward_minutes=0)
    client.post(
        "/api/general-rewards", headers=as_admin(client), json={"weeks": 2, "minutes": 60}
    )
    regra(db, child, since=HOJE - timedelta(days=30))
    besteira(db, admin, child, outro, HOJE - timedelta(days=1))

    por_origem = {p.meta.origin.split(":")[0]: p for p in progresso(db, child.id, HOJE)}

    assert por_origem["tipo"].days_clean == 30
    assert por_origem["geral"].clean_since == HOJE


def test_besteira_de_antes_dos_combinados_nao_conta(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=5))
    besteira(db, admin, child, id_tipo, HOJE - timedelta(days=9))

    (p,) = progresso(db, child.id, HOJE)

    assert p.clean_since == HOJE - timedelta(days=5)


def test_sem_regra_de_tela_nao_ha_progresso(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client)

    assert progresso(db, child.id, HOJE) == []


def test_premio_gravado_e_idempotente_e_nao_volta_atras(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = tipo(client)
    regra(db, child, since=HOJE - timedelta(days=8))

    registrar_premios(db, child.id, HOJE)
    registrar_premios(db, child.id, HOJE)
    assert db.query(EarnedReward).count() == 1

    # Anotada depois, com data de antes do prêmio: ele já foi dado.
    besteira(db, admin, child, id_tipo, HOJE - timedelta(days=4))
    registrar_premios(db, child.id, HOJE)

    ganho = db.query(EarnedReward).one()
    assert (ganho.minutes, ganho.name, ganho.weeks) == (60, "Roubar comida", 1)


# --------------------------------------------------------------------------
# Bônus no fim de semana.
# --------------------------------------------------------------------------


def test_sabado_do_premio() -> None:
    quarta, sabado, domingo = date(2026, 12, 9), date(2026, 12, 12), date(2026, 12, 13)

    assert sabado_do_premio(quarta) == sabado
    assert sabado_do_premio(sabado) == sabado
    assert sabado_do_premio(domingo) == sabado
    assert sabado_do_premio(date(2026, 12, 14)) == date(2026, 12, 19)


def test_bonus_respeita_o_teto_e_sobra_vai_pro_domingo() -> None:
    regras = ScreenRules(weekend_bonus_cap=180)
    ganhos = [premio(120, date(2026, 12, 9)), premio(120, date(2026, 12, 10))]

    assert bonus_do_dia(ganhos, regras, date(2026, 12, 11)) == 0
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 12)) == 180
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 13)) == 60
    # Nada se perde: zerou no domingo, então o seguinte não herda nada.
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 19)) == 0


def test_bonus_que_nao_coube_vai_pro_fim_de_semana_seguinte() -> None:
    regras = ScreenRules(weekend_bonus_cap=120)
    ganhos = [premio(60, date(2026, 12, 9)) for _ in range(5)]  # 5h

    assert bonus_do_dia(ganhos, regras, date(2026, 12, 12)) == 120
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 13)) == 120
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 14)) == 0  # segunda
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 19)) == 60
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 20)) == 0


def test_premio_novo_entra_junto_com_o_que_sobrou() -> None:
    regras = ScreenRules(weekend_bonus_cap=120)
    ganhos = [premio(180, date(2026, 12, 9)), premio(60, date(2026, 12, 16))]

    assert bonus_do_dia(ganhos, regras, date(2026, 12, 12)) == 120
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 13)) == 60
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 19)) == 60


def test_premio_de_domingo_so_vale_no_domingo() -> None:
    regras = ScreenRules(weekend_bonus_cap=0)
    ganhos = [premio(60, date(2026, 12, 13))]

    assert bonus_do_dia(ganhos, regras, date(2026, 12, 12)) == 0
    assert bonus_do_dia(ganhos, regras, date(2026, 12, 13)) == 60


def test_premio_anulado_nao_da_bonus() -> None:
    anulado = premio(60, date(2026, 12, 9))
    anulado.canceled_at = datetime.now(UTC)

    assert bonus_do_dia([anulado], ScreenRules(weekend_bonus_cap=0), date(2026, 12, 12)) == 0


def test_desconto_come_o_bonus_por_ultimo(db: Session, admin: User, child: User) -> None:
    sabado = sabado_do_premio(HOJE + timedelta(days=1))
    regra(db, child, since=HOJE - timedelta(days=30))
    db.add(
        EarnedReward(
            child_id=child.id, origin="geral:1", reached_on=sabado, weeks=1, minutes=60
        )
    )
    t = Trombadice(title="x", child_id=child.id, author_id=admin.id, occurred_at=datetime.now(UTC))
    db.add(t)
    db.flush()
    db.add(
        ScreenPenalty(
            child_id=child.id, trombadice_id=t.id, minutes=250, day=sabado, author_id=admin.id
        )
    )
    db.commit()

    saldo = saldo_do_dia(db, child.id, sabado)

    assert saldo.bonus == 60
    assert (saldo.game_left, saldo.phone_left, saldo.bonus_left) == (0, 0, 50)


# --------------------------------------------------------------------------
# API.
# --------------------------------------------------------------------------


def test_filho_ve_o_proprio_progresso_e_o_ganho_fica_visto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client)
    regra(db, child, since=HOJE - timedelta(days=8))

    assert client.get("/api/unseen", headers=as_child(client)).json()["premios_novos"] == 0
    registrar_premios(db, child.id, HOJE)
    assert client.get("/api/unseen", headers=as_child(client)).json()["premios_novos"] == 1

    resposta = client.get("/api/premios", headers=as_child(client), params={"child_id": 999})

    assert resposta.status_code == 200, resposta.text
    dados = resposta.json()
    assert dados["child_id"] == child.id
    assert dados["progress"][0]["days_left"] == 6
    assert dados["earned"][0]["minutes"] == 60
    assert client.get("/api/unseen", headers=as_child(client)).json()["premios_novos"] == 0


def test_pai_entrega_e_anula_e_desfaz(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client, reward_minutes=0, reward_text="Escolhe o iFood")
    regra(db, child, since=HOJE - timedelta(days=8))
    (ganho,) = client.get(
        "/api/premios", headers=as_admin(client), params={"child_id": child.id}
    ).json()["earned"]
    url = f"/api/earned-rewards/{ganho['id']}"

    entregue = client.patch(url, headers=as_admin(client), json={"delivered": True}).json()
    assert entregue["delivered_at"] is not None
    assert client.patch(url, headers=as_admin(client), json={"delivered": False}).json()[
        "delivered_at"
    ] is None

    anulado = client.patch(url, headers=as_admin(client), json={"canceled": True}).json()
    assert anulado["canceled_at"] is not None
    # Anulado continua gravado: apagar faria a próxima leitura gravar de novo.
    client.get("/api/premios", headers=as_admin(client), params={"child_id": child.id})
    assert db.query(EarnedReward).count() == 1


def test_filho_nao_entrega_nem_anula(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    tipo(client)
    regra(db, child, since=HOJE - timedelta(days=8))
    registrar_premios(db, child.id, HOJE)
    ganho = db.query(EarnedReward).one()

    resposta = client.patch(
        f"/api/earned-rewards/{ganho.id}", headers=as_child(client), json={"delivered": True}
    )

    assert resposta.status_code == 403


def test_hoje_traz_o_bonus_dos_premios(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """`/api/hoje` grava os prêmios antes de calcular, senão o bônus de hoje só
    apareceria depois de alguém abrir a lista de prêmios."""
    tipo(client)
    regra(db, child, since=HOJE - timedelta(days=8))

    client.get("/api/hoje", headers=as_child(client))

    assert db.query(EarnedReward).count() == 1


def test_regra_sem_data_vale_a_partir_de_hoje(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    corpo = {
        "phone_minutes": 120,
        "game_minutes": 120,
        "deduct_order": "game",
        "carry_over": True,
        "carry_max_days": 3,
        "weekend_bonus_cap": 180,
        "since": None,
    }

    resposta = client.put(f"/api/screen-rules/{child.id}", headers=as_admin(client), json=corpo)

    assert resposta.json()["since"] == HOJE.isoformat()
