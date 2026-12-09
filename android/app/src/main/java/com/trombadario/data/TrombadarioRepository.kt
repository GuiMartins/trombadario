package com.trombadario.data

import com.trombadario.data.remote.ApiProvider
import com.trombadario.data.remote.AssuntoConversaDto
import com.trombadario.data.remote.AssuntoCreateDto
import com.trombadario.data.remote.AssuntoDto
import com.trombadario.data.remote.AssuntoUpdateDto
import com.trombadario.data.remote.BirthdayDto
import com.trombadario.data.remote.DatasComRegistroDto
import com.trombadario.data.remote.ReportDto
import com.trombadario.data.remote.GeneralRewardCreateDto
import com.trombadario.data.remote.GeneralRewardDto
import com.trombadario.data.remote.GeneralRewardUpdateDto
import com.trombadario.data.remote.ScreenRulesDto
import com.trombadario.data.remote.ScreenRulesInDto
import com.trombadario.data.remote.TrombadiceCategoryCreateDto
import com.trombadario.data.remote.TrombadiceCategoryDto
import com.trombadario.data.remote.TrombadiceCategoryUpdateDto
import com.trombadario.data.remote.TrombadiceCreateDto
import com.trombadario.data.remote.TrombadiceDto
import com.trombadario.data.remote.TrombadiceUpdateDto
import com.trombadario.data.remote.PunishmentCreateDto
import com.trombadario.data.remote.ProximoInicioDto
import com.trombadario.data.remote.PedidoCreateDto
import com.trombadario.data.remote.PedidoDecisionDto
import com.trombadario.data.remote.PedidoDto
import com.trombadario.data.remote.PropostaConquistaCreateDto
import com.trombadario.data.remote.EarnedRewardDto
import com.trombadario.data.remote.EarnedRewardUpdateDto
import com.trombadario.data.remote.HojeDto
import com.trombadario.data.remote.PremiosDto
import com.trombadario.data.remote.PunishmentDto
import com.trombadario.data.remote.PunishmentReactionDto
import com.trombadario.data.remote.PunishmentUpdateDto
import com.trombadario.data.remote.ScreenPenaltyDto
import com.trombadario.data.remote.ScreenPenaltyUpdateDto
import com.trombadario.data.remote.SplashMessageCreateDto
import com.trombadario.data.remote.SplashMessageDto
import com.trombadario.data.remote.SplashMessageRandomDto
import com.trombadario.data.remote.SplashMessageUpdateDto
import com.trombadario.data.remote.TaskCompletionCreateDto
import com.trombadario.data.remote.TaskCompletionDto
import com.trombadario.data.remote.TaskCreateDto
import com.trombadario.data.remote.TaskDto
import com.trombadario.data.remote.TaskUpdateDto
import com.trombadario.data.remote.TokenDto
import com.trombadario.data.remote.TrombadarioApi
import com.trombadario.data.remote.UnseenCountsDto
import com.trombadario.data.remote.UserCreateDto
import com.trombadario.data.remote.UserDto
import com.trombadario.data.remote.UserUpdateDto
import java.io.IOException
import kotlinx.coroutines.flow.first
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.Response

/**
 * Single facade over the API. Every call funnels through [call] so that the two
 * cross-cutting rules live in exactly one place: a network failure means "not at
 * home", and a 401 ends the session.
 */
