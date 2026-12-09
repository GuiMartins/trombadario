from datetime import date

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.castigos import apagar_castigos_sem_causa
from app.deps import AdminUser, CurrentUser, DbSession
from app.desconto import criar_desconto_automatico
from app.models import Kind, Role, Trombadice, TrombadiceCategory, User
from app.periodo import data_local, intervalo
from app.schemas import DatasComRegistro, TrombadiceCreate, TrombadiceOut, TrombadiceUpdate
from app.visto import marcar_visto

router = APIRouter(prefix="/api/trombadices", tags=["trombadices"])

NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Trombadice não encontrada"
)


def _get_or_404(db: DbSession, trombadice_id: int) -> Trombadice:
    trombadice = db.get(Trombadice, trombadice_id)
    if trombadice is None:
        raise NOT_FOUND
    return trombadice


def _escopo(query, current_user: User, child_id: int | None):
    """Quem pode ver o quê. Para o filho o `child_id` pedido é ignorado: o
    escopo é o id dele, peça o que pedir.

    Só trombadice: as conquistas registradas antes de o app virar só os
    Combinados continuam no banco, e não aparecem em lugar nenhum."""
    query = query.where(Trombadice.kind == Kind.TROMBADICE)
    if current_user.role is Role.ADMIN:
        return query.where(Trombadice.child_id == child_id) if child_id is not None else query
    return query.where(Trombadice.child_id == current_user.id)


def _categoria_valida(db: DbSession, category_id: int | None) -> TrombadiceCategory | None:
    """O tipo escolhido, recusando o que não existe.

    Desativado continua servindo para **editar**: o pai que aposentou "Escola"
    ainda precisa poder corrigir a data de uma anotação daquele tipo sem que a
    correção troque o que aconteceu. Quem não oferece tipo pausado é a tela de
    cadastro, que só lista os ativos."""
    if category_id is None:
        return None
    categoria = db.get(TrombadiceCategory, category_id)
    if categoria is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esse tipo de trombadice não existe",
        )
    return categoria


def _filtros(
    db: DbSession,
    query,
    category_id: int | None,
    de: date | None,
    ate: date | None,
    q: str | None,
):
    if category_id is not None:
        query = query.where(Trombadice.category_id == category_id)

    inicio, fim = intervalo(de, ate)
    if inicio is not None:
        query = query.where(Trombadice.occurred_at >= inicio)
    if fim is not None:
        query = query.where(Trombadice.occurred_at < fim)

    if q and (termo := q.strip()):
        # `ilike` no SQLite só ignora maiúscula em ASCII: "Escola" acha
        # "escola", mas "ÁGUA" não acha "água". Vale o que custa - o alternativo
        # é carregar uma extensão de collation no container.
        alvo = f"%{termo}%"
        # O nome do tipo entra na busca porque agora ele é o título do que a
        # tela mostra: procurar "mentira" e não achar as anotações do tipo
        # "Mentira" seria a busca mentindo.
        tipos = select(TrombadiceCategory.id).where(TrombadiceCategory.name.ilike(alvo))
        query = query.where(
            or_(
                Trombadice.title.ilike(alvo),
                Trombadice.description.ilike(alvo),
                Trombadice.category_id.in_(tipos),
            )
        )
    return query


@router.get("", response_model=list[TrombadiceOut])
def list_trombadices(
    current_user: CurrentUser,
    db: DbSession,
    child_id: int | None = None,
    category_id: int | None = None,
    de: date | None = None,
    ate: date | None = None,
    q: str | None = None,
) -> list[Trombadice]:
    query = (
        select(Trombadice)
        .options(selectinload(Trombadice.penalties), selectinload(Trombadice.category))
        .order_by(Trombadice.occurred_at.desc(), Trombadice.id.desc())
    )
    query = _filtros(db, _escopo(query, current_user, child_id), category_id, de, ate, q)
    achadas = list(db.scalars(query))
    # O feed do filho está aberto na frente dele: isto é o "visto".
    marcar_visto(db, achadas, current_user)
    return achadas


