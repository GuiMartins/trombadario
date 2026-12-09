package com.trombadario.ui.hoje

import androidx.annotation.StringRes
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.rounded.Bolt
import androidx.compose.material.icons.rounded.DoNotDisturbOn
import androidx.compose.material.icons.rounded.EmojiEvents
import androidx.compose.material.icons.rounded.MoreVert
import androidx.compose.material.icons.rounded.Redeem
import androidx.compose.material.icons.rounded.Smartphone
import androidx.compose.material.icons.rounded.SportsEsports
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import com.trombadario.ui.components.IconBadge
import com.trombadario.ui.theme.extraColors
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Timer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.remote.EarnedRewardDto
import com.trombadario.data.remote.HojeDto
import com.trombadario.data.remote.PremioProgressoDto
import com.trombadario.data.remote.ScreenPenaltyDto
import com.trombadario.data.remote.UserDto
import com.trombadario.ui.components.AdaptiveScreen
import com.trombadario.ui.components.AppTopBar
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.MessageScreen
import com.trombadario.ui.components.formatMinutos
import com.trombadario.ui.viewModelFactory
import java.time.LocalDate
import java.time.format.DateTimeFormatter

/**
 * Hoje: quanto de tela sobrou e o que foi descontado. Tomou o lugar da aba
 * Castigo quando o castigo virou minutos de tela.
 *
 * O filho vê o dia dele, sem botão nenhum. O pai escolhe o filho, perdoa,
 * corrige e exclui - as mesmas três ações do painel (`/descontos`). Os
 * castigos antigos, em dias, ficam a um toque pra ele.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HojeScreen(
    container: AppContainer,
    currentUser: UserDto,
    onOpenOldPunishments: () -> Unit,
) {
    val viewModel: HojeViewModel = viewModel(
        factory = viewModelFactory { HojeViewModel(container, currentUser) }
    )
    val state by viewModel.state.collectAsStateWithLifecycle()

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.load() }

    Scaffold(
        topBar = { AppTopBar(title = stringResource(R.string.hoje_title), currentUser = currentUser) },
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            when {
                state.loading -> LoadingScreen()
                state.error != null && state.hoje == null -> MessageScreen(
                    icon = Icons.Rounded.Timer,
                    title = stringResource(R.string.hoje_title),
                    message = stringResource(state.error!!),
                    actionLabel = stringResource(R.string.action_retry),
                    onAction = { viewModel.load() },
                )
                else -> PullToRefreshBox(
                    isRefreshing = state.refreshing,
                    onRefresh = { viewModel.load(isRefresh = true) },
                    modifier = Modifier.fillMaxSize(),
                ) {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        if (currentUser.isAdmin && state.children.size > 1) {
                            item {
                                Row(
                                    Modifier.horizontalScroll(rememberScrollState()),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                ) {
                                    state.children.forEach { filho ->
                                        FilterChip(
                                            selected = filho.id == state.selectedChildId,
                                            onClick = { viewModel.selectChild(filho.id) },
                                            label = { Text(filho.displayName) },
                                        )
                                    }
                                }
                            }
                        }
                        val hoje = state.hoje
                        if (hoje == null) {
                            item { Text(stringResource(R.string.hoje_sem_filho)) }
                        } else {
                            item { Saldo(hoje) }
                            item {
                                Titulo(
                                    if (hoje.penalties.isEmpty()) R.string.hoje_sem_desconto else R.string.hoje_descontos,
                                    valor = hoje.penalties.filter { it.forgivenAt == null }.sumOf { it.minutes }
                                        .takeIf { it > 0 }?.let { "−" + formatMinutos(it) },
                                )
                            }
                            if (hoje.penalties.isNotEmpty()) {
                                item {
                                    DescontosCard(
                                        descontos = hoje.penalties,
                                        isAdmin = currentUser.isAdmin,
                                        onToggleForgiven = viewModel::toggleForgiven,
                                        onEdit = viewModel::startEdit,
                                        onDelete = viewModel::askDelete,
                                    )
                                }
                            }
                        }
                        val premios = state.premios
                        if (premios != null && premios.progress.isNotEmpty()) {
                            item { Titulo(R.string.hoje_proximos_premios) }
                            items(premios.progress, key = { "meta-${it.origin}" }) { ProgressoCard(it) }
                        }
                        val ganhos = premios?.earned.orEmpty()
                        if (ganhos.isNotEmpty()) {
                            item { Titulo(R.string.hoje_premios_ganhos) }
                            items(ganhos, key = { "ganho-${it.id}" }) { ganho ->
                                GanhoCard(
                                    ganho = ganho,
                                    isAdmin = currentUser.isAdmin,
                                    onToggleDelivered = { viewModel.toggleDelivered(ganho) },
                                    onToggleCanceled = { viewModel.toggleCanceled(ganho) },
                                )
                            }
                        }
                        if (currentUser.isAdmin) {
                            item {
                                TextButton(onClick = onOpenOldPunishments) {
                                    Text(stringResource(R.string.hoje_castigos_antigos))
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    state.editor?.let { editor ->
        AlertDialog(
            onDismissRequest = viewModel::dismissEdit,
            title = { Text(stringResource(R.string.hoje_corrigir)) },
            text = {
                Column {
                    OutlinedTextField(
                        value = editor.minutes,
                        onValueChange = { v ->
                            viewModel.updateEditor { it.copy(minutes = v.filter(Char::isDigit)) }
                        },
                        label = { Text(stringResource(R.string.hoje_minutos)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = editor.day,
                        onValueChange = { v ->
                            viewModel.updateEditor {
                                it.copy(day = v.filter { c -> c.isDigit() || c == '-' })
                            }
                        },
                        label = { Text(stringResource(R.string.hoje_dia)) },
                        supportingText = { Text(stringResource(R.string.combinados_since_dica_data)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    state.editorError?.let {
                        Spacer(Modifier.height(8.dp))
                        Text(stringResource(it), color = MaterialTheme.colorScheme.error)
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = viewModel::saveEdit) { Text(stringResource(R.string.action_save)) }
            },
            dismissButton = {
                TextButton(onClick = viewModel::dismissEdit) { Text(stringResource(R.string.action_cancel)) }
            },
        )
    }

    state.confirmingDeleteOf?.let { alvo ->
        AlertDialog(
            onDismissRequest = viewModel::cancelDelete,
            title = { Text(stringResource(R.string.hoje_excluir_titulo)) },
            text = { Text(stringResource(R.string.hoje_excluir_mensagem, alvo.title)) },
            confirmButton = {
                TextButton(onClick = viewModel::confirmDelete) { Text(stringResource(R.string.action_delete)) }
            },
            dismissButton = {
                TextButton(onClick = viewModel::cancelDelete) { Text(stringResource(R.string.action_cancel)) }
            },
        )
    }
}

/**
 * O dia inteiro de tela como um anel: cada cor é o que sobrou de uma fonte
 * (videogame, celular, bônus) e o trilho vazio é o que foi descontado. O número
 * do meio é a única coisa grande da tela. Igual pros dois papéis.
 */
