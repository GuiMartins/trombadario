package com.trombadario.ui.tipos

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.trombadario.AppContainer
import com.trombadario.R
import com.trombadario.data.ApiResult
import com.trombadario.data.remote.GeneralRewardCreateDto
import com.trombadario.data.remote.GeneralRewardDto
import com.trombadario.data.remote.GeneralRewardUpdateDto
import com.trombadario.data.remote.ScreenRulesDto
import com.trombadario.data.remote.ScreenRulesInDto
import com.trombadario.data.remote.TrombadiceCategoryCreateDto
import com.trombadario.data.remote.TrombadiceCategoryDto
import com.trombadario.data.remote.TrombadiceCategoryUpdateDto
import com.trombadario.data.remote.UserDto
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.format.DateTimeParseException

/**
 * Uma besteira dos Combinados sendo cadastrada ou corrigida (null id = criando).
 * Os números são texto porque vêm de campo de texto; vazio conta como o valor
 * desligado (zero), menos `steps` e `resetDays`, que vazios ficam no padrão da
 * folha.
 */
data class TipoEditor(
    val id: Int? = null,
    val name: String = "",
    /** Vazio ao criar: sem posição pedida o servidor põe no fim da lista. */
    val position: String = "",
    val firstMinutes: String = "",
    val stepMinutes: String = "",
    val steps: String = "3",
    val capMinutes: String = "",
    val resetDays: String = "7",
    val rewardWeeks: String = "",
    val rewardMinutes: String = "",
    val rewardText: String = "",
)

/** O prêmio por semanas sem nenhuma besteira (null id = criando). */
data class PremioEditor(
    val id: Int? = null,
    val weeks: String = "1",
    val minutes: String = "",
    val text: String = "",
)

/** A regra de tela de um filho sendo editada. */
data class TelaEditor(
    val childId: Int,
    val childName: String,
    val gameMinutes: String = "",
    val phoneMinutes: String = "",
    val deductOrder: String = "game",
    val carryOver: Boolean = true,
    val carryMaxDays: String = "",
    val weekendBonusCap: String = "",
    /** ISO `yyyy-MM-dd`, ou vazio = desde sempre. */
    val since: String = "",
)

/**
 * Os limites que a API impõe em cada campo (os `Field(...)` do backend).
 *
 * Estão aqui porque a tela tem que recusar **antes** de mandar: o que passa
 * deles volta 422, e 422 é uma recusa que nenhuma tela sabia nomear - virava
 * "não consegui falar com o servidor", que mandava procurar problema no Wi-Fi
 * enquanto o servidor estava ali, respondendo.
 */
object LimitesDoTipo {
    const val NOME = 60
    const val ORDEM = 999
    const val MINUTOS = 1440
    const val DEGRAUS = 10
    const val DIAS = 365
    const val SEMANAS = 52
    const val TEXTO = 120
    const val DIAS_SEGUIDOS = 30
}

/** O que a própria tela recusa, antes de qualquer requisição. */
enum class ErroDoTipo {
    NOME_VAZIO,
    NOME_LONGO,
    ORDEM_ALTA,
    MINUTOS_DEMAIS,
    DEGRAUS_FORA,
    DIAS_DEMAIS,
    SEMANAS_DEMAIS,
    TEXTO_LONGO,
    TETO_MENOR,
}

/**
 * O que impede esta besteira de ser salva, ou `null` quando está tudo certo.
 *
 * Função pura e fora do ViewModel para o teste poder chamá-la direto - as
 * mesmas regras valem no servidor, que é quem decide de verdade (o filho tem o
 * APK na mão), mas repetidas aqui elas viram recado em português.
 */
