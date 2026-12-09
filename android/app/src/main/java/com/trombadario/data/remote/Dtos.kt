package com.trombadario.data.remote

import kotlinx.serialization.EncodeDefault
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class HealthDto(
    val app: String,
    @SerialName("server_id") val serverId: String,
    // Default false so an older server (before the setup wizard existed) still
    // parses instead of failing the whole health check.
    @SerialName("setup_required") val setupRequired: Boolean = false,
)

/** O que ainda não foi visto - pai ou filho, nunca os dois ao mesmo tempo (os
 *  campos que não valem pro papel de quem pergunta vêm 0 do servidor). */
@Serializable
data class UnseenCountsDto(
    @SerialName("pedidos_pendentes") val pedidosPendentes: Int = 0,
    // Trombadice e conquista são a mesma tabela no servidor, mas chegam
    // separadas: cada uma toca um som diferente, e som no Android é propriedade
    // do canal de notificação.
    @SerialName("trombadices_novas") val trombadicesNovas: Int = 0,
    @SerialName("conquistas_novas") val conquistasNovas: Int = 0,
    @SerialName("castigos_novos") val castigosNovos: Int = 0,
    @SerialName("decisoes_novas") val decisoesNovas: Int = 0,
    // O único que vale pros dois papéis: assunto é a única coisa que os dois
    // cadastram, e em cada lado a conta é "o que o outro trouxe e eu não vi".
    @SerialName("assuntos_novos") val assuntosNovos: Int = 0,
    // Desconto de tela de hoje que o filho ainda não viu.
    @SerialName("descontos_novos") val descontosNovos: Int = 0,
    // Prêmio atingido que o filho ainda não viu.
    @SerialName("premios_novos") val premiosNovos: Int = 0,
)

@Serializable
data class TokenDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("token_type") val tokenType: String,
)

@Serializable
data class UserDto(
    val id: Int,
    val username: String,
    @SerialName("display_name") val displayName: String,
    val role: String,
    @SerialName("is_active") val isActive: Boolean,
    // Só fazem sentido pro filho; o pai lê os próprios valores como true e nunca
    // usa. `canDiscuss` desligado some com a tela de Assuntos inteira, não só
    // com o botão de criar - ver o modelo no backend.
    @SerialName("can_request") val canRequest: Boolean = true,
    @SerialName("can_discuss") val canDiscuss: Boolean = true,
    /** Dia de nascimento em ISO ("2014-03-25"), nulo enquanto o pai não
     *  cadastrar. Só a do filho faz alguma coisa: no dia dele o app não abre,
     *  vira festa (ver [BirthdayDto]). */
    @SerialName("birth_date") val birthDate: String? = null,
) {
    val isAdmin: Boolean get() = role == ROLE_ADMIN

    companion object {
        const val ROLE_ADMIN = "admin"
        const val ROLE_CHILD = "child"
    }
}

@Serializable
data class UserCreateDto(
    val username: String,
    val password: String,
    @SerialName("display_name") val displayName: String,
    val role: String,
    @SerialName("birth_date") val birthDate: String? = null,
)

// `@EncodeDefault` (em `birthDate`) é experimental na kotlinx.serialization; o
// opt-in é o jeito oficial de usá-la sem ligar o flag no módulo inteiro.
@OptIn(ExperimentalSerializationApi::class)
@Serializable
data class UserUpdateDto(
    @SerialName("display_name") val displayName: String? = null,
    val password: String? = null,
    @SerialName("is_active") val isActive: Boolean? = null,
    @SerialName("can_request") val canRequest: Boolean? = null,
    @SerialName("can_discuss") val canDiscuss: Boolean? = null,
    /**
     * O único campo que vai no corpo mesmo valendo null, e por isso a anotação:
     * o backend usa `exclude_unset`, então **omitir é "não mexe" e mandar nulo
     * é "apaga"** - e apagar precisa existir, senão uma data digitada errada
     * faria festa no dia errado pra sempre.
     *
     * Seguro porque o formulário sempre carrega a data atual da conta: salvar
     * qualquer outra coisa reescreve o aniversário com o valor que está na
     * tela, que é o mesmo que já estava lá.
     */
    @EncodeDefault(EncodeDefault.Mode.ALWAYS)
    @SerialName("birth_date") val birthDate: String? = null,
)

