package com.trombadario.ui.hoje

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.ApiResult
import com.trombadario.data.remote.EarnedRewardDto
import com.trombadario.data.remote.EarnedRewardUpdateDto
import com.trombadario.data.remote.HojeDto
import com.trombadario.data.remote.PremiosDto
import com.trombadario.data.remote.ScreenPenaltyDto
import com.trombadario.data.remote.ScreenPenaltyUpdateDto
import com.trombadario.data.remote.UserDto
import java.time.LocalDate
import java.time.format.DateTimeParseException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Corrigir um desconto: minutos e dia, como texto enquanto o pai digita. */
data class DescontoEditor(val id: Int, val minutes: String, val day: String)

data class HojeState(
    val loading: Boolean = true,
    val refreshing: Boolean = false,
    /** Só do pai: de quem ele está olhando o dia. */
    val children: List<UserDto> = emptyList(),
    val selectedChildId: Int? = null,
    val hoje: HojeDto? = null,
    /** Nulo enquanto não chegou, ou num servidor sem prêmios: a seção some. */
    val premios: PremiosDto? = null,
    val editor: DescontoEditor? = null,
    val confirmingDeleteOf: ScreenPenaltyDto? = null,
    @StringRes val error: Int? = null,
    @StringRes val editorError: Int? = null,
)

/**
 * O saldo de tela do dia. A conta é toda do servidor (`/api/hoje`): o app não
 * soma desconto nenhum, pelo mesmo motivo de não decidir se alguém está de
 * castigo - o relógio e as regras moram lá.
 */
class HojeViewModel(
    private val container: AppContainer,
    private val currentUser: UserDto,
) : ViewModel() {

    private val _state = MutableStateFlow(HojeState())
    val state: StateFlow<HojeState> = _state.asStateFlow()

    fun load(isRefresh: Boolean = false) {
        _state.update { if (isRefresh) it.copy(refreshing = true) else it.copy(loading = it.hoje == null) }
        viewModelScope.launch {
            var filho: Int? = null
            if (currentUser.isAdmin) {
                val filhos = (container.repository.listUsers() as? ApiResult.Success)
                    ?.data.orEmpty().filter { !it.isAdmin && it.isActive }
                filho = _state.value.selectedChildId?.takeIf { id -> filhos.any { it.id == id } }
                    ?: filhos.firstOrNull()?.id
                _state.update { it.copy(children = filhos, selectedChildId = filho) }
                if (filho == null) {
                    _state.update { it.copy(loading = false, refreshing = false, hoje = null) }
                    return@launch
                }
            }
            // Prêmios primeiro: `/api/premios` e `/api/hoje` gravam os prêmios
            // atingidos, e o bônus do fim de semana sai deles.
            val premios = (container.repository.premios(filho) as? ApiResult.Success)?.data
            val resultado = container.repository.hoje(filho)
            _state.update {
                when (resultado) {
                    is ApiResult.Success -> it.copy(
                        loading = false,
                        refreshing = false,
                        hoje = resultado.data,
                        premios = premios,
                        error = null,
                    )
                    is ApiResult.NotFound -> it.copy(
                        loading = false, refreshing = false, error = R.string.hoje_servidor_antigo,
                    )
                    else -> it.copy(loading = false, refreshing = false, error = R.string.hoje_load_error)
                }
            }
        }
    }

    fun selectChild(childId: Int) {
        if (childId == _state.value.selectedChildId) return
        _state.update { it.copy(selectedChildId = childId, hoje = null, premios = null) }
        load()
    }

    fun toggleForgiven(desconto: ScreenPenaltyDto) = atualizar(
        desconto.id, ScreenPenaltyUpdateDto(forgiven = desconto.forgivenAt == null),
    )

    fun toggleDelivered(premio: EarnedRewardDto) = atualizarPremio(
        premio.id, EarnedRewardUpdateDto(delivered = premio.deliveredAt == null),
    )

    fun toggleCanceled(premio: EarnedRewardDto) = atualizarPremio(
        premio.id, EarnedRewardUpdateDto(canceled = premio.canceledAt == null),
    )

    private fun atualizarPremio(id: Int, update: EarnedRewardUpdateDto) {
        viewModelScope.launch {
            container.repository.updateEarnedReward(id, update)
            load(isRefresh = true)
        }
    }

    fun startEdit(desconto: ScreenPenaltyDto) = _state.update {
        it.copy(
            editor = DescontoEditor(desconto.id, desconto.minutes.toString(), desconto.day),
            editorError = null,
        )
    }

    fun updateEditor(transform: (DescontoEditor) -> DescontoEditor) =
        _state.update { s -> s.copy(editor = s.editor?.let(transform), editorError = null) }

    fun dismissEdit() = _state.update { it.copy(editor = null, editorError = null) }

    fun saveEdit() {
        val editor = _state.value.editor ?: return
        val minutos = editor.minutes.toIntOrNull()
        if (minutos == null || minutos !in 1..LIMITE_MINUTOS) {
            _state.update { it.copy(editorError = R.string.hoje_error_minutos) }
            return
        }
        val dia = try {
            LocalDate.parse(editor.day.trim()).toString()
        } catch (_: DateTimeParseException) {
            _state.update { it.copy(editorError = R.string.combinados_error_data) }
            return
        }
        _state.update { it.copy(editor = null) }
        atualizar(editor.id, ScreenPenaltyUpdateDto(minutes = minutos, day = dia))
    }

    fun askDelete(desconto: ScreenPenaltyDto) = _state.update { it.copy(confirmingDeleteOf = desconto) }

    fun cancelDelete() = _state.update { it.copy(confirmingDeleteOf = null) }

    fun confirmDelete() {
        val alvo = _state.value.confirmingDeleteOf ?: return
        _state.update { it.copy(confirmingDeleteOf = null) }
        viewModelScope.launch {
            container.repository.deleteScreenPenalty(alvo.id)
            load(isRefresh = true)
        }
    }

    /** Depois de mexer, relê o dia inteiro: perdoar muda o saldo, e o saldo é
     *  conta do servidor. */
    private fun atualizar(id: Int, update: ScreenPenaltyUpdateDto) {
        viewModelScope.launch {
            container.repository.updateScreenPenalty(id, update)
            load(isRefresh = true)
        }
    }

    companion object {
        const val LIMITE_MINUTOS = 1440
    }
}