fun validar(editor: TipoEditor): ErroDoTipo? {
    val nome = editor.name.trim()
    if (nome.isEmpty()) return ErroDoTipo.NOME_VAZIO
    if (nome.length > LimitesDoTipo.NOME) return ErroDoTipo.NOME_LONGO

    val ordem = editor.position.trim().toIntOrNull()
    if (ordem != null && ordem > LimitesDoTipo.ORDEM) return ErroDoTipo.ORDEM_ALTA

    val primeira = editor.firstMinutes.numero()
    val teto = editor.capMinutes.numero()
    val minutos = listOf(primeira, editor.stepMinutes.numero(), teto, editor.rewardMinutes.numero())
    if (minutos.any { it > LimitesDoTipo.MINUTOS }) return ErroDoTipo.MINUTOS_DEMAIS
    if (editor.steps.numero(3) !in 1..LimitesDoTipo.DEGRAUS) return ErroDoTipo.DEGRAUS_FORA
    if (editor.resetDays.numero(7) > LimitesDoTipo.DIAS) return ErroDoTipo.DIAS_DEMAIS
    if (editor.rewardWeeks.numero() > LimitesDoTipo.SEMANAS) return ErroDoTipo.SEMANAS_DEMAIS
    if (editor.rewardText.trim().length > LimitesDoTipo.TEXTO) return ErroDoTipo.TEXTO_LONGO
    // Os dois números se contradizem. O servidor também recusa (400); barrar
    // aqui evita a ida e volta pra dizer o óbvio.
    if (teto > 0 && teto < primeira) return ErroDoTipo.TETO_MENOR

    return null
}

data class TiposState(
    val loading: Boolean = true,
    /**
     * A lista não carregou. Diferente de lista vazia, e por isso um campo
     * próprio: dizer "nenhuma besteira cadastrada" quando a leitura falhou
     * manda o pai cadastrar de novo o que já existe.
     */
    val loadFailed: Boolean = false,
    val tipos: List<TrombadiceCategoryDto> = emptyList(),
    val premios: List<GeneralRewardDto> = emptyList(),
    val filhos: List<UserDto> = emptyList(),
    val regras: Map<Int, ScreenRulesDto> = emptyMap(),
    val editor: TipoEditor? = null,
    val premioEditor: PremioEditor? = null,
    val telaEditor: TelaEditor? = null,
    val confirmingDeleteOf: TrombadiceCategoryDto? = null,
    val confirmingDeletePremio: GeneralRewardDto? = null,
    val submitting: Boolean = false,
    /** O que a tela recusou, ou o motivo que ela sabe nomear. */
    @StringRes val validationError: Int? = null,
    /** O que o servidor respondeu quando recusou com algo que a tela não
     *  nomeia. Mesmo par de campos da tela de Contas. */
    val serverError: String? = null,
)

/**
 * Os Combinados: as besteiras com o que custam e o que premiam, o prêmio geral
 * e o tempo de tela de cada filho.
 *
 * Mesma tela do painel web (`/combinados`), porque toda funcionalidade da conta
 * pai nasce nos dois lugares. A folha impressa sai só do painel - impressora é
 * coisa de computador.
 */
class TiposViewModel(private val container: AppContainer) : ViewModel() {

    private val _state = MutableStateFlow(TiposState())
    val state: StateFlow<TiposState> = _state.asStateFlow()

    fun load() {
        _state.update { it.copy(loading = it.tipos.isEmpty()) }
        viewModelScope.launch {
            val repo = container.repository
            val tipos = async { repo.listTrombadiceCategories() }
            val premios = async { repo.listGeneralRewards() }
            val usuarios = async { repo.listUsers() }

            val filhos = (usuarios.await() as? ApiResult.Success)?.data
                ?.filter { it.role == UserDto.ROLE_CHILD && it.isActive }
                .orEmpty()
            val regras = filhos
                .map { filho -> filho.id to async { repo.getScreenRules(filho.id) } }
                .mapNotNull { (id, pedido) ->
                    (pedido.await() as? ApiResult.Success)?.data?.let { id to it }
                }
                .toMap()

            val listaDeTipos = tipos.await()
            _state.update {
                it.copy(
                    loading = false,
                    loadFailed = listaDeTipos !is ApiResult.Success,
                    tipos = (listaDeTipos as? ApiResult.Success)?.data.orEmpty(),
                    premios = (premios.await() as? ApiResult.Success)?.data.orEmpty(),
                    filhos = filhos,
                    regras = regras,
                )
            }
        }
    }

