package com.trombadario.notifications

import com.trombadario.data.remote.UnseenCountsDto

/**
 * Os tipos de novidade que o app avisa, todos só pro filho. Cada um tem **canal
 * e som próprios** - no Android o som é propriedade do `NotificationChannel`,
 * não da notificação, então tipos com sons diferentes são obrigatoriamente
 * canais diferentes. De brinde, quem usa ganha controle por tipo nas
 * configurações do sistema sem nada de código.
 */
enum class Novidade {
    TROMBADICE,
    /** Desconto de tela de hoje. */
    DESCONTO,
    /** Prêmio dos Combinados atingido. */
    PREMIO,
}

/** Última contagem conhecida por categoria - guardada localmente pra decidir
 *  se vale notificar de novo. Sem Android nenhum aqui de propósito: é a parte
 *  pura e testável em JVM da lógica do worker. */
data class NotificationBaseline(
    val trombadices: Int = 0,
    val descontos: Int = 0,
    val premios: Int = 0,
)

/**
 * Quais categorias **subiram** em relação à última passada do worker.
 *
 * Sem essa comparação, o mesmo item ainda não lido geraria uma notificação nova
 * a cada 15 minutos - a contagem em si não zera sozinha, só quando a pessoa abre
 * a tela de verdade no app (é o "visto" de sempre, do lado do servidor, que faz
 * a próxima leitura de `/api/unseen` cair).
 *
 * Devolve a lista, e não um sim/não, porque cada categoria vira uma notificação
 * separada no seu próprio canal - é o que faz cada tipo tocar o som dele.
 */
fun novidades(baseline: NotificationBaseline, fresh: UnseenCountsDto): List<Novidade> = buildList {
    if (fresh.trombadicesNovas > baseline.trombadices) add(Novidade.TROMBADICE)
    if (fresh.descontosNovos > baseline.descontos) add(Novidade.DESCONTO)
    if (fresh.premiosNovos > baseline.premios) add(Novidade.PREMIO)
}

/** Quantos ainda não vistos naquela categoria - é o número que vai no texto da
 *  notificação ("2 descontos novos"). */
fun UnseenCountsDto.contagemDe(novidade: Novidade): Int = when (novidade) {
    Novidade.TROMBADICE -> trombadicesNovas
    Novidade.DESCONTO -> descontosNovos
    Novidade.PREMIO -> premiosNovos
}