/**
 * Se hoje é aniversário de quem perguntou. Quem decide é o servidor: pelo
 * relógio do aparelho, bastaria adiantar a data em Configurações pra ter festa
 * numa terça-feira qualquer - e a festa **substitui o app inteiro** no dia.
 */
@Serializable
data class BirthdayDto(
    @SerialName("is_birthday") val isBirthday: Boolean = false,
    @SerialName("display_name") val displayName: String = "",
    @SerialName("birth_date") val birthDate: String? = null,
    /** Quantos anos faz hoje. Nulo fora do aniversário. */
    val age: Int? = null,
)

@Serializable
data class TrombadiceDto(
    val id: Int,
    val title: String,
    val description: String,
    // ISO-8601 with an explicit offset, always UTC - the backend guarantees it
    // (see backend/app/types.py). Parsed with Instant, rendered in local time.
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("child_id") val childId: Int,
    @SerialName("author_id") val authorId: Int,
    /** The task that wasn't done, when this trombadice is about one. */
    @SerialName("task_id") val taskId: Int? = null,
    /** Trombadice ou conquista; ver [Tipo]. Default para o app instalado hoje
     *  não quebrar se o servidor for mais novo que ele. */
    val kind: String = Tipo.TROMBADICE,
    /** O tipo cadastrado pelo pai (ver [TrombadiceCategoryDto]). Nulo em
     *  conquista, que continua na lista fechada do campo abaixo. */
    @SerialName("category_id") val categoryId: Int? = null,
    /** O nome do tipo, junto do id: sem ele a tela precisaria da lista inteira
     *  em mãos só pra escrever uma etiqueta, e o filho leria "categoria 3". */
    @SerialName("category_name") val categoryName: String? = null,
    /** Só de conquista; ver [CategoriaDeConquista]. */
    @SerialName("conquista_category") val conquistaCategory: String? = null,
    /** Quando o filho viu. Nulo = ainda não viu. Marcado sozinho pelo servidor
     *  na leitura dele - não existe chamada para o app fazer. */
    @SerialName("seen_at") val seenAt: String? = null,
)

/** O que o registro é: coisa errada ou coisa boa. */
object Tipo {
    const val TROMBADICE = "trombadice"
    const val CONQUISTA = "conquista"

    val TODOS = listOf(TROMBADICE, CONQUISTA)
}

/**
 * As categorias de **conquista**, as mesmas do backend e na mesma ordem.
 *
 * Continua fechada no código, ao contrário da lista de trombadice: aquela virou
 * cadastro do pai (ver [TrombadiceCategoryDto]) porque cada casa repete as
 * mesmas coisas e só quem convive sabe quais são. Conquista é o pai
 * reconhecendo algo, não uma taxonomia que ele mantém.
 */
object CategoriaDeConquista {
    const val AJUDOU = "ajudou"
    const val RESPONSABILIDADE = "responsabilidade"
    const val ESTUDOU = "estudou"
    const val GENTILEZA = "gentileza"
    const val INICIATIVA = "iniciativa"
    const val SUPEROU = "superou"
    const val CUIDOU = "cuidou"
    const val OUTRA_BOA = "outra_boa"

    val TODAS = listOf(
        AJUDOU, RESPONSABILIDADE, ESTUDOU, GENTILEZA, INICIATIVA, SUPEROU, CUIDOU, OUTRA_BOA,
    )

    const val PADRAO = OUTRA_BOA
}

/**
 * Um tipo de trombadice da lista do pai.
 *
 * `emUso` vem do servidor porque é o que decide se dá pra apagar: com anotação
 * apontando pro tipo, apagar deixaria o registro sem dizer o que aconteceu.
 * A tela precisa saber disso **antes** do toque, não depois do erro.
 */