    // ---------------------------------------------------------------- besteira

    fun startCreate() = _state.update { it.limpo().copy(editor = TipoEditor()) }

    fun startEdit(tipo: TrombadiceCategoryDto) = _state.update {
        it.limpo().copy(
            editor = TipoEditor(
                id = tipo.id,
                name = tipo.name,
                position = tipo.position.toString(),
                firstMinutes = tipo.firstMinutes.toString(),
                stepMinutes = tipo.stepMinutes.toString(),
                steps = tipo.steps.toString(),
                capMinutes = tipo.capMinutes.toString(),
                resetDays = tipo.resetDays.toString(),
                rewardWeeks = tipo.rewardWeeks.toString(),
                rewardMinutes = tipo.rewardMinutes.toString(),
                rewardText = tipo.rewardText,
            ),
        )
    }

    fun dismissEditor() = _state.update { it.copy(editor = null) }

    fun updateEditor(transform: (TipoEditor) -> TipoEditor) = _state.update { current ->
        current.copy(editor = current.editor?.let(transform), validationError = null, serverError = null)
    }

    fun save() {
        val editor = _state.value.editor ?: return
        if (_state.value.submitting) return

        validar(editor)?.let { erro ->
            _state.update { it.copy(validationError = erro.mensagem(), serverError = null) }
            return
        }

        _state.update { it.copy(submitting = true, validationError = null, serverError = null) }
        viewModelScope.launch {
            val nome = editor.name.trim()
            val posicao = editor.position.trim().toIntOrNull()
            val result = if (editor.id == null) {
                container.repository.createTrombadiceCategory(
                    TrombadiceCategoryCreateDto(
                        name = nome,
                        position = posicao,
                        firstMinutes = editor.firstMinutes.numero(),
                        stepMinutes = editor.stepMinutes.numero(),
                        steps = editor.steps.numero(3),
                        capMinutes = editor.capMinutes.numero(),
                        resetDays = editor.resetDays.numero(7),
                        rewardWeeks = editor.rewardWeeks.numero(),
                        rewardMinutes = editor.rewardMinutes.numero(),
                        rewardText = editor.rewardText.trim(),
                    )
                )
            } else {
                container.repository.updateTrombadiceCategory(
                    editor.id,
                    TrombadiceCategoryUpdateDto(
                        name = nome,
                        position = posicao,
                        firstMinutes = editor.firstMinutes.numero(),
                        stepMinutes = editor.stepMinutes.numero(),
                        steps = editor.steps.numero(3),
                        capMinutes = editor.capMinutes.numero(),
                        resetDays = editor.resetDays.numero(7),
                        rewardWeeks = editor.rewardWeeks.numero(),
                        rewardMinutes = editor.rewardMinutes.numero(),
                        rewardText = editor.rewardText.trim(),
                    ),
                )
            }
            terminar(result) { it.copy(editor = null) }
        }
    }

    /** Aposentar sem mexer no que passou: some da hora de registrar e continua
     *  nomeando o que já foi registrado com ela. */
    fun toggleActive(tipo: TrombadiceCategoryDto) {
        viewModelScope.launch {
            container.repository.updateTrombadiceCategory(
                tipo.id,
                TrombadiceCategoryUpdateDto(isActive = !tipo.isActive),
            )
            load()
        }
    }

    fun askDelete(tipo: TrombadiceCategoryDto) = _state.update { it.copy(confirmingDeleteOf = tipo) }

    fun cancelDelete() = _state.update { it.copy(confirmingDeleteOf = null) }

    fun confirmDelete() {
        val tipo = _state.value.confirmingDeleteOf ?: return
        viewModelScope.launch {
            container.repository.deleteTrombadiceCategory(tipo.id)
            _state.update { it.copy(confirmingDeleteOf = null) }
            load()
        }
    }

    // ------------------------------------------------------------ prêmio geral

    fun startCreatePremio() = _state.update { it.limpo().copy(premioEditor = PremioEditor()) }

