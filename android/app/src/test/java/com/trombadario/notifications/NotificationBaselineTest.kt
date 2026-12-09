package com.trombadario.notifications

import com.trombadario.data.remote.UnseenCountsDto
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationBaselineTest {

    @Test
    fun nenhumaCategoriaSubiuNaoAvisaNada() {
        val baseline = NotificationBaseline(trombadices = 2, descontos = 1)
        val fresh = UnseenCountsDto(trombadicesNovas = 2, descontosNovos = 1)

        assertEquals(emptyList<Novidade>(), novidades(baseline, fresh))
    }

    @Test
    fun soAcategoriaQueSubiuEntraNaLista() {
        val baseline = NotificationBaseline(trombadices = 1, descontos = 1)
        val fresh = UnseenCountsDto(trombadicesNovas = 1, descontosNovos = 2)

        assertEquals(listOf(Novidade.DESCONTO), novidades(baseline, fresh))
    }

    @Test
    fun categoriaQueCaiuNaoEntra() {
        // Item foi visto no app entre uma checagem e outra - a contagem caiu,
        // não subiu, então não é novidade.
        val baseline = NotificationBaseline(trombadices = 3)
        val fresh = UnseenCountsDto(trombadicesNovas = 1)

        assertEquals(emptyList<Novidade>(), novidades(baseline, fresh))
    }

    @Test
    fun variasCategoriasPodemSubirNoMesmoCiclo() {
        val fresh = UnseenCountsDto(trombadicesNovas = 1, descontosNovos = 1, premiosNovos = 2)

        assertEquals(
            listOf(Novidade.TROMBADICE, Novidade.DESCONTO, Novidade.PREMIO),
            novidades(NotificationBaseline(), fresh),
        )
    }

    @Test
    fun baselineZeradoEContagemZeradaNaoAvisaNada() {
        assertEquals(
            emptyList<Novidade>(),
            novidades(NotificationBaseline(), UnseenCountsDto()),
        )
    }

    @Test
    fun contagemDeDevolveONumeroDaCategoria() {
        val fresh = UnseenCountsDto(trombadicesNovas = 2, descontosNovos = 7, premiosNovos = 8)

        assertEquals(2, fresh.contagemDe(Novidade.TROMBADICE))
        assertEquals(7, fresh.contagemDe(Novidade.DESCONTO))
        assertEquals(8, fresh.contagemDe(Novidade.PREMIO))
    }
}
