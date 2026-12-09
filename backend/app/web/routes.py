from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select

from app.castigos import (
    apagar_castigos_sem_causa,
    proximo_inicio,
    sem_sobreposicao,
)
from app.combinados import (
    como_funciona,
    escada,
    fmt_data,
    fmt_minutos,
    fmt_semanas,
    premios_gerais_validos,
    rotulo_da_vez,
    tem_premio,
)
from app.deps import DbSession
from app.desconto import criar_desconto_automatico, custo, saldo_do_dia
from app.models import (
    CONQUISTA_PADRAO,
    ROTULO_DA_CONQUISTA,
    Assunto,
    ConquistaCategory,
    EarnedReward,
    GeneralReward,
    Kind,
    Pedido,
    Periodicity,
    Punishment,
    RequestKind,
    RequestStatus,
    Role,
    ScreenPenalty,
    ScreenRules,
    SplashMessage,
    Task,
    TaskCompletion,
    Trombadice,
    TrombadiceCategory,
    User,
)
from app.periodo import (
    data_local,
    e_aniversario,
    hoje_local,
    intervalo,
    mes_anterior,
    mes_seguinte,
    semanas_do_mes,
)
from app.premios import registrar_premios
from app.routers.reports import report
from app.routers.tasks import estado_da_tarefa
from app.security import create_access_token, hash_password, verify_password
from app.setup_state import setup_required
from app.visto import marcar_assunto_visto, marcar_visto_pai
from app.web.deps import SESSION_COOKIE, AdminWeb, MaybeUser, RedirectTo

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(tags=["web"])

WEEKDAY_NAMES = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

# Como chamar "o período de agora" de cada periodicidade. "Feito neste período"
# está certo e não é como ninguém fala.
ROTULO_DO_PERIODO = {
    Periodicity.DAILY: "hoje",
    Periodicity.WEEKLY: "hoje",
    Periodicity.MONTHLY: "este mês",
    Periodicity.ONCE: "",
}
WEEKDAY_INICIAIS = ["S", "T", "Q", "Q", "S", "S", "D"]
MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]

# Janelas do relatório. Uma semana, um mês e um trimestre cobrem "como foi
# esses dias", "como foi o mês" e "está melhorando?".
JANELAS = {7: "7 dias", 30: "30 dias", 90: "3 meses"}

TIPO_ROTULOS = {Kind.TROMBADICE: "Trombadice", Kind.CONQUISTA: "Conquista"}


def _tipos_de_trombadice(db: DbSession, incluir_inativos: bool = False) -> list[TrombadiceCategory]:
    """A lista que o pai cadastrou, na ordem que ele escolheu.

    Os inativos entram só onde precisam aparecer (a página de tipos e a
    correção de uma anotação antiga): oferecer no cadastro o que ele aposentou
    seria desfazer a aposentadoria."""
    query = select(TrombadiceCategory).order_by(TrombadiceCategory.position, TrombadiceCategory.name)
    if not incluir_inativos:
        query = query.where(TrombadiceCategory.is_active)
    return list(db.scalars(query))


def _redirect(url: str) -> RedirectResponse:
    # 303 so the browser switches to GET - without it a refresh would resubmit
    # the form.
    return RedirectResponse(url, status_code=303)


def _tarefa_do_filho(db: DbSession, task_id: str, child_id: int) -> int | None:
    """Só aceita a tarefa se ela for daquele filho - atrelar a tarefa de um
    irmão faria o registro afirmar uma coisa falsa. Na dúvida, sem tarefa."""
    if not task_id:
        return None
    task = db.get(Task, int(task_id))
    return task.id if task is not None and task.child_id == child_id else None


def _campos_da_trombadice(
    db: DbSession,
    child_id: int,
    task_id: str,
    category_id: str,
    categoria_conquista: str,
    kind: str,
) -> tuple[int, int | None, int | None, ConquistaCategory | None, Kind]:
    """Resolve filho, tarefa e tipo a partir do que o formulário mandou.

    Com tarefa escolhida, ela é que diz **de quem é** o registro - a tarefa
    pertence a um filho só. Por isso o campo de filho some da tela quando há
    tarefa: já está respondido.

    Título não está aqui e não volta: desde que o tipo virou lista cadastrada,
    o título de tela sai do tipo escolhido (ou do nome da tarefa) na leitura -
    ver `Trombadice.display_title`.
    """
    tipo = Kind(kind) if kind in {k.value for k in Kind} else Kind.TROMBADICE

    # Conquista não se atrela a tarefa: o vínculo existe pra dizer o que **não**
    # foi cumprido, e diria o contrário do que significa.
    tarefa = db.get(Task, int(task_id)) if task_id and tipo is Kind.TROMBADICE else None
    if tarefa is not None:
        child_id = tarefa.child_id

    if tipo is Kind.CONQUISTA:
        # O formulário manda as duas listas e só a do tipo escolhido vale. Assim
        # nenhuma precisa ser desabilitada no navegador: o CSS esconde a outra e
        # o servidor ignora o que ela mandou.
        conquista = (
            ConquistaCategory(categoria_conquista)
            if categoria_conquista in {c.value for c in ConquistaCategory}
            else CONQUISTA_PADRAO
        )
        return child_id, None, None, conquista, tipo

    # Trombadice: o tipo tem que existir de verdade. Vazio ou inventado devolve
    # None, e quem chama recusa - sem tipo a anotação não diz o que aconteceu.
    escolhido = db.get(TrombadiceCategory, int(category_id)) if category_id.isdigit() else None
    return (
        child_id,
        tarefa.id if tarefa is not None else None,
        escolhido.id if escolhido is not None else None,
        None,
        tipo,
    )


def _filho_valido(db: DbSession, child_id: str) -> int | None:
    """Vazio, ou qualquer coisa que não seja uma conta de filho de verdade,
    quer dizer "pra todos os filhos"."""
    if not child_id:
        return None
    child = db.get(User, int(child_id))
    return child.id if child is not None and child.role is Role.CHILD else None


def _children(db: DbSession) -> list[User]:
    return list(db.scalars(select(User).where(User.role == Role.CHILD).order_by(User.display_name)))


def _local_input(moment: datetime) -> str:
    """Formats for <input type="datetime-local">, which has no timezone."""
    return moment.astimezone().strftime("%Y-%m-%dT%H:%M")


# Para os formulários de edição preencherem o campo de data sem cada rota ter
# que formatar tudo de novo antes de renderizar.
templates.env.filters["hora_local"] = _local_input
templates.env.filters["minutos"] = fmt_minutos
templates.env.filters["data_curta"] = fmt_data


def _parse_local(value: str) -> datetime:
    """<input type="datetime-local"> submits wall-clock with no offset; the
    server attaches its own zone, which is the same house."""
    return datetime.fromisoformat(value).astimezone()


def _parse_dia(value: str) -> date | None:
    """<input type="date"> manda "AAAA-MM-DD", ou vazio quando a pessoa limpou
    o campo - e limpar é a única forma de desfazer uma data cadastrada errada.

    Estoura ValueError no que não for data, em vez de devolver None junto com o
    campo vazio: quem chama decide, e as duas decisões são diferentes - criando
    conta não há data anterior pra preservar, editando há.

    Nada de `astimezone()` aqui, ao contrário do `_parse_local` acima: dia de
    aniversário não tem hora, e colar o fuso do servidor num dia é o jeito de
    ele virar o dia anterior em algum lugar."""
    return date.fromisoformat(value) if value.strip() else None


TEMA_COOKIE = "trombadario_tema"
TEMAS = ("sistema", "claro", "escuro")


def _tema(request: Request) -> str:
    """Nunca devolve o que veio no cookie sem conferir: esse valor vai parar
    dentro de um atributo do <html>."""
    escolhido = request.cookies.get(TEMA_COOKIE, "")
    return escolhido if escolhido in TEMAS else "sistema"


def _render(request: Request, template: str, user: User | None = None, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name=template,
        context={"user": user, "tema": _tema(request), **context},
    )


@router.post("/tema")
def tema_set(
    request: Request,
    valor: Annotated[str, Form()],
    next: Annotated[str, Form()] = "/",
):
    # Só caminho de dentro de casa. Sem isso, um "next" com http:// ou //outro
    # transformaria o botão de tema em redirecionamento para fora.
    destino = next if next.startswith("/") and not next.startswith("//") else "/"

    response = _redirect(destino)
    if valor == "sistema":
        response.delete_cookie(TEMA_COOKIE)
    elif valor in TEMAS:
        # Um ano: é preferência de aparência, não sessão. Sem HttpOnly de
        # propósito - não protege nada e não custa nada.
        response.set_cookie(TEMA_COOKIE, valor, max_age=31536000, samesite="strict")
    return response


