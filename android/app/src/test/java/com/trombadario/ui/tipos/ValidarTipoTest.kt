package com.trombadario.ui.tipos

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/**
 * As regras que a tela aplica antes de mandar o tipo pro servidor.
 *
 * Elas existem porque o que passa dos limites da API volta 422 - uma recusa que
 * a tela não sabia nomear e que aparecia como "não consegui falar com o
 * servidor", mandando procurar problema na rede com o servidor respondendo.
 */
class ValidarTipoTest {

    @Test
    fun tipoComumPassa() {
        assertNull(validar(TipoEditor(name = "Mentir", firstMinutes = "120", stepMinutes = "60", capMinutes = "240")))
    }

    @Test
    fun camposDeNumeroVaziosSaoZeroENaoErro() {
        // Vazio é o desligado: não desconta, sem teto, e vai pro fim da fila.
        assertNull(validar(TipoEditor(name = "Birra")))
    }

    @Test
    fun nomeSoComEspacoContaComoVazio() {
        assertEquals(ErroDoTipo.NOME_VAZIO, validar(TipoEditor(name = "   ")))
    }

    @Test
    fun nomeNoLimiteAindaPassa() {
        assertNull(validar(TipoEditor(name = "a".repeat(LimitesDoTipo.NOME))))
    }

    @Test
    fun nomeAcimaDoLimiteERecusadoAqui() {
        assertEquals(
            ErroDoTipo.NOME_LONGO,
            validar(TipoEditor(name = "a".repeat(LimitesDoTipo.NOME + 1))),
        )
    }

    @Test
    fun ordemAcimaDoLimiteERecusadaAqui() {
        assertEquals(
            ErroDoTipo.ORDEM_ALTA,
            validar(TipoEditor(name = "Mentira", position = "1000")),
        )
    }

    @Test
    fun minutosAcimaDeUmDiaSaoRecusadosEmQualquerCampo() {
        val demais = (LimitesDoTipo.MINUTOS + 1).toString()
        listOf(
            TipoEditor(name = "Mentir", firstMinutes = demais),
            TipoEditor(name = "Mentir", stepMinutes = demais),
            TipoEditor(name = "Mentir", capMinutes = demais),
            TipoEditor(name = "Mentir", rewardMinutes = demais),
        ).forEach { assertEquals(ErroDoTipo.MINUTOS_DEMAIS, validar(it)) }
    }

    @Test
    fun degrausForaDeUmADezSaoRecusados() {
        assertEquals(ErroDoTipo.DEGRAUS_FORA, validar(TipoEditor(name = "Mentir", steps = "0")))
        assertEquals(ErroDoTipo.DEGRAUS_FORA, validar(TipoEditor(name = "Mentir", steps = "11")))
    }

    @Test
    fun degrausEmBrancoFicamNoPadraoDaFolha() {
        assertNull(validar(TipoEditor(name = "Mentir", steps = "", resetDays = "")))
    }

    @Test
    fun tetoMenorQueABaseContinuaSendoRecusado() {
        assertEquals(
            ErroDoTipo.TETO_MENOR,
            validar(TipoEditor(name = "Mentir", firstMinutes = "120", capMinutes = "60")),
        )
    }

    @Test
    fun tetoZeroNaoContradizNada() {
        // Zero em teto é "sem teto", não um teto de zero minuto.
        assertNull(validar(TipoEditor(name = "Mentir", firstMinutes = "120", capMinutes = "0")))
    }
}
