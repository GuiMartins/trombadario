"""O que acontece com um castigo em dias antigo quando a causa some.

Castigo em dias saiu do app (os Combinados cobram minutos de tela, ver
`app/desconto.py`), mas os que já foram dados continuam no banco - e apagar a
anotação que causou um deles não pode deixá-lo solto lá.
"""


from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Punishment, Trombadice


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