@Serializable
data class TrombadiceCategoryDto(
    val id: Int,
    val name: String,
    val position: Int = 0,
    @SerialName("is_active") val isActive: Boolean = true,
    @SerialName("em_uso") val emUso: Int = 0,
    /**
     * O que uma anotação deste tipo custaria agora, pro filho que a tela
     * perguntou: minutos de tela e que vez seria. Só vem quando a listagem
     * passa `childId`; nulo diz "não perguntei", não "custa zero".
     *
     * Quem calcula é o servidor: contar a vez é conta de data, e neste app data
     * nenhuma é decidida pelo aparelho.
     */
    @SerialName("previsao_minutos") val previsaoMinutos: Int? = null,
    @SerialName("previsao_vez") val previsaoVez: Int? = null,
    /**
     * Os Combinados: quanto a besteira custa em minutos de tela e o que se ganha
     * por ficar sem ela. Zero continua sendo o desligado (`firstMinutes` zero =
     * não desconta, `capMinutes` zero = sem teto, `rewardWeeks` zero = sem
     * prêmio).
     */
    @SerialName("first_minutes") val firstMinutes: Int = 0,
    @SerialName("step_minutes") val stepMinutes: Int = 0,
    val steps: Int = 3,
    @SerialName("cap_minutes") val capMinutes: Int = 0,
    @SerialName("reset_days") val resetDays: Int = 7,
    @SerialName("reward_weeks") val rewardWeeks: Int = 0,
    @SerialName("reward_minutes") val rewardMinutes: Int = 0,
    @SerialName("reward_text") val rewardText: String = "",
    /** A escada já calculada pelo servidor, um número por degrau. */
    val ladder: List<Int> = emptyList(),
)

@Serializable
data class TrombadiceCategoryCreateDto(
    val name: String,
    /** Nulo = vai pro fim da lista. */
    val position: Int? = null,
    @SerialName("first_minutes") val firstMinutes: Int = 0,
    @SerialName("step_minutes") val stepMinutes: Int = 0,
    val steps: Int = 3,
    @SerialName("cap_minutes") val capMinutes: Int = 0,
    @SerialName("reset_days") val resetDays: Int = 7,
    @SerialName("reward_weeks") val rewardWeeks: Int = 0,
    @SerialName("reward_minutes") val rewardMinutes: Int = 0,
    @SerialName("reward_text") val rewardText: String = "",
)

@Serializable
data class TrombadiceCategoryUpdateDto(
    val name: String? = null,
    val position: Int? = null,
    @SerialName("is_active") val isActive: Boolean? = null,
    // Nulo é "não mexe", como nos outros campos - e aqui não falta nada, porque
    // quem desliga é o zero e não a ausência.
    @SerialName("first_minutes") val firstMinutes: Int? = null,
    @SerialName("step_minutes") val stepMinutes: Int? = null,
    val steps: Int? = null,
    @SerialName("cap_minutes") val capMinutes: Int? = null,
    @SerialName("reset_days") val resetDays: Int? = null,
    @SerialName("reward_weeks") val rewardWeeks: Int? = null,
    @SerialName("reward_minutes") val rewardMinutes: Int? = null,
    @SerialName("reward_text") val rewardText: String? = null,
)

/**
 * A regra de tela de um filho: quanto ele tem por dia e como o desconto anda.
 * `configured` falso = o pai ainda não preencheu, e os números vêm zerados.
 */
@Serializable
data class ScreenRulesDto(
    @SerialName("child_id") val childId: Int,
    val configured: Boolean = true,
    @SerialName("phone_minutes") val phoneMinutes: Int = 0,
    @SerialName("game_minutes") val gameMinutes: Int = 0,
    /** "game" ou "phone": de onde o desconto sai primeiro. */
    @SerialName("deduct_order") val deductOrder: String = "game",
    @SerialName("carry_over") val carryOver: Boolean = true,
    @SerialName("carry_max_days") val carryMaxDays: Int = 0,
    @SerialName("weekend_bonus_cap") val weekendBonusCap: Int = 0,
    /** ISO `yyyy-MM-dd`, desde quando os Combinados valem. */
    val since: String? = null,
)

/**
 * O PUT grava a regra inteira. **Nenhum campo tem default de propósito**: a
 * kotlinx omite valor default do corpo, e um "0 minutos de celular" omitido
 * chegaria ao servidor como campo faltando (422).
 */
@Serializable
data class ScreenRulesInDto(
    @SerialName("phone_minutes") val phoneMinutes: Int,
    @SerialName("game_minutes") val gameMinutes: Int,
    @SerialName("deduct_order") val deductOrder: String,
    @SerialName("carry_over") val carryOver: Boolean,
    @SerialName("carry_max_days") val carryMaxDays: Int,
    @SerialName("weekend_bonus_cap") val weekendBonusCap: Int,
    val since: String?,
)

/** Prêmio por semanas sem **nenhuma** besteira. */
@Serializable
data class GeneralRewardDto(
    val id: Int,
    val weeks: Int,
    val minutes: Int = 0,
    val text: String = "",
    val position: Int = 0,
)

