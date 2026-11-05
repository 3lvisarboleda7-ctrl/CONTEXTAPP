plugins { id("com.android.application") version "9.1.0" }
android {
    namespace = "pe.uni.contextapp.paridad"
    compileSdk = 36
    defaultConfig {
        applicationId = "pe.uni.contextapp.paridad"
        minSdk = 29
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    sourceSets.getByName("androidTest").assets.srcDir("build/referencia")
}
dependencies {
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test:core:1.6.1")
    androidTestImplementation("junit:junit:4.13.2")
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.24.3")
}

val prepararReferencia by tasks.registering(Sync::class) {
    from("..") { include("*_demo.onnx", "vectores_demo.json") }
    into(layout.buildDirectory.dir("referencia"))
}
tasks.matching { it.name == "preDebugAndroidTestBuild" }.configureEach {
    dependsOn(prepararReferencia)
}
