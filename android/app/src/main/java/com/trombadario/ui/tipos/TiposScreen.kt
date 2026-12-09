package com.trombadario.ui.tipos

import androidx.annotation.StringRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.remote.GeneralRewardDto
import com.trombadario.data.remote.ScreenRulesDto
import com.trombadario.data.remote.TrombadiceCategoryDto
import com.trombadario.data.remote.UserDto
import com.trombadario.ui.components.AdaptiveScreen
import com.trombadario.ui.components.AppTopBar
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.formatMinutos
import com.trombadario.ui.viewModelFactory

/**
 * Os Combinados - a mesma tela do painel web (`/combinados`), porque toda
 * funcionalidade da conta pai nasce nos dois lugares: as besteiras com o que
 * cada uma custa de tela e o que premia, o prêmio por semanas sem nenhuma
 * besteira e o tempo de tela de cada filho.
 *
 * Cadastrar aqui é também o que faz a tela de anotação ficar curta: lá o pai
 * escolhe a besteira e, se quiser, conta os detalhes.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TiposScreen(container: AppContainer, currentUser: UserDto, onBack: () -> Unit) {
    val viewModel: TiposViewModel = viewModel(factory = viewModelFactory { TiposViewModel(container) })
    val state by viewModel.state.collectAsStateWithLifecycle()

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.load() }

    Scaffold(
        containerColor = Color.Transparent,
        topBar = {
            AppTopBar(
                title = stringResource(R.string.tipos_title),
                currentUser = currentUser,
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = stringResource(R.string.action_back),
                        )
                    }
                },
            )
        },
        floatingActionButton = {
            FloatingActionButton(
                // Círculo, não o squircle padrão do M3 - é o botão redondo do
                // mockup, como nas outras telas de cadastro.
                shape = CircleShape,
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
                onClick = viewModel::startCreate,
            ) {
                Icon(Icons.Default.Add, contentDescription = stringResource(R.string.tipos_new))
            }
        },
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            if (state.loading) {
                LoadingScreen()
                return@AdaptiveScreen
            }

            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 96.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                item {
                    Text(
                        text = stringResource(R.string.tipos_intro),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(bottom = 8.dp),
                    )
                }

                if (state.tipos.isEmpty()) {
                    item {
                        Text(
                            // "Nenhum tipo cadastrado" só é verdade quando a
                            // lista chegou vazia. Com a leitura falhando, essa
                            // frase mandava cadastrar de novo o que já existe.
                            text = stringResource(
                                if (state.loadFailed) R.string.tipos_load_error
                                else R.string.tipos_empty
                            ),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(vertical = 24.dp),
                        )
                    }
                } else {
                    items(state.tipos, key = { it.id }) { tipo ->
                        TipoCard(
                            tipo = tipo,
                            onClick = { viewModel.startEdit(tipo) },
                            onToggle = { viewModel.toggleActive(tipo) },
                            onDelete = { viewModel.askDelete(tipo) },
                        )
                    }
                }

                item { Secao(R.string.combinados_premios_titulo, R.string.combinados_premios_intro) }
                items(state.premios, key = { "premio-${it.id}" }) { premio ->
                    PremioCard(
                        premio = premio,
                        onClick = { viewModel.startEditPremio(premio) },
                        onDelete = { viewModel.askDeletePremio(premio) },
                    )
                }
                item {
                    TextButton(onClick = viewModel::startCreatePremio) {
                        Text(stringResource(R.string.combinados_premio_novo))
                    }
                }

                item { Secao(R.string.combinados_tela_titulo, R.string.combinados_tela_intro) }
                items(state.filhos, key = { "tela-${it.id}" }) { filho ->
                    TelaCard(
                        filho = filho,
                        regra = state.regras[filho.id],
                        onClick = { viewModel.startEditTela(filho) },
                    )
                }
            }
        }
    }

    state.editor?.let { editor ->
        AlertDialog(
            onDismissRequest = viewModel::dismissEditor,
            title = {
                Text(
                    stringResource(
                        if (editor.id == null) R.string.tipos_new else R.string.tipos_edit
                    )
                )
            },
            text = {
                // Rola: com os três campos de castigo o formulário passa da
                // altura do diálogo num celular estreito.
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    OutlinedTextField(
                        value = editor.name,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(name = v) } },
                        label = { Text(stringResource(R.string.tipos_name)) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(12.dp))
                    OutlinedTextField(
                        value = editor.position,
                        onValueChange = { v ->
                            viewModel.updateEditor { it.copy(position = v.filter(Char::isDigit)) }
                        },
                        label = { Text(stringResource(R.string.tipos_position)) },
                        supportingText = { Text(stringResource(R.string.tipos_position_dica)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(16.dp))
                    Text(
                        text = stringResource(R.string.combinados_perde_titulo),
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = stringResource(R.string.combinados_perde_intro),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Numero(
                        value = editor.firstMinutes,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(firstMinutes = v) } },
                        label = R.string.combinados_first_minutes,
                    )
                    Numero(
                        value = editor.stepMinutes,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(stepMinutes = v) } },
                        label = R.string.combinados_step_minutes,
                    )
                    Numero(
                        value = editor.steps,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(steps = v) } },
                        label = R.string.combinados_steps,
                        dica = R.string.combinados_steps_dica,
                    )
                    Numero(
                        value = editor.capMinutes,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(capMinutes = v) } },
                        label = R.string.combinados_cap_minutes,
                        dica = R.string.combinados_cap_minutes_dica,
                    )
                    Numero(
                        value = editor.resetDays,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(resetDays = v) } },
                        label = R.string.combinados_reset_days,
                        dica = R.string.combinados_reset_days_dica,
                    )
                    Spacer(Modifier.height(16.dp))
                    Text(
                        text = stringResource(R.string.combinados_ganha_titulo),
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Numero(
                        value = editor.rewardWeeks,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(rewardWeeks = v) } },
                        label = R.string.combinados_reward_weeks,
                        dica = R.string.combinados_reward_weeks_dica,
                    )
                    Numero(
                        value = editor.rewardMinutes,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(rewardMinutes = v) } },
                        label = R.string.combinados_reward_minutes,
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = editor.rewardText,
                        onValueChange = { v -> viewModel.updateEditor { it.copy(rewardText = v) } },
                        label = { Text(stringResource(R.string.combinados_reward_text)) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    ErroDoFormulario(state.validationError, state.serverError)
                }
            },
            confirmButton = {
                TextButton(onClick = viewModel::save, enabled = !state.submitting) {
                    Text(stringResource(R.string.action_save))
                }
            },
            dismissButton = {
                TextButton(onClick = viewModel::dismissEditor) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        )
    }

    state.premioEditor?.let { editor ->
        AlertDialog(
            onDismissRequest = viewModel::dismissPremio,
            title = {
                Text(
                    stringResource(
                        if (editor.id == null) R.string.combinados_premio_novo
                        else R.string.combinados_premio_editar
                    )
                )
            },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    Numero(
                        value = editor.weeks,
                        onValueChange = { v -> viewModel.updatePremio { it.copy(weeks = v) } },
                        label = R.string.combinados_premio_semanas,
                    )
                    Numero(
                        value = editor.minutes,
                        onValueChange = { v -> viewModel.updatePremio { it.copy(minutes = v) } },
                        label = R.string.combinados_reward_minutes,
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = editor.text,
                        onValueChange = { v -> viewModel.updatePremio { it.copy(text = v) } },
                        label = { Text(stringResource(R.string.combinados_reward_text)) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    ErroDoFormulario(state.validationError, state.serverError)
                }
            },
            confirmButton = {
                TextButton(onClick = viewModel::savePremio, enabled = !state.submitting) {
                    Text(stringResource(R.string.action_save))
                }
            },
            dismissButton = {
                TextButton(onClick = viewModel::dismissPremio) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        )
    }

    state.telaEditor?.let { editor ->
        AlertDialog(
            onDismissRequest = viewModel::dismissTela,
            title = { Text(stringResource(R.string.combinados_tela_de, editor.childName)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    Numero(
                        value = editor.gameMinutes,
                        onValueChange = { v -> viewModel.updateTela { it.copy(gameMinutes = v) } },
                        label = R.string.combinados_game_minutes,
                    )
                    Numero(
                        value = editor.phoneMinutes,
                        onValueChange = { v -> viewModel.updateTela { it.copy(phoneMinutes = v) } },
                        label = R.string.combinados_phone_minutes,
                    )
                    Spacer(Modifier.height(12.dp))
                    Text(
                        stringResource(R.string.combinados_ordem),
                        style = MaterialTheme.typography.labelLarge,
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(
                            selected = editor.deductOrder == "game",
                            onClick = { viewModel.updateTela { it.copy(deductOrder = "game") } },
                            label = { Text(stringResource(R.string.combinados_videogame)) },
                        )
                        FilterChip(
                            selected = editor.deductOrder == "phone",
                            onClick = { viewModel.updateTela { it.copy(deductOrder = "phone") } },
                            label = { Text(stringResource(R.string.combinados_celular)) },
                        )
                    }
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                    ) {
                        Text(
                            stringResource(R.string.combinados_carry_over),
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.weight(1f),
                        )
                        Switch(
                            checked = editor.carryOver,
                            onCheckedChange = { v -> viewModel.updateTela { it.copy(carryOver = v) } },
                        )
                    }
                    if (editor.carryOver) {
                        Numero(
                            value = editor.carryMaxDays,
                            onValueChange = { v -> viewModel.updateTela { it.copy(carryMaxDays = v) } },
                            label = R.string.combinados_carry_max_days,
                            dica = R.string.combinados_carry_max_days_dica,
                        )
                    }
                    Numero(
                        value = editor.weekendBonusCap,
                        onValueChange = { v -> viewModel.updateTela { it.copy(weekendBonusCap = v) } },
                        label = R.string.combinados_bonus_cap,
                        dica = R.string.combinados_bonus_cap_dica,
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = editor.since,
                        onValueChange = { v ->
                            viewModel.updateTela { it.copy(since = v.filter { c -> c.isDigit() || c == '-' }) }
                        },
                        label = { Text(stringResource(R.string.combinados_since)) },
                        supportingText = { Text(stringResource(R.string.combinados_since_dica)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    ErroDoFormulario(state.validationError, state.serverError)
                }
            },
            confirmButton = {
                TextButton(onClick = viewModel::saveTela, enabled = !state.submitting) {
                    Text(stringResource(R.string.action_save))
                }
            },
            dismissButton = {
                TextButton(onClick = viewModel::dismissTela) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        )
    }

    state.confirmingDeletePremio?.let { premio ->
        AlertDialog(
            onDismissRequest = viewModel::cancelDeletePremio,
            title = { Text(stringResource(R.string.combinados_premio_excluir)) },
            text = {
                Text(
                    resumoDoPremio(
                        premio.weeks, premio.minutes, premio.text, R.string.combinados_resumo_premio_geral
                    )
                )
            },
            confirmButton = {
                TextButton(onClick = viewModel::confirmDeletePremio) {
                    Text(stringResource(R.string.action_delete))
                }
            },
            dismissButton = {
                TextButton(onClick = viewModel::cancelDeletePremio) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        )
    }

    state.confirmingDeleteOf?.let { tipo ->
        AlertDialog(
            onDismissRequest = viewModel::cancelDelete,
            title = { Text(stringResource(R.string.tipos_delete_confirm_title)) },
            text = { Text(tipo.name) },
            confirmButton = {
                TextButton(onClick = viewModel::confirmDelete) {
                    Text(stringResource(R.string.action_delete))
                }
            },
            dismissButton = {
                TextButton(onClick = viewModel::cancelDelete) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        )
    }
}

/** Um campo de número: só dígitos, porque minuto e dia não têm vírgula. */
@Composable
private fun Numero(
    value: String,
    onValueChange: (String) -> Unit,
    @StringRes label: Int,
    @StringRes dica: Int? = null,
) {
    Spacer(Modifier.height(8.dp))
    OutlinedTextField(
        value = value,
        onValueChange = { v -> onValueChange(v.filter(Char::isDigit)) },
        label = { Text(stringResource(label)) },
        supportingText = dica?.let { { Text(stringResource(it)) } },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        modifier = Modifier.fillMaxWidth(),
    )
}

