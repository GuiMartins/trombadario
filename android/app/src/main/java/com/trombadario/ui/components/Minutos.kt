package com.trombadario.ui.components

/**
 * Minutos no jeito curto da folha dos Combinados: `30min`, `1h`, `1h30`.
 * O mesmo formato do painel web (`fmt_minutos`, em `app/combinados.py`), pra
 * folha impressa, o painel e o app dizerem a mesma coisa do mesmo jeito.
 */
fun formatMinutos(minutos: Int): String {
    if (minutos < 60) return "${minutos}min"
    val horas = minutos / 60
    val resto = minutos % 60
    return if (resto == 0) "${horas}h" else "${horas}h" + resto.toString().padStart(2, '0')
}
