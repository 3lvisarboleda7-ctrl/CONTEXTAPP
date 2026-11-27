# Reglas de R8 para la APK de release (la que publica apk.yml).

# WorkManager crea su base interna de Room por reflexión (WorkDatabase_Impl).
# El modo completo de R8 de AGP 9 borra su constructor vacío porque nadie lo
# llama en el código, y la app se cae al arrancar con
# "NoSuchMethodException: androidx.work.impl.WorkDatabase_Impl.<init> []".
# Las versiones de depuración no usan R8: por eso no se ve con `flutter run`.
-keep class * extends androidx.room.RoomDatabase {
    <init>();
}

# ONNX Runtime (el modelo del dueño en el launcher, solo dev): su código nativo
# busca las clases Java por nombre (FindClass de ai/onnxruntime/TensorInfo,
# OnnxTensor, OrtException…). R8 las renombraba y al evaluar una app crítica
# la app se cerraba con «JNI DETECTED ERROR: java_class == null in call to
# GetMethodID» (Xiaomi, 27/11): por eso no llegaba ningún riesgo.evaluado.
-keep class ai.onnxruntime.** { *; }