@Composable
private fun Saldo(hoje: HojeDto) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (!hoje.configured) {
                Text(
                    stringResource(R.string.hoje_nao_configurado),
                    style = MaterialTheme.typography.bodyMedium,
                    textAlign = TextAlign.Center,
                )
                return@Column
            }
            val extra = MaterialTheme.extraColors
            val scheme = MaterialTheme.colorScheme
            Box(contentAlignment = Alignment.Center) {
                SaldoRing(
                    partes = listOf(
                        hoje.gameLeft to extra.videogame,
                        hoje.phoneLeft to extra.conquista,
                        hoje.bonusLeft to scheme.tertiary,
                    ),
                    total = hoje.gameBase + hoje.phoneBase + hoje.bonus,
                    modifier = Modifier.size(184.dp),
                )
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    if (hoje.totalLeft > 0) {
                        Text(formatMinutos(hoje.totalLeft), style = MaterialTheme.typography.displayMedium)
                        Text(
                            stringResource(R.string.hoje_sobrou),
                            style = MaterialTheme.typography.labelMedium,
                            color = scheme.onSurfaceVariant,
                        )
                    } else {
                        Text(
                            stringResource(R.string.hoje_sem_tela),
                            style = MaterialTheme.typography.headlineMedium,
                            color = scheme.error,
                        )
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Fonte(
                    icon = Icons.Rounded.SportsEsports,
                    cor = extra.videogame,
                    sobrou = hoje.gameLeft,
                    de = stringResource(R.string.hoje_de_no_videogame, formatMinutos(hoje.gameBase)),
                    modifier = Modifier.weight(1f),
                )
                Fonte(
                    icon = Icons.Rounded.Smartphone,
                    cor = extra.conquista,
                    sobrou = hoje.phoneLeft,
                    de = stringResource(R.string.hoje_de_no_celular, formatMinutos(hoje.phoneBase)),
                    modifier = Modifier.weight(1f),
                )
                if (hoje.bonus > 0) {
                    Fonte(
                        icon = Icons.Rounded.Bolt,
                        cor = scheme.tertiary,
                        sobrou = hoje.bonusLeft,
                        de = stringResource(R.string.hoje_de_de_bonus, formatMinutos(hoje.bonus)),
                        modifier = Modifier.weight(1f),
                    )
                }
            }
            if (hoje.carriedIn > 0) {
                Linha(stringResource(R.string.hoje_veio_de_ontem, formatMinutos(hoje.carriedIn)))
            }
            if (hoje.carriedOut > 0) {
                Linha(stringResource(R.string.hoje_passa_pra_amanha, formatMinutos(hoje.carriedOut)))
            }
            if (hoje.lost > 0) {
                Linha(stringResource(R.string.hoje_caiu, formatMinutos(hoje.lost)))
            }
        }
    }
}