    fun startEditPremio(premio: GeneralRewardDto) = _state.update {
        it.limpo().copy(
            premioEditor = PremioEditor(
                id = premio.id,
                weeks = premio.weeks.toString(),
                minutes = premio.minutes.toString(),
                text = premio.text,
            ),
        )
    }

    fun dismissPremio() = _state.update { it.copy(premioEditor = null) }

    fun updatePremio(transform: (PremioEditor) -> PremioEditor) = _state.update { current ->
        current.copy(
            premioEditor = current.premioEditor?.let(transform),
            validationError = null,
            serverError = null,
        )
    }

    fun savePremio() {
        val editor = _state.value.premioEditor ?: return
        if (_state.value.submitting) return
        val semanas = editor.weeks.numero()
        val minutos = editor.minutes.numero()
        val texto = editor.text.trim()
        val erro = when {
            semanas !in 1..LimitesDoTipo.SEMANAS -> R.string.combinados_error_semanas
            minutos > LimitesDoTipo.MINUTOS -> R.string.combinados_error_minutos
            texto.length > LimitesDoTipo.TEXTO -> R.string.combinados_error_texto
            // Sem minutos e sem texto não premia nada - seria uma linha vazia
            // na folha impressa.
            minutos == 0 && texto.isEmpty() -> R.string.combinados_error_premio_vazio
            else -> null
        }
        if (erro != null) {
            _state.update { it.copy(validationError = erro, serverError = null) }
            return
        }

        _state.update { it.copy(submitting = true, validationError = null, serverError = null) }
        viewModelScope.launch {
            val result = if (editor.id == null) {
                container.repository.createGeneralReward(
                    GeneralRewardCreateDto(weeks = semanas, minutes = minutos, text = texto)
                )
            } else {
                container.repository.updateGeneralReward(
                    editor.id,
                    GeneralRewardUpdateDto(weeks = semanas, minutes = minutos, text = texto),
                )
            }
            terminar(result) { it.copy(premioEditor = null) }
        }
    }

    fun askDeletePremio(premio: GeneralRewardDto) =
        _state.update { it.copy(confirmingDeletePremio = premio) }

    fun cancelDeletePremio() = _state.update { it.copy(confirmingDeletePremio = null) }

    fun confirmDeletePremio() {
        val premio = _state.value.confirmingDeletePremio ?: return
        viewModelScope.launch {
            container.repository.deleteGeneralReward(premio.id)
            _state.update { it.copy(confirmingDeletePremio = null) }
            load()
        }
    }

    // ------------------------------------------------------------ tempo de tela

    fun startEditTela(filho: UserDto) = _state.update {
        val regra = it.regras[filho.id]
        val configurada = regra?.configured == true
        it.limpo().copy(
            telaEditor = TelaEditor(
                childId = filho.id,
                childName = filho.displayName,
                gameMinutes = if (configurada) regra!!.gameMinutes.toString() else "",
                phoneMinutes = if (configurada) regra!!.phoneMinutes.toString() else "",
                deductOrder = regra?.deductOrder ?: "game",
                carryOver = regra?.carryOver ?: true,
                carryMaxDays = if (configurada) regra!!.carryMaxDays.toString() else "",
                weekendBonusCap = if (configurada) regra!!.weekendBonusCap.toString() else "",
                since = regra?.since.orEmpty(),
            ),
        )
    }

    fun dismissTela() = _state.update { it.copy(telaEditor = null) }

    fun updateTela(transform: (TelaEditor) -> TelaEditor) = _state.update { current ->
        current.copy(
            telaEditor = current.telaEditor?.let(transform),
            validationError = null,
            serverError = null,
        )
    }