# --------------------------------------------------------------------------
# Primeiro acesso
# --------------------------------------------------------------------------


@router.get("/setup", response_class=HTMLResponse)
def setup_form(request: Request, db: DbSession):
    if not setup_required(db):
        return _redirect("/login")
    return _render(request, "setup.html")


@router.post("/setup")
def setup_submit(
    request: Request,
    db: DbSession,
    username: Annotated[str, Form()],
    display_name: Annotated[str, Form()],
    password: Annotated[str, Form()],
    password_confirm: Annotated[str, Form()],
):
    if not setup_required(db):
        return _redirect("/login")

    error = None
    if len(username.strip()) < 3:
        error = "O usuário precisa de pelo menos 3 caracteres"
    elif len(password) < 6:
        error = "A senha precisa de pelo menos 6 caracteres"
    elif password != password_confirm:
        error = "As senhas não conferem"

    if error:
        return _render(request, "setup.html", error=error, username=username,
                       display_name=display_name)

    db.add(
        User(
            username=username.strip(),
            password_hash=hash_password(password),
            display_name=display_name.strip() or username.strip(),
            role=Role.ADMIN,
        )
    )
    db.commit()
    return _redirect("/login")


# --------------------------------------------------------------------------
# Sessão
# --------------------------------------------------------------------------


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request, db: DbSession, user: MaybeUser):
    if setup_required(db):
        return _redirect("/setup")
    if user is not None and user.role is Role.ADMIN:
        return _redirect("/")
    return _render(request, "login.html")


@router.post("/login")
def login_submit(
    request: Request,
    db: DbSession,
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return _render(request, "login.html", error="Usuário ou senha inválidos")

    if user.role is not Role.ADMIN:
        return _render(request, "login.html", child_blocked=True)

    response = _redirect("/")
    response.set_cookie(
        SESSION_COOKIE,
        create_access_token(user.username, user.role.value),
        httponly=True,
        samesite="strict",
        # HTTP on the home LAN, so Secure would make the cookie undeliverable.
        secure=False,
        max_age=60 * 60 * 24 * 30,
    )
    return response


@router.post("/logout")
def logout():
    response = _redirect("/login")
    response.delete_cookie(SESSION_COOKIE)
    return response


# --------------------------------------------------------------------------
# Painel
# --------------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: DbSession, user: AdminWeb):
    """Hoje: o saldo de tela de cada filho e os descontos do dia, pela mesma
    conta da API (`saldo_do_dia`)."""
    now = datetime.now(UTC)
    punishments = list(db.scalars(select(Punishment).order_by(Punishment.starts_at.desc())))
    recentes = list(
        db.scalars(select(Trombadice).order_by(Trombadice.occurred_at.desc()).limit(10))
    )
    filhos = _children(db)
    hoje = hoje_local()
    # Grava os prêmios atingidos antes do saldo: o bônus do fim de semana sai
    # deles. Mesma ordem da API (`/api/hoje`).
    progresso = {f.id: registrar_premios(db, f.id, hoje) for f in filhos}
    ganhos = {
        f.id: list(
            db.scalars(
                select(EarnedReward)
                .where(EarnedReward.child_id == f.id)
                .order_by(EarnedReward.reached_on.desc(), EarnedReward.id.desc())
                .limit(30)
            )
        )
        for f in filhos
    }
    return _render(
        request,
        "index.html",
        user=user,
        saldos=[(f, saldo_do_dia(db, f.id, hoje)) for f in filhos],
        progresso=progresso,
        ganhos=ganhos,
        hoje=hoje,
        # Castigo em dias ainda valendo, de antes dos Combinados. Some sozinho
        # quando o último acabar.
        ativos=[p for p in punishments if p.is_active_at(now)],
        recentes=recentes,
        children={c.id: c for c in filhos},
    )


# --------------------------------------------------------------------------
# Descontos de tela
# --------------------------------------------------------------------------


@router.get("/descontos", response_class=HTMLResponse)
def descontos_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    editar: int | None = None,
):
    query = select(ScreenPenalty).order_by(ScreenPenalty.day.desc(), ScreenPenalty.id.desc())
    if child_id:
        query = query.where(ScreenPenalty.child_id == child_id)
    filhos = _children(db)
    return _render(
        request,
        "descontos.html",
        user=user,
        descontos=list(db.scalars(query.limit(200))),
        children={c.id: c for c in filhos},
        filhos=filhos,
        selected_child=child_id,
        editando=editar,
        tem_castigo_antigo=db.scalar(select(Punishment.id).limit(1)) is not None,
    )


def _voltar(form: dict[str, str], padrao: str = "/descontos") -> str:
    """Pra onde voltar depois de mexer num desconto ou prêmio: a página de onde
    veio (Hoje ou Descontos), nunca um endereço de fora."""
    destino = form.get("voltar", "")
    return destino if destino.startswith("/") and not destino.startswith("//") else padrao


@router.post("/descontos/{penalty_id}/perdoar")
async def desconto_perdoar(penalty_id: int, request: Request, db: DbSession, user: AdminWeb):
    """Perdoar e desfazer o perdão no mesmo botão: um toque errado não pode
    perdoar pra sempre."""
    form = await _form(request)
    desconto = db.get(ScreenPenalty, penalty_id)
    if desconto is not None:
        desconto.forgiven_at = None if desconto.forgiven_at else datetime.now(UTC)
        db.commit()
    return _redirect(_voltar(form))


@router.post("/descontos/{penalty_id}/editar")
async def desconto_editar(penalty_id: int, request: Request, db: DbSession, user: AdminWeb):
    form = await _form(request)
    desconto = db.get(ScreenPenalty, penalty_id)
    minutos = _numero(form.get("minutes", ""), 0)
    if desconto is not None and 1 <= minutos <= 1440:
        desconto.minutes = minutos
        try:
            desconto.day = date.fromisoformat(form.get("day", ""))
        except ValueError:
            pass
        db.commit()
    return _redirect(_voltar(form))


@router.post("/premios/{reward_id}/entregar")
async def premio_entregar(reward_id: int, request: Request, db: DbSession, user: AdminWeb):
    """Entregue e desfazer no mesmo botão, como Perdoar."""
    form = await _form(request)
    premio = db.get(EarnedReward, reward_id)
    if premio is not None:
        premio.delivered_at = None if premio.delivered_at else datetime.now(UTC)
        db.commit()
    return _redirect(_voltar(form, padrao="/"))


@router.post("/premios/{reward_id}/anular")
async def premio_anular(reward_id: int, request: Request, db: DbSession, user: AdminWeb):
    """Anular (e desfazer) o prêmio que não devia ter saído. Não apaga: apagado,
    a próxima leitura o gravaria de novo (ver `models.EarnedReward`)."""
    form = await _form(request)
    premio = db.get(EarnedReward, reward_id)
    if premio is not None:
        premio.canceled_at = None if premio.canceled_at else datetime.now(UTC)
        db.commit()
    return _redirect(_voltar(form, padrao="/"))


@router.post("/descontos/{penalty_id}/delete")
async def desconto_delete(penalty_id: int, request: Request, db: DbSession, user: AdminWeb):
    form = await _form(request)
    desconto = db.get(ScreenPenalty, penalty_id)
    if desconto is not None:
        db.delete(desconto)
        db.commit()
    return _redirect(_voltar(form))


# --------------------------------------------------------------------------
# Trombadices
# --------------------------------------------------------------------------


def _mes_pedido(mes: str | None, dia_escolhido: date | None) -> date:
    """Qual mês o calendário abre: o pedido, senão o do dia filtrado, senão o
    de hoje."""
    if mes:
        try:
            return date.fromisoformat(f"{mes}-01")
        except ValueError:
            pass
    return (dia_escolhido or hoje_local()).replace(day=1)


