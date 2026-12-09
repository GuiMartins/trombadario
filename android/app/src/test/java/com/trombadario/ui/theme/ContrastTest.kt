package com.trombadario.ui.theme

import androidx.compose.material3.ColorScheme
import androidx.compose.ui.graphics.Color
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * O irmão do `test_contraste.py` da web: refaz a conta nos dois temas pra cada
 * par cor-de-fundo/cor-de-texto que o app realmente empareja. Nasceu porque um
 * acento com o mesmo tom nos dois temas passava no tema em que foi olhado e
 * reprovava no outro - e isso só aparece medindo.
 */
class ContrastTest {

    private val minimoTexto = 4.5
    private val minimoComponente = 3.0

    private fun luminancia(cor: Color): Double {
        fun canal(v: Float): Double =
            if (v <= 0.04045f) v / 12.92 else Math.pow((v + 0.055) / 1.055, 2.4)
        return 0.2126 * canal(cor.red) + 0.7152 * canal(cor.green) + 0.0722 * canal(cor.blue)
    }

    private fun contraste(a: Color, b: Color): Double {
        val (clara, escura) = luminancia(a).let { la ->
            val lb = luminancia(b)
            if (la >= lb) la to lb else lb to la
        }
        return (clara + 0.05) / (escura + 0.05)
    }

    private fun checar(nome: String, frente: Color, fundo: Color, minimo: Double) {
        val razao = contraste(frente, fundo)
        assertTrue(
            "$nome: $frente sobre $fundo dá %.2f:1, abaixo do mínimo %.1f:1"
                .format(razao, minimo),
            razao >= minimo,
        )
    }

    /** Os pares que o Material realmente pinta um em cima do outro. */
    private fun checarEsquema(tema: String, esquema: ColorScheme) {
        checar("$tema background/onBackground", esquema.onBackground, esquema.background, minimoTexto)
        checar("$tema surface/onSurface", esquema.onSurface, esquema.surface, minimoTexto)
        checar(
            "$tema surfaceVariant/onSurfaceVariant",
            esquema.onSurfaceVariant, esquema.surfaceVariant, minimoTexto,
        )
        checar("$tema primary/onPrimary", esquema.onPrimary, esquema.primary, minimoTexto)
        checar(
            "$tema primaryContainer/onPrimaryContainer",
            esquema.onPrimaryContainer, esquema.primaryContainer, minimoTexto,
        )
        checar("$tema secondary/onSecondary", esquema.onSecondary, esquema.secondary, minimoTexto)
        checar(
            "$tema secondaryContainer/onSecondaryContainer",
            esquema.onSecondaryContainer, esquema.secondaryContainer, minimoTexto,
        )
        checar("$tema tertiary/onTertiary", esquema.onTertiary, esquema.tertiary, minimoTexto)
        checar("$tema error/onError", esquema.onError, esquema.error, minimoTexto)
    }

    @Test
    fun `esquema claro tem contraste suficiente em todo par`() {
        checarEsquema("claro", LightColors)
    }

    @Test
    fun `esquema escuro tem contraste suficiente em todo par`() {
        checarEsquema("escuro", DarkColors)
    }

    @Test
    fun `cores de trabalho continuam legiveis nos dois temas`() {
        for ((tema, esquema, extra) in listOf(
            Triple("claro", LightColors, LightExtra),
            Triple("escuro", DarkColors, DarkExtra),
        )) {
            for ((nomeFundo, fundo) in listOf(
                "fundo" to esquema.background,
                "cartão" to esquema.surface,
                "cartão 2" to esquema.surfaceContainerHighest,
            )) {
                checar("$tema conquista/$nomeFundo", extra.conquista, fundo, minimoTexto)
                checar("$tema videogame/$nomeFundo", extra.videogame, fundo, minimoTexto)
                checar("$tema marca/$nomeFundo", esquema.primary, fundo, minimoTexto)
                checar("$tema âmbar/$nomeFundo", esquema.tertiary, fundo, minimoTexto)
                checar("$tema secundário/$nomeFundo", esquema.onSurfaceVariant, fundo, minimoTexto)
            }
            checar(
                "$tema conquistaContainer/onConquistaContainer",
                extra.onConquistaContainer, extra.conquistaContainer, minimoTexto,
            )
            checar(
                "$tema videogameContainer/onVideogameContainer",
                extra.onVideogameContainer, extra.videogameContainer, minimoTexto,
            )
            checar(
                "$tema tertiaryContainer/onTertiaryContainer",
                esquema.onTertiaryContainer, esquema.tertiaryContainer, minimoTexto,
            )
            // A borda do campo de texto delimita componente: 3:1 basta.
            checar("$tema outline/cartão", esquema.outline, esquema.surface, minimoComponente)
            checar("$tema outline/fundo", esquema.outline, esquema.background, minimoComponente)
        }
    }
}
