import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Heredado: datos de la clave de firma. key.properties NO está en git; en CI lo
// escribe .github/workflows/apk.yml a partir de los secretos del repositorio.
val propiedadesFirma = Properties()
val archivoFirma = rootProject.file("key.properties")
val hayClavePropia = archivoFirma.exists()
if (hayClavePropia) {
    propiedadesFirma.load(FileInputStream(archivoFirma))
}

android {
    namespace = "pe.uni.contextapp"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "pe.uni.contextapp"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        // Android 10 (API 29): antes no existe el evento ACTIVITY_RESUMED de
        // UsageStatsManager, que es la base de la captura (PLAN §4.1).
        minSdk = 29
        targetSdk = flutter.targetSdkVersion
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildFeatures {
        resValues = true
    }

    // PLAN §9.3: dos apps en el mismo celular. Un bug en dev nunca rompe el dataset.
    flavorDimensions += "entorno"
    productFlavors {
        create("recoleccion") {
            dimension = "entorno"
            resValue("string", "app_name", "ContextApp")
        }
        create("dev") {
            dimension = "entorno"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
            resValue("string", "app_name", "ContextApp Dev")
        }
    }

    // Los modelos de demostración de ml/paridad/ (ver la tarea modelosDemo).
    sourceSets.getByName("dev").assets.directories.add(
        layout.buildDirectory.dir("modelos_demo").get().asFile.path
    )

    signingConfigs {
        create("release") {
            if (hayClavePropia) {
                keyAlias = propiedadesFirma.getProperty("keyAlias")
                keyPassword = propiedadesFirma.getProperty("keyPassword")
                storeFile = file(propiedadesFirma.getProperty("storeFile"))
                storePassword = propiedadesFirma.getProperty("storePassword")
            }
        }
    }

    buildTypes {
        release {
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
            // Con la clave propia, todas las APK comparten firma y una se instala
            // encima de la anterior. Sin key.properties (un clon recién hecho) se
            // usa la de depuración, para que `flutter build apk` no falle.
            signingConfig = if (hayClavePropia) {
                signingConfigs.getByName("release")
            } else {
                signingConfigs.getByName("debug")
            }
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    // CapturaPeriodicaWorker (PLAN §11.1): sin servicio en primer plano.
    implementation("androidx.work:work-runtime-ktx:2.10.1")

    // Ubicación (Fused Location) y movimiento (Activity Transition API), PLAN §7.1.
    implementation("com.google.android.gms:play-services-location:21.3.0")

    // Pruebas de ProcesadorUso en la JVM, sin celular.
    testImplementation("junit:junit:4.13.2")
    // En la JVM, org.json de Android es un esqueleto que lanza excepciones:
    // FeaturesTest lee los vectores de ml/paridad/ con la biblioteca real.
    testImplementation("org.json:json:20240303")

    // Inferencia del launcher v2 (PLAN §9.8), solo en dev: son ~15 MB de
    // bibliotecas nativas que la APK de recoleccion no necesita. Misma versión
    // que la prueba de paridad de ml/paridad/android.
    "devImplementation"("com.microsoft.onnxruntime:onnxruntime-android:1.24.3")

    // Paridad y latencia del modelo en un celular real (InferenciaTest).
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("junit:junit:4.13.2")
}

// Los modelos de demostración de Juan y sus 200 vectores entran solo en la
// APK dev, copiados de ml/paridad/ al compilar: no se duplican en git.
val modelosDemo by tasks.registering(Sync::class) {
    from(rootProject.file("../../ml/paridad")) { include("*_demo.onnx", "vectores_demo.json") }
    into(layout.buildDirectory.dir("modelos_demo"))
}
tasks.matching { it.name.startsWith("mergeDev") && it.name.endsWith("Assets") }.configureEach {
    dependsOn(modelosDemo)
}

// FeaturesTest compara Features.kt con los vectores de Juan, y
// PoliticaVectoresTest a PoliticaProteccion.kt con los casos del motor de
// política en Python; los dos se leen donde están. Además de la ruta, el
// CONTENIDO de cada archivo es entrada de la tarea: si no, al regenerar los
// casos en Python Gradle daba la tarea por al día (UP-TO-DATE) y salía verde
// aunque Kotlin ya no coincidiera (15/11/2026).
tasks.withType<Test>().configureEach {
    val features = rootProject.file("../../ml/paridad/features_demo.json")
    val politica = rootProject.file("../../backend/adaptacion/politica_vectores.json")
    inputs.file(features).withPropertyName("paridadFeatures").withPathSensitivity(PathSensitivity.NONE)
    inputs.file(politica).withPropertyName("politicaVectores").withPathSensitivity(PathSensitivity.NONE)
    systemProperty("paridad.features", features.absolutePath)
    systemProperty("politica.vectores", politica.absolutePath)
}