@router.get("/datas", response_model=DatasComRegistro)
def dates_with_trombadices(
    current_user: CurrentUser,
    db: DbSession,
    child_id: int | None = None,
    category_id: int | None = None,
    q: str | None = None,
) -> DatasComRegistro:
    """Os dias que têm alguma coisa, para o calendário do filtro só deixar
    clicar neles.

    Agrupado em Python e não em SQL de propósito: o banco guarda UTC e o dia
    que interessa é o local, então agrupar por `date(occurred_at)` no SQLite
    jogaria tudo que aconteceu depois das 21h para o dia seguinte."""
    query = _filtros(
        db, _escopo(select(Trombadice), current_user, child_id), category_id, None, None, q
    )
    dias = {data_local(t.occurred_at) for t in db.scalars(query)}
    return DatasComRegistro(datas=sorted(dias))


@router.get("/{trombadice_id}", response_model=TrombadiceOut)
def get_trombadice(trombadice_id: int, current_user: CurrentUser, db: DbSession) -> Trombadice:
    trombadice = _get_or_404(db, trombadice_id)
    if trombadice.kind is not Kind.TROMBADICE:
        raise NOT_FOUND
    if current_user.role is not Role.ADMIN and trombadice.child_id != current_user.id:
        # 404, not 403: a child probing ids shouldn't learn that a trombadice
        # about someone else exists.
        raise NOT_FOUND
    marcar_visto(db, [trombadice], current_user)
    return trombadice


@router.post("", response_model=TrombadiceOut, status_code=status.HTTP_201_CREATED)
def create_trombadice(payload: TrombadiceCreate, admin: AdminUser, db: DbSession) -> Trombadice:
    child = db.get(User, payload.child_id)
    if child is None or child.role is not Role.CHILD:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filho inválido")
    categoria = _categoria_valida(db, payload.category_id)
    if categoria is not None and not categoria.is_active:
        # Editar uma anotação de tipo aposentado continua valendo; cadastrar
        # uma nova, não - o pai tirou aquilo da lista de propósito.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esse tipo de trombadice está desativado",
        )

    trombadice = Trombadice(
        # Vazio, e é o normal: o título de tela sai do tipo na leitura - ver
        # `Trombadice.display_title`.
        title=payload.title.strip(),
        description=payload.description,
        kind=Kind.TROMBADICE,
        category_id=payload.category_id,
        occurred_at=payload.occurred_at,
        child_id=payload.child_id,
        author_id=admin.id,
    )
    db.add(trombadice)
    # `flush` antes do desconto: ele guarda o id da anotação que o gerou, e a
    # anotação só tem id depois de ir ao banco. Um commit só para as duas coisas
    # - registrar a anotação sem o desconto dela seria metade do fato.
    db.flush()
    criar_desconto_automatico(db, trombadice, admin)
    db.commit()
    db.refresh(trombadice)
    return trombadice


@router.patch("/{trombadice_id}", response_model=TrombadiceOut)
def update_trombadice(
    trombadice_id: int, payload: TrombadiceUpdate, admin: AdminUser, db: DbSession
) -> Trombadice:
    """Corrigir o que já foi cadastrado.

    **Não recalcula o desconto que a anotação gerou.** Corrigir o tipo ou a data
    não pode reescrever um desconto que a criança já pode ter visto - o caminho
    pra isso é Corrigir o desconto, que existe justamente pra quando o que foi
    digitado estava errado. Mesmo espírito de `ends_at` sobreviver a Encerrar."""
    trombadice = _get_or_404(db, trombadice_id)
    data = payload.model_dump(exclude_unset=True)

    if data.get("category_id") is not None:
        _categoria_valida(db, data["category_id"])

    for field, value in data.items():
        setattr(trombadice, field, value)
    db.commit()
    db.refresh(trombadice)
    return trombadice


@router.delete("/{trombadice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trombadice(trombadice_id: int, admin: AdminUser, db: DbSession) -> None:
    """Apagar a anotação leva o desconto e o castigo que ela gerou.

    O desconto cai pela FK (CASCADE): ele não tem como apontar outra causa.

    O castigo só existia por causa dela; sem a causa ele viraria um castigo
    solto, que é o que "castigo sem trombadice não existe" proíbe. Vale também
    pro castigo cadastrado à mão cuja única causa era esta anotação - antes, o
    vínculo caía por CASCADE e sobrava o órfão."""
    trombadice = _get_or_404(db, trombadice_id)
    apagar_castigos_sem_causa(db, trombadice)
    db.delete(trombadice)
    db.commit()
