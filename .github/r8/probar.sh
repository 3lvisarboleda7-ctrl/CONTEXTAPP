#!/usr/bin/env bash
set -euo pipefail
directorio=$(dirname -- "$0")
temporal=$(mktemp -d)
trap 'rm -rf -- "$temporal"' EXIT
bueno="$temporal/bueno"
while read -r clase parametros; do
  printf 'ai.onnxruntime.%s -> ai.onnxruntime.%s:\n' "$clase" "$clase"
  if [[ -n "$parametros" ]]; then
    echo '# comentario del mapping'
    if [[ "$clase" == TensorInfo ]]; then
      printf '    9:12:void <init>(%s):45:46 -> <init>\n' "$parametros"
    else
      printf '    void <init>(%s) -> <init>\n' "$parametros"
    fi
  fi
done > "$bueno" <<'CLASES'
OrtSession
OrtEnvironment
OnnxValue
OnnxJavaType
OnnxModelMetadata
OnnxSparseTensor
TensorInfo long[],java.lang.String[],int
NodeInfo java.lang.String,ai.onnxruntime.ValueInfo
OrtException int,java.lang.String
OnnxTensor long,long,ai.onnxruntime.TensorInfo
OnnxSequence long,long,ai.onnxruntime.SequenceInfo
OnnxMap long,long,ai.onnxruntime.MapInfo
SequenceInfo int,int
MapInfo int,int,int
CLASES

sed 's/-> ai\.onnxruntime\.OnnxModelMetadata:/-> a.b:/' "$bueno" > "$temporal/renombrada"
sed '/^ai\.onnxruntime\.OnnxSparseTensor /d' "$bueno" > "$temporal/ausente"
sed '/^    9:12:/d' "$bueno" > "$temporal/sin_constructor"
awk '/^    9:12:/ { print "ejemplo.Otra -> a.b:" } { print }' "$bueno" > "$temporal/otra_clase"
: > "$temporal/vacio"
awk '{ printf "%s\r\n", $0 }' "$bueno" > "$temporal/crlf"
# TensorInfo renombrada, y otra biblioteca con una clase TensorInfo intacta que no cuenta.
sed 's/-> ai\.onnxruntime\.TensorInfo:/-> a.z:/' "$bueno" > "$temporal/otro_paquete"
printf 'org.tensorflow.TensorInfo -> org.tensorflow.TensorInfo:\n    void <init>(long[],java.lang.String[],int) -> <init>\n' \
  >> "$temporal/otro_paquete"
# Lo que hizo R8 con la regla sin «{ *; }»: la clase queda, el constructor del JNI no.
sed 's/void <init>(long\[\],java\.lang\.String\[\],int)/void <init>(long[],ai.onnxruntime.OnnxJavaType,int)/' \
  "$bueno" > "$temporal/firma_distinta"

fallo=0
probar() {
  local caso=$1 esperado=$2 obtenido=0
  bash "$directorio/onnx.sh" "$temporal/$caso" >/dev/null 2>&1 || obtenido=$?
  if [[ "$obtenido" == "$esperado" ]]; then
    echo "OK $caso (salida $obtenido)"
  else
    echo "::error::$caso dio $obtenido y se esperaba $esperado"
    fallo=1
  fi
}
probar bueno 0
probar renombrada 1
probar ausente 1
probar sin_constructor 1
probar otra_clase 1
probar vacio 1
probar inexistente 1
probar crlf 0
probar otro_paquete 1
probar firma_distinta 1
exit "$fallo"
