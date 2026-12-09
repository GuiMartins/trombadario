from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.models import User
from tests.conftest import as_admin, as_child, auth_header, corpo_de_trombadice

OCCURRED_AT = "2026-08-01T14:30:00+00:00"


def test_filho_ve_trombadice_nova_sem_efeito_colateral(
    client: TestClient, admin: User, child: User
) -> None:
    client.post(
        "/api/trombadices",
        headers=as_admin(client),
        json=corpo_de_trombadice(
            client, child.id, title="Machou a irmã", occurred_at=datetime.now(UTC).isoformat()
        ),
    )

    assert client.get("/api/unseen", headers=as_child(client)).json()["trombadices_novas"] == 1
    assert client.get("/api/unseen", headers=as_child(client)).json()["trombadices_novas"] == 1

    client.get("/api/trombadices", headers=as_child(client))

    assert client.get("/api/unseen", headers=as_child(client)).json()["trombadices_novas"] == 0


def test_filho_nao_ve_novidade_do_irmao(
    client: TestClient, admin: User, child: User, other_child: User
) -> None:
    client.post(
        "/api/trombadices",
        headers=as_admin(client),
        json=corpo_de_trombadice(
            client, other_child.id, title="Bagunça", occurred_at=datetime.now(UTC).isoformat()
        ),
    )

    assert client.get("/api/unseen", headers=as_child(client)).json()["trombadices_novas"] == 0
    irma = auth_header(client, "filha", "senha-da-filha")
    assert client.get("/api/unseen", headers=irma).json()["trombadices_novas"] == 1


def test_unseen_exige_autenticacao(client: TestClient) -> None:
    assert client.get("/api/unseen").status_code == 401