@router.get("/trombadices", response_class=HTMLResponse)
def trombadices_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    kind: str | None = None,
    category_id: int | None = None,
    conquista_category: str | None = None,
    dia: date | None = None,
    q: str | None = None,
    mes: str | None = None,
    editar: int | None = None,
    erro: str | None = None,
):
    conquista = (
        ConquistaCategory(conquista_category)
        if conquista_category in {c.value for c in ConquistaCategory}
        else None
    )
    tipo = Kind(kind) if kind in {k.value for k in Kind} else None

    base = select(Trombadice)
    if child_id:
        base = base.where(Trombadice.child_id == child_id)
    if tipo is not None:
        base = base.where(Trombadice.kind == tipo)
    # Dois filtros porque são duas listas: a do pai (trombadice) e o enum
    # fechado (conquista). Ver o mesmo par em routers/trombadices.py.
    if category_id:
        base = base.where(Trombadice.category_id == category_id)
    if conquista is not None:
        base = base.where(Trombadice.conquista_category == conquista)
    if q and (termo := q.strip()):
        alvo = f"%{termo}%"
        nomes = select(TrombadiceCategory.id).where(TrombadiceCategory.name.ilike(alvo))
        base = base.where(
            or_(
                Trombadice.title.ilike(alvo),
                Trombadice.description.ilike(alvo),
                Trombadice.category_id.in_(nomes),
            )
        )

    # O calendário mostra os dias que existem **com os outros filtros já
    # aplicados**: filtrar por "agressão" e ver dias clicáveis sem nenhuma
    # agressão seria mentira.
    dias_com_registro = {data_local(t.occurred_at) for t in db.scalars(base)}

    query = base.order_by(Trombadice.occurred_at.desc(), Trombadice.id.desc())
    if dia is not None:
        inicio, fim = intervalo(dia, dia)
        query = query.where(Trombadice.occurred_at >= inicio, Trombadice.occurred_at < fim)

    children = _children(db)
    mes_aberto = _mes_pedido(mes, dia)
    editando = db.get(Trombadice, editar) if editar else None
    ativos = _tipos_de_trombadice(db)
    # Corrigir uma anotação de tipo aposentado não pode trocar o que aconteceu:
    # o tipo dela entra na lista do formulário mesmo desativado.
    do_formulario = ativos
    if editando is not None and editando.category is not None and editando.category not in ativos:
        do_formulario = [*ativos, editando.category]
    # O custo de cada tipo entra no rótulo da <option>: sem JavaScript nenhum, o
    # pai lê "Mentir - perde 2h" na hora de escolher em vez de descobrir depois.
    filho_do_formulario = _filho_do_formulario(children, editando, child_id)
    url = _construtor_de_url(
        "/trombadices",
        {
            "child_id": child_id,
            "kind": tipo.value if tipo else None,
            "category_id": category_id,
            "conquista_category": conquista.value if conquista else None,
            "q": q,
            "dia": dia,
            "mes": mes,
        },
    )
    return _render(
        request,
        "trombadices.html",
        user=user,
        trombadices=list(db.scalars(query)),
        children=children,
        children_by_id={c.id: c for c in children},
        tasks=list(db.scalars(select(Task).where(Task.is_active).order_by(Task.name))),
        selected_child=child_id,
        tipos_de_trombadice=do_formulario,
        custo_do_tipo=_custo_dos_tipos(db, do_formulario, filho_do_formulario),
        filho_do_formulario=filho_do_formulario,
        escolhido=None,
        categorias_conquista=ROTULO_DA_CONQUISTA,
        chips_categoria=_chips_de_categoria(url, ativos, tipo, category_id, conquista),
        filtrando_categoria=bool(category_id) or conquista is not None,
        category_id=category_id,
        conquista_category=conquista,
        tipos=TIPO_ROTULOS,
        tipo_escolhido=tipo,
        busca=q or "",
        dia_escolhido=dia,
        agora=_local_input(datetime.now(UTC)),
        erro=erro,
        # Editar reaproveita o formulário de cima em vez de abrir uma página
        # nova: é o mesmo formulário, com os campos preenchidos.
        editando=editando,
        url=url,
        **_calendario(mes_aberto, dias_com_registro),
    )


def _filho_do_formulario(
    children: list[User], editando: Trombadice | None, child_id: int | None
) -> int | None:
    """De quem é a anotação que o formulário está montando, para o custo de cada
    tipo ser o custo **daquele** filho: recorrência é por criança.

    Editando, é o filho do registro; senão o do filtro, senão o primeiro da
    lista - a mesma ordem em que o `<select>` já vem marcado."""
    if editando is not None:
        return editando.child_id
    if child_id:
        return child_id
    return children[0].id if children else None


def _custo_dos_tipos(
    db: DbSession, tipos: list[TrombadiceCategory], child_id: int | None
) -> dict[int, tuple[int, int]]:
    """Quanto cada tipo custaria hoje para este filho: `{tipo_id: (minutos, vez)}`.

    Fica vazio sem filho escolhido - e o template então não promete nada."""
    if child_id is None:
        return {}
    dia = hoje_local()
    return {t.id: custo(db, child_id, t, dia) for t in tipos}


@router.get("/trombadices/tipos-select", response_class=HTMLResponse)
def trombadice_tipos_select(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    category_id: int | None = None,
):
    """Só o bloco do seletor de tipo, com o custo recalculado para outro filho.

    O custo é por criança, então trocar o filho no formulário tem que trocar os
    rótulos. Alvo de um `hx-get` no `change` do seletor de filho; sem JavaScript
    o bloco simplesmente não atualiza e o render inicial da página continua
    correto - mesma degradação dos filtros da lista."""
    tipos = _tipos_de_trombadice(db)
    return _render(
        request,
        "_tipos_select.html",
        user=user,
        tipos_de_trombadice=tipos,
        custo_do_tipo=_custo_dos_tipos(db, tipos, child_id),
        editando=None,
        escolhido=category_id,
    )


def _chips_de_categoria(
    url,
    tipos: list[TrombadiceCategory],
    tipo_escolhido: Kind | None,
    category_id: int | None,
    conquista: ConquistaCategory | None,
) -> list[dict]:
    """Os chips de filtro por tipo, das duas listas.

    O endereço de cada um sai daqui, e não do template, porque cada chip mexe em
    **dois** parâmetros: liga o dele e desliga o da outra lista, senão marcar
    "Mentira" depois de "Foi gentil" pediria as duas coisas ao mesmo tempo e não
    acharia nada. Jinja não desempacota `**kwargs` numa chamada, então montar
    isso lá viraria uma sopa de `if`.

    Com um tipo escolhido, só a lista dele: oferecer "falta de respeito" numa
    lista de conquistas seria oferecer um filtro que nunca acha nada."""
    chips = []
    if tipo_escolhido is not Kind.CONQUISTA:
        chips += [
            {
                "url": url(category_id=c.id, conquista_category=None),
                "rotulo": c.name,
                "ativo": category_id == c.id,
            }
            for c in tipos
        ]
    if tipo_escolhido is not Kind.TROMBADICE:
        chips += [
            {
                "url": url(category_id=None, conquista_category=c.value),
                "rotulo": rotulo,
                "ativo": conquista is c,
            }
            for c, rotulo in ROTULO_DA_CONQUISTA.items()
        ]
    return chips


def _construtor_de_url(base: str, atual: dict):
    """Devolve uma função que remonta o endereço da página trocando um filtro e
    mantendo os outros.

    Existe porque montar isso no template com concatenação vira uma sopa de
    `if` e um `&` esquecido em algum ramo. Aqui é uma linha e o urlencode cuida
    do escape."""

    def url(**mudancas) -> str:
        params = {**atual, **mudancas}
        limpos = {k: str(v) for k, v in params.items() if v not in (None, "")}
        return f"{base}?{urlencode(limpos)}" if limpos else base

    return url


def _calendario(mes_aberto: date, dias_com_registro: set[date]) -> dict:
    return {
        "mes_aberto": mes_aberto,
        "mes_nome": f"{MESES[mes_aberto.month - 1]} de {mes_aberto.year}",
        "mes_anterior": mes_anterior(mes_aberto).strftime("%Y-%m"),
        "mes_seguinte": mes_seguinte(mes_aberto).strftime("%Y-%m"),
        "semanas": semanas_do_mes(mes_aberto),
        "dias_com_registro": dias_com_registro,
        "iniciais": WEEKDAY_INICIAIS,
        "hoje": hoje_local(),
    }


@router.post("/trombadices")
def trombadice_create(
    db: DbSession,
    user: AdminWeb,
    child_id: Annotated[int, Form()],
    occurred_at: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
    task_id: Annotated[str, Form()] = "",
    kind: Annotated[str, Form()] = "trombadice",
    category_id: Annotated[str, Form()] = "",
    categoria_conquista: Annotated[str, Form()] = "outra_boa",
):
    filho, tarefa, tipo_id, conquista, tipo = _campos_da_trombadice(
        db, child_id, task_id, category_id, categoria_conquista, kind
    )
    if tipo is Kind.TROMBADICE and tipo_id is None:
        # Sem tipo não sobra registro nenhum: a anotação não diria o que
        # aconteceu. Volta sem gravar, com a página explicando.
        return _redirect("/trombadices?erro=sem-tipo")

    trombadice = Trombadice(
        # Sem título: ele sai do tipo (ou da tarefa) na leitura - ver
        # `Trombadice.display_title`.
        title="",
        description=description.strip(),
        kind=tipo,
        category_id=tipo_id,
        conquista_category=conquista,
        occurred_at=_parse_local(occurred_at),
        child_id=filho,
        task_id=tarefa,
        author_id=user.id,
    )
    db.add(trombadice)
    # `flush` antes do desconto: ele guarda o id da anotação que o gerou, e a
    # anotação só tem id depois de ir ao banco. As duas coisas num commit só -
    # anotação registrada sem o desconto dela seria metade do que o pai pediu.
    db.flush()
    criar_desconto_automatico(db, trombadice, user)
    db.commit()
    return _redirect("/trombadices")


