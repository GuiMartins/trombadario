package com.trombadario.ui.hoje

import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.material.icons.rounded.DoNotDisturbOn
import androidx.compose.material.icons.rounded.MoreVert
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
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
import com.trombadario.ui.components.AppUpdateBanner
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
 * corrige e exclui - as mesmas três ações do painel (`/descontos`).
 */
private const val GANHOS_RECOLHIDOS = 3

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HojeScreen(
    container: AppContainer,
    currentUser: UserDto,
) {
    val viewModel: HojeViewModel = viewModel(
        factory = viewModelFactory { HojeViewModel(container, currentUser) }
    )
    val state by viewModel.state.collectAsStateWithLifecycle()

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.load() }
    var verTodosGanhos by rememberSaveable { mutableStateOf(false) }

    Scaffold(
        topBar = { AppTopBar(title = stringResource(R.string.hoje_title), currentUser = currentUser) },
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            Column(Modifier.fillMaxSize()) {
                // O Hoje é onde o app abre: é aqui que a versão nova tem que aparecer.
                AppUpdateBanner()
                Box(Modifier.fillMaxWidth().weight(1f)) {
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
                                verticalArrangement = Arrangement.spacedBy(10.dp),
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
                                    // Dois por linha: em lista cheia, cinco prêmios já
                                    // empurravam os ganhos pra fora da tela.
                                    items(premios.progress.chunked(2), key = { par -> "meta-" + par.joinToString("-") { it.origin } }) { par ->
                                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                            par.forEach { PremioTile(it, Modifier.weight(1f)) }
                                            if (par.size == 1) Spacer(Modifier.weight(1f))
                                        }
                                    }
                                }
                                // O que falta entregar vem primeiro e sempre aparece; o
                                // resto do histórico fica recolhido nos últimos três.
                                val ganhos = premios?.earned.orEmpty()
                                    .sortedByDescending { it.text.isNotBlank() && it.deliveredAt == null && it.canceledAt == null }
                                val pendentes = ganhos.count { it.text.isNotBlank() && it.deliveredAt == null && it.canceledAt == null }
                                val visiveis = if (verTodosGanhos) ganhos else ganhos.take(maxOf(pendentes, GANHOS_RECOLHIDOS))
                                if (ganhos.isNotEmpty()) {
                                    item { Titulo(R.string.hoje_premios_ganhos) }
                                    items(visiveis, key = { "ganho-${it.id}" }) { ganho ->
                                        GanhoCard(
                                            ganho = ganho,
                                            isAdmin = currentUser.isAdmin,
                                            onToggleDelivered = { viewModel.toggleDelivered(ganho) },
                                            onToggleCanceled = { viewModel.toggleCanceled(ganho) },
                                        )
                                    }
                                    if (ganhos.size > visiveis.size || verTodosGanhos) {
                                        item {
                                            TextButton(onClick = { verTodosGanhos = !verTodosGanhos }) {
                                                Text(
                                                    if (verTodosGanhos) stringResource(R.string.hoje_ver_menos)
                                                    else stringResource(R.string.hoje_ver_todos, ganhos.size),
                                                )
                                            }
                                        }
                                    }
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
 * O dia inteiro de tela numa barra só: cada cor é o que sobrou de uma fonte
 * (videogame, celular, bônus) e o trecho cinza é o que já foi descontado. O
 * número grande é a única coisa grande da tela; embaixo, uma coluna por fonte.
 * Era um anel centralizado, que ocupava meia tela pra dizer um número.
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
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (!hoje.configured) {
                Text(stringResource(R.string.hoje_nao_configurado), style = MaterialTheme.typography.bodyMedium)
                return@Column
            }
            val extra = MaterialTheme.extraColors
            val scheme = MaterialTheme.colorScheme
            val total = hoje.gameBase + hoje.phoneBase + hoje.bonus
            Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (hoje.totalLeft > 0) {
                    Text(formatMinutos(hoje.totalLeft), style = MaterialTheme.typography.displaySmall)
                    Text(
                        stringResource(R.string.hoje_sobrou),
                        style = MaterialTheme.typography.bodyMedium,
                        color = scheme.onSurfaceVariant,
                        modifier = Modifier.padding(bottom = 6.dp).weight(1f),
                    )
                } else {
                    Text(
                        stringResource(R.string.hoje_sem_tela),
                        style = MaterialTheme.typography.headlineMedium,
                        color = scheme.error,
                        modifier = Modifier.weight(1f),
                    )
                }
                Text(
                    stringResource(R.string.hoje_de_total, formatMinutos(total)),
                    style = MaterialTheme.typography.labelMedium,
                    color = scheme.onSurfaceVariant,
                    modifier = Modifier.padding(bottom = 6.dp),
                )
            }
            SaldoBarra(
                partes = listOf(
                    hoje.gameLeft to extra.videogame,
                    hoje.phoneLeft to extra.conquista,
                    hoje.bonusLeft to scheme.tertiary,
                    (total - hoje.totalLeft) to scheme.surfaceContainerHighest,
                ),
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Fonte(formatMinutos(hoje.gameLeft), stringResource(R.string.hoje_fonte_videogame), extra.onVideogameContainer, Modifier.weight(1f))
                Fonte(formatMinutos(hoje.phoneLeft), stringResource(R.string.hoje_fonte_celular), extra.onConquistaContainer, Modifier.weight(1f))
                if (hoje.bonus > 0) {
                    Fonte(formatMinutos(hoje.bonusLeft), stringResource(R.string.hoje_fonte_bonus), scheme.onTertiaryContainer, Modifier.weight(1f))
                }
                if (hoje.carriedIn > 0) {
                    Fonte("−" + formatMinutos(hoje.carriedIn), stringResource(R.string.hoje_fonte_ontem), scheme.primary, Modifier.weight(1f))
                }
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

/** Trechos proporcionais aos minutos, com um respiro entre eles. Trecho zerado
 *  não entra: um peso 0 quebraria o `weight`. */
@Composable
private fun SaldoBarra(partes: List<Pair<Int, Color>>) {
    Row(
        Modifier
            .fillMaxWidth()
            .height(14.dp)
            .clip(CircleShape),
        horizontalArrangement = Arrangement.spacedBy(3.dp),
    ) {
        val visiveis = partes.filter { it.first > 0 }
        if (visiveis.isEmpty()) {
            Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.surfaceContainerHighest))
        }
        visiveis.forEach { (minutos, cor) ->
            Box(Modifier.weight(minutos.toFloat()).fillMaxHeight().background(cor))
        }
    }
}

