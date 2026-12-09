package com.trombadario.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ReleaseParserTest {

    private val tagUrl = "https://github.com/GuiMartins/trombadario/releases/tag/"

    @Test
    fun `reads the version and the apk url from the latest-release redirect`() {
        val info = ReleaseParser.fromLatestRedirect("${tagUrl}v1.7.0")!!
        assertEquals(SemVer(1, 7, 0), info.version)
        assertEquals("trombadario-v1.7.0.apk", info.apkName)
        assertEquals(
            "https://github.com/GuiMartins/trombadario/releases/download/v1.7.0/trombadario-v1.7.0.apk",
            info.apkUrl,
        )
    }

    @Test
    fun `redirect that is not a version tag of this repo is ignored`() {
        assertNull(ReleaseParser.fromLatestRedirect(null))
        assertNull(ReleaseParser.fromLatestRedirect("${tagUrl}nightly"))
        // No release yet: GitHub sends /releases/latest to the releases list.
        assertNull(ReleaseParser.fromLatestRedirect("https://github.com/GuiMartins/trombadario/releases"))
        assertNull(ReleaseParser.fromLatestRedirect("https://example.com/GuiMartins/trombadario/releases/tag/v9.9.9"))
        assertNull(ReleaseParser.fromLatestRedirect("http://github.com/GuiMartins/trombadario/releases/tag/v9.9.9"))
    }

    @Test
    fun `semver parsing rejects dev builds`() {
        assertEquals(SemVer(1, 10, 0), SemVer.parse("1.10.0"))
        assertEquals(SemVer(1, 10, 0), SemVer.parse("v1.10.0"))
        assertNull(SemVer.parse("0.0.0-dev"))
        assertNull(SemVer.parse("1.2"))
    }

    @Test
    fun `compares numerically not lexically`() {
        assertTrue(SemVer(1, 10, 0) > SemVer(1, 9, 9))
        assertTrue(SemVer(2, 0, 0) > SemVer(1, 99, 99))
    }

    @Test
    fun `offers only strictly newer releases`() {
        val info = ReleaseParser.fromLatestRedirect("${tagUrl}v1.7.0")
        assertEquals(info, ReleaseParser.newerThan(SemVer(1, 6, 1), info))
        assertNull(ReleaseParser.newerThan(SemVer(1, 7, 0), info))
        assertNull(ReleaseParser.newerThan(SemVer(1, 8, 0), info))
        assertNull(ReleaseParser.newerThan(SemVer(1, 6, 1), null))
    }
}