@Serializable
data class GeneralRewardCreateDto(
    val weeks: Int,
    val minutes: Int = 0,
    val text: String = "",
)

@Serializable
data class GeneralRewardUpdateDto(
    val weeks: Int? = null,
    val minutes: Int? = null,
    val text: String? = null,
)

/**
 * Sem título: a tela pede o tipo e, se quiser, os detalhes - o título de tela
 * sai do tipo (ou do nome da tarefa) na leitura. O campo continua existindo na
 * API para o que foi escrito à mão antes desta mudança, mas o app não escreve
 * nele.
 */
@Serializable
data class TrombadiceCreateDto(
    val description: String,
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("child_id") val childId: Int,
    @SerialName("task_id") val taskId: Int? = null,
    val kind: String = Tipo.TROMBADICE,
    /** Obrigatório em trombadice, e o servidor recusa sem ele: é o tipo que diz
     *  o que aconteceu. Nulo só quando `kind` é conquista. */
    @SerialName("category_id") val categoryId: Int? = null,
    @SerialName("conquista_category") val conquistaCategory: String? = null,
)

@Serializable
data class TrombadiceUpdateDto(
    val description: String? = null,
    @SerialName("occurred_at") val occurredAt: String? = null,
    @SerialName("task_id") val taskId: Int? = null,
    @SerialName("category_id") val categoryId: Int? = null,
    @SerialName("conquista_category") val conquistaCategory: String? = null,
)

// --------------------------------------------------------------------------
// Tarefas
// --------------------------------------------------------------------------

@Serializable
data class TaskDto(
    val id: Int,
    val name: String,
    val description: String,
    val periodicity: String,
    /** Python weekday numbers, 0 = Monday. */
    val weekdays: List<Int> = emptyList(),
    @SerialName("day_of_month") val dayOfMonth: Int? = null,
    @SerialName("child_id") val childId: Int,
    @SerialName("is_active") val isActive: Boolean,
    /** Hoje é dia dessa tarefa? Calculado no servidor, como o `is_active` do
     *  castigo - o calendário do celular não decide isso. */
    @SerialName("due_today") val dueToday: Boolean = false,
    /** A conclusão do período de agora, ou nulo se ainda não foi feita.
     *  Traduzir data em período é conta do servidor: "feito em 03/08" não diz
     *  se a semana desta tarefa está cumprida. */
    @SerialName("current_completion") val currentCompletion: TaskCompletionDto? = null,
    /** As últimas vezes, pro cartão. O histórico inteiro (uma linha por dia,
     *  pra sempre) fica em /completions, paginado. */
    @SerialName("recent_completions") val recentCompletions: List<TaskCompletionDto> = emptyList(),
) {
    companion object {
        const val DAILY = "daily"
        const val WEEKLY = "weekly"
        const val MONTHLY = "monthly"
        const val ONCE = "once"
    }
}

@Serializable
data class TaskCreateDto(
    val name: String,
    val description: String = "",
    val periodicity: String = TaskDto.DAILY,
    val weekdays: List<Int> = emptyList(),
    @SerialName("day_of_month") val dayOfMonth: Int? = null,
    @SerialName("child_id") val childId: Int,
)

@Serializable
data class TaskUpdateDto(
    val name: String? = null,
    val description: String? = null,
    val periodicity: String? = null,
    val weekdays: List<Int>? = null,
    @SerialName("day_of_month") val dayOfMonth: Int? = null,
    @SerialName("is_active") val isActive: Boolean? = null,
)

@Serializable
data class TaskCompletionDto(
    val id: Int,
    @SerialName("task_id") val taskId: Int,
    @SerialName("child_id") val childId: Int,
    val note: String,
    /** Qual período esta conclusão satisfaz (o dia, o mês, ou "once"). */
    @SerialName("period_key") val periodKey: String,
    @SerialName("completed_at") val completedAt: String,
)

@Serializable
data class TaskCompletionCreateDto(
    val note: String = "",
)

// --------------------------------------------------------------------------
// Castigos
// --------------------------------------------------------------------------

