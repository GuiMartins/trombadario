package com.trombadario.notifications

import android.content.Context
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.trombadario.data.remote.UnseenCountsDto
import kotlinx.coroutines.flow.first

private val Context.notificationBaselineDataStore
        by preferencesDataStore(name = "trombadario_notification_baseline")

/** Guarda a última contagem de `/api/unseen` que o worker viu, pra
 *  [novidades] saber quais subiram desde então. Store próprio, separado do
 *  `ServerConfigStore` - não é config de servidor, é estado interno do
 *  poller. */
class NotificationBaselineStore(private val context: Context) {

    suspend fun read(): NotificationBaseline {
        val prefs = context.notificationBaselineDataStore.data.first()
        return NotificationBaseline(
            trombadices = prefs[KEY_TROMBADICES] ?: 0,
            descontos = prefs[KEY_DESCONTOS] ?: 0,
            premios = prefs[KEY_PREMIOS] ?: 0,
        )
    }

    suspend fun write(counts: UnseenCountsDto) {
        context.notificationBaselineDataStore.edit { prefs ->
            prefs[KEY_TROMBADICES] = counts.trombadicesNovas
            prefs[KEY_DESCONTOS] = counts.descontosNovos
            prefs[KEY_PREMIOS] = counts.premiosNovos
        }
    }

    private companion object {
        val KEY_TROMBADICES: Preferences.Key<Int> = intPreferencesKey("trombadices")
        val KEY_DESCONTOS: Preferences.Key<Int> = intPreferencesKey("descontos")
        val KEY_PREMIOS: Preferences.Key<Int> = intPreferencesKey("premios")
    }
}