@router.post("/trombadices/{trombadice_id}/editar")
def trombadice_edit(
    trombadice_id: int,
    db: DbSession,
    user: AdminWeb,
    child_id: Annotated[int, Form()],
    occurred_at: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
    task_id: Annotated[str, Form()] = "",
    category_id: Annotated[str, Form()] = "",
    categoria_conquista: Annotated[str, Form()] = "outra_boa",
):
    """Corrigir o que já foi cadastrado - a data errada, o tipo errado, o filho
    errado.

    Só o pai chega aqui: `AdminWeb` é a mesma dependência de todo o painel, e o
    painel inteiro é admin-only por decisão de segurança (ver CLAUDE.md)."""
    trombadice = db.get(Trombadice, trombadice_id)
    if trombadice is None:
        return _redirect("/trombadices")

    # O tipo do registro não se edita - trombadice não vira conquista. Vale o
    # que já está gravado, e a lista de categoria é a dele.
    filho, tarefa, tipo_id, conquista, _ = _campos_da_trombadice(
        db, child_id, task_id, category_id, categoria_conquista, trombadice.kind.value
    )
    if trombadice.kind is Kind.TROMBADICE and tipo_id is None:
        return _redirect(f"/trombadices?editar={trombadice_id}&erro=sem-tipo")

    # `title` fica como está: em registro antigo é texto escrito à mão, e
    # reescrevê-lo com o nome do tipo apagaria o que o pai contou naquele dia.
    trombadice.description = description.strip()
    if trombadice.kind is Kind.TROMBADICE:
        trombadice.category_id = tipo_id
    else:
        trombadice.conquista_category = conquista
    trombadice.occurred_at = _parse_local(occurred_at)
    trombadice.child_id = filho
    trombadice.task_id = tarefa
    # `author_id` fica como está: quem cadastrou continua sendo quem cadastrou.
    db.commit()
    return _redirect("/trombadices")


@router.post("/trombadices/{trombadice_id}/delete")
def trombadice_delete(trombadice_id: int, db: DbSession, user: AdminWeb):
    if (trombadice := db.get(Trombadice, trombadice_id)) is not None:
        # Leva junto o castigo que ficaria sem causa nenhuma - castigo solto é
        # punição que a criança lê sem saber de onde veio (ver `app/castigos.py`).
        apagar_castigos_sem_causa(db, trombadice)
        db.delete(trombadice)
        db.commit()
    return _redirect("/trombadices")


# --------------------------------------------------------------------------
# Tipos de trombadice
# --------------------------------------------------------------------------


def _em_uso(db: DbSession) -> dict[int, int]:
    """Quantas anotações apontam para cada tipo - uma consulta agrupada, não uma
    por linha. É o que decide se o botão de apagar aparece."""
    linhas = db.execute(
        select(Trombadice.category_id, func.count(Trombadice.id))
        .where(Trombadice.category_id.is_not(None))
        .group_by(Trombadice.category_id)
    )
    return dict(linhas.all())


@router.get("/tipos")
def tipos_page(user: AdminWeb, editar: int | None = None, erro: str | None = None):
    """A página de tipos virou a de Combinados; o endereço antigo continua
    levando pra lá, com o que vinha na query."""
    query = urlencode({k: v for k, v in {"editar": editar, "erro": erro}.items() if v})
    return _redirect(f"/combinados{'?' + query if query else ''}")


@router.get("/combinados", response_class=HTMLResponse)
def combinados_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    editar: int | None = None,
    erro: str | None = None,
    editar_premio: int | None = None,
):
    tipos = _tipos_de_trombadice(db, incluir_inativos=True)
    filhos = _children(db)
    return _render(
        request,
        "combinados.html",
        user=user,
        tipos=tipos,
        escada_do_tipo={t.id: escada(t) for t in tipos},
        em_uso=_em_uso(db),
        editando=db.get(TrombadiceCategory, editar) if editar else None,
        erro=erro,
        proxima_posicao=max((t.position for t in tipos), default=-1) + 1,
        filhos=filhos,
        regras_do_filho={f.id: db.get(ScreenRules, f.id) for f in filhos},
        premios=list(db.scalars(select(GeneralReward).order_by(GeneralReward.position))),
        premio_editando=db.get(GeneralReward, editar_premio) if editar_premio else None,
        fmt_minutos=fmt_minutos,
        fmt_semanas=fmt_semanas,
    )


def _numero(texto: str, antes: int) -> int:
    """Texto que não é número mantém o valor que já estava: o navegador não sabe
    recusar isso sozinho, e apagar o campo por causa de um dedo torto seria pior
    que ignorar."""
    return int(texto) if texto.strip().isdigit() else antes


def _config_combinados(form: dict[str, str], atual: TrombadiceCategory | None) -> dict | None:
    """A escada e o prêmio do tipo, lidos do formulário. `None` = o pai se
    contradisse (teto abaixo da 1ª vez) e a página tem que dizer isso."""

    def campo(nome: str, padrao: int) -> int:
        return _numero(form.get(nome, ""), getattr(atual, nome) if atual else padrao)

    config = {
        "first_minutes": campo("first_minutes", 0),
        "step_minutes": campo("step_minutes", 0),
        "steps": max(1, min(campo("steps", 3), 10)),
        "cap_minutes": campo("cap_minutes", 0),
        "reset_days": campo("reset_days", 7),
        "reward_weeks": campo("reward_weeks", 0),
        "reward_minutes": campo("reward_minutes", 0),
        "reward_text": form.get("reward_text", atual.reward_text if atual else "").strip()[:120],
    }
    if config["cap_minutes"] and config["cap_minutes"] < config["first_minutes"]:
        return None
    return config


def _nome_em_uso(db: DbSession, nome: str, ignorando: int | None = None) -> bool:
    query = select(TrombadiceCategory).where(func.lower(TrombadiceCategory.name) == nome.lower())
    if ignorando is not None:
        query = query.where(TrombadiceCategory.id != ignorando)
    return db.scalar(query) is not None


async def _form(request: Request) -> dict[str, str]:
    return {k: v for k, v in (await request.form()).items() if isinstance(v, str)}


@router.post("/tipos")
async def tipo_create(request: Request, db: DbSession, user: AdminWeb):
    form = await _form(request)
    nome = form.get("name", "").strip()
    if not nome:
        return _redirect("/combinados")
    if _nome_em_uso(db, nome):
        # Dois "Mentira" na lista partiriam o relatório ao meio sem ninguém
        # perceber - as anotações ficariam divididas entre os dois.
        return _redirect("/combinados?erro=nome-repetido")
    config = _config_combinados(form, None)
    if config is None:
        return _redirect("/combinados?erro=teto-menor")
    ultima = db.scalar(select(func.max(TrombadiceCategory.position)))
    posicao = form.get("position", "")
    db.add(
        TrombadiceCategory(
            name=nome,
            position=int(posicao) if posicao.isdigit() else (0 if ultima is None else ultima + 1),
            **config,
        )
    )
    db.commit()
    return _redirect("/combinados")


@router.post("/tipos/{category_id}/editar")
async def tipo_edit(category_id: int, request: Request, db: DbSession, user: AdminWeb):
    tipo = db.get(TrombadiceCategory, category_id)
    form = await _form(request)
    nome = form.get("name", "").strip()
    if tipo is None or not nome:
        return _redirect("/combinados")
    if _nome_em_uso(db, nome, ignorando=category_id):
        return _redirect(f"/combinados?editar={category_id}&erro=nome-repetido")
    config = _config_combinados(form, tipo)
    if config is None:
        return _redirect(f"/combinados?editar={category_id}&erro=teto-menor")
    # Renomear vale para o que já está gravado junto: o registro aponta a linha,
    # não uma cópia do nome, então corrigir "Mentria" conserta o histórico
    # inteiro de uma vez.
    tipo.name = nome
    if (posicao := form.get("position", "")).isdigit():
        tipo.position = int(posicao)
    for campo, valor in config.items():
        setattr(tipo, campo, valor)
    db.commit()
    return _redirect("/combinados")


