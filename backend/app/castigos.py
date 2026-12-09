"""Quando o castigo em dias começa, e o que acontece com ele quando a causa some.

Desde os Combinados nada novo gera castigo em dias - a besteira custa minutos
de tela (`app/desconto.py`). O que ficou aqui serve aos castigos que já estão no
banco e ao cadastro à mão, que a API ainda aceita.

Mora fora dos routers porque a API e o painel web precisam da **mesma**
resposta: duas contas em dois lugares é como o prazo sugerido e o começo da
fila sairiam diferentes conforme a tela. Mesmo motivo de `app/periodo.py`
concentrar a tradução de fuso.
"""

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Punishment, Trombadice

SOBREPOSICAO = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Esse período se sobrepõe a outro castigo desse filho",
)


def proximo_inicio(db: Session, child_id: int, agora: datetime) -> datetime:
    """Quando o próximo castigo deste filho começa: emendado no fim do último da
    fila, ou agora, quando não há fila.

    É o que faz castigo virar **sequência** sem o pai ter que fazer conta de
    calendário. Aplicar um castigo hoje e outro em seguida quer dizer "e mais um
    dia depois desse", não dois castigos sobrepostos - dois valendo ao mesmo
    tempo não significam nada pra criança, que só pode estar de castigo ou não.
    Desde que o castigo é automático, é também o que garante isso sem ninguém
    pedir: trombadice durante castigo emenda no fim, não em cima.

    Quem manda é o **fim de verdade** (`effective_end`), não o `ends_at`: um
    castigo que o pai encerrou antes já acabou e não segura mais a fila.

    Fica aqui, e não em cada tela, porque app e painel precisam da mesma
    resposta - e porque quando o castigo começa é conta de servidor, como todo
    resto de data neste projeto.
    """
    fins = [
        p.effective_end
        for p in db.scalars(select(Punishment).where(Punishment.child_id == child_id))
    ]
    return max([agora, *fins])


def sem_sobreposicao(
    db: Session,
    child_id: int,
    starts_at: datetime,
    ends_at: datetime,
    ignorando: int | None = None,
) -> None:
    """Recusa um período que cruze outro castigo do mesmo filho.

    Requisito do usuário: não pode haver dois castigos valendo ao mesmo tempo.
    O automático nunca tropeça nisto (nasce em `proximo_inicio`), mas o cadastro
    à mão tropeçaria, e a checagem tem que ser no servidor pelo mesmo motivo de
    sempre - o filho tem o APK na mão.

    **O que já está no banco não é reescrito.** Uma instalação que tenha dois
    castigos sobrepostos de antes continua com eles, e por isso a tela do filho
    segue preparada pra mostrar mais de um. A invariante vale pra escrita nova.

    Compara pelo `effective_end`: um castigo que o pai encerrou antes já acabou e
    não impede nada depois disso.
    """
    outros = db.scalars(select(Punishment).where(Punishment.child_id == child_id))
    for outro in outros:
        if outro.id == ignorando:
            continue
        if starts_at < outro.effective_end and outro.starts_at < ends_at:
            raise SOBREPOSICAO


def apagar_castigos_sem_causa(db: Session, trombadice: Trombadice) -> None:
    """Apaga todo castigo que ficaria sem causa nenhuma ao apagar esta anotação.

    Pega o gerado automaticamente por ela e também o cadastrado à mão cuja única
    causa era ela. Antes desta função o vínculo caía por CASCADE e sobrava um
    castigo órfão - uma punição que a criança lê sem saber de onde veio, que é
    exatamente o que "castigo sem trombadice não existe" proíbe.

    É aqui, e não numa FK do banco, por duas razões. A decisão tem uma condição
    que o banco não sabe avaliar - o castigo que o pai depois atrelou a outras
    trombadices ainda tem por que existir. E, no SQLite, acrescentar a coluna com
    FK exigiria recriar a tabela, o que apagaria todos os vínculos de causa da
    instalação (ver o comentário em `models.Punishment.origin_trombadice_id`).

    Então o SET NULL também é feito aqui, no castigo que sobrevive: ele deixa de
    dizer que nasceu de uma anotação que não existe mais, e continua apontando as
    causas que restaram.

    Deixa buraco na fila em vez de puxar os seguintes pra frente, mantendo o que
    Encerrar já faz: um castigo dado com data continua com ela.
    """
    for castigo in list(
        db.scalars(
            select(Punishment).where(Punishment.trombadices.any(Trombadice.id == trombadice.id))
        )
    ):
        if all(t.id == trombadice.id for t in castigo.trombadices):
            db.delete(castigo)

    # O que sobrou e apontava esta anotação como origem para de apontar: o rastro
    # não pode citar uma linha que deixou de existir.
    for castigo in db.scalars(
        select(Punishment).where(Punishment.origin_trombadice_id == trombadice.id)
    ):
        castigo.origin_trombadice_id = None
