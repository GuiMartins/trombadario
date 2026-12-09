package com.trombadario.ui.trombadicedetail

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.SentimentDissatisfied
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.remote.UserDto
import com.trombadario.ui.components.AdaptiveScreen
import com.trombadario.ui.components.AppTopBar
import com.trombadario.ui.components.nomeDoTipo
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.MessageScreen
import com.trombadario.ui.components.formatDateTime
import com.trombadario.ui.components.parseInstant
import com.trombadario.ui.viewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TrombadiceDetailScreen(
    container: AppContainer,
    currentUser: UserDto,
    trombadiceId: Int?,
    onBack: () -> Unit,
    onEdit: (Int) -> Unit,
) {
    val viewModel: TrombadiceDetailViewModel = viewModel(
        factory = viewModelFactory { TrombadiceDetailViewModel(container, trombadiceId) }
    )
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.deleted) {
        if (state.deleted) onBack()
    }

    Scaffold(
        topBar = {
            AppTopBar(
                title = stringResource(R.string.trombadice_detail_title),
                currentUser = currentUser,
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            Icons.AutoMirrored.Rounded.ArrowBack,
                            contentDescription = stringResource(R.string.action_back),
                        )
                    }
                },
                actions = {
                    // Admin only. The backend refuses these for a child anyway;
                    // this just keeps the UI honest about what is on offer.
                    if (currentUser.isAdmin && state.event != null) {
                        IconButton(onClick = { onEdit(state.event!!.id) }) {
                            Icon(
                                Icons.Rounded.Edit,
                                contentDescription = stringResource(R.string.action_edit),
                            )
                        }
                        IconButton(onClick = viewModel::askDelete) {
                            Icon(
                                Icons.Rounded.Delete,
                                contentDescription = stringResource(R.string.action_delete),
                            )
                        }
                    }
                },
            )
        }
    ) { padding ->
        AdaptiveScreen(modifier = Modifier.padding(padding)) {
            val event = state.event
            when {
                state.loading -> LoadingScreen()

                event == null -> MessageScreen(
                    icon = Icons.Rounded.SentimentDissatisfied,
                    title = stringResource(R.string.feed_error),
                    message = "",
                    actionLabel = stringResource(R.string.action_back),
                    onAction = onBack,
                )

                else -> Column(Modifier.fillMaxSize().padding(24.dp)) {
                    Text(
                        text = parseInstant(event.occurredAt).formatDateTime(),
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(text = event.title, style = MaterialTheme.typography.headlineSmall)
                    // O tipo só quando ele acrescenta: no que foi cadastrado
                    // sem texto escrito à mão o título já é o nome do tipo.
                    val tipo = nomeDoTipo(event)
                    if (tipo != null && tipo != event.title) {
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = tipo,
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    if (event.description.isNotBlank()) {
                        Spacer(Modifier.height(16.dp))
                        Text(
                            text = event.description,
                            style = MaterialTheme.typography.bodyLarge,
                        )
                    }
                    // A lista só avisa o que ele ainda não viu; a hora mora aqui.
                    if (currentUser.isAdmin) {
                        Spacer(Modifier.height(16.dp))
                        Text(
                            text = event.seenAt?.let {
                                stringResource(R.string.visto_em, parseInstant(it).formatDateTime())
                            } ?: stringResource(R.string.visto_ainda_nao),
                            style = MaterialTheme.typography.labelLarge,
                            color = if (event.seenAt == null) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                        )
                    }
                }
            }
        }
    }

    if (state.confirmingDelete) {
        AlertDialog(
            onDismissRequest = viewModel::cancelDelete,
            title = { Text(stringResource(R.string.trombadice_delete_confirm_title)) },
            text = { Text(stringResource(R.string.trombadice_delete_confirm_message)) },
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