@Serializable
data class PunishmentDto(
    val id: Int,
    val reason: String,
    @SerialName("starts_at") val startsAt: String,
    @SerialName("ends_at") val endsAt: String,
    @SerialName("ended_early_at") val endedEarlyAt: String? = null,
    /** Quando o filho viu este castigo. Nulo = ainda não viu. */
    @SerialName("seen_at") val seenAt: String? = null,
    /** O filho escreve, os dois papéis leem - nunca é o pai quem grava aqui. */
    @SerialName("reaction_text") val reactionText: String? = null,
    @SerialName("reaction_at") val reactionAt: String? = null,
    @SerialName("child_id") val childId: Int,
    @SerialName("trombadice_ids") val trombadiceIds: List<Int> = emptyList(),
    // As trombadices completas - o filho não precisa de uma segunda busca só
    // pra saber o título de cada uma, e o pai já as tinha de graça.
    val trombadices: List<TrombadiceDto> = emptyList(),
    // Computed server-side: the phone's clock is not the authority on whether
    // someone is grounded.
    @SerialName("is_active") val isActive: Boolean = false,
    /** Já foi dado, mas ainda não começou - o próximo da fila. Calculado no
     *  servidor pelo mesmo motivo que `isActive`. Só o pai recebe castigo
     *  agendado: pro filho, castigo que não está valendo não existe. */
    @SerialName("is_scheduled") val isScheduled: Boolean = false,
    /** De onde este castigo veio. Nulos = cadastrado à mão; preenchidos =
     *  gerado pela anotação, no nível de recorrência que estava na conta. É o
     *  que deixa o cartão dizer "automático, 2ª vez seguida" em vez de largar
     *  um número de dias sem explicação. */
    @SerialName("origin_trombadice_id") val originTrombadiceId: Int? = null,
    @SerialName("recurrence_level") val recurrenceLevel: Int? = null,
)

/** Quando começaria um castigo aplicado agora a este filho: já, ou emendado no
 *  fim do que ele está cumprindo. Quem responde é o servidor - o relógio do
 *  aparelho não decide data nenhuma neste app. */
@Serializable
data class ProximoInicioDto(
    @SerialName("starts_at") val startsAt: String,
    @SerialName("em_fila") val emFila: Boolean = false,
)

/** Nulo/vazio apaga a reação - o filho pode mudar de ideia. */
@Serializable
data class PunishmentReactionDto(
    @SerialName("reaction_text") val reactionText: String? = null,
)

@Serializable
data class PunishmentCreateDto(
    @SerialName("child_id") val childId: Int,
    @SerialName("ends_at") val endsAt: String,
    /** Nulo = começa agora, que é o caso comum. Preenchido, o pai está
     *  registrando um castigo que já tinha começado. */
    @SerialName("starts_at") val startsAt: String? = null,
    val reason: String = "",
    // Sem default: castigo é consequência de alguma coisa que aconteceu, e o
    // servidor recusa a lista vazia. Sem o default, esquecer de preencher vira
    // erro de compilação em vez de um 400 em tempo de execução.
    @SerialName("trombadice_ids") val trombadiceIds: List<Int>,
)

@Serializable
data class PunishmentUpdateDto(
    val reason: String? = null,
    /** Corrigir quando começou é corrigir engano de digitação: antes disto, um
     *  castigo cadastrado com a data errada só saía da frente sendo encerrado,
     *  e o histórico ficava com um "cumprido em parte" que nunca houve. */
    @SerialName("starts_at") val startsAt: String? = null,
    @SerialName("ends_at") val endsAt: String? = null,
    @SerialName("child_id") val childId: Int? = null,
    @SerialName("trombadice_ids") val trombadiceIds: List<Int>? = null,
    /** True encerra agora; **false desfaz** o encerramento. Nulo não mexe. */
    @SerialName("end_now") val endNow: Boolean? = null,
)

// --------------------------------------------------------------------------
// Frases de abertura
// --------------------------------------------------------------------------

@Serializable
data class SplashMessageDto(
    val id: Int,
    val text: String,
    /** null = vale pra todos os filhos. */
    @SerialName("child_id") val childId: Int? = null,
    @SerialName("is_active") val isActive: Boolean = true,
)

@Serializable
data class SplashMessageCreateDto(
    val text: String,
    @SerialName("child_id") val childId: Int? = null,
)

@Serializable
data class SplashMessageUpdateDto(
    val text: String? = null,
    @SerialName("child_id") val childId: Int? = null,
    @SerialName("is_active") val isActive: Boolean? = null,
)

/** `text` nulo quando não há frase que se aplique - o app pula a tela. */
@Serializable
data class SplashMessageRandomDto(val text: String? = null)


// --------------------------------------------------------------------------
// Relatório
// --------------------------------------------------------------------------

@Serializable
data class ContagemDto(val rotulo: String, val total: Int)