/** Mesmo par da tela de Contas: o que a tela recusou vem de `strings.xml`, o
 *  que o servidor recusou vem dele mesmo. */
@Composable
private fun ErroDoFormulario(@StringRes validacao: Int?, servidor: String?) {
    val erro = validacao?.let { stringResource(it) } ?: servidor ?: return
    Spacer(Modifier.height(8.dp))
    Text(erro, color = MaterialTheme.colorScheme.error)
}

@Composable
private fun Secao(@StringRes titulo: Int, @StringRes intro: Int) {
    Column(Modifier.padding(top = 24.dp, bottom = 4.dp)) {
        Text(stringResource(titulo), style = MaterialTheme.typography.titleMedium)
        Text(
            stringResource(intro),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** "1 semana sem fazer: +1h e Escolhe o iFood" - ou, no prêmio geral, "1 semana
 *  sem nenhuma besteira: +1h". */
@Composable
private fun resumoDoPremio(
    semanas: Int,
    minutos: Int,
    texto: String,
    @StringRes formato: Int = R.string.combinados_resumo_premio,
): String {
    val oQue = listOfNotNull(
        minutos.takeIf { it > 0 }?.let { "+" + formatMinutos(it) },
        texto.trim().takeIf { it.isNotEmpty() },
    ).joinToString(" e ")
    return stringResource(
        formato,
        pluralStringResource(R.plurals.combinados_semanas, semanas, semanas),
        oQue,
    )
}

@Composable
private fun TipoCard(
    tipo: TrombadiceCategoryDto,
    onClick: () -> Unit,
    onToggle: () -> Unit,
    onDelete: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(text = tipo.name, style = MaterialTheme.typography.bodyLarge)
            Spacer(Modifier.height(4.dp))
            // A escada como a folha imprime: "perde −1h · −2h · −3h".
            Text(
                text = if (tipo.ladder.isEmpty()) {
                    stringResource(R.string.combinados_nao_desconta)
                } else {
                    stringResource(
                        R.string.combinados_resumo_perde,
                        tipo.ladder.joinToString(" · ") { "−" + formatMinutos(it) },
                    )
                },
                style = MaterialTheme.typography.labelMedium,
                color = if (tipo.ladder.isEmpty()) {
                    MaterialTheme.colorScheme.onSurfaceVariant
                } else {
                    MaterialTheme.colorScheme.primary
                },
            )
            val temPremio = tipo.rewardWeeks > 0 && (tipo.rewardMinutes > 0 || tipo.rewardText.isNotBlank())
            Text(
                text = if (temPremio) {
                    resumoDoPremio(tipo.rewardWeeks, tipo.rewardMinutes, tipo.rewardText)
                } else {
                    stringResource(R.string.combinados_sem_recompensa)
                },
                style = MaterialTheme.typography.labelMedium,
                color = if (temPremio) {
                    MaterialTheme.colorScheme.tertiary
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                },
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = pluralStringResource(R.plurals.tipos_em_uso, tipo.emUso, tipo.emUso),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                if (!tipo.isActive) {
                    Text(
                        text = stringResource(R.string.tipos_desativado),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                TextButton(onClick = onToggle) {
                    Text(
                        stringResource(
                            if (tipo.isActive) R.string.tipos_desativar else R.string.tipos_reativar
                        )
                    )
                }
                // Sem botão de excluir no que está em uso: o servidor recusaria
                // (a anotação ficaria sem dizer o que aconteceu), então oferecer
                // só entregaria um erro. O caminho é desativar.
                if (tipo.emUso == 0) {
                    TextButton(onClick = onDelete) { Text(stringResource(R.string.action_delete)) }
                }
            }
        }
    }
}

@Composable
private fun PremioCard(premio: GeneralRewardDto, onClick: () -> Unit, onDelete: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Row(Modifier.padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = resumoDoPremio(
                    premio.weeks, premio.minutes, premio.text, R.string.combinados_resumo_premio_geral
                ),
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.weight(1f).padding(vertical = 12.dp),
            )
            TextButton(onClick = onDelete) { Text(stringResource(R.string.action_delete)) }
        }
    }
}

@Composable
private fun TelaCard(filho: UserDto, regra: ScreenRulesDto?, onClick: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(text = filho.displayName, style = MaterialTheme.typography.bodyLarge)
            Text(
                text = if (regra?.configured == true) {
                    stringResource(
                        R.string.combinados_tela_resumo,
                        formatMinutos(regra.gameMinutes),
                        formatMinutos(regra.phoneMinutes),
                    )
                } else {
                    stringResource(R.string.combinados_tela_vazia)
                },
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