/**
 * Os arcos são desenhados com ponta redonda, que avança meia espessura além do
 * ângulo pedido; por isso cada arco desconta as duas pontas e um respiro, senão
 * as cores encostariam uma na outra. Enche uma vez ao abrir - com "remover
 * animações" ligado no sistema, o Android zera a duração sozinho.
 */
@Composable
private fun SaldoRing(partes: List<Pair<Int, Color>>, total: Int, modifier: Modifier = Modifier) {
    val trilho = MaterialTheme.colorScheme.surfaceContainerHighest
    var aberto by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { aberto = true }
    val enchido by animateFloatAsState(
        targetValue = if (aberto) 1f else 0f,
        animationSpec = tween(durationMillis = 300),
        label = "saldo",
    )
    Canvas(modifier) {
        val espessura = 14.dp.toPx()
        val raio = (size.minDimension - espessura) / 2
        val topLeft = Offset(center.x - raio, center.y - raio)
        val arco = Size(raio * 2, raio * 2)
        drawCircle(trilho, radius = raio, style = Stroke(espessura))
        if (total <= 0) return@Canvas
        val ponta = Math.toDegrees((espessura / 2 / raio).toDouble()).toFloat()
        val respiro = 3f
        var inicio = -90f
        partes.forEach { (minutos, cor) ->
            if (minutos <= 0) return@forEach
            val varrido = 360f * minutos / total * enchido
            val visivel = (varrido - 2 * ponta - respiro).coerceAtLeast(0.1f)
            drawArc(
                color = cor,
                startAngle = inicio + ponta + respiro / 2,
                sweepAngle = visivel,
                useCenter = false,
                topLeft = topLeft,
                size = arco,
                style = Stroke(espessura, cap = StrokeCap.Round),
            )
            inicio += varrido
        }
    }
}

/** Uma fonte de tela embaixo do anel: o que sobrou dela, e de quanto. */
@Composable
private fun Fonte(icon: ImageVector, cor: Color, sobrou: Int, de: String, modifier: Modifier = Modifier) {
    Row(
        modifier = modifier
            .background(MaterialTheme.colorScheme.surfaceContainerHighest, MaterialTheme.shapes.medium)
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(icon, contentDescription = null, tint = cor, modifier = Modifier.size(20.dp))
        Column {
            Text(formatMinutos(sobrou), style = MaterialTheme.typography.titleSmall)
            Text(
                de,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
            )
        }
    }
}

