"""A besteira custa minutos de tela: a vez, o desconto gravado e o saldo do dia.

O que se testa aqui é a conta (`app/desconto.py`) e o fato de que registrar a
anotação **já grava o desconto**, no tamanho certo. Era o castigo em dias, que
o pai fazia no olho antes de virar regra do tipo.

Datas relativas a hoje, nunca fixas de calendário: teste com data fixa fica
vermelho na virada do mês, e já ficou.
"""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.desconto import saldo_do_dia
from app.models import Punishment, ScreenPenalty, ScreenRules, Trombadice, User
from app.periodo import hoje_local
from tests.conftest import as_admin, as_child

ESCADA = {"first_minutes": 60, "step_minutes": 60, "steps": 3, "cap_minutes": 240, "reset_days": 7}


def cria_tipo(client: TestClient, nome: str = "Mentir", **config) -> int:
    resposta = client.post(
        "/api/trombadice-categories",
        headers=as_admin(client),
        json={"name": nome, **(config or ESCADA)},
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def anota(client: TestClient, child_id: int, category_id: int, dias_atras: int = 0) -> dict:
    quando = datetime.now(UTC) - timedelta(days=dias_atras)
    resposta = client.post(
        "/api/trombadices",
        headers=as_admin(client),
        json={"child_id": child_id, "category_id": category_id, "occurred_at": quando.isoformat()},
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def descontos(client: TestClient, child_id: int) -> list[dict]:
    resposta = client.get(
        "/api/screen-penalties", headers=as_admin(client), params={"child_id": child_id}
    )
    assert resposta.status_code == 200, resposta.text
    return sorted(resposta.json(), key=lambda d: d["id"])


def regra(db: Session, child: User, **campos) -> ScreenRules:
    valores = {
        "game_minutes": 120,
        "phone_minutes": 120,
        "deduct_order": "game",
        "carry_over": True,
        "carry_max_days": 3,
        "weekend_bonus_cap": 180,
        **campos,
    }
    regras = ScreenRules(child_id=child.id, **valores)
    db.add(regras)
    db.commit()
    return regras


def desconto_em(db: Session, child: User, admin: User, dia: date, minutos: int) -> None:
    """Desconto gravado direto, pra testar o saldo sem depender da escada."""
    t = Trombadice(
        title="x",
        child_id=child.id,
        author_id=admin.id,
        occurred_at=datetime.now(UTC),
    )
    db.add(t)
    db.flush()
    db.add(
        ScreenPenalty(
            child_id=child.id, trombadice_id=t.id, minutes=minutos, day=dia, author_id=admin.id
        )
    )
    db.commit()


# --------------------------------------------------------------------------
# A vez e o desconto gravado.
# --------------------------------------------------------------------------


def test_anotar_grava_o_desconto(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client)

    trombadice = anota(client, child.id, id_tipo)

    (desconto,) = descontos(client, child.id)
    assert desconto["minutes"] == 60
    assert desconto["occurrence"] == 1
    assert desconto["trombadice_id"] == trombadice["id"]
    assert desconto["day"] == hoje_local().isoformat()
    assert desconto["title"] == "Mentir"


def test_repetir_sobe_a_escada_ate_o_ultimo_degrau(
    client: TestClient, admin: User, child: User
) -> None:
    """60, 120, 180 e então para: "3ª vez ou +"."""
    id_tipo = cria_tipo(client)
    for _ in range(4):
        anota(client, child.id, id_tipo)

    assert [d["minutes"] for d in descontos(client, child.id)] == [60, 120, 180, 180]
    assert [d["occurrence"] for d in descontos(client, child.id)] == [1, 2, 3, 4]


def test_teto_segura_o_degrau(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(
        client, first_minutes=120, step_minutes=120, steps=3, cap_minutes=200, reset_days=7
    )
    for _ in range(3):
        anota(client, child.id, id_tipo)

    assert [d["minutes"] for d in descontos(client, child.id)] == [120, 200, 200]


def test_sete_dias_sem_repetir_zera_a_contagem(
    client: TestClient, admin: User, child: User
) -> None:
    """Sete dias limpos no meio zeram; seis ainda contam."""
    id_tipo = cria_tipo(client)
    anota(client, child.id, id_tipo, dias_atras=15)
    anota(client, child.id, id_tipo, dias_atras=8)  # 6 dias limpos: 2ª vez
    anota(client, child.id, id_tipo, dias_atras=0)  # 7 dias limpos: zera

    assert [d["occurrence"] for d in descontos(client, child.id)] == [1, 2, 1]


def test_reset_zero_nunca_zera(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client, **{**ESCADA, "reset_days": 0})
    anota(client, child.id, id_tipo, dias_atras=60)
    anota(client, child.id, id_tipo)

    assert [d["occurrence"] for d in descontos(client, child.id)] == [1, 2]


def test_vez_e_por_tipo_e_por_filho(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    irmao = User(username="irmao", display_name="Irmão", role=child.role, password_hash="x")
    db.add(irmao)
    db.commit()
    mentir = cria_tipo(client)
    roubar = cria_tipo(client, "Roubar comida")
    anota(client, child.id, mentir)
    anota(client, child.id, roubar)
    anota(client, irmao.id, mentir)

    assert [d["occurrence"] for d in descontos(client, child.id)] == [1, 1]
    assert [d["occurrence"] for d in descontos(client, irmao.id)] == [1]


def test_anotacao_de_antes_dos_combinados_nao_conta(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = cria_tipo(client, **{**ESCADA, "reset_days": 0})
    anota(client, child.id, id_tipo, dias_atras=10)
    regra(db, child, since=hoje_local() - timedelta(days=5))

    anota(client, child.id, id_tipo)

    assert descontos(client, child.id)[-1]["occurrence"] == 1


def test_besteira_de_ontem_anotada_hoje_desconta_hoje(
    client: TestClient, admin: User, child: User
) -> None:
    """Se valesse no dia da besteira, ela não custaria nada: ontem já passou."""
    id_tipo = cria_tipo(client)

    anota(client, child.id, id_tipo, dias_atras=1)

    assert descontos(client, child.id)[0]["day"] == hoje_local().isoformat()


def test_tipo_sem_escada_nao_desconta(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client, first_minutes=0)

    anota(client, child.id, id_tipo)

    assert descontos(client, child.id) == []


def test_anotar_nao_gera_mais_castigo_em_dias(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    anota(client, child.id, cria_tipo(client))

    assert db.query(Punishment).count() == 0


def test_mudar_a_escada_nao_recalcula_o_que_foi_dado(
    client: TestClient, admin: User, child: User
) -> None:
    id_tipo = cria_tipo(client)
    anota(client, child.id, id_tipo)

    client.patch(
        f"/api/trombadice-categories/{id_tipo}",
        headers=as_admin(client),
        json={"first_minutes": 30},
    )

    assert descontos(client, child.id)[0]["minutes"] == 60


def test_apagar_a_anotacao_apaga_o_desconto(client: TestClient, admin: User, child: User) -> None:
    trombadice = anota(client, child.id, cria_tipo(client))

    apagou = client.delete(f"/api/trombadices/{trombadice['id']}", headers=as_admin(client))

    assert apagou.status_code == 204
    assert descontos(client, child.id) == []


def test_previsao_diz_o_que_a_anotacao_vai_custar(
    client: TestClient, admin: User, child: User
) -> None:
    id_tipo = cria_tipo(client)
    anota(client, child.id, id_tipo)

    tipos = client.get(
        "/api/trombadice-categories", headers=as_admin(client), params={"child_id": child.id}
    ).json()

    mentir = next(t for t in tipos if t["id"] == id_tipo)
    assert (mentir["previsao_minutos"], mentir["previsao_vez"]) == (120, 2)


def test_sem_child_id_a_previsao_e_nula(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client)

    tipos = client.get("/api/trombadice-categories", headers=as_admin(client)).json()

    assert next(t for t in tipos if t["id"] == id_tipo)["previsao_minutos"] is None


def test_filho_nao_recebe_previsao(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client)

    tipos = client.get(
        "/api/trombadice-categories", headers=as_child(client), params={"child_id": child.id}
    ).json()

    assert next(t for t in tipos if t["id"] == id_tipo)["previsao_minutos"] is None


# --------------------------------------------------------------------------
# Corrigir, perdoar, apagar - só o pai.
# --------------------------------------------------------------------------


def test_perdoar_e_desfazer(client: TestClient, admin: User, child: User) -> None:
    anota(client, child.id, cria_tipo(client))
    (desconto,) = descontos(client, child.id)

    perdoado = client.patch(
        f"/api/screen-penalties/{desconto['id']}", headers=as_admin(client), json={"forgiven": True}
    ).json()
    assert perdoado["forgiven_at"] is not None

    de_novo = client.patch(
        f"/api/screen-penalties/{desconto['id']}", headers=as_admin(client), json={"forgiven": True}
    ).json()
    assert de_novo["forgiven_at"] == perdoado["forgiven_at"]

    desfeito = client.patch(
        f"/api/screen-penalties/{desconto['id']}", headers=as_admin(client), json={"forgiven": False}
    ).json()
    assert desfeito["forgiven_at"] is None


def test_corrigir_minutos_e_dia(client: TestClient, admin: User, child: User) -> None:
    anota(client, child.id, cria_tipo(client))
    (desconto,) = descontos(client, child.id)
    ontem = (hoje_local() - timedelta(days=1)).isoformat()

    corrigido = client.patch(
        f"/api/screen-penalties/{desconto['id']}",
        headers=as_admin(client),
        json={"minutes": 45, "day": ontem},
    ).json()

    assert (corrigido["minutes"], corrigido["day"]) == (45, ontem)


def test_filho_nao_corrige_nem_apaga(client: TestClient, admin: User, child: User) -> None:
    anota(client, child.id, cria_tipo(client))
    (desconto,) = descontos(client, child.id)

    url = f"/api/screen-penalties/{desconto['id']}"
    assert client.patch(url, headers=as_child(client), json={"forgiven": True}).status_code == 403
    assert client.delete(url, headers=as_child(client)).status_code == 403


def test_apagar_o_desconto(client: TestClient, admin: User, child: User) -> None:
    anota(client, child.id, cria_tipo(client))
    (desconto,) = descontos(client, child.id)

    url = f"/api/screen-penalties/{desconto['id']}"
    assert client.delete(url, headers=as_admin(client)).status_code == 204
    assert descontos(client, child.id) == []


def test_filho_so_ve_os_de_hoje_que_valem(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    id_tipo = cria_tipo(client)
    anota(client, child.id, id_tipo)
    anota(client, child.id, id_tipo)
    primeiro, segundo = descontos(client, child.id)
    client.patch(
        f"/api/screen-penalties/{segundo['id']}", headers=as_admin(client), json={"forgiven": True}
    )
    desconto_em(db, child, admin, hoje_local() - timedelta(days=2), 30)

    vistos = client.get(
        "/api/screen-penalties",
        headers=as_child(client),
        params={"de": "2000-01-01", "child_id": 999},
    ).json()

    assert [d["id"] for d in vistos] == [primeiro["id"]]
    assert vistos[0]["seen_at"] is not None


# --------------------------------------------------------------------------
# O saldo do dia.
# --------------------------------------------------------------------------


def test_sem_desconto_o_saldo_e_o_dia_inteiro(db: Session, child: User) -> None:
    regra(db, child)

    saldo = saldo_do_dia(db, child.id, hoje_local())

    assert (saldo.game_left, saldo.phone_left, saldo.total_left) == (120, 120, 240)


def test_desconto_sai_primeiro_do_videogame(db: Session, admin: User, child: User) -> None:
    regra(db, child)
    desconto_em(db, child, admin, hoje_local(), 150)

    saldo = saldo_do_dia(db, child.id, hoje_local())

    assert (saldo.game_left, saldo.phone_left) == (0, 90)
    assert saldo.deducted_today == 150


def test_ordem_pelo_celular(db: Session, admin: User, child: User) -> None:
    regra(db, child, deduct_order="phone")
    desconto_em(db, child, admin, hoje_local(), 60)

    saldo = saldo_do_dia(db, child.id, hoje_local())

    assert (saldo.game_left, saldo.phone_left) == (120, 60)


def test_o_que_nao_coube_passa_pro_dia_seguinte(db: Session, admin: User, child: User) -> None:
    regra(db, child)
    ontem = hoje_local() - timedelta(days=1)
    desconto_em(db, child, admin, ontem, 300)

    assert saldo_do_dia(db, child.id, ontem).carried_out == 60
    hoje = saldo_do_dia(db, child.id, hoje_local())
    assert hoje.carried_in == 60
    assert (hoje.game_left, hoje.phone_left) == (60, 120)


def test_carry_desligado_o_resto_se_perde(db: Session, admin: User, child: User) -> None:
    regra(db, child, carry_over=False)
    ontem = hoje_local() - timedelta(days=1)
    desconto_em(db, child, admin, ontem, 300)

    assert saldo_do_dia(db, child.id, ontem).lost == 60
    assert saldo_do_dia(db, child.id, hoje_local()).total_left == 240


def test_no_maximo_tres_dias_seguidos_sem_tela(db: Session, admin: User, child: User) -> None:
    """Um desconto de 20h com 4h por dia: três dias zerados e o resto cai."""
    regra(db, child, carry_max_days=3)
    inicio = hoje_local() - timedelta(days=3)
    desconto_em(db, child, admin, inicio, 1200)

    dias = [saldo_do_dia(db, child.id, inicio + timedelta(days=n)) for n in range(4)]

    assert [d.total_left for d in dias] == [0, 0, 0, 240]
    assert dias[2].lost == 1200 - 3 * 240
    assert dias[3].carried_in == 0


def test_desconto_perdoado_nao_tira_tela(db: Session, admin: User, child: User) -> None:
    regra(db, child)
    desconto_em(db, child, admin, hoje_local(), 60)
    db.query(ScreenPenalty).update({"forgiven_at": datetime.now(UTC)})
    db.commit()

    assert saldo_do_dia(db, child.id, hoje_local()).total_left == 240


def test_hoje_pelo_filho_e_sempre_hoje_e_marca_visto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    regra(db, child)
    anota(client, child.id, cria_tipo(client))

    resposta = client.get(
        "/api/hoje", headers=as_child(client), params={"dia": "2000-01-01", "child_id": 999}
    )

    assert resposta.status_code == 200, resposta.text
    hoje = resposta.json()
    assert hoje["day"] == hoje_local().isoformat()
    assert hoje["child_id"] == child.id
    assert (hoje["game_left"], hoje["phone_left"], hoje["total_left"]) == (60, 120, 180)
    assert [d["title"] for d in hoje["penalties"]] == ["Mentir"]
    assert db.query(ScreenPenalty).one().seen_at is not None


def test_pai_ve_hoje_de_um_filho_sem_marcar_visto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    regra(db, child)
    anota(client, child.id, cria_tipo(client))

    hoje = client.get("/api/hoje", headers=as_admin(client), params={"child_id": child.id}).json()

    assert hoje["deducted_today"] == 60
    assert db.query(ScreenPenalty).one().seen_at is None


def test_pai_precisa_dizer_de_quem(client: TestClient, admin: User, child: User) -> None:
    assert client.get("/api/hoje", headers=as_admin(client)).status_code == 400


def test_sem_regra_de_tela_o_saldo_diz_que_nao_esta_configurado(
    client: TestClient, admin: User, child: User
) -> None:
    anota(client, child.id, cria_tipo(client))

    hoje = client.get("/api/hoje", headers=as_admin(client), params={"child_id": child.id}).json()

    assert hoje["configured"] is False
    assert hoje["deducted_today"] == 60


def test_unseen_conta_desconto_de_hoje_do_filho(
    client: TestClient, admin: User, child: User
) -> None:
    anota(client, child.id, cria_tipo(client))

    assert client.get("/api/unseen", headers=as_child(client)).json()["descontos_novos"] == 1
    client.get("/api/hoje", headers=as_child(client))
    assert client.get("/api/unseen", headers=as_child(client)).json()["descontos_novos"] == 0


def test_relatorio_soma_os_minutos(client: TestClient, admin: User, child: User) -> None:
    id_tipo = cria_tipo(client)
    anota(client, child.id, id_tipo)
    anota(client, child.id, id_tipo)

    relatorio = client.get("/api/reports", headers=as_admin(client)).json()

    assert (relatorio["descontos_no_periodo"], relatorio["minutos_descontados"]) == (2, 180)


# --------------------------------------------------------------------------
# Castigos em dias que já estavam no banco.
# --------------------------------------------------------------------------


def test_apagar_a_anotacao_apaga_o_castigo_antigo_dela(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """Castigo em dias saiu do app, mas o que já está no banco não pode ficar
    solto quando a anotação que o causou é apagada."""
    trombadice = anota(client, child.id, cria_tipo(client))
    agora = datetime.now(UTC)
    castigo = Punishment(
        child_id=child.id,
        author_id=admin.id,
        starts_at=agora,
        ends_at=agora + timedelta(days=1),
    )
    castigo.trombadices.append(db.get(Trombadice, trombadice["id"]))
    db.add(castigo)
    db.commit()

    client.delete(f"/api/trombadices/{trombadice['id']}", headers=as_admin(client))

    assert db.query(Punishment).count() == 0


def test_a_lista_de_anotacoes_diz_quanto_cada_uma_custou(
    client: TestClient, admin: User, child: User
) -> None:
    # A lista mostra o custo na própria linha, sem uma chamada por anotação.
    com_escada = cria_tipo(client)
    sem_escada = cria_tipo(client, "Birra", first_minutes=0)
    primeira = anota(client, child.id, com_escada)
    segunda = anota(client, child.id, com_escada)
    gratis = anota(client, child.id, sem_escada)
    desconto_da_primeira = next(
        d for d in descontos(client, child.id) if d["trombadice_id"] == primeira["id"]
    )
    client.patch(
        f"/api/screen-penalties/{desconto_da_primeira['id']}",
        headers=as_admin(client),
        json={"forgiven": True},
    )

    lista = {
        t["id"]: t["penalty_minutes"]
        for t in client.get("/api/trombadices", headers=as_admin(client)).json()
    }

    assert segunda["penalty_minutes"] == 120
    assert lista[segunda["id"]] == 120
    assert lista[primeira["id"]] == 0  # perdoado
    assert lista[gratis["id"]] is None  # não gerou desconto
