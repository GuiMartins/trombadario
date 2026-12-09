package com.trombadario.ui.theme

import androidx.compose.ui.graphics.Color

// Paleta "placar" (09/12/2026): superfície lisa sobre fundo neutro, um vermelho
// de marca e três cores de trabalho com papel fixo - vermelho é desconto, teal é
// coisa boa (conquista, prêmio, feito, celular), índigo é videogame, âmbar é
// pendente e bônus. Os mesmos hex estão no `:root` do app.css; os pares que
// carregam texto passam de 5:1 nos dois temas (ContrastTest e test_contraste.py).

// ---------- claro ----------
val BackgroundLight = Color(0xFFF5F5F2)
val SurfaceLight = Color(0xFFFFFFFF)
val SurfaceLowLight = Color(0xFFFAFAF7)
val SurfaceHighLight = Color(0xFFF0F0EC)
val SurfaceHighestLight = Color(0xFFECECE7)
val InkLight = Color(0xFF18181B)
val InkSoftLight = Color(0xFF5C5C66)
// Borda de campo: precisa de 3:1 contra o cartão (componente, não texto).
val OutlineLight = Color(0xFF85858F)
val DividerLight = Color(0xFFDDDDD7)

val BrandLight = Color(0xFFBA3216)
val OnBrandLight = Color(0xFFFFFFFF)
val BrandContainerLight = Color(0xFFFFE2D9)
val OnBrandContainerLight = Color(0xFF5A1606)

val TealLight = Color(0xFF0D6E66)
val TealContainerLight = Color(0xFFD5F5EE)
val OnTealContainerLight = Color(0xFF0B4A44)

val IndigoLight = Color(0xFF4F46E5)
val IndigoContainerLight = Color(0xFFE4E3FF)
val OnIndigoContainerLight = Color(0xFF2E2A8C)

val AmberLight = Color(0xFF8F5208)
val AmberContainerLight = Color(0xFFFFEFC7)
val OnAmberContainerLight = Color(0xFF5C3400)

val ErrorLight = Color(0xFFB3261E)

// ---------- escuro ----------
// Não é o claro invertido: grafite levemente frio, e os acentos clareados até
// passar de 7:1 sobre o cartão.
val BackgroundDark = Color(0xFF111113)
val SurfaceDark = Color(0xFF1B1B1F)
val SurfaceLowDark = Color(0xFF18181B)
val SurfaceHighDark = Color(0xFF222227)
val SurfaceHighestDark = Color(0xFF26262C)
val InkDark = Color(0xFFF3F3F4)
val InkSoftDark = Color(0xFFA9A9B3)
val OutlineDark = Color(0xFF7A7A85)
val DividerDark = Color(0xFF2E2E35)

val BrandDark = Color(0xFFFF8F73)
val OnBrandDark = Color(0xFF3A0B00)
val BrandContainerDark = Color(0xFF4A1A0E)
val OnBrandContainerDark = Color(0xFFFFD9CE)

val TealDark = Color(0xFF5EDCCB)
val OnTealDark = Color(0xFF00201D)
val TealContainerDark = Color(0xFF0E3B36)
val OnTealContainerDark = Color(0xFFC6F5EC)

val IndigoDark = Color(0xFFA5B4FC)
val IndigoContainerDark = Color(0xFF25264A)
val OnIndigoContainerDark = Color(0xFFDCDDFF)

val AmberDark = Color(0xFFFBBF24)
val OnAmberDark = Color(0xFF2A1A00)
val AmberContainerDark = Color(0xFF3A2C0A)
val OnAmberContainerDark = Color(0xFFFFE6A8)

val ErrorDark = Color(0xFFFFB4AB)

/**
 * As cores da festa de aniversário: confete, fogos e balões.
 *
 * Não entram no `ColorScheme` nem no `ContrastTest` porque **não carregam texto
 * nem delimitam campo** - são partículas desenhadas no `Canvas`. O que elas
 * precisam é aparecer tanto sobre o fundo claro quanto sobre o escuro, então são
 * todas de meio-tom - nada de amarelo-claro, que some no claro, nem de vinho,
 * que some no escuro.
 */
val FestaCores = listOf(
    Color(0xFFE4634F), // coral
    Color(0xFFE0A030), // âmbar
    Color(0xFF2E9E9B), // teal
    Color(0xFFD9548E), // rosa
    Color(0xFF7C5CC4), // roxo
    Color(0xFF4FA84F), // verde
)
