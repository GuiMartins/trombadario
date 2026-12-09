package com.trombadario.ui.feed

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.FilterList
import androidx.compose.material.icons.rounded.PriorityHigh
import androidx.compose.material.icons.rounded.Star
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
import com.trombadario.ui.components.IconBadge
import com.trombadario.ui.components.ehConquista
import com.trombadario.ui.components.nomeDoTipo
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.MessageScreen
import com.trombadario.ui.components.formatDateTime
import com.trombadario.ui.components.parseInstant
import com.trombadario.ui.theme.extraColors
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
                        // A bolinha substitui repetir "Conquistas · Falta de
                        // respeito" na tela - quem quer saber o quê exatamente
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
                                    LazyColumn(
                                        contentPadding = androidx.compose.foundation.layout.PaddingValues(
                                            start = 16.dp, end = 16.dp, top = 8.dp, bottom = 96.dp,
                                        ),
                                        verticalArrangement = Arrangement.spacedBy(8.dp),
                                    ) {
                                        items(state.events, key = { it.id }) { event ->
                                            EventCard(
                                                event = event,
                                                childName = if (currentUser.isAdmin && state.children.size > 1) {
                                                    viewModel.displayNameOf(event.childId)
                                                } else {
                                                    null
                                                },
                                                // "Visto" é informação pro pai. Mostrar pro
                                                // filho que o pai sabe que ele viu não
                                                // acrescenta nada e pesa.
                                                mostrarVisto = currentUser.isAdmin,
                                                onClick = { onOpenTrombadice(event.id) },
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
                kind = state.kind,
                onSelectKind = viewModel::selectKind,
                tipos = state.tipos,
                categoryId = state.categoryId,
                onSelectCategoryId = viewModel::selectCategoryId,
                conquistaCategory = state.conquistaCategory,
                onSelectConquistaCategory = viewModel::selectConquistaCategory,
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

@Composable
private fun EventCard(
    event: TrombadiceDto,
    childName: String?,
    mostrarVisto: Boolean,
    onClick: () -> Unit,
) {
    val conquista = ehConquista(event.kind)
    val extra = MaterialTheme.extraColors
    val scheme = MaterialTheme.colorScheme

    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = scheme.surface),
    ) {
        Row(Modifier.padding(16.dp), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            // Cor e ícone diferentes, não só texto: numa lista misturada o pai
            // precisa distinguir coisa boa de trombadice sem ler.
            if (conquista) {
                IconBadge(
                    icon = Icons.Rounded.Star,
                    container = extra.conquistaContainer,
                    content = extra.onConquistaContainer,
                    contentDescription = stringResource(R.string.tipo_conquista),
                )
            } else {
                IconBadge(
                    icon = Icons.Rounded.PriorityHigh,
                    container = scheme.primaryContainer,
                    content = scheme.onPrimaryContainer,
                    contentDescription = stringResource(R.string.tipo_trombadice),
                )
            }
            Column(Modifier.weight(1f)) {
                Text(
                    text = event.title,
                    style = MaterialTheme.typography.titleMedium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                if (event.description.isNotBlank()) {
                    Spacer(Modifier.height(2.dp))
                    Text(
                        text = event.description,
                        style = MaterialTheme.typography.bodyMedium,
                        color = scheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Spacer(Modifier.height(8.dp))
                // A etiqueta do tipo só quando ela acrescenta: o título já é o
                // nome do tipo no que foi cadastrado sem texto escrito à mão, e
                // repetir "Mentira" embaixo de "Mentira" é ruído.
                val tipo = nomeDoTipo(event)?.takeIf { it != event.title }
                val meta = listOfNotNull(parseInstant(event.occurredAt).formatDateTime(), tipo, childName)
                Text(
                    text = meta.joinToString(" · "),
                    style = MaterialTheme.typography.labelSmall,
                    color = scheme.onSurfaceVariant,
                )
                if (mostrarVisto) {
                    Text(
                        text = event.seenAt?.let {
                            stringResource(R.string.visto_em, parseInstant(it).formatDateTime())
                        } ?: stringResource(R.string.visto_ainda_nao),
                        style = MaterialTheme.typography.labelSmall,
                        color = if (event.seenAt == null) scheme.primary else scheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}