/** Espelha `schemas.Report`. Os nomes vêm em português porque o backend também
 *  fala português aqui - inventar uma tradução no meio só criaria dois
 *  vocabulários para a mesma coisa. */
@Serializable
data class ReportDto(
    val de: String,
    val ate: String,
    val total: Int,
    @SerialName("por_dia") val porDia: List<ContagemDto> = emptyList(),
    @SerialName("por_semana") val porSemana: List<ContagemDto> = emptyList(),
    @SerialName("por_mes") val porMes: List<ContagemDto> = emptyList(),
    @SerialName("por_categoria") val porCategoria: List<ContagemDto> = emptyList(),
    @SerialName("por_filho") val porFilho: List<ContagemDto> = emptyList(),
    @SerialName("por_tarefa") val porTarefa: List<ContagemDto> = emptyList(),
    @SerialName("dias_com_registro") val diasComRegistro: Int = 0,
    @SerialName("media_por_dia_com_registro") val mediaPorDiaComRegistro: Double = 0.0,
    @SerialName("dia_mais_pesado") val diaMaisPesado: ContagemDto? = null,
    @SerialName("castigos_no_periodo") val castigosNoPeriodo: Int = 0,
    @SerialName("dias_de_castigo") val diasDeCastigo: Double = 0.0,
    @SerialName("descontos_no_periodo") val descontosNoPeriodo: Int = 0,
    @SerialName("minutos_descontados") val minutosDescontados: Int = 0,
    @SerialName("maior_sequencia_limpa") val maiorSequenciaLimpa: Int = 0,
    @SerialName("nao_vistas") val naoVistas: Int = 0,
    val conquistas: Int = 0,
    @SerialName("conquistas_por_categoria")
    val conquistasPorCategoria: List<ContagemDto> = emptyList(),
)

@Serializable
data class DatasComRegistroDto(val datas: List<String> = emptyList())

// --------------------------------------------------------------------------
// Pedidos
// --------------------------------------------------------------------------

@Serializable
data class PedidoDto(
    val id: Int,
    /** pedido | conquista_proposta - mesma tabela, dois fluxos que só diferem
     *  no que acontece na aprovação (ver PropostaConquistaCreateDto). */
    val kind: String = "pedido",
    val title: String,
    val justification: String,
    /** Só preenchido quando kind == conquista_proposta. */
    val category: String? = null,
    /** pendente | aprovado | negado. */
    val status: String,
    @SerialName("decision_note") val decisionNote: String = "",
    @SerialName("decided_at") val decidedAt: String? = null,
    @SerialName("child_id") val childId: Int,
    @SerialName("created_at") val createdAt: String,
) {
    companion object {
        const val PENDENTE = "pendente"
        const val APROVADO = "aprovado"
        const val NEGADO = "negado"

        const val PEDIDO = "pedido"
        const val CONQUISTA_PROPOSTA = "conquista_proposta"
    }
}

@Serializable
data class PedidoCreateDto(
    val title: String,
    val justification: String = "",
)

@Serializable
data class PropostaConquistaCreateDto(
    val title: String,
    val justification: String = "",
    val category: String,
)

@Serializable
data class PedidoDecisionDto(
    val status: String,
    @SerialName("decision_note") val decisionNote: String = "",
)


// --------------------------------------------------------------------------
// Assuntos pra conversar
// --------------------------------------------------------------------------

/**
 * A pauta de uma conversa que vai acontecer pessoalmente - a única coisa do app
 * que pai e filho cadastram do mesmo jeito.
 *
 * Não tem campo de resposta de propósito: o texto é o assunto a tratar, não o
 * que foi dito. Um chat aqui viraria o substituto da conversa em vez do
 * lembrete dela.
 */
@Serializable
data class AssuntoDto(
    val id: Int,
    val title: String,
    val description: String = "",
    @SerialName("child_id") val childId: Int,
    @SerialName("author_id") val authorId: Int,
    /** Nulo = ainda não conversaram. Instante e não booleano, como o `seenAt`:
     *  "conversamos" sem "quando" não responde a pergunta que se faz depois. */
    @SerialName("talked_at") val talkedAt: String? = null,
    @SerialName("talked_by_id") val talkedById: Int? = null,
    @SerialName("talked_note") val talkedNote: String = "",
    @SerialName("created_at") val createdAt: String,
    @SerialName("seen_by_parent_at") val seenByParentAt: String? = null,
    @SerialName("seen_by_child_at") val seenByChildAt: String? = null,
    /** Quem trouxe o assunto, resolvido no servidor. O app não teria como saber
     *  sozinho: o filho não conhece o id do pai. */
    @SerialName("by_child") val byChild: Boolean = false,
) {
    val pendente: Boolean get() = talkedAt == null
}

