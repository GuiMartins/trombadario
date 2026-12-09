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

/** O que o filho ainda não viu (pro pai vem tudo 0). Um campo por canal de
 *  notificação: som no Android é propriedade do canal. */
@Serializable
data class UnseenCountsDto(
    @SerialName("trombadices_novas") val trombadicesNovas: Int = 0,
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
    /** O tipo cadastrado pelo pai (ver [TrombadiceCategoryDto]). */
    @SerialName("category_id") val categoryId: Int? = null,
    /** O nome do tipo, junto do id: sem ele a tela precisaria da lista inteira
     *  em mãos só pra escrever uma etiqueta, e o filho leria "categoria 3". */
    @SerialName("category_name") val categoryName: String? = null,
    /** Quando o filho viu. Nulo = ainda não viu. Marcado sozinho pelo servidor
     *  na leitura dele - não existe chamada para o app fazer. */
    @SerialName("seen_at") val seenAt: String? = null,
    /** O desconto de tela que ela gerou: soma do que não foi perdoado. Zero =
     *  perdoado; nulo = não gerou desconto (ou servidor antigo). */
    @SerialName("penalty_minutes") val penaltyMinutes: Int? = null,
)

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
 * sai do tipo na leitura. O campo continua existindo na
 * API para o que foi escrito à mão antes desta mudança, mas o app não escreve
 * nele.
 */
@Serializable
data class TrombadiceCreateDto(
    val description: String,
    @SerialName("occurred_at") val occurredAt: String,
    @SerialName("child_id") val childId: Int,
    /** Obrigatório: é o tipo que diz o que aconteceu, e quanto custa. */
    @SerialName("category_id") val categoryId: Int,
)

@Serializable
data class TrombadiceUpdateDto(
    val description: String? = null,
    @SerialName("occurred_at") val occurredAt: String? = null,
    @SerialName("category_id") val categoryId: Int? = null,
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
    @SerialName("dias_com_registro") val diasComRegistro: Int = 0,
    @SerialName("media_por_dia_com_registro") val mediaPorDiaComRegistro: Double = 0.0,
    @SerialName("dia_mais_pesado") val diaMaisPesado: ContagemDto? = null,
    @SerialName("descontos_no_periodo") val descontosNoPeriodo: Int = 0,
    @SerialName("minutos_descontados") val minutosDescontados: Int = 0,
    @SerialName("premios_no_periodo") val premiosNoPeriodo: Int = 0,
    @SerialName("maior_sequencia_limpa") val maiorSequenciaLimpa: Int = 0,
    @SerialName("nao_vistas") val naoVistas: Int = 0,
)

@Serializable
data class DatasComRegistroDto(val datas: List<String> = emptyList())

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
