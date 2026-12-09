from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categorias import TIPOS_INICIAIS
from app.models import (
    Assunto,
    EarnedReward,
    Punishment,
    Role,
    ScreenPenalty,
    ScreenRules,
    SplashMessage,
    Trombadice,
    TrombadiceCategory,
    User,
)
from app.periodo import hoje_local
from app.security import create_access_token
from app.web.deps import SESSION_COOKIE
from tests.conftest import ADMIN_PASSWORD, CHILD_PASSWORD, make_user

PAGINAS_ADMIN = [
    "/", "/trombadices", "/descontos", "/combinados", "/relatorio", "/frases", "/contas",
]


def login_web(client: TestClient, username: str, password: str):
    return client.post(
        "/login", data={"username": username, "password": password}, follow_redirects=False
    )


def test_servidor_virgem_manda_todo_mundo_pro_setup(client: TestClient) -> None:
    for path in [*PAGINAS_ADMIN, "/login"]:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303, path
        assert response.headers["location"] == "/setup", path


def test_setup_cria_a_conta_e_some(client: TestClient, db: Session) -> None:
    response = client.post(
        "/setup",
        data={
            "username": "pai",
            "display_name": "Pai",
            "password": "senha-do-pai",
            "password_confirm": "senha-do-pai",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert db.query(User).filter(User.role == Role.ADMIN).count() == 1
    # Depois de configurado, a tela de setup não existe mais.
    assert client.get("/setup", follow_redirects=False).headers["location"] == "/login"


def test_setup_recusa_senhas_diferentes(client: TestClient, db: Session) -> None:
    response = client.post(
        "/setup",
        data={
            "username": "pai",
            "display_name": "Pai",
            "password": "senha-do-pai",
            "password_confirm": "outra-coisa",
        },
    )

    assert "As senhas não conferem" in response.text
    assert db.query(User).count() == 0


def test_pai_loga_e_recebe_cookie_httponly(client: TestClient, admin: User) -> None:
    response = login_web(client, "pai", ADMIN_PASSWORD)

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    cookie = response.headers["set-cookie"]
    # HttpOnly pra JavaScript nenhum conseguir ler o token; SameSite=Strict é a
    # defesa de CSRF deste painel (ver CLAUDE.md).
    assert "httponly" in cookie.lower()
    assert "samesite=strict" in cookie.lower()


def test_sem_sessao_toda_pagina_manda_pro_login(client: TestClient, admin: User) -> None:
    for path in PAGINAS_ADMIN:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303, path
        assert response.headers["location"] == "/login", path


def test_pai_abre_todas_as_paginas(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    for path in PAGINAS_ADMIN:
        assert client.get(path).status_code == 200, path


def test_filho_nao_loga_no_painel_web(client: TestClient, admin: User, child: User) -> None:
    response = login_web(client, "filho", CHILD_PASSWORD)

    # Sem cookie e sem redirect: o navegador printa à vontade, então deixar o
    # filho entrar aqui anularia o FLAG_SECURE do app.
    assert response.status_code == 200
    assert "use o aplicativo no celular" in response.text
    assert SESSION_COOKIE not in response.headers.get("set-cookie", "")


def test_filho_com_token_valido_ainda_leva_403_no_web(
    client: TestClient, admin: User, child: User
) -> None:
    # O token é legítimo - o filho consegue um pela API, que ele precisa usar.
    # O que não pode é ele valer no painel.
    token = create_access_token(child.username, child.role.value)
    client.cookies.set(SESSION_COOKIE, token)

    for path in PAGINAS_ADMIN:
        assert client.get(path).status_code == 403, path


def test_api_do_filho_continua_funcionando(client: TestClient, admin: User, child: User) -> None:
    token = create_access_token(child.username, child.role.value)

    response = client.get("/api/trombadices", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200


def test_logout_apaga_a_sessao(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    assert client.get("/").status_code == 200

    client.post("/logout", follow_redirects=False)

    assert client.get("/", follow_redirects=False).headers["location"] == "/login"


def test_pai_nao_consegue_desativar_a_propria_conta(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post(f"/contas/{admin.id}/toggle", follow_redirects=False)

    # Desativar a conta que está logada trancaria todo mundo do lado de fora,
    # sem volta que não fosse SQL na mão.
    assert admin.is_active is True


def test_castigo_ignora_trombadice_de_outro_filho(
    client: TestClient, db: Session, admin: User, child: User, other_child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    da_outra = client.post(
        "/api/trombadices",
        headers={"Authorization": f"Bearer {create_access_token('pai', 'admin')}"},
        json={
            "title": "Da filha",
            "occurred_at": "2026-08-01T14:30:00+00:00",
            "child_id": other_child.id,
            "category_id": _tipo(db),
        },
    ).json()

    client.post(
        "/castigos",
        data={
            "child_id": child.id,
            "ends_at": "2026-12-31T23:59",
            "reason": "x",
            "trombadice_ids": [da_outra["id"]],
        },
        follow_redirects=False,
    )

    # A trombadice da irmã é descartada - o vínculo colocaria o nome dela no
    # registro do irmão. E sem sobrar nenhuma, o castigo não nasce: castigo vem
    # de alguma coisa que aconteceu, e nada do que foi marcado aconteceu com
    # este filho.
    assert db.query(Punishment).count() == 0


# --------------------------------------------------------------------------
# Tema claro / escuro
# --------------------------------------------------------------------------


def test_tema_escolhido_vira_atributo_no_html(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post("/tema", data={"valor": "escuro", "next": "/trombadices"})

    assert 'data-tema="escuro"' in client.get("/trombadices").text


def test_tema_sistema_nao_escreve_atributo(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    client.post("/tema", data={"valor": "escuro", "next": "/"})

    client.post("/tema", data={"valor": "sistema", "next": "/"})

    # Sem atributo, quem manda é o prefers-color-scheme do sistema - inclusive
    # quando ele troca sozinho ao anoitecer.
    assert "data-tema" not in client.get("/").text


def test_tema_desconhecido_no_cookie_nao_entra_no_html(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    client.cookies.set("trombadario_tema", '"><script>alert(1)</script>')

    corpo = client.get("/").text

    assert "data-tema" not in corpo
    assert "<script>alert" not in corpo


def test_tema_volta_pra_pagina_onde_estava(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    response = client.post(
        "/tema", data={"valor": "claro", "next": "/descontos"}, follow_redirects=False
    )

    assert response.headers["location"] == "/descontos"


def test_tema_nao_redireciona_pra_fora_de_casa(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    for fora in ["https://exemplo.com", "//exemplo.com", "javascript:alert(1)"]:
        response = client.post(
            "/tema", data={"valor": "claro", "next": fora}, follow_redirects=False
        )
        assert response.headers["location"] == "/", fora


def test_tema_preserva_o_filtro_da_pagina(client: TestClient, admin: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    corpo = client.get("/trombadices?child_id=7").text

    # O botão de tema tem que voltar pra lista filtrada, não pra lista inteira.
    assert 'name="next" value="/trombadices?child_id=7"' in corpo


# --------------------------------------------------------------------------
# Editar o que já foi cadastrado (só o pai)
# --------------------------------------------------------------------------


def test_pai_corrige_o_tipo_de_uma_trombadice(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, tipo="Birra / descontrole", description="no parquinho")
    registrada = db.scalars(select(Trombadice)).one()

    client.post(
        f"/trombadices/{registrada.id}/editar",
        data={
            "child_id": child.id,
            "occurred_at": "2026-08-02T11:30",
            "category_id": _tipo(db, "Agressão"),
            "description": "machucou a irmã no parquinho",
        },
    )

    db.refresh(registrada)
    assert registrada.category.name == "Agressão"
    assert registrada.description == "machucou a irmã no parquinho"
    # O título de tela acompanha a correção, porque sai do tipo.
    assert registrada.display_title == "Agressão"


def test_editar_nao_troca_quem_cadastrou(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    outro_pai = make_user(db, "mae", "senha-da-mae", Role.ADMIN, "Mãe")
    trombadice = Trombadice(
        title="errado",
        description="",
        occurred_at=datetime.now(UTC),
        child_id=child.id,
        author_id=outro_pai.id,
    )
    db.add(trombadice)
    db.commit()

    login_web(client, "pai", ADMIN_PASSWORD)
    client.post(
        f"/trombadices/{trombadice.id}/editar",
        data={
            "child_id": child.id,
            "occurred_at": "2026-08-02T11:30",
            "category_id": _tipo(db, "Mentira"),
            "description": "certo",
        },
    )

    db.refresh(trombadice)
    assert trombadice.description == "certo"
    # Quem cadastrou continua sendo quem cadastrou - corrigir não é assumir.
    assert trombadice.author_id == outro_pai.id


def test_formulario_vem_preenchido_pra_editar(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    trombadice = Trombadice(
        title="Machou a irma",
        description="no parquinho",
        occurred_at=datetime.now(UTC),
        child_id=child.id,
        author_id=admin.id,
    )
    db.add(trombadice)
    db.commit()
    login_web(client, "pai", ADMIN_PASSWORD)

    corpo = client.get(f"/trombadices?editar={trombadice.id}").text

    # O título saiu da tela: o que vem preenchido são os detalhes, o tipo e a
    # data.
    assert "no parquinho" in corpo
    assert f'action="/trombadices/{trombadice.id}/editar"' in corpo
    assert "Salvar correção" in corpo


def test_editar_conta_muda_o_nome_e_nao_o_login(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post(f"/contas/{child.id}/editar", data={"display_name": "João"})

    db.refresh(child)
    assert child.display_name == "João"
    assert child.username == "filho"


def test_editar_frase(client: TestClient, db: Session, admin: User, child: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    client.post("/frases", data={"text": "Arruma essa cma", "child_id": ""})
    frase = db.scalars(select(SplashMessage)).one()

    client.post(f"/frases/{frase.id}/editar", data={"text": "Arruma essa cama", "child_id": ""})

    db.refresh(frase)
    assert frase.text == "Arruma essa cama"


def test_filho_nao_edita_nada(client: TestClient, db: Session, admin: User, child: User) -> None:
    trombadice = Trombadice(
        title="original",
        description="",
        occurred_at=datetime.now(UTC),
        child_id=child.id,
        author_id=admin.id,
    )
    db.add(trombadice)
    db.commit()

    # Sem sessão de pai, toda rota do painel manda pro login - inclusive as de
    # edição. O painel inteiro é admin-only por decisão de segurança.
    for rota, dados in [
        (f"/trombadices/{trombadice.id}/editar", {"title": "hackeado", "child_id": child.id,
                                                  "occurred_at": "2026-08-02T11:30"}),
        (f"/contas/{child.id}/editar", {"display_name": "hackeado"}),
    ]:
        response = client.post(rota, data=dados, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/login", rota

    db.refresh(trombadice)
    assert trombadice.title == "original"


# --------------------------------------------------------------------------
# Categoria, filtros, calendário e relatório no painel
# --------------------------------------------------------------------------


def _tipo(db: Session, nome: str = "Outra") -> int:
    """O id de um tipo da lista inicial. Os testes falam por nome porque id de
    linha não diz nada em asserção."""
    return db.scalar(select(TrombadiceCategory.id).where(TrombadiceCategory.name == nome))


def _cria_trombadice(client: TestClient, db: Session, child_id: int, **campos) -> None:
    # O formulário manda as duas listas de categoria; o servidor lê só a do
    # tipo escolhido. Aqui vão as duas, como o navegador faz.
    if "tipo" in campos:
        campos["category_id"] = _tipo(db, campos.pop("tipo"))
    dados = {
        "child_id": child_id,
        "occurred_at": "2026-08-02T11:30",
        "kind": "trombadice",
        "category_id": _tipo(db),
        "categoria_conquista": "outra_boa",
        **campos,
    }
    resposta = client.post("/trombadices", data=dados, follow_redirects=False)
    assert resposta.status_code == 303, resposta.text


def test_tipo_escolhido_e_gravado(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    _cria_trombadice(client, db, child.id, tipo="Agressão")

    registrada = db.scalars(select(Trombadice)).one()
    assert registrada.category.name == "Agressão"
    # Ninguém digitou título: ele sai do tipo na leitura.
    assert registrada.title == ""
    assert registrada.display_title == "Agressão"


def test_tipo_invalido_nao_grava_nada(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    resposta = client.post(
        "/trombadices",
        data={
            "child_id": child.id,
            "occurred_at": "2026-08-02T11:30",
            "category_id": "9999",
        },
        follow_redirects=False,
    )

    # Nada de 500 e nada de gravar registro que não diz o que aconteceu: volta
    # com a página explicando.
    assert resposta.headers["location"] == "/trombadices?erro=sem-tipo"
    assert db.scalars(select(Trombadice)).all() == []


def test_sem_tipo_nao_grava_nada(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    resposta = client.post(
        "/trombadices",
        data={"child_id": child.id, "occurred_at": "2026-08-02T11:30"},
        follow_redirects=False,
    )

    # Sem tipo o registro não diria o que aconteceu - e o título não existe
    # mais para salvá-lo.
    assert resposta.headers["location"] == "/trombadices?erro=sem-tipo"
    assert db.scalars(select(Trombadice)).all() == []


def test_filtro_de_categoria_no_painel(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, tipo="Agressão", description="empurrou")
    _cria_trombadice(client, db, child.id, tipo="Mentira", description="inventou uma história")

    corpo = client.get(f"/trombadices?category_id={_tipo(db, 'Agressão')}").text

    # Os detalhes distinguem as duas: os **nomes** dos tipos aparecem na tela de
    # qualquer jeito, porque o formulário de cima lista a lista inteira.
    assert "empurrou" in corpo
    assert "inventou uma história" not in corpo


def test_busca_por_palavra_no_painel(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, description="Bagunca na sala")
    _cria_trombadice(client, db, child.id, description="Nada a ver")

    corpo = client.get("/trombadices?q=sala").text

    assert "Bagunca na sala" in corpo
    assert "Nada a ver" not in corpo


def test_calendario_so_deixa_clicar_em_dia_com_registro(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, occurred_at="2026-08-05T10:00")

    corpo = client.get("/trombadices?mes=2026-08").text

    # O dia 5 vira link; o 6, que não tem nada, não.
    assert "dia=2026-08-05" in corpo
    assert "dia=2026-08-06" not in corpo


def test_calendario_respeita_o_filtro_de_categoria(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, occurred_at="2026-08-05T10:00", tipo="Agressão")
    _cria_trombadice(client, db, child.id, occurred_at="2026-08-07T10:00", tipo="Mentira")

    corpo = client.get(f"/trombadices?mes=2026-08&category_id={_tipo(db, 'Agressão')}").text

    # Acender um dia sem nenhuma agressão seria mentira.
    assert "dia=2026-08-05" in corpo
    assert "dia=2026-08-07" not in corpo


def test_filtrar_por_dia_mostra_so_aquele_dia(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, description="Do dia 5", occurred_at="2026-08-05T10:00")
    _cria_trombadice(client, db, child.id, description="Do dia 7", occurred_at="2026-08-07T10:00")

    corpo = client.get("/trombadices?dia=2026-08-05").text

    assert "Do dia 5" in corpo
    assert "Do dia 7" not in corpo


def test_painel_mostra_se_o_filho_ja_viu(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id)

    assert "ainda não viu" in client.get("/trombadices").text


def test_relatorio_e_so_do_pai(client: TestClient, admin: User, child: User) -> None:
    resposta = client.get("/relatorio", follow_redirects=False)

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/login"


def test_relatorio_conta_o_que_foi_cadastrado(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    hoje = datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M")
    _cria_trombadice(client, db, child.id, occurred_at=hoje, tipo="Mentira")

    corpo = client.get("/relatorio?dias=7").text

    assert "Mentira" in corpo
    assert "Relatório" in corpo


def test_relatorio_ignora_janela_inventada(
    client: TestClient, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    # Cai na janela padrão em vez de aceitar qualquer número da barra de
    # endereços.
    assert client.get("/relatorio?dias=99999").status_code == 200


def test_painel_nao_reescreve_a_pauta_do_filho(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """Mesma regra da API: mudar o texto do outro é mudar o que ele quis dizer.
    O pai tem Excluir para o que não deveria estar lá."""
    assunto = Assunto(title="Queria falar do celular", child_id=child.id, author_id=child.id)
    db.add(assunto)
    db.commit()
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post(
        f"/assuntos/{assunto.id}/editar",
        data={"title": "Outra coisa", "child_id": child.id},
        follow_redirects=False,
    )

    db.refresh(assunto)
    assert assunto.title == "Queria falar do celular"


def test_pagina_de_tipos_e_so_do_pai(client: TestClient, admin: User, child: User) -> None:
    resposta = client.get("/tipos", follow_redirects=False)

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/login"


def test_pai_cadastra_tipo_pelo_painel(
    client: TestClient, db: Session, admin: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post("/tipos", data={"name": "Mexeu no celular escondido"})

    tipos = db.scalars(select(TrombadiceCategory).order_by(TrombadiceCategory.position)).all()
    assert tipos[-1].name == "Mexeu no celular escondido"
    # Sem posição pedida, entra no fim da lista.
    assert tipos[-1].position == len(tipos) - 1


def test_nome_repetido_no_painel_nao_grava(
    client: TestClient, db: Session, admin: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    resposta = client.post("/tipos", data={"name": "mentira"}, follow_redirects=False)

    assert resposta.headers["location"] == "/combinados?erro=nome-repetido"
    assert len(db.scalars(select(TrombadiceCategory)).all()) == len(TIPOS_INICIAIS)


def test_renomear_tipo_no_painel_conserta_o_historico(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, tipo="Mentira")
    registrada = db.scalars(select(Trombadice)).one()

    client.post(f"/tipos/{_tipo(db, 'Mentira')}/editar", data={"name": "Mentiu pra mim"})

    db.refresh(registrada)
    # O registro aponta a linha, não uma cópia do nome.
    assert registrada.display_title == "Mentiu pra mim"


def test_desativar_tipo_tira_ele_do_formulario(
    client: TestClient, db: Session, admin: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post(f"/tipos/{_tipo(db, 'Escola')}/toggle")

    # Some da hora de registrar, mas continua na página de tipos, com o botão
    # de reativar.
    assert "Escola" not in client.get("/trombadices").text
    assert "Reativar" in client.get("/tipos").text


def test_tipo_em_uso_nao_e_apagado_pelo_painel(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _cria_trombadice(client, db, child.id, tipo="Mentira")

    resposta = client.post(
        f"/tipos/{_tipo(db, 'Mentira')}/delete", follow_redirects=False
    )

    # Apagar deixaria a anotação sem dizer o que aconteceu.
    assert resposta.headers["location"] == "/combinados?erro=em-uso"
    assert _tipo(db, "Mentira") is not None


def test_tipo_sem_uso_e_apagado_pelo_painel(
    client: TestClient, db: Session, admin: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)

    client.post(f"/tipos/{_tipo(db, 'Escola')}/delete")

    assert _tipo(db, "Escola") is None


# --------------------------------------------------------------------------
# A fila de castigos no painel
# --------------------------------------------------------------------------


def _trombadice_de(db: Session, admin: User, child: User) -> Trombadice:
    trombadice = Trombadice(
        title="Bagunça",
        occurred_at=datetime.now(UTC),
        child_id=child.id,
        author_id=admin.id,
    )
    db.add(trombadice)
    db.commit()
    return trombadice


def _hora_local(delta: timedelta) -> str:
    """Como o <input type="datetime-local"> manda: hora de parede, sem fuso."""
    return (datetime.now(UTC) + delta).astimezone().strftime("%Y-%m-%dT%H:%M")


def _castiga_pelo_painel(client: TestClient, child: User, trombadice: Trombadice, ends_at: str):
    """Sem `starts_at`: é o caminho da fila, o mesmo que o formulário percorre
    quando o pai não mexe no campo que já vem preenchido."""
    return client.post(
        "/castigos",
        data={"child_id": child.id, "ends_at": ends_at, "trombadice_ids": [trombadice.id]},
        follow_redirects=False,
    )


def _tipo_pelo_painel(client: TestClient, db: Session, **campos) -> TrombadiceCategory:
    dados = {"name": "Xingou", "first_minutes": "60", "step_minutes": "60", **campos}
    client.post("/tipos", data=dados, follow_redirects=False)
    return db.scalar(select(TrombadiceCategory).where(TrombadiceCategory.name == "Xingou"))


def _anota_pelo_painel(client: TestClient, child: User, tipo: TrombadiceCategory) -> None:
    client.post(
        "/trombadices",
        data={
            "child_id": child.id,
            "occurred_at": _hora_local(timedelta(0)),
            "category_id": tipo.id,
        },
        follow_redirects=False,
    )


def test_painel_recusa_teto_menor_que_a_primeira_vez(
    client: TestClient, db: Session, admin: User
) -> None:
    """Os dois números se contradizem, e o navegador não sabe recusar isso - quem
    recusa é o servidor, com a página explicando."""
    login_web(client, "pai", ADMIN_PASSWORD)

    resposta = client.post(
        "/tipos",
        data={"name": "Xingou", "first_minutes": "120", "cap_minutes": "60"},
        follow_redirects=False,
    )

    assert resposta.headers["location"] == "/combinados?erro=teto-menor"
    assert db.scalar(select(TrombadiceCategory).where(TrombadiceCategory.name == "Xingou")) is None


def test_anotar_pelo_painel_grava_o_desconto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """O pai diz que aconteceu e o desconto de tela já está lá - pela mesma
    função da API. E nenhum castigo em dias nasce mais."""
    login_web(client, "pai", ADMIN_PASSWORD)
    tipo = _tipo_pelo_painel(client, db)

    _anota_pelo_painel(client, child, tipo)
    _anota_pelo_painel(client, child, tipo)

    descontos = db.scalars(select(ScreenPenalty).order_by(ScreenPenalty.id)).all()
    assert [(d.minutes, d.occurrence) for d in descontos] == [(60, 1), (120, 2)]
    assert db.scalar(select(Punishment)) is None


def test_apagar_anotacao_pelo_painel_apaga_o_desconto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    tipo = _tipo_pelo_painel(client, db)
    _anota_pelo_painel(client, child, tipo)
    trombadice = db.scalar(select(Trombadice).where(Trombadice.category_id == tipo.id))

    client.post(f"/trombadices/{trombadice.id}/delete", follow_redirects=False)

    assert db.scalar(select(ScreenPenalty)) is None


def test_hoje_mostra_o_saldo_e_o_desconto(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    db.add(ScreenRules(child_id=child.id, game_minutes=120, phone_minutes=120))
    db.commit()
    _anota_pelo_painel(client, child, _tipo_pelo_painel(client, db, first_minutes="90"))

    pagina = client.get("/").text

    assert "<b>30min</b><span class=\"sub\">de 2h no videogame</span>" in pagina
    assert "2h30" in pagina
    assert "−1h30" in pagina


def test_perdoar_pelo_painel_devolve_a_tela_e_desfaz(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _anota_pelo_painel(client, child, _tipo_pelo_painel(client, db))
    desconto = db.scalar(select(ScreenPenalty))

    resposta = client.post(
        f"/descontos/{desconto.id}/perdoar", data={"voltar": "/"}, follow_redirects=False
    )
    assert resposta.headers["location"] == "/"
    db.refresh(desconto)
    assert desconto.forgiven_at is not None

    client.post(f"/descontos/{desconto.id}/perdoar", data={}, follow_redirects=False)
    db.refresh(desconto)
    assert desconto.forgiven_at is None


def test_voltar_nao_leva_pra_fora(client: TestClient, db: Session, admin: User, child: User) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _anota_pelo_painel(client, child, _tipo_pelo_painel(client, db))
    desconto = db.scalar(select(ScreenPenalty))

    resposta = client.post(
        f"/descontos/{desconto.id}/perdoar",
        data={"voltar": "//exemplo.com"},
        follow_redirects=False,
    )

    assert resposta.headers["location"] == "/descontos"


def test_corrigir_e_excluir_desconto_pelo_painel(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    _anota_pelo_painel(client, child, _tipo_pelo_painel(client, db))
    desconto = db.scalar(select(ScreenPenalty))
    ontem = hoje_local() - timedelta(days=1)

    assert "Corrigir" in client.get("/descontos").text
    client.post(
        f"/descontos/{desconto.id}/editar",
        data={"minutes": "45", "day": ontem.isoformat()},
        follow_redirects=False,
    )
    db.refresh(desconto)
    assert (desconto.minutes, desconto.day) == (45, ontem)

    client.post(f"/descontos/{desconto.id}/delete", follow_redirects=False)
    assert db.scalar(select(ScreenPenalty)) is None


def test_hoje_mostra_premio_e_entrega(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    login_web(client, "pai", ADMIN_PASSWORD)
    db.add(
        ScreenRules(
            child_id=child.id,
            game_minutes=120,
            phone_minutes=120,
            since=hoje_local() - timedelta(days=8),
        )
    )
    db.commit()
    _tipo_pelo_painel(client, db, reward_weeks="1", reward_text="Escolhe o iFood")

    pagina = client.get("/").text

    assert "Próximos prêmios" in pagina
    assert "<b class=\"cresce\">6 dias</b>" in pagina
    assert "A entregar" in pagina
    ganho = db.scalar(select(EarnedReward))
    client.post(f"/premios/{ganho.id}/entregar", data={"voltar": "/"}, follow_redirects=False)
    db.refresh(ganho)
    assert ganho.delivered_at is not None
    assert "A entregar" not in client.get("/").text

    client.post(f"/premios/{ganho.id}/anular", follow_redirects=False)
    db.refresh(ganho)
    assert ganho.canceled_at is not None


def test_o_custo_do_tipo_aparece_no_formulario_de_anotacao(
    client: TestClient, db: Session, admin: User, child: User
) -> None:
    """O pai lê quanto vai custar **antes** de salvar, no rótulo da opção - sem
    JavaScript nenhum, correto no primeiro render."""
    login_web(client, "pai", ADMIN_PASSWORD)
    _tipo_pelo_painel(client, db, first_minutes="90")

    pagina = client.get("/trombadices").text

    assert "perde 1h30 (1ª vez)" in pagina


def test_trocar_de_filho_recarrega_o_custo(
    client: TestClient, db: Session, admin: User, child: User, other_child: User
) -> None:
    """A vez é por criança, então o bloco do seletor tem rota própria pro HTMX
    trocar só ele."""
    login_web(client, "pai", ADMIN_PASSWORD)
    tipo = _tipo_pelo_painel(client, db)
    _anota_pelo_painel(client, child, tipo)

    dele = client.get("/trombadices/tipos-select", params={"child_id": child.id}).text
    do_irmao = client.get("/trombadices/tipos-select", params={"child_id": other_child.id}).text

    # Ele já tem uma: a próxima custa duas horas. O irmão continua na primeira.
    assert "perde 2h (2ª vez)" in dele
    assert "perde 1h (1ª vez)" in do_irmao