    fun saveTela() {
        val editor = _state.value.telaEditor ?: return
        if (_state.value.submitting) return
        val since = editor.since.trim()
        val minutos = listOf(
            editor.gameMinutes.numero(),
            editor.phoneMinutes.numero(),
            editor.weekendBonusCap.numero(),
        )
        val erro = when {
            minutos.any { it > LimitesDoTipo.MINUTOS } -> R.string.combinados_error_minutos
            editor.carryMaxDays.numero() > LimitesDoTipo.DIAS_SEGUIDOS ->
                R.string.combinados_error_dias_seguidos
            since.isNotEmpty() && !dataValida(since) -> R.string.combinados_error_data
            else -> null
        }
        if (erro != null) {
            _state.update { it.copy(validationError = erro, serverError = null) }
            return
        }

        _state.update { it.copy(submitting = true, validationError = null, serverError = null) }
        viewModelScope.launch {
            val result = container.repository.putScreenRules(
                editor.childId,
                ScreenRulesInDto(
                    phoneMinutes = editor.phoneMinutes.numero(),
                    gameMinutes = editor.gameMinutes.numero(),
                    deductOrder = editor.deductOrder,
                    carryOver = editor.carryOver,
                    carryMaxDays = editor.carryMaxDays.numero(),
                    weekendBonusCap = editor.weekendBonusCap.numero(),
                    since = since.ifEmpty { null },
                ),
            )
            terminar(result) { it.copy(telaEditor = null) }
        }
    }

    // ------------------------------------------------------------------- comum

    private fun terminar(result: ApiResult<*>, fechar: (TiposState) -> TiposState) {
        if (result is ApiResult.Success) {
            _state.update { fechar(it.copy(submitting = false)) }
            load()
        } else {
            _state.update { it.copy(submitting = false).comFalha(result) }
        }
    }
}

private fun TiposState.limpo() = copy(validationError = null, serverError = null)

private fun dataValida(texto: String): Boolean = try {
    LocalDate.parse(texto)
    true
} catch (_: DateTimeParseException) {
    false
}

/**
 * A recusa do servidor virando recado de tela.
 *
 * Antes tudo o que não era 409 nem 400 caía em "não consegui falar com o
 * servidor" - inclusive o 422, que é o servidor respondendo, e inclusive o 404
 * de um servidor velho demais pra conhecer a rota. Os dois mandavam o pai olhar
 * a rede, que estava boa.
 */
private fun TiposState.comFalha(result: ApiResult<*>): TiposState = when {
    // 409: duas besteiras com o mesmo nome partiriam o relatório ao meio.
    result is ApiResult.Failure && result.code == 409 ->
        copy(validationError = R.string.tipos_error_repetido)
    result is ApiResult.Failure && result.message != null -> copy(serverError = result.message)
    result is ApiResult.Failure -> copy(validationError = R.string.tipos_error_recusado)
    // A rota não existe nesse servidor: o Trombadário do ZimaOS é anterior aos
    // Combinados. É o app conversando com um servidor velho, não falta de rede.
    result is ApiResult.NotFound -> copy(validationError = R.string.tipos_error_servidor_antigo)
    result is ApiResult.Forbidden -> copy(validationError = R.string.tipos_error_sem_permissao)
    // Sobrou o que é de rede mesmo (e o 401, que já derruba a sessão sozinho).
    else -> copy(validationError = R.string.login_error_network)
}

@StringRes
private fun ErroDoTipo.mensagem(): Int = when (this) {
    ErroDoTipo.NOME_VAZIO -> R.string.tipos_error_empty
    ErroDoTipo.NOME_LONGO -> R.string.tipos_error_nome_longo
    ErroDoTipo.ORDEM_ALTA -> R.string.tipos_error_ordem_alta
    ErroDoTipo.MINUTOS_DEMAIS -> R.string.combinados_error_minutos
    ErroDoTipo.DEGRAUS_FORA -> R.string.combinados_error_degraus
    ErroDoTipo.DIAS_DEMAIS -> R.string.combinados_error_dias
    ErroDoTipo.SEMANAS_DEMAIS -> R.string.combinados_error_semanas
    ErroDoTipo.TEXTO_LONGO -> R.string.combinados_error_texto
    ErroDoTipo.TETO_MENOR -> R.string.combinados_error_teto_menor
}

/** Campo de número vazio vale o padrão - zero, que é o desligado, salvo onde
 *  o padrão da folha é outro (degraus e dias pra zerar). */
private fun String.numero(padrao: Int = 0): Int = trim().toIntOrNull()?.coerceAtLeast(0) ?: padrao
