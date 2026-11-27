#!/usr/bin/env bash
# Comprueba las clases y los constructores que el código nativo busca por JNI.
set -euo pipefail
mapa=${1:-}
if [[ ! -f "$mapa" || ! -s "$mapa" ]]; then
  echo "::error::No existe el mapping de R8 o está vacío: $mapa"
  exit 1
fi

awk '
BEGIN {
  paquete = "ai.onnxruntime."
  split("OrtSession OrtEnvironment OnnxValue OnnxJavaType OnnxModelMetadata OnnxSparseTensor", clases)
  for (i in clases) firma[clases[i]] = ""
  firma["TensorInfo"] = "long[],java.lang.String[],int"
  firma["NodeInfo"] = "java.lang.String,ai.onnxruntime.ValueInfo"
  firma["OrtException"] = "int,java.lang.String"
  firma["OnnxTensor"] = "long,long,ai.onnxruntime.TensorInfo"
  firma["OnnxSequence"] = "long,long,ai.onnxruntime.SequenceInfo"
  firma["OnnxMap"] = "long,long,ai.onnxruntime.MapInfo"
  firma["SequenceInfo"] = "int,int"
  firma["MapInfo"] = "int,int,int"
}
{ sub(/\r$/, "") }
/^#/ { next }
! /^[[:blank:]]/ {
  clase = ""
  if (NF == 3 && $2 == "->" && $3 == $1 ":" && index($1, paquete) == 1) {
    nombre = substr($1, length(paquete) + 1)
    if (nombre in firma) {
      clase = nombre
      encontrada[clase] = 1
    }
  }
  next
}
clase != "" && firma[clase] != "" && $3 == "->" && $4 == "<init>" && NF == 4 {
  sub(/^[0-9]+:[0-9]+:/, "", $1)
  sub(/:[0-9]+(:[0-9]+)?$/, "", $2)
  if ($1 == "void" && $2 == "<init>(" firma[clase] ")") constructor[clase] = 1
}
END {
  for (nombre in firma) {
    if (!(nombre in encontrada)) {
      print "::error::R8 renombró o quitó " paquete nombre
      fallo = 1
    } else if (firma[nombre] != "" && !(nombre in constructor)) {
      print "::error::Falta el constructor " paquete nombre "(" firma[nombre] ") en su bloque"
      fallo = 1
    }
  }
  exit fallo
}' < "$mapa"
echo "ONNX Runtime conserva las 14 clases y los 8 constructores en $mapa"
