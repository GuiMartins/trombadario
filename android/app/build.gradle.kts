plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.serialization")
}

// The published version is decided by the tag the release workflow computes, which
// passes it back in as -PversionName (see .github/workflows/release.yml) - so the APK
// says the same version as the GitHub release it came from, and the self-update can
// compare the two. A local build has no tag and says so ("-dev"), which also turns the
// self-update off. Same scheme as the Casshole.
fun versionCodeFrom(versionName: String): Int {
    val parts = versionName.substringBefore("-").split(".").mapNotNull { it.toIntOrNull() }
    if (parts.size < 3) return 1
    // Android rejects 0 - the dev fallback ("0.0.0-dev") would land there.
    return (parts[0] * 10_000 + parts[1] * 100 + parts[2]).coerceAtLeast(1)
}

val appVersionName = (findProperty("versionName") as String?)?.removePrefix("v") ?: "0.0.0-dev"

android {
    namespace = "com.trombadario"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.trombadario"
        minSdk = 26
        targetSdk = 34
        versionCode = versionCodeFrom(appVersionName)
        versionName = appVersionName
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // Only configured when RELEASE_STORE_FILE is set (CI, via GitHub Secrets) -
    // local/dev.sh builds never touch this and keep using assembleDebug, so
    // there's nothing to configure for local development. See CLAUDE.md.
    val releaseStoreFile = System.getenv("RELEASE_STORE_FILE")
    if (releaseStoreFile != null) {
        signingConfigs {
            create("release") {
                storeFile = file(releaseStoreFile)
                storePassword = System.getenv("RELEASE_STORE_PASSWORD")
                keyAlias = System.getenv("RELEASE_KEY_ALIAS")
                keyPassword = System.getenv("RELEASE_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (releaseStoreFile != null) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        // java.time on minSdk 26 is fine, but desugaring keeps the door open for
        // API levels below 26 without rewriting every date call.
        isCoreLibraryDesugaringEnabled = true
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.4")
    implementation("androidx.lifecycle:lifecycle-process:2.8.4")
    implementation("androidx.activity:activity-compose:1.9.1")
    implementation("androidx.appcompat:appcompat:1.7.0")

    // 2024.09.00 é o primeiro BOM com material3 1.3.0 - o que traz o
    // PullToRefreshBox oficial e estável. Sobe junto ui/foundation de 1.6.8
    // pra 1.7.x; verificado que builda e roda com o mesmo compilador
    // (kotlinCompilerExtensionVersion 1.5.14, pareado com Kotlin 1.9.24 pela
    // tabela oficial - não subiu compilador nem Kotlin, só o BOM).
    val composeBom = platform("androidx.compose:compose-bom:2024.09.02")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material3:material3-window-size-class")
    implementation("androidx.compose.material:material-icons-core")
    implementation("androidx.compose.material:material-icons-extended")

    implementation("androidx.navigation:navigation-compose:2.7.7")
    implementation("androidx.datastore:datastore-preferences:1.1.1")

    // CoroutineWorker mora aqui, não em work-runtime-ktx (que virou um shim
    // vazio a partir da 2.9). Notificação local do "novidades" chegou - ver
    // notifications/NovidadesWorker.kt.
    //
    // Pinado em 2.9.1, não na última estável: a partir da 2.10 o AAR passa a
    // exigir compileSdk 35 + AGP 8.6+ (checado batendo de frente com o build -
    // ver histórico do commit). Subir isso arrastaria compileSdk/AGP do projeto
    // inteiro, fora do escopo desta feature.
    implementation("androidx.work:work-runtime:2.9.1")

    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.jakewharton.retrofit:retrofit2-kotlinx-serialization-converter:1.0.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.6.3")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // The session token is a real account credential, so it never lives in
    // plain DataStore. Same call as the Casshole email password.
    implementation("androidx.security:security-crypto:1.1.0-alpha06")

    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.0.4")

    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")

    androidTestImplementation(composeBom)
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
    androidTestImplementation("androidx.test:runner:1.5.2")
    androidTestImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")
    // O teste da virada de página é a única forma de olhar a animação: a
    // MainActivity é FLAG_SECURE, então captura de tela e gravação saem em
    // branco. A activity do teste não é, e o relógio dela pode ser parado no
    // meio do movimento.
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