/** Uma fonte de tela embaixo da barra: o número na cor dela e o nome. */
@Composable
private fun Fonte(valor: String, nome: String, cor: Color, modifier: Modifier = Modifier) {
    Column(modifier) {
        Text(valor, style = MaterialTheme.typography.titleMedium, color = cor, maxLines = 1)
        Text(
            nome,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
        )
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

/** Um prêmio a caminho, em meia largura: quantos dias faltam (grande), o que
 *  dá, de quê, e a barra do bloco. Dois por linha. */
@Composable
private fun PremioTile(p: PremioProgressoDto, modifier: Modifier = Modifier) {
    val bloco = (p.weeks * 7).coerceAtLeast(1)
    val extra = MaterialTheme.extraColors
    Card(
        modifier = modifier,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = pluralStringResource(R.plurals.hoje_dias_curto, p.daysLeft, p.daysLeft),
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.weight(1f),
                    maxLines = 1,
                )
                Text(
                    text = oQueGanha(p.minutes, p.text),
                    style = MaterialTheme.typography.labelMedium,
                    color = extra.onConquistaContainer,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier
                        .padding(start = 6.dp)
                        .widthIn(max = 80.dp)
                        .background(extra.conquistaContainer, MaterialTheme.shapes.extraSmall)
                        .padding(horizontal = 6.dp, vertical = 2.dp),
                )
            }
            Text(
                text = p.name.ifBlank { stringResource(R.string.hoje_premio_geral) },
                style = MaterialTheme.typography.titleSmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            LinearProgressIndicator(
                progress = { ((bloco - p.daysLeft).toFloat() / bloco).coerceIn(0f, 1f) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(6.dp),
                color = extra.conquista,
                trackColor = extra.conquistaContainer,
                strokeCap = StrokeCap.Round,
                gapSize = 0.dp,
                drawStopIndicator = {},
            )
        }
    }
}

/** Um prêmio ganho, numa linha: o que deu, de quê e quando. O pai entrega o
 *  que não é tela num toque; anular e desfazer ficam no menu. */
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
        colors = CardDefaults.cardColors(
            containerColor = if (aEntregar) scheme.tertiaryContainer else scheme.surface,
        ),
    ) {
        Row(
            Modifier
                .fillMaxWidth()
                .padding(start = 16.dp, end = if (isAdmin) 4.dp else 16.dp, top = 8.dp, bottom = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Column(Modifier.weight(1f)) {
                Text(
                    text = oQueGanha(ganho.minutes, ganho.text),
                    style = MaterialTheme.typography.titleSmall,
                    textDecoration = if (anulado) TextDecoration.LineThrough else null,
                    color = if (aEntregar) scheme.onTertiaryContainer else scheme.onSurface,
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
                    color = if (aEntregar) scheme.onTertiaryContainer else scheme.onSurfaceVariant,
                )
            }
            if (isAdmin) {
                if (aEntregar) {
                    TextButton(onClick = onToggleDelivered) { Text(stringResource(R.string.hoje_entregue)) }
                }
                var menu by remember { mutableStateOf(false) }
                Box {
                    IconButton(onClick = { menu = true }) {
                        Icon(Icons.Rounded.MoreVert, contentDescription = stringResource(R.string.hoje_mais_acoes))
                    }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        if (ganho.deliveredAt != null) {
                            DropdownMenuItem(
                                text = { Text(stringResource(R.string.hoje_desfazer_entrega)) },
                                onClick = { menu = false; onToggleDelivered() },
                            )
                        }
                        DropdownMenuItem(
                            text = { Text(stringResource(if (anulado) R.string.hoje_desfazer_anular else R.string.hoje_anular)) },
                            onClick = { menu = false; onToggleCanceled() },
                        )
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
            .padding(start = 16.dp, end = if (isAdmin) 4.dp else 16.dp, top = 6.dp, bottom = 6.dp),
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