@Serializable
data class AssuntoCreateDto(
    val title: String,
    val description: String = "",
    /** Só o pai manda. Vindo do filho o servidor ignora - o assunto é dele. */
    @SerialName("child_id") val childId: Int? = null,
)

@Serializable
data class AssuntoUpdateDto(
    val title: String? = null,
    val description: String? = null,
)

/** `talked = false` desmarca: um toque errado não pode encerrar pra sempre uma
 *  conversa que não aconteceu. Mesma ideia de desmarcar tarefa. */
@Serializable
data class AssuntoConversaDto(
    val talked: Boolean = true,
    val note: String = "",
)

/** Um desconto de tela: o que uma besteira custou (ver `ScreenPenalty` no
 *  servidor). `day` é dia, sem hora, em ISO (`2026-12-09`). */
@Serializable
data class ScreenPenaltyDto(
    val id: Int,
    @SerialName("child_id") val childId: Int,
    @SerialName("trombadice_id") val trombadiceId: Int,
    val minutes: Int,
    val occurrence: Int = 1,
    val day: String,
    @SerialName("forgiven_at") val forgivenAt: String? = null,
    @SerialName("seen_at") val seenAt: String? = null,
    val title: String = "",
)

/** Corrigir e perdoar. Nulo é "não mexe"; `forgiven = false` desfaz o perdão. */
@Serializable
data class ScreenPenaltyUpdateDto(
    val minutes: Int? = null,
    val day: String? = null,
    val forgiven: Boolean? = null,
)

/** O saldo de tela de um filho num dia, já calculado pelo servidor. */
@Serializable
data class HojeDto(
    @SerialName("child_id") val childId: Int,
    val day: String,
    val configured: Boolean = false,
    @SerialName("game_base") val gameBase: Int = 0,
    @SerialName("phone_base") val phoneBase: Int = 0,
    val bonus: Int = 0,
    @SerialName("deducted_today") val deductedToday: Int = 0,
    @SerialName("carried_in") val carriedIn: Int = 0,
    @SerialName("carried_out") val carriedOut: Int = 0,
    val lost: Int = 0,
    @SerialName("game_left") val gameLeft: Int = 0,
    @SerialName("phone_left") val phoneLeft: Int = 0,
    @SerialName("bonus_left") val bonusLeft: Int = 0,
    @SerialName("total_left") val totalLeft: Int = 0,
    val penalties: List<ScreenPenaltyDto> = emptyList(),
)

/** Um prêmio ganho (ver `EarnedReward` no servidor). `name` vazio = o geral. */
@Serializable
data class EarnedRewardDto(
    val id: Int,
    @SerialName("child_id") val childId: Int,
    val origin: String = "",
    val name: String = "",
    @SerialName("reached_on") val reachedOn: String,
    val weeks: Int = 1,
    val minutes: Int = 0,
    val text: String = "",
    @SerialName("delivered_at") val deliveredAt: String? = null,
    @SerialName("canceled_at") val canceledAt: String? = null,
    @SerialName("seen_at") val seenAt: String? = null,
    @SerialName("is_general") val isGeneral: Boolean = false,
)

/** Entregar e anular, com volta. Nulo é "não mexe". */
@Serializable
data class EarnedRewardUpdateDto(
    val delivered: Boolean? = null,
    val canceled: Boolean? = null,
)

/** Quanto falta pra um prêmio, já calculado pelo servidor. */
@Serializable
data class PremioProgressoDto(
    val origin: String,
    val name: String = "",
    val weeks: Int = 1,
    val minutes: Int = 0,
    val text: String = "",
    @SerialName("clean_since") val cleanSince: String,
    @SerialName("next_on") val nextOn: String,
    @SerialName("days_clean") val daysClean: Int = 0,
    @SerialName("days_left") val daysLeft: Int = 0,
)

@Serializable
data class PremiosDto(
    @SerialName("child_id") val childId: Int,
    val progress: List<PremioProgressoDto> = emptyList(),
    val earned: List<EarnedRewardDto> = emptyList(),
)
