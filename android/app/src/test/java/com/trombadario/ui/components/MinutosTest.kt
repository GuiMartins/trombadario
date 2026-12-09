package com.trombadario.ui.components

import org.junit.Assert.assertEquals
import org.junit.Test

/** O jeito curto da folha dos Combinados, igual ao `fmt_minutos` do painel. */
class MinutosTest {

    @Test
    fun menosDeUmaHoraEmMinutos() {
        assertEquals("30min", formatMinutos(30))
    }

    @Test
    fun horaCheiaSemMinutos() {
        assertEquals("1h", formatMinutos(60))
        assertEquals("4h", formatMinutos(240))
    }

    @Test
    fun horaQuebradaComDoisDigitos() {
        assertEquals("1h30", formatMinutos(90))
        assertEquals("2h05", formatMinutos(125))
    }
}