/** Título de seção, com um número à direita quando ele resume a seção. */
@Composable
private fun Titulo(@StringRes texto: Int, valor: String? = null) {
    Row(
        Modifier
            .fillMaxWidth()
            .padding(top = 8.dp, start = 4.dp, end = 4.dp),
        verticalAlignment = Alignment.Bottom,
    ) {
        Text(
            text = stringResource(texto),
            style = MaterialTheme.typography.titleMedium,
            modifier = Modifier.weight(1f),
        )
        if (valor != null) {
            Text(valor, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
        }
    }
}

/** "+1h e Escolhe o iFood" - o que o prêmio dá. */
private fun oQueGanha(minutos: Int, texto: String): String = listOfNotNull(
    minutos.takeIf { it > 0 }?.let { "+" + formatMinutos(it) },
    texto.trim().takeIf { it.isNotEmpty() },
).joinToString(" e ")

@Composable
private fun ProgressoCard(p: PremioProgressoDto) {
    val bloco = (p.weeks * 7).coerceAtLeast(1)
    val extra = MaterialTheme.extraColors
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                IconBadge(Icons.Rounded.EmojiEvents, extra.conquistaContainer, extra.onConquistaContainer)
                Column(Modifier.weight(1f)) {
                    Text(
                        text = p.name.ifBlank { stringResource(R.string.hoje_premio_geral) },
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Text(
                        text = oQueGanha(p.minutes, p.text),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Text(
                    text = pluralStringResource(R.plurals.hoje_faltam_dias, p.daysLeft, p.daysLeft),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Spacer(Modifier.height(12.dp))
            LinearProgressIndicator(
                progress = { ((bloco - p.daysLeft).toFloat() / bloco).coerceIn(0f, 1f) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(8.dp),
                color = extra.conquista,
                trackColor = MaterialTheme.colorScheme.surfaceContainerHighest,
                strokeCap = StrokeCap.Round,
                gapSize = 0.dp,
                drawStopIndicator = {},
            )
        }
    }
}

@Composable
private fun GanhoCard(
    ganho: EarnedRewardDto,
    isAdmin: Boolean,
    onToggleDelivered: () -> Unit,
    onToggleCanceled: () -> Unit,
) {
    val anulado = ganho.canceledAt != null
    val aEntregar = ganho.text.isNotBlank() && ganho.deliveredAt == null && !anulado
    val scheme = MaterialTheme.colorScheme
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = scheme.surface),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                if (anulado) {
                    IconBadge(Icons.Rounded.Redeem, scheme.surfaceContainerHighest, scheme.onSurfaceVariant)
                } else {
                    IconBadge(Icons.Rounded.Redeem, scheme.tertiaryContainer, scheme.onTertiaryContainer)
                }
                Column(Modifier.weight(1f)) {
                    Text(
                        text = oQueGanha(ganho.minutes, ganho.text),
                        style = MaterialTheme.typography.titleSmall,
                        textDecoration = if (anulado) TextDecoration.LineThrough else null,
                    )
                    Text(
                        text = listOfNotNull(
                            ganho.name.ifBlank { stringResource(R.string.hoje_premio_geral) },
                            formatarDia(ganho.reachedOn),
                            stringResource(R.string.hoje_premio_entregue).takeIf { ganho.deliveredAt != null },
                            stringResource(R.string.hoje_premio_a_entregar).takeIf { aEntregar },
                            stringResource(R.string.hoje_premio_anulado).takeIf { anulado },
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.labelMedium,
                        color = scheme.onSurfaceVariant,
                    )
                }
            }
            if (isAdmin) {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .padding(top = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
                ) {
                    TextButton(onClick = onToggleCanceled) {
                        Text(stringResource(if (anulado) R.string.hoje_desfazer else R.string.hoje_anular))
                    }
                    if (ganho.text.isNotBlank() && !anulado) {
                        if (ganho.deliveredAt == null) {
                            FilledTonalButton(onClick = onToggleDelivered) {
                                Text(stringResource(R.string.hoje_entregue))
                            }
                        } else {
                            TextButton(onClick = onToggleDelivered) {
                                Text(stringResource(R.string.hoje_desfazer))
                            }
                        }
                    }
                }
            }
        }
    }
}

/** "2026-12-09" → "09/12". O dia vem pronto do servidor; aqui é só o jeito de
 *  escrever. */
private fun formatarDia(iso: String): String =
    runCatching { LocalDate.parse(iso).format(DateTimeFormatter.ofPattern("dd/MM")) }.getOrDefault(iso)

@Composable
private fun Linha(texto: String) {
    Text(
        texto,
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(top = 8.dp),
        textAlign = TextAlign.Center,
    )
}

/** Os descontos do dia num cartão só, uma linha cada - é uma lista, não uma pilha de recados. */
@Composable
private fun DescontosCard(
    descontos: List<ScreenPenaltyDto>,
    isAdmin: Boolean,
    onToggleForgiven: (ScreenPenaltyDto) -> Unit,
    onEdit: (ScreenPenaltyDto) -> Unit,
    onDelete: (ScreenPenaltyDto) -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(vertical = 4.dp)) {
            descontos.forEachIndexed { i, desconto ->
                if (i > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                DescontoLinha(
                    desconto = desconto,
                    isAdmin = isAdmin,
                    onToggleForgiven = { onToggleForgiven(desconto) },
                    onEdit = { onEdit(desconto) },
                    onDelete = { onDelete(desconto) },
                )
            }
        }
    }
}

