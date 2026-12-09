"""As migrations rodando de verdade, contra um banco com linha dentro.

O resto da suíte monta o schema com `Base.metadata.create_all` e insere tudo
pelo ORM. Isso é rápido e serve para quase tudo, mas deixa um buraco: nada nunca
passa pelas migrations, então um `server_default` que discorde de como o ORM
grava o valor só aparece em produção.

Foi exatamente o que aconteceu com `category`: a migration punha "outra" e o
`Enum(..., native_enum=False)` guarda o **nome** do membro, "OUTRA". Todos os
testes passavam e a página quebrava com LookupError na primeira leitura.
"""

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from alembic import command
from alembic.config import Config
from app.models import (
    ConquistaCategory,
    EarnedReward,
    GeneralReward,
    Kind,
    Punishment,
    ScreenPenalty,
    ScreenRules,
    Trombadice,
    TrombadiceCategory,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent

# A revisão logo antes da que acrescentou `category` e `seen_at`.
ANTES_DA_CATEGORIA = "ac8900eb456b"

# A revisão logo antes da que pôs preço de castigo no tipo.
ANTES_DO_CASTIGO_AUTOMATICO = "e1f2a3b4c5d6"


def _alembic(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    return config


@pytest.fixture
def banco_antigo(tmp_path: Path) -> str:
    """Um banco na versão anterior, com uma trombadice já cadastrada."""
    arquivo = tmp_path / "antigo.db"
    url = f"sqlite:///{arquivo}"
    command.upgrade(_alembic(url), ANTES_DA_CATEGORIA)

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(arquivo)
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('pai','x','Pai','ADMIN',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('filho','x','Joao','CHILD',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into trombadices (title,description,occurred_at,child_id,author_id,"
        "created_at,updated_at) values ('Machou a irma','no parquinho',?,2,1,?,?)",
        (agora, agora, agora),
    )
    conexao.commit()
    conexao.close()
    return url


def test_linha_antiga_continua_legivel_pelo_orm(banco_antigo: str) -> None:
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        trombadice = sessao.scalars(select(Trombadice)).one()

        assert trombadice.title == "Machou a irma"
        # O que a migration escreveu tem que ser exatamente o que o ORM entende.
        # O tipo virou linha da tabela nova, e a coluna do enum ficou vazia -
        # ela é só de conquista agora.
        assert trombadice.category.name == "Outra"
        assert trombadice.conquista_category is None
        assert trombadice.seen_at is None
        # O que já existia é trombadice: conquista não existia quando aquilo
        # foi cadastrado.
        assert trombadice.kind is Kind.TROMBADICE


def test_o_que_ja_existia_sobrevive(banco_antigo: str) -> None:
    command.upgrade(_alembic(banco_antigo), "head")

    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    try:
        assert conexao.execute("select count(*) from users").fetchone()[0] == 2
        assert conexao.execute("select count(*) from trombadices").fetchone()[0] == 1
        # `batch_alter_table` recria a tabela; o ON DELETE do vínculo com tarefa
        # tem que sobreviver à recriação, senão apagar uma tarefa passaria a
        # levar junto o registro do que aconteceu.
        fks = conexao.execute("pragma foreign_key_list('trombadices')").fetchall()
        para_tarefa = [f for f in fks if f[2] == "tasks"]
        assert para_tarefa and para_tarefa[0][6] == "SET NULL"
    finally:
        conexao.close()


def test_task_completion_trava_um_por_periodo(tmp_path: Path) -> None:
    """`UniqueConstraint(task_id, period_key)` não é enum - a pegadinha do
    `native_enum=False` não se aplica aqui. O que só a migration real garante
    é que a constraint existe de fato no banco, não só no `create_all` que o
    resto da suíte usa. Sem isso, "uma vez por período" seria só uma promessa
    da rota, quebrável por qualquer segunda escrita concorrente."""
    arquivo = tmp_path / "novo.db"
    url = f"sqlite:///{arquivo}"
    command.upgrade(_alembic(url), "head")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(arquivo)
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('pai','x','Pai','ADMIN',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('filho','x','Joao','CHILD',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into tasks (name,description,periodicity,weekdays,day_of_month,child_id,"
        "author_id,is_active,created_at,updated_at) values "
        "('Arrumar a cama','','DAILY','',null,2,1,1,?,?)",
        (agora, agora),
    )
    conexao.execute(
        "insert into task_completions (task_id,child_id,note,period_key,completed_at)"
        " values (1,2,'','2026-08-03',?)",
        (agora,),
    )
    conexao.commit()

    with pytest.raises(sqlite3.IntegrityError):
        conexao.execute(
            "insert into task_completions (task_id,child_id,note,period_key,completed_at)"
            " values (1,2,'de novo','2026-08-03',?)",
            (agora,),
        )
    conexao.close()


def test_pedido_pendente_legivel_pelo_orm(banco_antigo: str) -> None:
    """`status` é enum `native_enum=False` - mesma pegadinha do `category`:
    a migration escreve "PENDENTE" (o nome do membro), não "pendente" (o
    valor). Errar isso passaria em toda a suíte (que usa create_all) e só
    estouraria LookupError na primeira leitura em produção."""
    command.upgrade(_alembic(banco_antigo), "head")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute(
        "insert into pedidos (title,justification,status,decision_note,child_id,created_at)"
        " values ('Ir na casa do amigo','fim de semana',?,'',2,?)",
        ("PENDENTE", agora),
    )
    conexao.commit()
    conexao.close()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        from app.models import Pedido, RequestStatus

        pedido = sessao.scalars(select(Pedido)).one()
        assert pedido.status is RequestStatus.PENDENTE
        assert pedido.child_id == 2


def test_conquista_proposta_legivel_pelo_orm(banco_antigo: str) -> None:
    """`kind` e `category` em `pedidos` são a mesma pegadinha de novo: a
    migration escreve "PEDIDO"/"AJUDOU" (o nome do membro), não "pedido"/
    "ajudou" (o valor)."""
    command.upgrade(_alembic(banco_antigo), "head")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute(
        "insert into pedidos (title,justification,status,decision_note,child_id,created_at,"
        "kind,category) values ('Ajudei a lavar a louça','depois do jantar',?,'',2,?,?,?)",
        ("PENDENTE", agora, "CONQUISTA_PROPOSTA", "AJUDOU"),
    )
    conexao.commit()
    conexao.close()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        from app.models import Pedido, RequestKind

        pedido = sessao.scalars(select(Pedido)).one()
        assert pedido.kind is RequestKind.CONQUISTA_PROPOSTA
        # `pedidos.category` não foi tocada: proposta de conquista continua no
        # enum fechado, que é o que a lista de conquista sempre foi.
        assert pedido.category is ConquistaCategory.AJUDOU


def test_ida_e_volta_da_migration(banco_antigo: str) -> None:
    config = _alembic(banco_antigo)
    command.upgrade(config, "head")

    command.downgrade(config, ANTES_DA_CATEGORIA)

    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    try:
        colunas = [c[1] for c in conexao.execute("pragma table_info('trombadices')")]
        assert "category" not in colunas
        assert "kind" not in colunas
        assert conexao.execute("select count(*) from trombadices").fetchone()[0] == 1
    finally:
        conexao.close()


def test_conclusao_semanal_vira_chave_por_dia(tmp_path: Path) -> None:
    """A migration precisa achar a tarefa semanal pelo **nome** do membro do
    enum ('WEEKLY'), não pelo valor ('weekly') - filtrar pelo valor não daria
    erro nenhum, só não acharia linha e deixaria a chave antiga no lugar.

    A chave antiga é a segunda-feira da semana. Deixada como está, ela travaria
    por engano a segunda seguinte, que na chave nova significa outra coisa."""
    arquivo = tmp_path / "semanal.db"
    url = f"sqlite:///{arquivo}"
    # Uma revisão antes da que reescreve as chaves: o banco precisa nascer com
    # o formato antigo pra migration ter o que consertar.
    command.upgrade(_alembic(url), "a7b8c9d0e1f2")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    # Quinta-feira, 06/08/2026, meio-dia UTC - longe da virada do dia em
    # qualquer fuso do Brasil, então o dia local é 06 com ou sem TZ no ambiente.
    quinta = "2026-08-06 12:00:00.000000"
    conexao = sqlite3.connect(arquivo)
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('pai','x','Pai','ADMIN',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('filho','x','Joao','CHILD',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into tasks (name,description,periodicity,weekdays,day_of_month,child_id,"
        "author_id,is_active,created_at,updated_at) values "
        "('Levar o lixo','','WEEKLY','0,3',null,2,1,1,?,?)",
        (agora, agora),
    )
    conexao.execute(
        # A segunda-feira daquela semana: o que a versão antiga gravava.
        "insert into task_completions (task_id,child_id,note,period_key,completed_at)"
        " values (1,2,'','2026-08-03',?)",
        (quinta,),
    )
    conexao.commit()
    conexao.close()

    command.upgrade(_alembic(url), "head")

    conexao = sqlite3.connect(arquivo)
    try:
        assert conexao.execute("select period_key from task_completions").fetchone()[0] == "2026-08-06"
        # A segunda-feira seguinte precisa continuar livre pra ser marcada.
        conexao.execute(
            "insert into task_completions (task_id,child_id,note,period_key,completed_at)"
            " values (1,2,'','2026-08-10',?)",
            (agora,),
        )
        conexao.commit()
    finally:
        conexao.close()


def test_conclusao_de_tarefa_diaria_nao_e_tocada(tmp_path: Path) -> None:
    """Só semanal muda de significado. Reescrever a chave da diária (que já era
    o dia) seria trabalho à toa, e a da mensal ('2026-08') viraria lixo."""
    arquivo = tmp_path / "diaria.db"
    url = f"sqlite:///{arquivo}"
    command.upgrade(_alembic(url), "a7b8c9d0e1f2")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(arquivo)
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('pai','x','Pai','ADMIN',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into users (username,password_hash,display_name,role,is_active,created_at)"
        " values ('filho','x','Joao','CHILD',1,?)",
        (agora,),
    )
    conexao.execute(
        "insert into tasks (name,description,periodicity,weekdays,day_of_month,child_id,"
        "author_id,is_active,created_at,updated_at) values "
        "('Guardar os brinquedos','','MONTHLY','',10,2,1,1,?,?)",
        (agora, agora),
    )
    conexao.execute(
        "insert into task_completions (task_id,child_id,note,period_key,completed_at)"
        " values (1,2,'','2026-08',?)",
        ("2026-08-10 12:00:00.000000",),
    )
    conexao.commit()
    conexao.close()

    command.upgrade(_alembic(url), "head")

    conexao = sqlite3.connect(arquivo)
    try:
        assert conexao.execute("select period_key from task_completions").fetchone()[0] == "2026-08"
    finally:
        conexao.close()


def test_conta_antiga_continua_podendo_conversar(banco_antigo: str) -> None:
    """`can_discuss` sem `server_default` nasceria NULL nas contas que já
    existem, e o ORM leria isso como "acesso desligado": todo filho já
    cadastrado ficaria trancado fora da funcionalidade nova, sem ninguém ter
    desligado nada. Mesmo motivo do `can_request` na migration dos pedidos."""
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        from app.models import User

        filho = sessao.scalars(select(User).where(User.username == "filho")).one()
        assert filho.can_discuss is True
        assert filho.can_request is True


def test_assunto_pendente_legivel_pelo_orm(banco_antigo: str) -> None:
    """A tabela nova, lida pelo ORM depois da migration de verdade. Não tem
    enum (o "já conversamos" é `talked_at` nulável), mas tem duas FKs pra
    `users` com ondelete diferente - e é o banco real que diz se elas foram
    criadas como o modelo declara."""
    command.upgrade(_alembic(banco_antigo), "head")

    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute(
        "insert into assuntos (title,description,child_id,author_id,talked_note,created_at)"
        " values ('Falar do celular','acho que mereço mais tempo',2,2,'',?)",
        (agora,),
    )
    conexao.commit()
    try:
        fks = {f[3]: f[6] for f in conexao.execute("pragma foreign_key_list('assuntos')")}
        # O autor tem que sobreviver: apagar a conta de quem escreveu não pode
        # levar junto a pauta. O filho, esse sim, leva os assuntos dele.
        assert fks["author_id"] == "RESTRICT"
        assert fks["child_id"] == "CASCADE"
    finally:
        conexao.close()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        from app.models import Assunto

        assunto = sessao.scalars(select(Assunto)).one()
        assert assunto.title == "Falar do celular"
        assert assunto.talked_at is None
        assert assunto.by_child is True


def test_aniversario_cadastrado_volta_como_date(banco_antigo: str) -> None:
    """`birth_date` não é enum, então a pegadinha do `native_enum=False` não se
    aplica - o risco aqui é outro, e é do SQLite: ele não tem tipo de data
    nativo, guarda texto, e uma coluna declarada com o tipo errado só apareceria
    na primeira leitura pelo ORM, em produção.

    A conta que já existia tem que continuar sem data: inventar um aniversário
    para quem nunca cadastrou um daria festa no dia errado."""
    command.upgrade(_alembic(banco_antigo), "head")

    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute("update users set birth_date = '2014-03-25' where username = 'filho'")
    conexao.commit()
    conexao.close()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        from app.models import User

        pai, filho = sessao.scalars(select(User).order_by(User.id)).all()
        assert filho.birth_date == date(2014, 3, 25)
        assert pai.birth_date is None


def test_tipo_antigo_vira_linha_e_o_enum_e_zerado(banco_antigo: str) -> None:
    """A pegadinha do `native_enum=False` pelo avesso.

    Os oito valores de trombadice saíram do enum em Python. Uma linha que
    continuasse com "AGRESSAO" na coluna do enum estouraria `LookupError` na
    primeira leitura pelo ORM - e passaria em toda a suíte, que monta o schema
    com `create_all` e nunca vê esta migration. Por isso a cópia para
    `category_id` **e** a limpeza da coluna antiga são a mesma migration."""
    # O banco tem que passar primeiro pela revisão em que `category` ainda
    # existia: é a linha gravada por ela que esta migration precisa converter.
    command.upgrade(_alembic(banco_antigo), "d0e1f2a3b4c5")
    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute(
        "insert into trombadices (title,description,occurred_at,child_id,author_id,"
        "created_at,updated_at,category,kind) values ('Empurrou','no recreio',?,2,1,?,?,?,?)",
        (agora, agora, agora, "AGRESSAO", "TROMBADICE"),
    )
    conexao.execute(
        "insert into trombadices (title,description,occurred_at,child_id,author_id,"
        "created_at,updated_at,category,kind) values ('Ajudou','na cozinha',?,2,1,?,?,?,?)",
        (agora, agora, agora, "AJUDOU", "CONQUISTA"),
    )
    conexao.commit()
    conexao.close()

    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        empurrou = sessao.scalars(
            select(Trombadice).where(Trombadice.title == "Empurrou")
        ).one()
        assert empurrou.category.name == "Agressão"
        assert empurrou.conquista_category is None
        # E o título de tela sai do tipo sem ninguém ter digitado nada.
        assert empurrou.display_title == "Empurrou"

        ajudou = sessao.scalars(select(Trombadice).where(Trombadice.title == "Ajudou")).one()
        # Conquista não migra: a lista dela continua sendo o enum.
        assert ajudou.conquista_category is ConquistaCategory.AJUDOU
        assert ajudou.category_id is None

        # A lista inicial é a antiga, com os mesmos nomes de tela e na mesma
        # ordem: quem já usava o app não recadastra nada.
        tipos = sessao.scalars(
            select(TrombadiceCategory).order_by(TrombadiceCategory.position)
        ).all()
        assert [t.name for t in tipos][:3] == [
            "Falta de respeito",
            "Falta de educação",
            "Não fez o que devia",
        ]
        assert all(t.is_active for t in tipos)


# --------------------------------------------------------------------------
# Castigo automático: os três números no tipo e o rastro no castigo
# --------------------------------------------------------------------------


def test_tipo_antigo_chega_sem_castigo_configurado(banco_antigo: str) -> None:
    """Zero nos três é o que toda instalação existente recebe, de propósito:
    nenhum tipo passa a gerar castigo até o pai preencher.

    E é inteiro, não texto: `server_default="0"` chega como string no SQLite, e
    uma coluna declarada errada só apareceria na primeira conta - que é
    exatamente a conta que a funcionalidade faz."""
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        tipos = sessao.scalars(select(TrombadiceCategory)).all()
        assert tipos
        for tipo in tipos:
            assert tipo.punishment_days == 0
            assert tipo.escalation_days == 0
            assert tipo.max_days == 0
            assert isinstance(tipo.punishment_days, int)


def test_castigo_antigo_nao_finge_ser_automatico(banco_antigo: str) -> None:
    """Nulo nos dois é a verdade sobre um castigo que o pai digitou: nível zero
    afirmaria que a conta automática o produziu.

    E o castigo sai inteiro do outro lado, **com as causas dele**. É por isso que
    `origin_trombadice_id` não tem FK: com FK, o SQLite exigiria recriar a tabela,
    e o `DROP TABLE punishments` do meio do caminho dispararia o ON DELETE CASCADE
    de `punishment_trombadices`, apagando todo vínculo de causa da instalação.

    Parte da revisão anterior à desta migration de propósito, pra medir só o que
    ela faz."""
    command.upgrade(_alembic(banco_antigo), ANTES_DO_CASTIGO_AUTOMATICO)
    agora = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    depois = (datetime.now(UTC) + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S.%f")
    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    conexao.execute(
        "insert into punishments (reason,starts_at,ends_at,child_id,author_id,created_at)"
        " values ('Bagunca',?,?,2,1,?)",
        (agora, depois, agora),
    )
    conexao.execute("insert into punishment_trombadices (punishment_id,trombadice_id) values (1,1)")
    conexao.commit()
    conexao.close()

    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        castigo = sessao.scalars(select(Punishment)).one()
        assert castigo.reason == "Bagunca"
        assert castigo.origin_trombadice_id is None
        assert castigo.recurrence_level is None
        # O vínculo com a causa sobrevive à recriação da tabela.
        assert [t.title for t in castigo.trombadices] == ["Machou a irma"]


# --------------------------------------------------------------------------
# Combinados: escada de minutos e prêmio no tipo, regra de tela do filho
# --------------------------------------------------------------------------

ANTES_DOS_COMBINADOS = "f2a3b4c5d6e7"


def test_tipo_antigo_chega_sem_desconto_de_tela(banco_antigo: str) -> None:
    """Nenhum tipo passa a descontar tela até o pai preencher - e os números
    voltam como inteiro, não como o texto do `server_default`."""
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        tipos = sessao.scalars(select(TrombadiceCategory)).all()
        assert tipos
        for tipo in tipos:
            assert tipo.first_minutes == 0
            assert tipo.reward_weeks == 0
            assert tipo.reward_text == ""
            assert (tipo.steps, tipo.reset_days) == (3, 7)
            assert isinstance(tipo.steps, int)


def test_regra_de_tela_grava_e_le_pelo_orm(banco_antigo: str) -> None:
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        sessao.add(ScreenRules(child_id=2, phone_minutes=120, game_minutes=120, since=date(2026, 11, 18)))
        sessao.add(GeneralReward(weeks=1, minutes=60))
        sessao.commit()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        regra = sessao.get(ScreenRules, 2)
        assert regra is not None
        assert regra.carry_over is True
        assert regra.deduct_order == "game"
        assert regra.since == date(2026, 11, 18)
        assert sessao.scalars(select(GeneralReward)).one().minutes == 60


def test_combinados_desfaz_sem_perder_anotacao(banco_antigo: str) -> None:
    """A anotação aponta o tipo com FK RESTRICT: desfazer não pode recriar a
    tabela de tipos (modo batch), senão o SQLite recusa o DROP."""
    config = _alembic(banco_antigo)
    command.upgrade(config, "head")
    command.downgrade(config, ANTES_DOS_COMBINADOS)

    conexao = sqlite3.connect(banco_antigo.removeprefix("sqlite:///"))
    try:
        colunas = [c[1] for c in conexao.execute("pragma table_info('trombadice_categories')")]
        assert "first_minutes" not in colunas
        assert conexao.execute("select count(*) from trombadices").fetchone()[0] == 1
    finally:
        conexao.close()


def test_desconto_de_tela_grava_e_le_pelo_orm(banco_antigo: str) -> None:
    """A tabela nova chega vazia e aceita o desconto, com o dia como `Date`; e
    a anotação existente continua lá, sem nenhum desconto inventado pra ela."""
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        assert sessao.scalars(select(ScreenPenalty)).all() == []
        anotacao = sessao.scalars(select(Trombadice)).one()
        sessao.add(
            ScreenPenalty(
                child_id=2, trombadice_id=anotacao.id, minutes=60, day=date(2026, 12, 9), author_id=1
            )
        )
        sessao.commit()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        desconto = sessao.scalars(select(ScreenPenalty)).one()
        assert (desconto.minutes, desconto.occurrence, desconto.day) == (60, 1, date(2026, 12, 9))
        assert desconto.counts


def test_premio_ganho_grava_e_le_pelo_orm(banco_antigo: str) -> None:
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        sessao.add(
            EarnedReward(
                child_id=2, origin="geral:1", reached_on=date(2026, 12, 9), weeks=1, minutes=60
            )
        )
        sessao.commit()

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        ganho = sessao.scalars(select(EarnedReward)).one()
        assert (ganho.text, ganho.name, ganho.reached_on) == ("", "", date(2026, 12, 9))
        assert ganho.counts and ganho.is_general


def test_tipo_antigo_chega_sem_pausa(banco_antigo: str) -> None:
    """Ninguém pausou nada antes desta coluna: o prêmio continua contando do
    `since`, e a data nula volta como None pelo ORM."""
    command.upgrade(_alembic(banco_antigo), "head")

    with sessionmaker(bind=create_engine(banco_antigo))() as sessao:
        tipos = sessao.scalars(select(TrombadiceCategory)).all()
        assert tipos
        assert all(t.active_since is None for t in tipos)
