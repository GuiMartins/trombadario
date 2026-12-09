package com.trombadario.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

internal val LightColors = lightColorScheme(
    primary = BrandLight,
    onPrimary = OnBrandLight,
    primaryContainer = BrandContainerLight,
    onPrimaryContainer = OnBrandContainerLight,
    secondary = TealLight,
    onSecondary = OnBrandLight,
    // Indicador da nav bar, chip selecionado e botão tonal saem daqui. Sem
    // definir, o Material entrega o lilás padrão dele. É o mesmo tom do
    // container da marca: "selecionado" é sempre o vermelho clarinho.
    secondaryContainer = BrandContainerLight,
    onSecondaryContainer = OnBrandContainerLight,
    tertiary = AmberLight,
    onTertiary = OnBrandLight,
    tertiaryContainer = AmberContainerLight,
    onTertiaryContainer = OnAmberContainerLight,
    background = BackgroundLight,
    onBackground = InkLight,
    surface = SurfaceLight,
    onSurface = InkLight,
    surfaceVariant = SurfaceHighestLight,
    onSurfaceVariant = InkSoftLight,
    // A nav bar usa surfaceContainer: branca, como os cartões.
    surfaceContainerLowest = SurfaceLight,
    surfaceContainerLow = SurfaceLowLight,
    surfaceContainer = SurfaceLight,
    surfaceContainerHigh = SurfaceHighLight,
    surfaceContainerHighest = SurfaceHighestLight,
    outline = OutlineLight,
    outlineVariant = DividerLight,
    error = ErrorLight,
)

internal val DarkColors = darkColorScheme(
    primary = BrandDark,
    onPrimary = OnBrandDark,
    primaryContainer = BrandContainerDark,
    onPrimaryContainer = OnBrandContainerDark,
    secondary = TealDark,
    onSecondary = OnTealDark,
    secondaryContainer = BrandContainerDark,
    onSecondaryContainer = OnBrandContainerDark,
    tertiary = AmberDark,
    onTertiary = OnAmberDark,
    tertiaryContainer = AmberContainerDark,
    onTertiaryContainer = OnAmberContainerDark,
    background = BackgroundDark,
    onBackground = InkDark,
    surface = SurfaceDark,
    onSurface = InkDark,
    surfaceVariant = SurfaceHighestDark,
    onSurfaceVariant = InkSoftDark,
    surfaceContainerLowest = BackgroundDark,
    surfaceContainerLow = SurfaceLowDark,
    surfaceContainer = SurfaceDark,
    surfaceContainerHigh = SurfaceHighDark,
    surfaceContainerHighest = SurfaceHighestDark,
    outline = OutlineDark,
    outlineVariant = DividerDark,
    error = ErrorDark,
)

/**
 * As cores de trabalho que o `ColorScheme` não tem nome pra dizer: a conquista
 * (teal, com o container dela) e o videogame (índigo). Seguem o padrão oficial
 * de estender o tema por `CompositionLocal`, então acompanham a escolha de tema
 * do app - `isSystemInDarkTheme()` ignoraria quem escolheu "escuro" em Ajustes.
 */
@Immutable
data class ExtraColors(
    val conquista: Color,
    val conquistaContainer: Color,
    val onConquistaContainer: Color,
    val videogame: Color,
    val videogameContainer: Color,
    val onVideogameContainer: Color,
)

internal val LightExtra = ExtraColors(
    conquista = TealLight,
    conquistaContainer = TealContainerLight,
    onConquistaContainer = OnTealContainerLight,
    videogame = IndigoLight,
    videogameContainer = IndigoContainerLight,
    onVideogameContainer = OnIndigoContainerLight,
)

internal val DarkExtra = ExtraColors(
    conquista = TealDark,
    conquistaContainer = TealContainerDark,
    onConquistaContainer = OnTealContainerDark,
    videogame = IndigoDark,
    videogameContainer = IndigoContainerDark,
    onVideogameContainer = OnIndigoContainerDark,
)

private val LocalExtraColors = staticCompositionLocalOf { LightExtra }

val MaterialTheme.extraColors: ExtraColors
    @Composable @ReadOnlyComposable get() = LocalExtraColors.current

/** Cartão 20, campo 14, ícone 12; botão e chip ficam em pílula (padrão do M3). */
private val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(14.dp),
    large = RoundedCornerShape(20.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

enum class ThemePreference { SYSTEM, LIGHT, DARK }

@Composable
fun TrombadarioTheme(
    preference: ThemePreference = ThemePreference.SYSTEM,
    content: @Composable () -> Unit,
) {
    val dark = when (preference) {
        ThemePreference.SYSTEM -> isSystemInDarkTheme()
        ThemePreference.LIGHT -> false
        ThemePreference.DARK -> true
    }
    CompositionLocalProvider(LocalExtraColors provides if (dark) DarkExtra else LightExtra) {
        MaterialTheme(
            colorScheme = if (dark) DarkColors else LightColors,
            typography = TrombadarioTypography,
            shapes = AppShapes,
            content = content,
        )
    }
}