@router.post("/tipos/{category_id}/toggle")
def tipo_toggle(category_id: int, db: DbSession, user: AdminWeb):
    """Aposentar um tipo sem mexer no que passou - mesma ideia da tarefa
    pausada. Desativado some da hora de registrar e continua nomeando o que já
    foi registrado com ele."""
    if (tipo := db.get(TrombadiceCategory, category_id)) is not None:
        tipo.is_active = not tipo.is_active
        db.commit()
    return _redirect("/combinados")


@router.post("/tipos/{category_id}/delete")
def tipo_delete(category_id: int, db: DbSession, user: AdminWeb):
    """Só apaga o que nunca foi usado - com anotação apontando para ele, apagar
    deixaria registro sem dizer o que aconteceu. Para tirar da frente sem mexer
    no passado existe o desativar."""
    tipo = db.get(TrombadiceCategory, category_id)
    if tipo is None:
        return _redirect("/combinados")
    if _em_uso(db).get(category_id):
        return _redirect("/combinados?erro=em-uso")
    db.delete(tipo)
    db.commit()
    return _redirect("/combinados")


@router.post("/combinados/tela/{child_id}")
async def regras_de_tela_save(child_id: int, request: Request, db: DbSession, user: AdminWeb):
    if _filho_valido(db, str(child_id)) is None:
        return _redirect("/combinados")
    form = await _form(request)
    regras = db.get(ScreenRules, child_id)
    if regras is None:
        regras = ScreenRules(child_id=child_id)
        db.add(regras)

    def campo(nome: str, teto: int) -> int:
        return min(_numero(form.get(nome, ""), getattr(regras, nome) or 0), teto)

    regras.phone_minutes = campo("phone_minutes", 1440)
    regras.game_minutes = campo("game_minutes", 1440)
    regras.deduct_order = "phone" if form.get("deduct_order") == "phone" else "game"
    # Checkbox desmarcado não vem no formulário: ausência é "não".
    regras.carry_over = form.get("carry_over") == "1"
    regras.carry_max_days = campo("carry_max_days", 30)
    regras.weekend_bonus_cap = campo("weekend_bonus_cap", 1440)
    try:
        # Em branco = a partir de hoje (ver `put_screen_rules`).
        regras.since = date.fromisoformat(form["since"]) if form.get("since") else hoje_local()
    except ValueError:
        pass
    db.commit()
    return _redirect("/combinados#tela")


def _premio_do_form(form: dict[str, str], atual: GeneralReward | None) -> dict | None:
    semanas = _numero(form.get("weeks", ""), atual.weeks if atual else 0)
    minutos = _numero(form.get("minutes", ""), atual.minutes if atual else 0)
    texto = form.get("text", "").strip()[:120]
    # Sem semanas, ou sem nada a ganhar, não é prêmio: seria uma linha vazia na
    # folha impressa.
    if not 1 <= semanas <= 52 or (minutos <= 0 and not texto):
        return None
    return {"weeks": semanas, "minutes": min(minutos, 1440), "text": texto}


@router.post("/combinados/premios")
async def premio_create(request: Request, db: DbSession, user: AdminWeb):
    dados = _premio_do_form(await _form(request), None)
    if dados is None:
        return _redirect("/combinados?erro=premio-vazio#premios")
    ultima = db.scalar(select(func.max(GeneralReward.position)))
    db.add(GeneralReward(position=0 if ultima is None else ultima + 1, **dados))
    db.commit()
    return _redirect("/combinados#premios")


@router.post("/combinados/premios/{reward_id}/editar")
async def premio_edit(reward_id: int, request: Request, db: DbSession, user: AdminWeb):
    premio = db.get(GeneralReward, reward_id)
    if premio is None:
        return _redirect("/combinados#premios")
    dados = _premio_do_form(await _form(request), premio)
    if dados is None:
        return _redirect(f"/combinados?editar_premio={reward_id}&erro=premio-vazio#premios")
    for campo, valor in dados.items():
        setattr(premio, campo, valor)
    db.commit()
    return _redirect("/combinados#premios")


@router.post("/combinados/premios/{reward_id}/delete")
def premio_delete(reward_id: int, db: DbSession, user: AdminWeb):
    if (premio := db.get(GeneralReward, reward_id)) is not None:
        db.delete(premio)
        db.commit()
    return _redirect("/combinados#premios")


@router.get("/combinados/folha", response_class=HTMLResponse)
def combinados_folha(
    request: Request, db: DbSession, user: AdminWeb, child_id: int | None = None
):
    """A folha A4 dos Combinados, pronta para imprimir: a mesma tabela "Se
    fizer, perde / Se não fizer, ganha" que a casa já tinha na parede, agora
    montada do que está cadastrado - assim o papel e o app nunca discordam."""
    filhos = _children(db)
    filho = next((f for f in filhos if f.id == child_id), filhos[0] if filhos else None)
    regras = db.get(ScreenRules, filho.id) if filho else None
    tipos = [t for t in _tipos_de_trombadice(db) if t.first_minutes > 0 or tem_premio(t)]
    escadas = {t.id: escada(t) for t in tipos}
    colunas = max((len(e) for e in escadas.values()), default=1) or 1
    return _render(
        request,
        "combinados_folha.html",
        user=user,
        filho=filho,
        filhos=filhos,
        regras=regras,
        tipos=tipos,
        escadas=escadas,
        colunas=colunas,
        rotulos=[rotulo_da_vez(i, colunas) for i in range(colunas)],
        premios=premios_gerais_validos(
            list(db.scalars(select(GeneralReward).order_by(GeneralReward.position)))
        ),
        frases=como_funciona(tipos, regras),
        # Os nomes das linhas de assinatura são os da folha que a casa já tinha:
        # quem assina é quem educa, e nem todo mundo que educa tem conta aqui.
        assinaturas=([filho.display_name] if filho else []) + ["Pai", "Mãe"],
        tem_premio=tem_premio,
        fmt_minutos=fmt_minutos,
        fmt_semanas=fmt_semanas,
        fmt_data=fmt_data,
    )


# --------------------------------------------------------------------------
# Tarefas
# --------------------------------------------------------------------------


@router.get("/tarefas", response_class=HTMLResponse)
def tasks_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    editar: int | None = None,
):
    query = select(Task).order_by(Task.is_active.desc(), Task.name)
    if child_id:
        query = query.where(Task.child_id == child_id)
    children = _children(db)
    editando = db.get(Task, editar) if editar else None
    tarefas = list(db.scalars(query))
    hoje = hoje_local()
    return _render(
        request,
        "tarefas.html",
        user=user,
        tasks=tarefas,
        # Se o período de agora já foi cumprido é conta de calendário, não de
        # template: quem sabe fazer é a mesma função que a API usa, senão o
        # painel e o app responderiam diferente sobre a mesma tarefa.
        estado={t.id: estado_da_tarefa(t, hoje) for t in tarefas},
        rotulo_do_periodo=ROTULO_DO_PERIODO,
        children=children,
        children_by_id={c.id: c for c in children},
        selected_child=child_id,
        weekday_names=WEEKDAY_NAMES,
        editando=editando,
        # A lista de dias vem pronta: comparar dentro do template com o campo
        # "0,2,4" cru dava um `in` que casava "1" com "10,12".
        editando_dias=(
            [int(d) for d in editando.weekdays.split(",") if d] if editando else []
        ),
    )


@router.post("/tarefas")
def task_create(
    db: DbSession,
    user: AdminWeb,
    name: Annotated[str, Form()],
    child_id: Annotated[int, Form()],
    periodicity: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
    weekdays: Annotated[list[int] | None, Form()] = None,
    day_of_month: Annotated[str, Form()] = "",
):
    period = Periodicity(periodicity)
    dias = sorted(set(weekdays or [])) if period is Periodicity.WEEKLY else []
    dia_mes = int(day_of_month) if period is Periodicity.MONTHLY and day_of_month else None

    db.add(
        Task(
            name=name.strip(),
            description=description.strip(),
            periodicity=period,
            weekdays=",".join(str(d) for d in dias),
            day_of_month=dia_mes,
            child_id=child_id,
            author_id=user.id,
        )
    )
    db.commit()
    return _redirect("/tarefas")


@router.post("/tarefas/{task_id}/editar")
def task_edit(
    task_id: int,
    db: DbSession,
    user: AdminWeb,
    name: Annotated[str, Form()],
    child_id: Annotated[int, Form()],
    periodicity: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
    weekdays: Annotated[list[int] | None, Form()] = None,
    day_of_month: Annotated[str, Form()] = "",
):
    task = db.get(Task, task_id)
    if task is None:
        return _redirect("/tarefas")

    period = Periodicity(periodicity)
    task.name = name.strip()
    task.description = description.strip()
    task.periodicity = period
    # Zera o campo que a nova periodicidade não usa, senão sobra lixo de antes:
    # uma tarefa "todo dia" guardando "segunda e quarta" de quando era semanal.
    task.weekdays = (
        ",".join(str(d) for d in sorted(set(weekdays or [])))
        if period is Periodicity.WEEKLY
        else ""
    )
    task.day_of_month = (
        int(day_of_month) if period is Periodicity.MONTHLY and day_of_month else None
    )
    task.child_id = child_id
    db.commit()
    return _redirect("/tarefas")


