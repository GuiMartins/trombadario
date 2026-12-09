package com.trombadario.ui.hoje

import androidx.annotation.StringRes
import androidx.compose.foundation.BorderStroke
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
import androidx.compose.material.icons.filled.Timer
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
import androidx.compose.ui.graphics.Color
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
        containerColor = Color.Transparent,
        topBar = { AppTopBar(title = stringResource(R.string.hoje_title), currentUser = currentUser) },
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            when {
                state.loading -> LoadingScreen()
                state.error != null && state.hoje == null -> MessageScreen(
                    icon = Icons.Default.Timer,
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
                                Text(
                                    text = stringResource(
                                        if (hoje.penalties.isEmpty()) {
                                            R.string.hoje_sem_desconto
                                        } else {
                                            R.string.hoje_descontos
                                        }
                                    ),
                                    style = MaterialTheme.typography.titleMedium,
                                    modifier = Modifier.padding(top = 8.dp),
                                )
                            }
                            items(hoje.penalties, key = { it.id }) { desconto ->
                                DescontoCard(
                                    desconto = desconto,
                                    isAdmin = currentUser.isAdmin,
                                    onToggleForgiven = { viewModel.toggleForgiven(desconto) },
                                    onEdit = { viewModel.startEdit(desconto) },
                                    onDelete = { viewModel.askDelete(desconto) },
                                )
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

/** O número grande e, embaixo, de onde ele vem. Igual pros dois papéis. */
@Composable
private fun Saldo(hoje: HojeDto) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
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
            Text(
                stringResource(R.string.hoje_sobrou),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                text = if (hoje.totalLeft > 0) {
                    formatMinutos(hoje.totalLeft)
                } else {
                    stringResource(R.string.hoje_sem_tela)
                },
                style = MaterialTheme.typography.displayMedium,
                color = if (hoje.totalLeft > 0) {
                    MaterialTheme.colorScheme.onSurface
                } else {
                    MaterialTheme.colorScheme.error
                },
            )
            Spacer(Modifier.height(8.dp))
            Text(
                stringResource(
                    R.string.hoje_videogame_de,
                    formatMinutos(hoje.gameLeft),
                    formatMinutos(hoje.gameBase),
                ),
                style = MaterialTheme.typography.bodyMedium,
            )
            Text(
                stringResource(
                    R.string.hoje_celular_de,
                    formatMinutos(hoje.phoneLeft),
                    formatMinutos(hoje.phoneBase),
                ),
                style = MaterialTheme.typography.bodyMedium,
            )
            if (hoje.bonus > 0) {
                Text(
                    stringResource(
                        R.string.hoje_bonus_de,
                        formatMinutos(hoje.bonusLeft),
                        formatMinutos(hoje.bonus),
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                )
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

@Composable
private fun Titulo(@StringRes texto: Int) {
    Text(
        text = stringResource(texto),
        style = MaterialTheme.typography.titleMedium,
        modifier = Modifier.padding(top = 8.dp),
    )
}

/** "+1h e Escolhe o iFood" - o que o prêmio dá. */
private fun oQueGanha(minutos: Int, texto: String): String = listOfNotNull(
    minutos.takeIf { it > 0 }?.let { "+" + formatMinutos(it) },
    texto.trim().takeIf { it.isNotEmpty() },
).joinToString(" e ")

@Composable
private fun ProgressoCard(p: PremioProgressoDto) {
    val bloco = (p.weeks * 7).coerceAtLeast(1)
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(
                text = p.name.ifBlank { stringResource(R.string.hoje_premio_geral) },
                style = MaterialTheme.typography.bodyLarge,
            )
            Text(
                text = oQueGanha(p.minutes, p.text),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.tertiary,
            )
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(
                progress = { ((bloco - p.daysLeft).toFloat() / bloco).coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth(),
                color = MaterialTheme.colorScheme.tertiary,
            )
            Spacer(Modifier.height(4.dp))
            Text(
                text = pluralStringResource(R.plurals.hoje_faltam_dias, p.daysLeft, p.daysLeft),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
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
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(
                text = oQueGanha(ganho.minutes, ganho.text),
                style = MaterialTheme.typography.bodyLarge,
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
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (isAdmin) {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    if (ganho.text.isNotBlank() && !anulado) {
                        TextButton(onClick = onToggleDelivered) {
                            Text(
                                stringResource(
                                    if (ganho.deliveredAt == null) R.string.hoje_entregue else R.string.hoje_desfazer
                                )
                            )
                        }
                    }
                    TextButton(onClick = onToggleCanceled) {
                        Text(stringResource(if (anulado) R.string.hoje_desfazer else R.string.hoje_anular))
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
        modifier = Modifier.padding(top = 4.dp),
        textAlign = TextAlign.Center,
    )
}

@Composable
private fun DescontoCard(
    desconto: ScreenPenaltyDto,
    isAdmin: Boolean,
    onToggleForgiven: () -> Unit,
    onEdit: () -> Unit,
    onDelete: () -> Unit,
) {
    val perdoado = desconto.forgivenAt != null
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = "−" + formatMinutos(desconto.minutes),
                    style = MaterialTheme.typography.titleMedium,
                    color = if (perdoado) {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    } else {
                        MaterialTheme.colorScheme.primary
                    },
                    textDecoration = if (perdoado) TextDecoration.LineThrough else null,
                )
                Spacer(Modifier.padding(start = 12.dp))
                Column(Modifier.weight(1f)) {
                    Text(desconto.title, style = MaterialTheme.typography.bodyLarge)
                    Text(
                        text = if (perdoado) {
                            stringResource(R.string.hoje_vez_perdoado, desconto.occurrence)
                        } else {
                            stringResource(R.string.hoje_vez, desconto.occurrence)
                        },
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            if (isAdmin) {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick = onToggleForgiven) {
                        Text(
                            stringResource(
                                if (perdoado) R.string.hoje_desfazer_perdao else R.string.hoje_perdoar
                            )
                        )
                    }
                    TextButton(onClick = onEdit) { Text(stringResource(R.string.hoje_corrigir)) }
                    TextButton(onClick = onDelete) { Text(stringResource(R.string.action_delete)) }
                }
            }
        }
    }
}
