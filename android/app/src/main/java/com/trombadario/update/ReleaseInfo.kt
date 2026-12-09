package com.trombadario.update

/** A plain `major.minor.patch` version. Anything with a suffix (the local "0.0.0-dev") isn't one. */
data class SemVer(val major: Int, val minor: Int, val patch: Int) : Comparable<SemVer> {
    override fun compareTo(other: SemVer): Int =
        compareValuesBy(this, other, SemVer::major, SemVer::minor, SemVer::patch)

    override fun toString() = "$major.$minor.$patch"

    companion object {
        private val PATTERN = Regex("""^v?(\d+)\.(\d+)\.(\d+)$""")

        fun parse(value: String): SemVer? {
            val match = PATTERN.matchEntire(value.trim()) ?: return null
            val (major, minor, patch) = match.destructured
            return SemVer(major.toInt(), minor.toInt(), patch.toInt())
        }
    }
}

data class ReleaseInfo(
    val version: SemVer,
    val apkName: String,
    val apkUrl: String,
)

/**
 * Reads the latest release from github.com's own redirect instead of api.github.com.
 *
 * The REST API allows 60 unauthenticated requests per hour **per IP**, and the whole house
 * shares one IP with every other app that checks GitHub - the limit was found already used
 * up while testing this. `github.com/{owner}/{repo}/releases/latest` is the documented
 * "link to the latest release": it answers 302 to `.../releases/tag/{tag}` (drafts and
 * pre-releases left out, same as the API), and the asset lives at the documented
 * `.../releases/download/{tag}/{name}`. The release workflow always names it
 * `trombadario-{tag}.apk`.
 */
object ReleaseParser {
    const val LATEST_URL = "https://github.com/GuiMartins/trombadario/releases/latest"
    private const val TAG_PREFIX = "https://github.com/GuiMartins/trombadario/releases/tag/"
    private const val DOWNLOAD_PREFIX = "https://github.com/GuiMartins/trombadario/releases/download/"

    /** Null when the redirect doesn't point at a version tag of this repo. */
    fun fromLatestRedirect(location: String?): ReleaseInfo? {
        if (location == null || !location.startsWith(TAG_PREFIX)) return null
        val tag = location.removePrefix(TAG_PREFIX).substringBefore('?').substringBefore('#').trimEnd('/')
        val version = SemVer.parse(tag) ?: return null
        val apkName = "trombadario-$tag.apk"
        return ReleaseInfo(version = version, apkName = apkName, apkUrl = "$DOWNLOAD_PREFIX$tag/$apkName")
    }

    /** The release worth offering, or null when the installed build is already as new (or newer). */
    fun newerThan(current: SemVer, release: ReleaseInfo?): ReleaseInfo? =
        release?.takeIf { it.version > current }
}