@router.post("/tarefas/{task_id}/toggle")
def task_toggle(task_id: int, db: DbSession, user: AdminWeb):
    if (task := db.get(Task, task_id)) is not None:
        task.is_active = not task.is_active
        db.commit()
    return _redirect("/tarefas")


@router.post("/tarefas/{task_id}/delete")
def task_delete(task_id: int, db: DbSession, user: AdminWeb):
    if (task := db.get(Task, task_id)) is not None:
        db.delete(task)
        db.commit()
    return _redirect("/tarefas")


@router.post("/tarefas/{task_id}/conclusoes/{completion_id}/apagar")
def task_completion_delete(task_id: int, completion_id: int, db: DbSession, user: AdminWeb):
    """Desmarcar um "feito" - o mesmo que o filho faz pelo app, aqui sem limite
    de período: o pai corrige qualquer registro, como em todo o resto."""
    completion = db.get(TaskCompletion, completion_id)
    if completion is not None and completion.task_id == task_id:
        db.delete(completion)
        db.commit()
    return _redirect("/tarefas")


# --------------------------------------------------------------------------
# Castigos
# --------------------------------------------------------------------------


@router.get("/castigos", response_class=HTMLResponse)
def punishments_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    category_id: int | None = None,
    dia: date | None = None,
    q: str | None = None,
    mes: str | None = None,
    editar: int | None = None,
    erro: str | None = None,
):
    now = datetime.now(UTC)

    base = select(Punishment)
    if child_id:
        base = base.where(Punishment.child_id == child_id)
    if category_id:
        # Castigo não tem categoria própria: herda a das trombadices que o
        # causaram. "Filtrar por agressão" quer dizer "castigos que vieram de
        # alguma agressão", que é a pergunta de verdade.
        base = base.where(Punishment.trombadices.any(Trombadice.category_id == category_id))
    if q and (termo := q.strip()):
        base = base.where(Punishment.reason.ilike(f"%{termo}%"))

    todos = list(db.scalars(base.order_by(Punishment.starts_at.desc())))

    # Todo dia em que houve castigo, não só o de início: senão o calendário não
    # deixaria clicar no meio de uma semana de castigo.
    dias_com_registro: set[date] = set()
    for p in todos:
        fim = min(p.ended_early_at, p.ends_at) if p.ended_early_at else p.ends_at
        d = data_local(p.starts_at)
        while d <= data_local(fim):
            dias_com_registro.add(d)
            d += timedelta(days=1)

    if dia is not None:
        inicio, fim_dia = intervalo(dia, dia)
        todos = [p for p in todos if p.starts_at < fim_dia and p.ends_at >= inicio]

    children = _children(db)
    editando = db.get(Punishment, editar) if editar else None

    # A fila de cada filho: quando começaria um castigo aplicado agora. Só
    # entram os que emendam em algo, porque "começa agora" é o normal e não
    # precisa ser dito. Uma linha por filho porque o campo "Quem" pode ser
    # trocado depois de a página carregar - falar só do primeiro seria mentira
    # metade das vezes.
    fila = [(c, inicio) for c in children if (inicio := proximo_inicio(db, c.id, now)) > now]
    # O formulário já vem preenchido com o começo da fila do primeiro filho, que
    # é o que ele vem com selecionado, e o prazo um dia **depois desse começo**:
    # emendando num castigo que termina amanhã à noite, sugerir "amanhã" daria
    # um castigo que acaba antes de começar.
    comeco_sugerido = proximo_inicio(db, children[0].id, now) if children else now
    url_castigos = _construtor_de_url(
        "/castigos",
        {
            "child_id": child_id,
            "category_id": category_id,
            "q": q,
            "dia": dia,
            "mes": mes,
        },
    )
    return _render(
        request,
        "castigos.html",
        user=user,
        punishments=[(p, p.is_active_at(now), p.is_scheduled_at(now)) for p in todos],
        children=children,
        children_by_id={c.id: c for c in children},
        trombadices=list(
            db.scalars(select(Trombadice).order_by(Trombadice.occurred_at.desc()).limit(50))
        ),
        fila=fila,
        inicio_sugerido=_local_input(comeco_sugerido),
        fim_sugerido=_local_input(comeco_sugerido + timedelta(days=1)),
        editando=editando,
        editando_trombadices=[t.id for t in editando.trombadices] if editando else [],
        erro=erro,
        selected_child=child_id,
        # Castigo só vem de trombadice, então só a lista dela faz sentido aqui -
        # não existe castigo por conquista para filtrar.
        chips_categoria=_chips_de_categoria(
            url_castigos, _tipos_de_trombadice(db), Kind.TROMBADICE, category_id, None
        ),
        filtrando_categoria=bool(category_id),
        category_id=category_id,
        conquista_category=None,
        tipos=None,
        tipo_escolhido=None,
        busca=q or "",
        dia_escolhido=dia,
        url=url_castigos,
        **_calendario(_mes_pedido(mes, dia), dias_com_registro),
    )


def _causas(db: DbSession, trombadice_ids: list[int] | None, child_id: int) -> list[Trombadice]:
    """As trombadices que justificam o castigo, já filtradas pelo filho escolhido
    - marcar a de um irmão colocaria o nome dele neste castigo.

    Devolve lista vazia quando não sobra nenhuma, e quem chama trata isso como
    erro: castigo sem causa não existe (ver `_resolve_trombadices` na API)."""
    if not trombadice_ids:
        return []
    chosen = db.scalars(select(Trombadice).where(Trombadice.id.in_(trombadice_ids)))
    return [t for t in chosen if t.child_id == child_id and t.kind is Kind.TROMBADICE]


def _sem_sobreposicao_web(
    db: DbSession,
    child_id: int,
    inicio: datetime,
    fim: datetime,
    destino: str,
    ignorando: int | None = None,
) -> None:
    """A mesma checagem da API, traduzida para o jeito do painel: o navegador
    volta com `?erro=` e a página explica, em vez de ver um JSON de 400.

    Quem decide é `app.castigos.sem_sobreposicao` - a regra vive num lugar só."""
    try:
        sem_sobreposicao(db, child_id, inicio, fim, ignorando=ignorando)
    except HTTPException:
        raise RedirectTo(destino) from None


@router.post("/castigos")
def punishment_create(
    db: DbSession,
    user: AdminWeb,
    child_id: Annotated[int, Form()],
    ends_at: Annotated[str, Form()],
    starts_at: Annotated[str, Form()] = "",
    reason: Annotated[str, Form()] = "",
    trombadice_ids: Annotated[list[int] | None, Form()] = None,
):
    causas = _causas(db, trombadice_ids, child_id)
    if not causas:
        # O navegador não sabe exigir "pelo menos um checkbox marcado", então
        # quem recusa é o servidor - o mesmo que já recusa na API.
        raise RedirectTo("/castigos?erro=sem-trombadice")

    # Campo vazio = o castigo entra na fila do filho, mesma regra da API: começa
    # quando o último dele terminar, ou agora, se ele não está de castigo. O
    # formulário já vem preenchido com esse instante, então o pai vê onde vai
    # emendar antes de salvar - e pode mudar, que é o caso de registrar um
    # castigo que já tinha começado.
    inicio = (
        _parse_local(starts_at) if starts_at.strip()
        else proximo_inicio(db, child_id, datetime.now(UTC))
    )
    fim = _parse_local(ends_at)
    if fim <= inicio:
        raise RedirectTo("/castigos?erro=fim-antes-do-inicio")
    # Dois castigos valendo ao mesmo tempo não dizem nada pra criança, que só
    # pode estar de castigo ou não - a mesma recusa da API.
    _sem_sobreposicao_web(db, child_id, inicio, fim, destino="/castigos?erro=sobreposicao")

    punishment = Punishment(
        reason=reason.strip(),
        starts_at=inicio,
        ends_at=fim,
        child_id=child_id,
        author_id=user.id,
    )
    punishment.trombadices = causas
    db.add(punishment)
    db.commit()
    return _redirect("/castigos")


