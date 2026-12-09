package com.trombadario.ui.feed

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.HorizontalDivider
import androidx.compose.ui.Alignment
import com.trombadario.ui.components.formatMinutos
import com.trombadario.ui.components.formatTime
import com.trombadario.ui.components.toLocalDate
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.FilterList
import androidx.compose.material.icons.rounded.SentimentDissatisfied
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.remote.TrombadiceDto
import com.trombadario.data.remote.UserDto
import com.trombadario.ui.components.AdaptiveScreen
import com.trombadario.ui.components.AppUpdateBanner
import com.trombadario.ui.components.AppTopBar
import com.trombadario.ui.components.FiltroBar
import com.trombadario.ui.components.nomeDoTipo
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.MessageScreen
import com.trombadario.ui.components.parseInstant
import com.trombadario.ui.viewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FeedScreen(
    container: AppContainer,
    currentUser: UserDto,
    onOpenTrombadice: (Int) -> Unit,
    onNewTrombadice: () -> Unit,
) {
    val viewModel: FeedViewModel = viewModel(
        factory = viewModelFactory { FeedViewModel(container, currentUser) }
    )
    val state by viewModel.state.collectAsStateWithLifecycle()
    var mostrarFiltros by remember { mutableStateOf(false) }

    // Covers both entering the screen and coming back to it - after saving a new
    // event, after editing one, after deleting one from the detail screen.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.load() }

    Scaffold(
        topBar = {
            AppTopBar(
                title = stringResource(R.string.feed_title),
                currentUser = currentUser,
                actions = {
                    IconButton(onClick = { mostrarFiltros = true }) {
                        // A bolinha substitui repetir "Paulo · Mentir" na tela - quem quer saber o quê exatamente
                        // está filtrado abre a folha de novo.
                        BadgedBox(badge = { if (state.filtrando) Badge() }) {
                            Icon(
                                Icons.Rounded.FilterList,
                                contentDescription = stringResource(R.string.filtro_abrir),
                            )
                        }
                    }
                },
            )
        },
        floatingActionButton = {
            if (currentUser.isAdmin) {
                FloatingActionButton(
                    // Círculo, não o squircle padrão do M3 - é o botão redondo
                    // do mockup.
                    shape = CircleShape,
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                    onClick = onNewTrombadice) {
                    Icon(Icons.Rounded.Add, contentDescription = stringResource(R.string.feed_new))
                }
            }
        },
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            Column(Modifier.fillMaxSize()) {
                AppUpdateBanner()
                Box(Modifier.fillMaxWidth().weight(1f)) {
                    when {
                        state.loading -> LoadingScreen()

                        state.error -> MessageScreen(
                            icon = Icons.Rounded.SentimentDissatisfied,
                            title = stringResource(R.string.feed_error),
                            message = "",
                            actionLabel = stringResource(R.string.action_retry),
                            onAction = viewModel::load,
                        )

                        else -> Column(Modifier.fillMaxSize()) {
                            // Os tipos à vista: é o filtro que mais se usa, e
                            // dentro da folha ele custava dois toques.
                            val tipos = state.tipos.filter { it.isActive || it.id == state.categoryId }
                            if (tipos.isNotEmpty()) {
                                Row(
                                    Modifier
                                        .horizontalScroll(rememberScrollState())
                                        .padding(horizontal = 16.dp),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                ) {
                                    FilterChip(
                                        selected = state.categoryId == null,
                                        onClick = { viewModel.selectCategoryId(null) },
                                        label = { Text(stringResource(R.string.feed_filter_all)) },
                                    )
                                    tipos.forEach { tipo ->
                                        FilterChip(
                                            selected = tipo.id == state.categoryId,
                                            onClick = {
                                                viewModel.selectCategoryId(tipo.id.takeIf { it != state.categoryId })
                                            },
                                            label = { Text(tipo.name) },
                                        )
                                    }
                                }
                            }
                            PullToRefreshBox(
                                isRefreshing = state.refreshing,
                                onRefresh = { viewModel.load(isRefresh = true) },
                                modifier = Modifier.fillMaxWidth().weight(1f),
                            ) {
                                if (state.events.isEmpty()) {
                                    MessageScreen(
                                        icon = Icons.Rounded.SentimentDissatisfied,
                                        title = stringResource(
                                            when {
                                                state.filtrando -> R.string.filtro_nenhum_resultado
                                                currentUser.isAdmin -> R.string.feed_empty_admin
                                                else -> R.string.feed_empty
                                            }
                                        ),
                                        message = "",
                                    )
                                } else {
                                    val porDia = remember(state.events) {
                                        state.events.groupBy { parseInstant(it.occurredAt).toLocalDate() }.toList()
                                    }
                                    LazyColumn(
                                        contentPadding = androidx.compose.foundation.layout.PaddingValues(
                                            start = 16.dp, end = 16.dp, top = 4.dp, bottom = 96.dp,
                                        ),
                                        verticalArrangement = Arrangement.spacedBy(6.dp),
                                    ) {
                                        items(porDia, key = { it.first.toString() }) { (dia, doDia) ->
                                            DiaCard(
                                                dia = dia,
                                                eventos = doDia,
                                                childNameOf = { id ->
                                                    if (currentUser.isAdmin && state.children.size > 1) {
                                                        viewModel.displayNameOf(id)
                                                    } else {
                                                        null
                                                    }
                                                },
                                                // "Ainda não viu" é informação pro pai. Mostrar
                                                // pro filho que o pai sabe se ele viu não
                                                // acrescenta nada e pesa.
                                                mostrarVisto = currentUser.isAdmin,
                                                onOpen = onOpenTrombadice,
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

    if (mostrarFiltros) {
        ModalBottomSheet(onDismissRequest = { mostrarFiltros = false }) {
            // Cada toque num chip já filtra a lista por trás na hora
            // (FeedViewModel.trocarFiltro chama load() a cada mudança) - a
            // folha não precisa de um botão "aplicar" separado.
            FiltroBar(
                children = state.children,
                selectedChildId = state.selectedChildId,
                onSelectChild = viewModel::selectChild,
                tipos = state.tipos,
                categoryId = state.categoryId,
                onSelectCategoryId = viewModel::selectCategoryId,
                busca = state.busca,
                onBuscaChange = viewModel::onBuscaChange,
                onBuscar = viewModel::buscar,
                dia = state.dia,
                diasComRegistro = state.diasComRegistro,
                onSelectDia = viewModel::selectDia,
                filtrando = state.filtrando,
                onLimpar = viewModel::limparFiltros,
                // O último chip ("Limpar filtros") não pode ficar colado na
                // borda de baixo - encosta na área de gestos do sistema.
                modifier = Modifier.navigationBarsPadding().padding(bottom = 16.dp),
            )
        }
    }
}

/** Um dia da lista: o rótulo (Hoje, Ontem, "sáb, 05/12"), quanto custou, e as
 *  anotações dele num cartão só, uma linha cada. */
@Composable
private fun DiaCard(
    dia: LocalDate,
    eventos: List<TrombadiceDto>,
    childNameOf: (Int) -> String?,
    mostrarVisto: Boolean,
    onOpen: (Int) -> Unit,
) {
    val scheme = MaterialTheme.colorScheme
    val hoje = LocalDate.now()
    val rotulo = when (dia) {
        hoje -> stringResource(R.string.feed_dia_hoje)
        hoje.minusDays(1) -> stringResource(R.string.feed_dia_ontem)
        // O Java abrevia o dia da semana com ponto ("qua."); no rótulo ele sobra.
        else -> dia.format(if (dia.year == hoje.year) DIA_CURTO else DIA_COM_ANO).replace(".", "")
    }
    val custo = eventos.sumOf { it.penaltyMinutes ?: 0 }
    Column {
        Row(
            Modifier
                .fillMaxWidth()
                .padding(start = 4.dp, end = 4.dp, top = 10.dp, bottom = 4.dp),
            verticalAlignment = Alignment.Bottom,
        ) {
            Text(
                rotulo.uppercase(PT_BR),
                style = MaterialTheme.typography.labelLarge,
                color = scheme.onSurfaceVariant,
                modifier = Modifier.weight(1f),
            )
            if (custo > 0) {
                Text("−" + formatMinutos(custo), style = MaterialTheme.typography.labelMedium, color = scheme.onSurfaceVariant)
            }
        }
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = scheme.surface),
        ) {
            eventos.forEachIndexed { i, event ->
                if (i > 0) HorizontalDivider(Modifier.padding(start = 34.dp), color = scheme.outlineVariant)
                EventoLinha(event, childNameOf(event.childId), mostrarVisto, onClick = { onOpen(event.id) })
            }
        }
    }
}

@Composable
private fun EventoLinha(
    event: TrombadiceDto,
    childName: String?,
    mostrarVisto: Boolean,
    onClick: () -> Unit,
) {
    val scheme = MaterialTheme.colorScheme
    // O tipo em destaque e o que foi escrito embaixo; sem tipo (registro
    // antigo), o título faz as vezes dele.
    val tipo = nomeDoTipo(event) ?: event.title
    val detalhe = listOfNotNull(
        event.description.trim().takeIf { it.isNotEmpty() && it != tipo },
        childName,
    ).joinToString(" · ")
    val naoViu = mostrarVisto && event.seenAt == null
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .heightIn(min = 56.dp)
            .padding(horizontal = 14.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(Modifier.size(8.dp).background(scheme.primary, CircleShape))
        Column(Modifier.weight(1f)) {
            Text(tipo, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (detalhe.isNotEmpty() || naoViu) {
                Text(
                    text = listOfNotNull(
                        detalhe.takeIf { it.isNotEmpty() },
                        stringResource(R.string.visto_ainda_nao).takeIf { naoViu },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = scheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        Column(horizontalAlignment = Alignment.End) {
            event.penaltyMinutes?.let { minutos ->
                Text(
                    text = if (minutos > 0) "−" + formatMinutos(minutos) else stringResource(R.string.feed_perdoado),
                    style = MaterialTheme.typography.labelLarge,
                    color = if (minutos > 0) scheme.primary else scheme.onSurfaceVariant,
                )
            }
            Text(
                parseInstant(event.occurredAt).formatTime(),
                style = MaterialTheme.typography.labelSmall,
                color = scheme.onSurfaceVariant,
            )
        }
    }
}

private val PT_BR = Locale("pt", "BR")
private val DIA_CURTO = DateTimeFormatter.ofPattern("EEE, dd/MM", PT_BR)
private val DIA_COM_ANO = DateTimeFormatter.ofPattern("EEE, dd/MM/yyyy", PT_BR)