class TrombadarioRepository(
    private val apiProvider: ApiProvider,
    private val serverConfigStore: ServerConfigStore,
    private val sessionStore: SessionStore,
) {
    /** Set by the app container; invoked whenever the server turns out to be
     *  unreachable, so the gate can flip without waiting for its own poll. */
    var onUnreachable: (() -> Unit)? = null
    var onSessionExpired: (() -> Unit)? = null

    private val json = Json { ignoreUnknownKeys = true }

    private suspend fun api(): TrombadarioApi? =
        serverConfigStore.baseUrl.first()?.let { apiProvider.api(it) }

    private suspend fun <T, R> request(
        block: suspend (TrombadarioApi) -> Response<T>,
        body: (Response<T>) -> ApiResult<R>,
    ): ApiResult<R> {
        val api = api() ?: return ApiResult.Unreachable
        return try {
            val response = block(api)
            when {
                response.isSuccessful -> body(response)
                response.code() == 401 -> {
                    sessionStore.clear()
                    onSessionExpired?.invoke()
                    ApiResult.Unauthorized
                }
                response.code() == 403 -> ApiResult.Forbidden
                response.code() == 404 -> ApiResult.NotFound
                else -> ApiResult.Failure(response.errorDetail(), response.code())
            }
        } catch (_: IOException) {
            // No connection, DNS failure, timeout: from the app's point of view
            // these are all "the home server isn't there".
            onUnreachable?.invoke()
            ApiResult.Unreachable
        }
    }

    private suspend fun <T> call(block: suspend (TrombadarioApi) -> Response<T>): ApiResult<T> =
        request(block) { response ->
            response.body()?.let { ApiResult.Success(it) }
                ?: ApiResult.Failure("Resposta vazia do servidor")
        }

    /** For 204 No Content endpoints, where an empty body is the success case. */
    private suspend fun callNoContent(
        block: suspend (TrombadarioApi) -> Response<Unit>,
    ): ApiResult<Unit> = request(block) { ApiResult.Success(Unit) }

    /**
     * O que o servidor disse junto da recusa.
     *
     * Duas formas, e as duas importam: `{"detail": "texto"}`, que é o que as
     * rotas escrevem à mão, e `{"detail": [{"loc": [...], "msg": "..."}]}`, que
     * é o 422 do Pydantic quando um campo não passa. A segunda voltava nula -
     * `decodeFromString` de uma lista para `String?` estourava e o `runCatching`
     * engolia -, então a tela que fosse mostrar "o que o servidor respondeu"
     * ficava sem nada para mostrar e caía no recado de rede, que era mentira:
     * o servidor tinha respondido.
     */
    private fun <T> Response<T>.errorDetail(): String? = runCatching {
        val corpo = errorBody()?.string().orEmpty()
        when (val detail = json.parseToJsonElement(corpo).jsonObject["detail"]) {
            is JsonPrimitive -> detail.contentOrNull
            // Um 422 pode reprovar mais de um campo de uma vez.
            is JsonArray ->
                detail.mapNotNull { it.jsonObject["msg"]?.jsonPrimitive?.contentOrNull }
                    .joinToString("; ")
                    .ifBlank { null }
            else -> null
        }
    }.getOrNull()

    suspend fun login(username: String, password: String): ApiResult<TokenDto> =
        call { it.login(username, password) }.onSuccess { sessionStore.save(it.accessToken) }

    suspend fun me(): ApiResult<UserDto> = call { it.me() }

    suspend fun unseenCounts(): ApiResult<UnseenCountsDto> = call { it.unseenCounts() }

    /** Se hoje é aniversário de quem está logado. Perguntado ao servidor, e não
     *  calculado aqui, porque o relógio do aparelho não decide nada neste app -
     *  e no dia da festa esta resposta substitui a interface inteira. */
    suspend fun birthday(): ApiResult<BirthdayDto> = call { it.birthday() }

    suspend fun listTrombadices(
        childId: Int? = null,
        kind: String? = null,
        categoryId: Int? = null,
        conquistaCategory: String? = null,
        de: String? = null,
        ate: String? = null,
        q: String? = null,
    ): ApiResult<List<TrombadiceDto>> =
        call { it.listTrombadices(childId, kind, categoryId, conquistaCategory, de, ate, q) }

    suspend fun trombadiceDates(
        childId: Int? = null,
        kind: String? = null,
        categoryId: Int? = null,
        conquistaCategory: String? = null,
        q: String? = null,
    ): ApiResult<DatasComRegistroDto> =
        call { it.trombadiceDates(childId, kind, categoryId, conquistaCategory, q) }

    /** Os tipos de trombadice cadastrados pelo pai. O filho recebe só os ativos:
     *  quem decide isso é o servidor, pelo papel de quem pergunta.
     *
     *  Com `childId`, cada tipo vem sabendo quanto custaria de castigo pra
     *  aquele filho - a recorrência é por criança. */
    suspend fun listTrombadiceCategories(
        childId: Int? = null,
    ): ApiResult<List<TrombadiceCategoryDto>> = call { it.listTrombadiceCategories(childId) }

    suspend fun createTrombadiceCategory(
        category: TrombadiceCategoryCreateDto,
    ): ApiResult<TrombadiceCategoryDto> = call { it.createTrombadiceCategory(category) }

    suspend fun updateTrombadiceCategory(
        id: Int,
        category: TrombadiceCategoryUpdateDto,
    ): ApiResult<TrombadiceCategoryDto> = call { it.updateTrombadiceCategory(id, category) }

    suspend fun deleteTrombadiceCategory(id: Int): ApiResult<Unit> =
        callNoContent { it.deleteTrombadiceCategory(id) }

    suspend fun getScreenRules(childId: Int): ApiResult<ScreenRulesDto> =
        call { it.getScreenRules(childId) }

    suspend fun putScreenRules(childId: Int, rules: ScreenRulesInDto): ApiResult<ScreenRulesDto> =
        call { it.putScreenRules(childId, rules) }

    suspend fun listGeneralRewards(): ApiResult<List<GeneralRewardDto>> =
        call { it.listGeneralRewards() }

    suspend fun createGeneralReward(reward: GeneralRewardCreateDto): ApiResult<GeneralRewardDto> =
        call { it.createGeneralReward(reward) }

    suspend fun updateGeneralReward(
        id: Int,
        reward: GeneralRewardUpdateDto,
    ): ApiResult<GeneralRewardDto> = call { it.updateGeneralReward(id, reward) }

    suspend fun deleteGeneralReward(id: Int): ApiResult<Unit> =
        callNoContent { it.deleteGeneralReward(id) }

    suspend fun hoje(childId: Int? = null): ApiResult<HojeDto> = call { it.hoje(childId) }

    suspend fun updateScreenPenalty(id: Int, update: ScreenPenaltyUpdateDto): ApiResult<ScreenPenaltyDto> =
        call { it.updateScreenPenalty(id, update) }

    suspend fun deleteScreenPenalty(id: Int): ApiResult<Unit> =
        callNoContent { it.deleteScreenPenalty(id) }

    suspend fun premios(childId: Int? = null): ApiResult<PremiosDto> = call { it.premios(childId) }

    suspend fun updateEarnedReward(id: Int, update: EarnedRewardUpdateDto): ApiResult<EarnedRewardDto> =
        call { it.updateEarnedReward(id, update) }

    suspend fun report(
        childId: Int? = null,
        de: String? = null,
        ate: String? = null,
    ): ApiResult<ReportDto> = call { it.report(childId, de, ate) }

    suspend fun getTrombadice(id: Int): ApiResult<TrombadiceDto> = call { it.getTrombadice(id) }

    suspend fun createTrombadice(event: TrombadiceCreateDto): ApiResult<TrombadiceDto> =
        call { it.createTrombadice(event) }

    suspend fun updateTrombadice(id: Int, event: TrombadiceUpdateDto): ApiResult<TrombadiceDto> =
        call { it.updateTrombadice(id, event) }

    suspend fun deleteTrombadice(id: Int): ApiResult<Unit> = callNoContent { it.deleteTrombadice(id) }

    suspend fun listUsers(): ApiResult<List<UserDto>> = call { it.listUsers() }

    suspend fun createUser(user: UserCreateDto): ApiResult<UserDto> = call { it.createUser(user) }

    suspend fun updateUser(id: Int, user: UserUpdateDto): ApiResult<UserDto> =
        call { it.updateUser(id, user) }

    suspend fun deleteUser(id: Int): ApiResult<Unit> = callNoContent { it.deleteUser(id) }

    suspend fun listTasks(childId: Int? = null): ApiResult<List<TaskDto>> =
        call { it.listTasks(childId) }

    suspend fun createTask(task: TaskCreateDto): ApiResult<TaskDto> = call { it.createTask(task) }

    suspend fun updateTask(id: Int, task: TaskUpdateDto): ApiResult<TaskDto> =
        call { it.updateTask(id, task) }

    suspend fun deleteTask(id: Int): ApiResult<Unit> = callNoContent { it.deleteTask(id) }

    suspend fun listPedidos(childId: Int? = null): ApiResult<List<PedidoDto>> =
        call { it.listPedidos(childId) }

    suspend fun createPedido(pedido: PedidoCreateDto): ApiResult<PedidoDto> =
        call { it.createPedido(pedido) }

    suspend fun createPropostaConquista(proposta: PropostaConquistaCreateDto): ApiResult<PedidoDto> =
        call { it.createPropostaConquista(proposta) }

    suspend fun decidePedido(id: Int, decision: PedidoDecisionDto): ApiResult<PedidoDto> =
        call { it.decidePedido(id, decision) }

    suspend fun listAssuntos(
        childId: Int? = null,
        pendentes: Boolean? = null,
    ): ApiResult<List<AssuntoDto>> = call { it.listAssuntos(childId, pendentes) }

    suspend fun createAssunto(assunto: AssuntoCreateDto): ApiResult<AssuntoDto> =
        call { it.createAssunto(assunto) }

    suspend fun updateAssunto(id: Int, assunto: AssuntoUpdateDto): ApiResult<AssuntoDto> =
        call { it.updateAssunto(id, assunto) }

    suspend fun markAssuntoTalked(id: Int, conversa: AssuntoConversaDto): ApiResult<AssuntoDto> =
        call { it.markAssuntoTalked(id, conversa) }

    suspend fun deleteAssunto(id: Int): ApiResult<Unit> = callNoContent { it.deleteAssunto(id) }

    suspend fun markTaskDone(
        taskId: Int,
        completion: TaskCompletionCreateDto,
    ): ApiResult<TaskCompletionDto> = call { it.markTaskDone(taskId, completion) }

    suspend fun undoTaskCompletion(taskId: Int, completionId: Int): ApiResult<Unit> =
        callNoContent { it.undoTaskCompletion(taskId, completionId) }

    suspend fun listPunishments(childId: Int? = null): ApiResult<List<PunishmentDto>> =
        call { it.listPunishments(childId) }

    suspend fun currentPunishments(): ApiResult<List<PunishmentDto>> =
        call { it.currentPunishments() }

    suspend fun nextPunishmentStart(childId: Int): ApiResult<ProximoInicioDto> =
        call { it.nextPunishmentStart(childId) }

    suspend fun createPunishment(punishment: PunishmentCreateDto): ApiResult<PunishmentDto> =
        call { it.createPunishment(punishment) }

    suspend fun updatePunishment(
        id: Int,
        punishment: PunishmentUpdateDto,
    ): ApiResult<PunishmentDto> = call { it.updatePunishment(id, punishment) }

    suspend fun deletePunishment(id: Int): ApiResult<Unit> =
        callNoContent { it.deletePunishment(id) }

    suspend fun reactToPunishment(
        id: Int,
        reaction: PunishmentReactionDto,
    ): ApiResult<PunishmentDto> = call { it.reactToPunishment(id, reaction) }

    suspend fun listSplashMessages(): ApiResult<List<SplashMessageDto>> =
        call { it.listSplashMessages() }

    suspend fun randomSplashMessage(): ApiResult<SplashMessageRandomDto> =
        call { it.randomSplashMessage() }

    suspend fun createSplashMessage(
        message: SplashMessageCreateDto,
    ): ApiResult<SplashMessageDto> = call { it.createSplashMessage(message) }

    suspend fun updateSplashMessage(
        id: Int,
        message: SplashMessageUpdateDto,
    ): ApiResult<SplashMessageDto> = call { it.updateSplashMessage(id, message) }

    suspend fun deleteSplashMessage(id: Int): ApiResult<Unit> =
        callNoContent { it.deleteSplashMessage(id) }

    fun logout() = sessionStore.clear()
}
