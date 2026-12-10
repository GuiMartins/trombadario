package com.trombadario.ui.users

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.remote.UserDto
import com.trombadario.ui.components.AdaptiveScreen
import com.trombadario.ui.components.AppTopBar
import com.trombadario.ui.components.LoadingScreen
import com.trombadario.ui.components.formatIsoDate
import com.trombadario.ui.viewModelFactory
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun UsersScreen(container: AppContainer, currentUser: UserDto, onBack: () -> Unit) {
    val viewModel: UsersViewModel = viewModel(factory = viewModelFactory { UsersViewModel(container) })
    val state by viewModel.state.collectAsStateWithLifecycle()

    Scaffold(
        topBar = {
            AppTopBar(
                title = stringResource(R.string.users_title),
                currentUser = currentUser,
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            Icons.AutoMirrored.Rounded.ArrowBack,
                            contentDescription = stringResource(R.string.action_back),
                        )
                    }
                },
            )
        },
        floatingActionButton = {
            FloatingActionButton(
                    // Círculo, não o squircle padrão do M3 - é o botão redondo
                    // do mockup.
                    shape = CircleShape,
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                    onClick = viewModel::startCreate) {
                Icon(Icons.Rounded.Add, contentDescription = stringResource(R.string.users_new))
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
                contentPadding = androidx.compose.foundation.layout.PaddingValues(
                    start = 16.dp, end = 16.dp, top = 8.dp, bottom = 96.dp,
                ),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(state.users, key = { it.id }) { user ->
                    UserCard(
                        user = user,
                        // Removing the account you are logged in as would leave
                        // the app in a state with no way back.
                        canDelete = user.id != currentUser.id,
                        onClick = { viewModel.startEdit(user) },
                        onDelete = { viewModel.askDelete(user) },
                    )
                }
            }
        }
    }

    state.editor?.let { editor ->
        UserEditorDialog(
            editor = editor,
            submitting = state.submitting,
            validationError = state.validationError,
            serverError = state.serverError,
            onChange = viewModel::updateEditor,
            onSave = viewModel::save,
            onDismiss = viewModel::dismissEditor,
        )
    }

    state.confirmingDeleteOf?.let { user ->
        AlertDialog(
            onDismissRequest = viewModel::cancelDelete,
            title = { Text(stringResource(R.string.users_delete_confirm_title)) },
            text = { Text("${user.displayName} — ${stringResource(R.string.users_delete_confirm_message)}") },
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

@Composable
private fun UserCard(
    user: UserDto,
    canDelete: Boolean,
    onClick: () -> Unit,
    onDelete: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Row(
            modifier = Modifier.padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // weight(1f) so a long display name can't push the delete icon out
            // and get clipped by the card.
            Column(Modifier.weight(1f)) {
                Text(
                    text = user.displayName,
                    style = MaterialTheme.typography.titleMedium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = buildString {
                        append(user.username)
                        append(" · ")
                        append(
                            stringResource(
                                if (user.isAdmin) R.string.users_role_admin else R.string.users_role_child
                            )
                        )
                        if (!user.isActive) {
                            append(" · ")
                            append(stringResource(R.string.users_inactive))
                        }
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                // Linha própria em vez de mais um "·" na de cima, que já é
                // maxLines = 1: o pai precisa bater o olho e ver que a data
                // está lá sem abrir cada conta, e truncada não serve.
                //
                // Só a data, sem o "é hoje!" que o painel mostra: lá quem
                // responde "é hoje" é o próprio servidor, que já tem a regra do
                // 29 de fevereiro. Aqui daria pra repetir a conta em Kotlin, e
                // aí seriam duas respostas pra mesma pergunta.
                user.birthDate?.let {
                    Text(
                        text = "🎂 ${formatIsoDate(it)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            if (canDelete) {
                IconButton(onClick = onDelete) {
                    Icon(
                        Icons.Rounded.Delete,
                        contentDescription = stringResource(R.string.action_delete),
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun UserEditorDialog(
    editor: UserEditor,
    submitting: Boolean,
    validationError: Int?,
    serverError: String?,
    onChange: ((UserEditor) -> UserEditor) -> Unit,
    onSave: () -> Unit,
    onDismiss: () -> Unit,
) {
    val creating = editor.id == null
    var escolhendoData by remember { mutableStateOf(false) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Text(stringResource(if (creating) R.string.users_new else R.string.action_edit))
        },
        text = {
            Column {
                if (creating) {
                    OutlinedTextField(
                        value = editor.username,
                        onValueChange = { value -> onChange { it.copy(username = value) } },
                        label = { Text(stringResource(R.string.users_form_username)) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(12.dp))
                }

                OutlinedTextField(
                    value = editor.displayName,
                    onValueChange = { value -> onChange { it.copy(displayName = value) } },
                    label = { Text(stringResource(R.string.users_form_display_name)) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.height(12.dp))

                var passwordVisible by remember { mutableStateOf(false) }
                OutlinedTextField(
                    value = editor.password,
                    onValueChange = { value -> onChange { it.copy(password = value) } },
                    label = {
                        Text(
                            stringResource(
                                if (creating) R.string.users_form_password
                                else R.string.users_form_new_password
                            )
                        )
                    },
                    supportingText = if (creating) null else {
                        { Text(stringResource(R.string.users_form_new_password_hint)) }
                    },
                    singleLine = true,
                    visualTransformation = if (passwordVisible) {
                        VisualTransformation.None
                    } else {
                        PasswordVisualTransformation()
                    },
                    trailingIcon = {
                        IconButton(onClick = { passwordVisible = !passwordVisible }) {
                            Icon(
                                imageVector = if (passwordVisible) {
                                    Icons.Rounded.VisibilityOff
                                } else {
                                    Icons.Rounded.Visibility
                                },
                                contentDescription = stringResource(
                                    if (passwordVisible) {
                                        R.string.login_hide_password
                                    } else {
                                        R.string.login_show_password
                                    }
                                ),
                            )
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                )

                if (creating) {
                    Spacer(Modifier.height(12.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(
                            checked = editor.isAdmin,
                            onCheckedChange = { value -> onChange { it.copy(isAdmin = value) } },
                        )
                        Text(stringResource(R.string.users_role_admin))
                    }
                } else {
                    Spacer(Modifier.height(12.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(
                            checked = editor.isActive,
                            onCheckedChange = { value -> onChange { it.copy(isActive = value) } },
                        )
                        Text(stringResource(R.string.users_form_active))
                    }
                }

                // Só na conta de filho: é a única em que a data faz alguma
                // coisa. Um campo na conta do pai ofereceria um aniversário que
                // nunca vira nada na tela.
                if (!editor.isAdmin) {
                    Spacer(Modifier.height(12.dp))
                    Text(
                        text = stringResource(R.string.users_form_birth_date),
                        style = MaterialTheme.typography.labelLarge,
                    )
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = editor.birthDate?.let { formatIsoDate(it) }
                                ?: stringResource(R.string.users_birth_date_empty),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1f),
                        )
                        TextButton(onClick = { escolhendoData = true }) {
                            Text(stringResource(R.string.users_birth_date_pick))
                        }
                        // Limpar precisa existir: uma data errada faria a festa
                        // no dia errado, e o filho não tem como corrigir nada.
                        if (editor.birthDate != null) {
                            TextButton(onClick = { onChange { it.copy(birthDate = null) } }) {
                                Text(stringResource(R.string.users_birth_date_clear))
                            }
                        }
                    }
                    Text(
                        text = stringResource(R.string.users_form_birth_date_hint),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }

                val message = validationError?.let { stringResource(it) } ?: serverError
                if (message != null) {
                    Spacer(Modifier.height(12.dp))
                    Text(
                        text = message,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                    )
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onSave, enabled = !submitting) {
                Text(stringResource(R.string.action_save))
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(stringResource(R.string.action_cancel)) }
        },
    )

    if (escolhendoData) {
        // O DatePicker fala em millis de meia-noite UTC, não em LocalDate;
        // passar pelo fuso do aparelho aqui deslocaria o aniversário em um dia
        // - a mesma armadilha documentada na tela de castigo.
        val pickerState = rememberDatePickerState(
            initialSelectedDateMillis = (editor.birthDate?.let { LocalDate.parse(it) }
                ?: LocalDate.now().minusYears(10))
                .atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
            // Ninguém nasceu no ano que vem, e rolar até 2100 procurando 2014
            // é trabalho à toa.
            yearRange = (LocalDate.now().year - 120)..LocalDate.now().year,
        )
        DatePickerDialog(
            onDismissRequest = { escolhendoData = false },
            confirmButton = {
                TextButton(onClick = {
                    pickerState.selectedDateMillis?.let { millis ->
                        val dia = LocalDate.ofInstant(Instant.ofEpochMilli(millis), ZoneOffset.UTC)
                        onChange { it.copy(birthDate = dia.toString()) }
                    }
                    escolhendoData = false
                }) { Text(stringResource(R.string.action_save)) }
            },
            dismissButton = {
                TextButton(onClick = { escolhendoData = false }) {
                    Text(stringResource(R.string.action_cancel))
                }
            },
        ) { DatePicker(state = pickerState) }
    }
}