@router.post("/castigos/{punishment_id}/editar")
def punishment_edit(
    punishment_id: int,
    db: DbSession,
    user: AdminWeb,
    child_id: Annotated[int, Form()],
    ends_at: Annotated[str, Form()],
    starts_at: Annotated[str, Form()] = "",
    reason: Annotated[str, Form()] = "",
    trombadice_ids: Annotated[list[int] | None, Form()] = None,
):
    punishment = db.get(Punishment, punishment_id)
    if punishment is None:
        return _redirect("/castigos")

    causas = _causas(db, trombadice_ids, child_id)
    if not causas:
        raise RedirectTo(f"/castigos?editar={punishment_id}&erro=sem-trombadice#editar")

    # Quando começou passou a ser editável: cadastrado com a data errada, o
    # registro já nasceu errado, e a única saída antes disto era Encerrar - o
    # que deixava no histórico um castigo "cumprido em parte" que nunca houve.
    inicio = _parse_local(starts_at) if starts_at.strip() else punishment.starts_at
    fim = _parse_local(ends_at)
    if fim <= inicio:
        raise RedirectTo(f"/castigos?editar={punishment_id}&erro=fim-antes-do-inicio#editar")
    _sem_sobreposicao_web(
        db,
        child_id,
        inicio,
        fim,
        destino=f"/castigos?editar={punishment_id}&erro=sobreposicao#editar",
        ignorando=punishment.id,
    )

    punishment.reason = reason.strip()
    punishment.starts_at = inicio
    punishment.ends_at = fim
    punishment.child_id = child_id
    punishment.trombadices = causas
    db.commit()
    return _redirect("/castigos")


@router.post("/castigos/{punishment_id}/encerrar")
def punishment_end(punishment_id: int, db: DbSession, user: AdminWeb):
    if (punishment := db.get(Punishment, punishment_id)) is not None:
        punishment.ended_early_at = datetime.now(UTC)
        db.commit()
    return _redirect("/castigos")


@router.post("/castigos/{punishment_id}/reabrir")
def punishment_reopen(punishment_id: int, db: DbSession, user: AdminWeb):
    """Desfaz o Encerrar. Um toque errado marcava o castigo como "encerrado
    antes" para sempre, e o prazo original já ficava guardado - então voltar
    atrás é só limpar o carimbo, mesmo espírito de desmarcar tarefa e reabrir
    assunto."""
    if (punishment := db.get(Punishment, punishment_id)) is not None:
        punishment.ended_early_at = None
        db.commit()
    return _redirect("/castigos")


@router.post("/castigos/{punishment_id}/delete")
def punishment_delete(punishment_id: int, db: DbSession, user: AdminWeb):
    if (punishment := db.get(Punishment, punishment_id)) is not None:
        db.delete(punishment)
        db.commit()
    return _redirect("/castigos")


# --------------------------------------------------------------------------
# Relatório
# --------------------------------------------------------------------------


@router.get("/relatorio", response_class=HTMLResponse)
def report_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    dias: int = 30,
):
    # Chama o mesmo código que serve o app, não uma segunda contagem paralela:
    # duas implementações dariam dois números para a mesma pergunta.
    if dias not in JANELAS:
        dias = 30
    ate = hoje_local()
    dados = report(admin=user, db=db, child_id=child_id, de=ate - timedelta(days=dias - 1), ate=ate)

    children = _children(db)
    return _render(
        request,
        "relatorio.html",
        user=user,
        dados=dados,
        children=children,
        selected_child=child_id,
        dias=dias,
        janelas=JANELAS,
        # O maior valor da série é o que define a altura das barras. Sem ele o
        # template teria que fazer a conta, e Jinja é ruim nisso.
        pico=max([d.total for d in dados.por_dia] or [0]),
    )


# --------------------------------------------------------------------------
# Frases de abertura
# --------------------------------------------------------------------------


@router.get("/frases", response_class=HTMLResponse)
def splash_page(request: Request, db: DbSession, user: AdminWeb, editar: int | None = None):
    children = _children(db)
    return _render(
        request,
        "frases.html",
        user=user,
        messages=list(db.scalars(select(SplashMessage).order_by(SplashMessage.id.desc()))),
        children=children,
        children_by_id={c.id: c for c in children},
        editando=db.get(SplashMessage, editar) if editar else None,
    )


@router.post("/frases")
def splash_create(
    db: DbSession,
    user: AdminWeb,
    text: Annotated[str, Form()],
    child_id: Annotated[str, Form()] = "",
):
    db.add(SplashMessage(text=text.strip(), child_id=_filho_valido(db, child_id), author_id=user.id))
    db.commit()
    return _redirect("/frases")


@router.post("/frases/{message_id}/editar")
def splash_edit(
    message_id: int,
    db: DbSession,
    user: AdminWeb,
    text: Annotated[str, Form()],
    child_id: Annotated[str, Form()] = "",
):
    message = db.get(SplashMessage, message_id)
    if message is None:
        return _redirect("/frases")

    message.text = text.strip()
    message.child_id = _filho_valido(db, child_id)
    db.commit()
    return _redirect("/frases")


@router.post("/frases/{message_id}/toggle")
def splash_toggle(message_id: int, db: DbSession, user: AdminWeb):
    if (message := db.get(SplashMessage, message_id)) is not None:
        message.is_active = not message.is_active
        db.commit()
    return _redirect("/frases")


@router.post("/frases/{message_id}/delete")
def splash_delete(message_id: int, db: DbSession, user: AdminWeb):
    if (message := db.get(SplashMessage, message_id)) is not None:
        db.delete(message)
        db.commit()
    return _redirect("/frases")


# --------------------------------------------------------------------------
# Contas
# --------------------------------------------------------------------------


@router.get("/contas", response_class=HTMLResponse)
def users_page(request: Request, db: DbSession, user: AdminWeb):
    users = list(db.scalars(select(User).order_by(User.role, User.display_name)))
    hoje = hoje_local()
    return _render(
        request,
        "contas.html",
        user=user,
        users=users,
        # Quem faz aniversário hoje. Calculado aqui e não no template porque a
        # regra do 29 de fevereiro mora em `app/periodo.py` - repetir um
        # `if` de dia e mês no Jinja seria a segunda resposta pra mesma
        # pergunta.
        aniversariantes={
            u.id for u in users if u.birth_date and e_aniversario(u.birth_date, hoje)
        },
    )


@router.post("/contas")
def user_create(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    username: Annotated[str, Form()],
    display_name: Annotated[str, Form()],
    password: Annotated[str, Form()],
    role: Annotated[str, Form()] = "child",
    birth_date: Annotated[str, Form()] = "",
):
    if db.scalar(select(User).where(User.username == username.strip())) is not None:
        raise RedirectTo("/contas?erro=usuario-existe")

    try:
        nascimento = _parse_dia(birth_date)
    except ValueError:
        # Conta nova não tem data anterior pra proteger, e o aniversário é
        # opcional: nasce sem, e o pai cadastra depois no cartão da conta.
        nascimento = None

    db.add(
        User(
            username=username.strip(),
            password_hash=hash_password(password),
            display_name=display_name.strip() or username.strip(),
            role=Role(role),
            birth_date=nascimento,
        )
    )
    db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/editar")
def user_edit(
    user_id: int,
    db: DbSession,
    user: AdminWeb,
    display_name: Annotated[str, Form()],
):
    """Corrigir o nome. O `username` não entra: é o login, e trocar ele deixaria
    a criança trancada para fora sem aviso nenhum."""
    if (target := db.get(User, user_id)) is not None and display_name.strip():
        target.display_name = display_name.strip()
        db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/senha")
def user_password(
    user_id: int,
    db: DbSession,
    user: AdminWeb,
    password: Annotated[str, Form()],
):
    if (target := db.get(User, user_id)) is not None and len(password) >= 6:
        target.password_hash = hash_password(password)
        db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/aniversario")
def user_birthday(
    user_id: int,
    db: DbSession,
    user: AdminWeb,
    birth_date: Annotated[str, Form()] = "",
):
    """Cadastra (ou limpa) o dia de nascimento. Campo vazio apaga: é a única
    forma de desfazer uma data digitada errada, e uma data errada faz a festa
    no dia errado.

    Formulário próprio como o de senha e o de nome, e não um campo a mais no
    de renomear: são coisas diferentes, e o de cima é pra criar conta nova."""
    target = db.get(User, user_id)
    if target is None:
        return _redirect("/contas")

    try:
        target.birth_date = _parse_dia(birth_date)
    except ValueError:
        # Data que não é data não apaga a que estava certa. O <input type="date">
        # nunca manda isso, mas navegador antigo renderiza o campo como texto -
        # e aí quem digita "25/03/2014" perderia o que já estava salvo.
        return _redirect("/contas")

    db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/toggle")
