package com.trombadario.notifications

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.media.AudioAttributes
import android.net.Uri
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.trombadario.R
import com.trombadario.TrombadarioApp
import com.trombadario.data.ApiResult
import com.trombadario.data.HomeState

/**
 * Checagem periódica (a cada 15 minutos, o piso do `PeriodicWorkRequest` -
 * agendado em `TrombadarioApp`) que só notifica quando: alguém está logado,
 * o celular está em casa agora (não confia no `HomeNetworkGate.state` já
 * guardado - ver `checkNow()`), e alguma categoria de `/api/unseen` subiu
 * desde a última vez que este worker rodou.
 *
 * Cada categoria vira uma notificação separada, no canal dela, com o som dela.
 *
 * Sem `WorkerFactory` customizado: o `AppContainer` é alcançado do mesmo jeito
 * que `MainActivity` já faz, via `applicationContext as TrombadarioApp`.
 */
class NovidadesWorker(
    context: Context,
    params: WorkerParameters,
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val container = (applicationContext as TrombadarioApp).container

        if (container.sessionStore.token.value == null) return Result.success()
        if (container.homeNetworkGate.checkNow() != HomeState.AtHome) return Result.success()

        // No aniversário o app não abre - avisar "trombadice nova" seria
        // justamente o Trombadário aparecendo no dia em que ele não existe.
        //
        // Sai sem gravar baseline nenhum, de propósito: o que aconteceu hoje
        // continua contando como novidade e é avisado amanhã. Gravar aqui faria
        // a contagem parar de subir em relação ao guardado, e aquele item nunca
        // mais notificaria - o mesmo bug da v1.1.0, por outro caminho.
        val hoje = (container.repository.birthday() as? ApiResult.Success)?.data
        if (hoje?.isBirthday == true) return Result.success()

        val fresh = (container.repository.unseenCounts() as? ApiResult.Success)?.data
            ?: return Result.success()

        val store = NotificationBaselineStore(applicationContext)
        val novas = novidades(store.read(), fresh)

        if (novas.isNotEmpty()) {
            // Sem permissão de notificação ninguém ficou sabendo da novidade.
            // Avançar o baseline aqui a perderia pra sempre: quando a permissão
            // voltasse, a contagem já não estaria "subindo" em relação ao que
            // ficou guardado, e o item nunca mais geraria notificação. Melhor
            // deixar o baseline como está e tentar de novo no próximo ciclo.
            if (!NotificationManagerCompat.from(applicationContext).areNotificationsEnabled()) {
                return Result.success()
            }
            novas.forEach { postNotification(applicationContext, it, fresh.contagemDe(it)) }
        }

        store.write(fresh)
        return Result.success()
    }

    private fun postNotification(context: Context, novidade: Novidade, quantidade: Int) {
        val canal = Canal.de(novidade)
        criarCanal(context, canal)

        val launchIntent = context.packageManager.getLaunchIntentForPackage(context.packageName)
        val pendingIntent = PendingIntent.getActivity(
            context,
            novidade.ordinal,
            launchIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val notification = NotificationCompat.Builder(context, canal.id)
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentTitle(
                context.resources.getQuantityString(canal.texto, quantidade, quantidade)
            )
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .build()

        // Um id por categoria: castigo novo não pode substituir a conquista que
        // ainda estava na barra.
        NotificationManagerCompat.from(context).notify(NOTIFICATION_ID_BASE + novidade.ordinal, notification)
    }

    /**
     * Idempotente pro nome e a descrição, mas **não pro som**: o Android trata
     * som e importância como imutáveis depois que o canal existe, e ignora
     * silenciosamente qualquer tentativa de mudá-los. Por isso o id carrega
     * `_v1` - trocar o som de um tipo exige um id novo, senão quem já tem o app
     * instalado continua ouvindo o antigo pra sempre.
     */
    private fun criarCanal(context: Context, canal: Canal) {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        // Canais que não servem mais e ficariam órfãos nas configurações do
        // sistema: o "novidades" da v1.1.0, sem som próprio, e os das funções
        // que saíram quando o app virou só os Combinados.
        CANAIS_ANTIGOS.forEach(manager::deleteNotificationChannel)

        manager.createNotificationChannel(
            NotificationChannel(
                canal.id,
                context.getString(canal.nome),
                NotificationManager.IMPORTANCE_DEFAULT,
            ).apply {
                description = context.getString(canal.descricao)
                setSound(
                    Uri.parse("android.resource://${context.packageName}/${canal.som}"),
                    AudioAttributes.Builder()
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                        .build(),
                )
            }
        )
    }

    /** O que cada tipo de novidade tem de próprio: canal, som e texto. */
    private data class Canal(
        val id: String,
        val nome: Int,
        val descricao: Int,
        val som: Int,
        val texto: Int,
    ) {
        companion object {
            fun de(novidade: Novidade): Canal = when (novidade) {
                Novidade.TROMBADICE -> Canal(
                    id = "trombadice_v1",
                    nome = R.string.canal_trombadice,
                    descricao = R.string.canal_trombadice_descricao,
                    som = R.raw.som_trombadice,
                    texto = R.plurals.notificacao_trombadice,
                )

                Novidade.DESCONTO -> Canal(
                    id = "desconto_v1",
                    nome = R.string.canal_desconto,
                    descricao = R.string.canal_desconto_descricao,
                    som = R.raw.som_desconto,
                    texto = R.plurals.notificacao_desconto,
                )

                Novidade.PREMIO -> Canal(
                    id = "premio_v1",
                    nome = R.string.canal_premio,
                    descricao = R.string.canal_premio_descricao,
                    som = R.raw.som_premio,
                    texto = R.plurals.notificacao_premio,
                )
            }
        }
    }

    private companion object {
        val CANAIS_ANTIGOS = listOf(
            "novidades", "pedido_v1", "conquista_v1", "castigo_v1", "decisao_v1", "assunto_v1",
        )
        const val NOTIFICATION_ID_BASE = 100
    }
}
