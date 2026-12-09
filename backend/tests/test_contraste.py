"""A paleta do painel, medida — nos dois temas, não só naquele em que se olhou.

O CSS já traz o número no comentário de cada cor escolhida, mas o número era
conferido na mão e só do lado que estava aberto no navegador. Deu no que tinha
que dar: o teal das conquistas entrou com o tom cru do mockup, passava folgado
no escuro (8,3:1) e reprovava no claro (2,9:1) — como texto **e** como borda do
cartão. Ninguém viu porque quem cadastrou a primeira conquista estava no escuro.

Este teste lê o `:root` do `app.css`, resolve os `light-dark()` e refaz a conta
nos dois temas. Ele não olha a página renderizada: trava a **paleta**, que é
onde esse tipo de erro nasce. Par de cor novo que vá para a tela entra na tabela
abaixo — se não entrar, ninguém mede.

Os mínimos são os da WCAG 2.1: 4,5:1 para texto normal, 3:1 para texto grande
(>=24px, ou >=18,7px em negrito) e para borda que delimita componente.
"""

import re
from pathlib import Path

import pytest

CSS = Path(__file__).resolve().parent.parent / "app" / "web" / "static" / "app.css"

TEXTO = 4.5
GRANDE = 3.0


def _luminancia(hexa: str) -> float:
    canais = [int(hexa[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contraste(frente: str, fundo: str) -> float:
    a, b = _luminancia(frente), _luminancia(fundo)
    claro, escuro = max(a, b), min(a, b)
    return (claro + 0.05) / (escuro + 0.05)


def _paleta(tema: str) -> dict[str, str]:
    """As variáveis do `:root`, resolvidas para um tema.

    Cada cor é declarada duas vezes no CSS (o valor claro puro e depois o
    `light-dark()`, que é o fallback para navegador sem suporte), então vale a
    última — a mesma regra da cascata.
    """
    raiz = re.search(r":root\s*\{(.*?)\n\}", CSS.read_text(encoding="utf-8"), re.S)
    assert raiz, "não achei o bloco :root em app.css"

    cores: dict[str, str] = {}
    for nome, valor in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", raiz.group(1)):
        valor = valor.strip()
        if par := re.fullmatch(r"light-dark\(\s*(#\w{6})\s*,\s*(#\w{6})\s*\)", valor):
            cores[nome] = par.group(1 if tema == "claro" else 2)
        elif re.fullmatch(r"#\w{6}", valor):
            cores[nome] = valor
    return cores


# frente, fundo, mínimo, onde isso aparece na tela.
PARES = [
    ("--ink", "--bg", TEXTO, "texto corrido sobre o fundo"),
    ("--ink", "--card", TEXTO, "texto do cartão"),
    ("--ink", "--card-2", TEXTO, "botão secundário, filtro, item do menu sob o mouse"),
    ("--ink-soft", "--bg", TEXTO, "texto secundário sobre o fundo"),
    ("--ink-soft", "--card", TEXTO, "sub do cartão, dia vazio do calendário, placeholder"),
    ("--ink-soft", "--card-2", TEXTO, "legenda da fonte de tela e nome do prêmio no Hoje"),
    ("--brand", "--bg", TEXTO, "link, total de descontos"),
    ("--brand", "--card", TEXTO, "link e total dentro do cartão"),
    ("--on-brand", "--brand", TEXTO, "letra dentro do botão cheio"),
    ("--on-brand-soft", "--brand-soft", TEXTO, "item ativo do menu, filtro ligado, etiqueta de desconto"),
    ("--teal", "--card", TEXTO, "número de prêmio no relatório"),
    ("--on-teal-soft", "--teal-soft", TEXTO, "etiqueta de visto, o que o prêmio dá no Hoje"),
    ("--on-amber-soft", "--amber-soft", TEXTO, "aviso, etiqueta de festa e de a entregar"),
    ("--danger", "--bg", TEXTO, "mensagem de erro"),
    ("--danger", "--card", TEXTO, "botão Excluir, 'sem tela' no Hoje"),
    # Bordas que delimitam componente: 3:1.
    ("--outline", "--card", GRANDE, "borda de campo de formulário"),
    # Os trechos da barra do saldo e os pontos das fontes são forma, não texto:
    # 3:1 contra o cartão pra cada fonte se distinguir do trecho descontado.
    ("--indigo", "--card", GRANDE, "trecho do videogame na barra do saldo"),
    ("--teal", "--card-2", GRANDE, "trecho do celular, barra de prêmio"),
    ("--amber", "--card", GRANDE, "trecho do bônus"),
]


@pytest.mark.parametrize("tema", ["claro", "escuro"])
@pytest.mark.parametrize(("frente", "fundo", "minimo", "onde"), PARES)
def test_contraste_minimo(tema: str, frente: str, fundo: str, minimo: float, onde: str) -> None:
    cores = _paleta(tema)
    for nome in (frente, fundo):
        assert nome in cores, f"{nome} sumiu do :root ou deixou de ser uma cor literal"

    razao = _contraste(cores[frente], cores[fundo])
    assert razao >= minimo, (
        f"no tema {tema}, {frente} ({cores[frente]}) sobre {fundo} ({cores[fundo]}) "
        f"dá {razao:.2f}:1, abaixo dos {minimo}:1 exigidos — {onde}"
    )


@pytest.mark.parametrize(
    "nome", ["--bg", "--card", "--card-2", "--ink", "--ink-soft", "--brand", "--teal", "--indigo", "--amber"]
)
def test_cor_muda_com_o_tema(nome: str) -> None:
    """Cor de superfície ou de texto tem que ter os dois valores.

    Um valor só significa que ela foi pensada num tema e herdada no outro — que
    é exatamente como o teal entrou. Hoje toda cor da paleta carrega texto ou
    desenha forma que precisa aparecer, então todas estão aqui.
    """
    assert _paleta("claro")[nome] != _paleta("escuro")[nome], (
        f"{nome} tem o mesmo valor nos dois temas — ou é `light-dark()`, "
        f"ou é decorativa e não devia estar nesta lista"
    )