def user_toggle(user_id: int, db: DbSession, user: AdminWeb):
    target = db.get(User, user_id)
    # Never let the panel deactivate the account being used to reach it, nor the
    # last admin - either would lock everyone out with no way back but SQL.
    if target is not None and target.id != user.id:
        target.is_active = not target.is_active
        db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/toggle-pedidos")
def user_toggle_can_request(user_id: int, db: DbSession, user: AdminWeb):
    # Rota própria, não um parâmetro genérico em cima de /toggle: os três
    # toggles significam coisas diferentes (conta ligada, pode pedir, pode
    # levantar assunto), e um parâmetro tipo string pra escolher qual campo
    # mexer é o tipo de ramificação implícita que este projeto evita.
    if (target := db.get(User, user_id)) is not None:
        target.can_request = not target.can_request
        db.commit()
    return _redirect("/contas")


@router.post("/contas/{user_id}/toggle-assuntos")
def user_toggle_can_discuss(user_id: int, db: DbSession, user: AdminWeb):
    if (target := db.get(User, user_id)) is not None:
        target.can_discuss = not target.can_discuss
        db.commit()
    return _redirect("/contas")


# --------------------------------------------------------------------------
# Assuntos pra conversar
# --------------------------------------------------------------------------


@router.get("/assuntos", response_class=HTMLResponse)
def assuntos_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    child_id: int | None = None,
    pendentes: str | None = None,
    editar: int | None = None,
):
    base = select(Assunto).order_by(Assunto.created_at.desc())
    if child_id:
        base = base.where(Assunto.child_id == child_id)
    if pendentes == "sim":
        base = base.where(Assunto.talked_at.is_(None))
    elif pendentes == "nao":
        base = base.where(Assunto.talked_at.is_not(None))
    assuntos = list(db.scalars(base))

    # O pai abrindo a página é o "visto" dele - dos assuntos que o filho
    # trouxe, que é o que a função sabe distinguir (ver app/visto.py).
    marcar_assunto_visto(db, assuntos, user)

    children = _children(db)
    editando = db.get(Assunto, editar) if editar else None
    return _render(
        request,
        "assuntos.html",
        user=user,
        assuntos=assuntos,
        children=children,
        children_by_id={c.id: c for c in children},
        selected_child=child_id,
        pendentes=pendentes,
        # Só o próprio autor corrige, então o formulário de edição não abre pro
        # que o filho escreveu - a mesma regra da API, não uma segunda.
        editando=editando if editando is not None and editando.author_id == user.id else None,
        url=_construtor_de_url(
            "/assuntos", {"child_id": child_id, "pendentes": pendentes}
        ),
    )


@router.post("/assuntos")
def assunto_create(
    db: DbSession,
    user: AdminWeb,
    title: Annotated[str, Form()],
    child_id: Annotated[int, Form()],
    description: Annotated[str, Form()] = "",
):
    if not title.strip():
        raise RedirectTo("/assuntos")
    db.add(
        Assunto(
            title=title.strip(),
            description=description.strip(),
            child_id=child_id,
            author_id=user.id,
        )
    )
    db.commit()
    return _redirect("/assuntos")


@router.post("/assuntos/{assunto_id}/editar")
def assunto_edit(
    assunto_id: int,
    db: DbSession,
    user: AdminWeb,
    title: Annotated[str, Form()],
    child_id: Annotated[int, Form()],
    description: Annotated[str, Form()] = "",
):
    assunto = db.get(Assunto, assunto_id)
    # Nem o pai reescreve a pauta que o filho trouxe, e o que já foi conversado
    # é história - as duas regras são as mesmas da API.
    if assunto is None or assunto.author_id != user.id or assunto.talked_at is not None:
        return _redirect("/assuntos")

    if title.strip():
        assunto.title = title.strip()
    assunto.description = description.strip()
    assunto.child_id = child_id
    db.commit()
    return _redirect("/assuntos")


@router.post("/assuntos/{assunto_id}/conversado")
def assunto_conversado(
    assunto_id: int,
    db: DbSession,
    user: AdminWeb,
    note: Annotated[str, Form()] = "",
):
    if (assunto := db.get(Assunto, assunto_id)) is not None:
        assunto.talked_at = datetime.now(UTC)
        assunto.talked_by_id = user.id
        assunto.talked_note = note.strip()
        db.commit()
    return _redirect("/assuntos")


@router.post("/assuntos/{assunto_id}/reabrir")
def assunto_reabrir(assunto_id: int, db: DbSession, user: AdminWeb):
    """Desmarcar, pelo mesmo motivo que desmarcar tarefa existe: um clique
    errado não pode encerrar pra sempre uma conversa que não aconteceu."""
    if (assunto := db.get(Assunto, assunto_id)) is not None:
        assunto.talked_at = None
        assunto.talked_by_id = None
        assunto.talked_note = ""
        db.commit()
    return _redirect("/assuntos")


@router.post("/assuntos/{assunto_id}/delete")
def assunto_delete(assunto_id: int, db: DbSession, user: AdminWeb):
    if (assunto := db.get(Assunto, assunto_id)) is not None:
        db.delete(assunto)
        db.commit()
    return _redirect("/assuntos")


# --------------------------------------------------------------------------
# Pedidos
# --------------------------------------------------------------------------


@router.get("/pedidos", response_class=HTMLResponse)
def pedidos_page(
    request: Request,
    db: DbSession,
    user: AdminWeb,
    status: str | None = None,
    child_id: int | None = None,
    kind: str | None = None,
):
    filtro = RequestStatus(status) if status in {s.value for s in RequestStatus} else None
    filtro_kind = RequestKind(kind) if kind in {k.value for k in RequestKind} else None

    base = select(Pedido)
    if filtro is not None:
        base = base.where(Pedido.status == filtro)
    if filtro_kind is not None:
        base = base.where(Pedido.kind == filtro_kind)
    if child_id:
        base = base.where(Pedido.child_id == child_id)
    pedidos = list(db.scalars(base.order_by(Pedido.created_at.desc())))

    # O pai vendo a lista é o próprio "visto" - mesma ideia de visto.py, só
    # que na direção contrária (ver comentário lá).
    marcar_visto_pai(db, [p for p in pedidos if p.status is RequestStatus.PENDENTE])

    children = _children(db)
    return _render(
        request,
        "pedidos.html",
        user=user,
        pedidos=pedidos,
        children=children,
        children_by_id={c.id: c for c in children},
        status_escolhido=filtro,
        kind_escolhido=filtro_kind,
        selected_child=child_id,
        categorias={c.value: r for c, r in ROTULO_DA_CONQUISTA.items()},
        url=_construtor_de_url(
            "/pedidos",
            {
                "status": filtro.value if filtro else None,
                "child_id": child_id,
                "kind": filtro_kind.value if filtro_kind else None,
            },
        ),
    )


def _promover_se_conquista(pedido: Pedido, db: DbSession, autor_id: int) -> None:
    """Aprovar uma proposta de conquista cria, além de decidir o pedido, a
    Trombadice de verdade - inserção nova, não o Pedido mutado com um status
    especial. author_id é de quem aprovou: o pai confirmando, não o filho que
    teve a ideia, preservando a regra de que autor é sempre quem registrou."""
    if pedido.kind is not RequestKind.CONQUISTA_PROPOSTA:
        return
    db.add(
        Trombadice(
            kind=Kind.CONQUISTA,
            title=pedido.title,
            description=pedido.justification,
            conquista_category=pedido.category,
            occurred_at=pedido.decided_at,
            child_id=pedido.child_id,
            author_id=autor_id,
        )
    )


@router.post("/pedidos/{pedido_id}/aprovar")
def pedido_aprovar(
    pedido_id: int,
    db: DbSession,
    user: AdminWeb,
    decision_note: Annotated[str, Form()] = "",
):
    pedido = db.get(Pedido, pedido_id)
    if pedido is not None and pedido.status is RequestStatus.PENDENTE:
        pedido.status = RequestStatus.APROVADO
        pedido.decision_note = decision_note.strip()
        pedido.decided_at = datetime.now(UTC)
        pedido.decided_by_id = user.id
        _promover_se_conquista(pedido, db, user.id)
        db.commit()
    return _redirect("/pedidos")


@router.post("/pedidos/{pedido_id}/negar")
def pedido_negar(
    pedido_id: int,
    db: DbSession,
    user: AdminWeb,
    decision_note: Annotated[str, Form()] = "",
):
    pedido = db.get(Pedido, pedido_id)
    if pedido is not None and pedido.status is RequestStatus.PENDENTE:
        pedido.status = RequestStatus.NEGADO
        pedido.decision_note = decision_note.strip()
        pedido.decided_at = datetime.now(UTC)
        pedido.decided_by_id = user.id
        db.commit()
    return _redirect("/pedidos")
