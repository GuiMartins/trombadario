package com.trombadario.ui.components

import com.trombadario.data.remote.TrombadiceDto

/**
 * O nome do tipo de uma anotação. A lista é cadastrada pelo pai, então o nome
 * vem do servidor junto do registro - não existe `strings.xml` que saiba o que
 * ele vai escrever. Nulo no que foi cadastrado sem tipo nenhum.
 */
fun nomeDoTipo(trombadice: TrombadiceDto): String? = trombadice.categoryName