@Composable
private fun DescontoLinha(
    desconto: ScreenPenaltyDto,
    isAdmin: Boolean,
    onToggleForgiven: () -> Unit,
    onEdit: () -> Unit,
    onDelete: () -> Unit,
) {
    val perdoado = desconto.forgivenAt != null
    val scheme = MaterialTheme.colorScheme
    Row(
        Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = if (isAdmin) 4.dp else 16.dp, top = 10.dp, bottom = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (perdoado) {
            IconBadge(Icons.AutoMirrored.Rounded.Undo, scheme.surfaceContainerHighest, scheme.onSurfaceVariant)
        } else {
            IconBadge(Icons.Rounded.DoNotDisturbOn, scheme.primaryContainer, scheme.onPrimaryContainer)
        }
        Column(Modifier.weight(1f)) {
            Text(desconto.title, style = MaterialTheme.typography.titleSmall)
            Text(
                text = if (perdoado) {
                    stringResource(R.string.hoje_vez_perdoado, desconto.occurrence)
                } else {
                    stringResource(R.string.hoje_vez, desconto.occurrence)
                },
                style = MaterialTheme.typography.labelMedium,
                color = scheme.onSurfaceVariant,
            )
        }
        Text(
            text = "−" + formatMinutos(desconto.minutes),
            style = MaterialTheme.typography.labelLarge,
            color = if (perdoado) scheme.onSurfaceVariant else scheme.primary,
            textDecoration = if (perdoado) TextDecoration.LineThrough else null,
        )
        if (isAdmin) {
            var menu by remember { mutableStateOf(false) }
            Box {
                IconButton(onClick = { menu = true }) {
                    Icon(Icons.Rounded.MoreVert, contentDescription = stringResource(R.string.hoje_mais_acoes))
                }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    DropdownMenuItem(
                        text = {
                            Text(stringResource(if (perdoado) R.string.hoje_desfazer_perdao else R.string.hoje_perdoar))
                        },
                        onClick = { menu = false; onToggleForgiven() },
                    )
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.hoje_corrigir)) },
                        onClick = { menu = false; onEdit() },
                    )
                    DropdownMenuItem(
                        text = { Text(stringResource(R.string.action_delete)) },
                        onClick = { menu = false; onDelete() },
                    )
                }
            }
        }
    }
}
