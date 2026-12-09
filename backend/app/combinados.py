"""Os Combinados: quanto cada besteira custa em minutos de tela e o que se ganha
por ficar sem ela.

Mesmo espírito de `app/castigos.py`: tudo aqui é calculado na leitura a partir do
que o pai cadastrou no tipo (`TrombadiceCategory`) e na regra de tela do filho
(`ScreenRules`). Nada de contador em coluna.

Este módulo começa com a escada e com o texto da folha impressa. O saldo do dia
e o progresso dos prêmios vêm depois, em cima das mesmas regras.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import date

from app.models import GeneralReward, ScreenRules, TrombadiceCategory

MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)  # fmt: skip


def minutos_da_vez(tipo: TrombadiceCategory, vez: int) -> int:
    """Quanto a `vez`-ésima repetição custa, já com degrau e teto aplicados.

    A partir do último degrau o custo para de crescer ("3ª vez ou +"). O teto
    corta o degrau que passaria dele - mas nunca abaixo da 1ª vez, que a API já
    impede de cadastrar assim."""
    if tipo.first_minutes <= 0:
        return 0
    degrau = min(max(vez, 1), max(tipo.steps, 1))
    minutos = tipo.first_minutes + tipo.step_minutes * (degrau - 1)
    if tipo.cap_minutes > 0:
        minutos = min(minutos, tipo.cap_minutes)
    return minutos


def escada(tipo: TrombadiceCategory) -> list[int]:
    """Um número por degrau, na ordem: o que a folha imprime em "1ª vez, 2ª vez,
    3ª vez ou +". Vazia quando o tipo não desconta nada."""
    if tipo.first_minutes <= 0:
        return []
    return [minutos_da_vez(tipo, vez) for vez in range(1, max(tipo.steps, 1) + 1)]


def tem_premio(tipo: TrombadiceCategory) -> bool:
    return tipo.reward_weeks > 0 and (tipo.reward_minutes > 0 or bool(tipo.reward_text.strip()))


def fmt_minutos(minutos: int) -> str:
    """`30min`, `1h`, `1h30` - o jeito curto da folha."""
    if minutos < 60:
        return f"{minutos}min"
    horas, resto = divmod(minutos, 60)
    return f"{horas}h{resto:02d}" if resto else f"{horas}h"


def fmt_semanas(semanas: int) -> str:
    return "1 semana" if semanas == 1 else f"{semanas} semanas"


def fmt_dias(dias: int) -> str:
    if dias % 7 == 0:
        return fmt_semanas(dias // 7)
    return "1 dia" if dias == 1 else f"{dias} dias"


def fmt_data(dia: date) -> str:
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def rotulo_da_vez(indice: int, total: int) -> str:
    if total == 1:
        return "toda vez"
    return f"{indice + 1}ª vez ou +" if indice == total - 1 else f"{indice + 1}ª vez"


def _lista(nomes: Sequence[str]) -> str:
    return nomes[0] if len(nomes) == 1 else f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def _regra_de_repeticao(tipos: Sequence[TrombadiceCategory]) -> str | None:
    """A regra de repetição da maioria vira a frase principal; quem é diferente
    vira exceção agrupada ("Em X e Y, o castigo aumenta 30min."). Repetir a
    regra em cada linha da tabela deixaria a folha ilegível para a criança."""
    com_escada = [t for t in tipos if t.first_minutes > 0]
    if not com_escada or max(t.steps for t in com_escada) <= 1:
        return None

    def chave(t: TrombadiceCategory) -> tuple[int, int, int, int]:
        return (t.step_minutes, t.steps, t.cap_minutes, t.reset_days)

    def cresce(t: TrombadiceCategory) -> str:
        if t.step_minutes <= 0 or t.steps <= 1:
            return "repetir não aumenta o castigo"
        return f"o castigo aumenta {fmt_minutos(t.step_minutes)}"

    def teto(t: TrombadiceCategory) -> str:
        if t.cap_minutes > 0 and t.step_minutes > 0 and t.steps > 1:
            return f", até no máximo {fmt_minutos(t.cap_minutes)}"
        return ""

    # `most_common` é estável: empate fica com quem aparece primeiro na lista, e
    # a frase não muda a cada leitura.
    principal_chave = Counter(chave(t) for t in com_escada).most_common(1)[0][0]
    principal = next(t for t in com_escada if chave(t) == principal_chave)

    frase = cresce(principal)
    if principal.step_minutes > 0 and principal.steps > 1:
        frase = f"cada vez que repetir, {frase}"
    texto = f"{frase[0].upper()}{frase[1:]}{teto(principal)}."
    if principal.reset_days > 0:
        texto += f" A contagem zera depois de {fmt_dias(principal.reset_days)} sem repetir."

    grupos: dict[tuple[int, int, int, int], list[TrombadiceCategory]] = {}
    for t in com_escada:
        if chave(t) != principal_chave:
            grupos.setdefault(chave(t), []).append(t)
    for grupo in grupos.values():
        primeiro = grupo[0]
        extra = teto(primeiro) if primeiro.cap_minutes != principal.cap_minutes else ""
        texto += f" Em {_lista([t.name for t in grupo])}, {cresce(primeiro)}{extra}."
    return texto


def como_funciona(
    tipos: Sequence[TrombadiceCategory], regras: ScreenRules | None
) -> list[str]:
    """As frases do "Como funciona" da folha, montadas das regras cadastradas -
    assim a folha impressa nunca diz uma coisa e o app calcula outra."""
    frases: list[str] = []
    if repeticao := _regra_de_repeticao(tipos):
        frases.append(repeticao)
    if regras is None:
        return frases
    if regras.game_minutes > 0 and regras.phone_minutes > 0:
        if regras.deduct_order == "phone":
            frases.append("O castigo sai primeiro do celular; quando acabar, do videogame.")
        else:
            frases.append("O castigo sai primeiro do videogame; quando acabar, do celular.")
    if regras.carry_over:
        limite = (
            f" (no máximo {fmt_dias(regras.carry_max_days)} seguidos sem tela)"
            if regras.carry_max_days > 0
            else ""
        )
        frases.append(
            "Se o castigo for maior que o tempo que sobrou no dia, o resto sai do dia "
            f"seguinte{limite}."
        )
    if regras.weekend_bonus_cap > 0:
        frases.append(
            f"O tempo ganho vale no fim de semana, até +{fmt_minutos(regras.weekend_bonus_cap)}"
            " por dia; o que não couber fica pro fim de semana seguinte."
        )
    return frases


def premios_gerais_validos(premios: Sequence[GeneralReward]) -> list[GeneralReward]:
    return [p for p in premios if p.minutes > 0 or p.text.strip()]
