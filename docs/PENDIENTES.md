# Pendientes

La lista viva del proyecto, por integrante. Se marca `[x]` al terminar, y lo terminado se queda para ver el avance. El detalle de cada hallazgo (`S1`, `M2`…) está en [HALLAZGOS.md](HALLAZGOS.md).

Marcar una casilla cambia este archivo, así que entra con el siguiente PR o directo en la rama de trabajo. Última revisión: 07/11/2026.

## Fechas que no se mueven

| Fecha | Qué pasa |
|---|---|
| **16/11** | Último día de instalación que permite completar los 30 días |
| **26/11** | Empieza la ventana de simulacros: días 24 a 30 de cada participante, hasta el 15/12 |
| **02/12** | Último día de P02, P04 y P11: primer corte real |
| **03/12** | Se congela el grupo principal |
| **15/12** | Tope de la recolección |
| **16/12** | Se congela a todos |
| **31/12** | Reducción de coordenadas |

## Elvis

### Participantes

- [x] Publicar la APK con el consentimiento `2026-11` y el corte (07/11, `f86d429`). Es la cuarta de noviembre: no debe salir otra este mes, salvo emergencia.
- [x] Comprobar la APK publicada en un celular real: P02 aceptó `2026-11`, envía eventos y Estado muestra su último día.
- [ ] Avisar al grupo de la actualización.
- [ ] Seguir quién actualiza: en `consentimientos`, quien no tenga `version_texto = '2026-11'` vigente. Quien no actualice sigue capturando en su celular después de su último día.
- [ ] Repartir las cuentas, hasta el 16/11. **Es el mayor riesgo:** 7 de 24 cuentas tienen datos, y el plan pide de 15 a 20 o más. Comprobar la contraseña de cada una antes de entregarla.
- [ ] Hablar con el profesor: temor por el uso de los datos, carta, recolección extendida y simulacros.

### Antes del 26/11, cuando empiezan los simulacros

- [ ] Definir quién coordina (#42). El [protocolo](PROTOCOLO_SIMULACROS.md) aún dice «por definir».
- [ ] Probar en un celular, con Steven: iniciar y terminar un simulacro, y abrir la copia de datos. La `0017` ya está en real y cambió esas reglas (S6).

### Del 10 al 16/11

- [ ] Dar el visto bueno a `registro_modelos`, y decidir los dos pares de umbrales (recomendado: sí). Ver la decisión H.
- [ ] Decidir con Juan el rango del puntaje (#96).
- [ ] Responder a Steven en #94. Recomendado: no este mes, porque necesita otra APK.
- [ ] Definir los voluntarios del launcher y su consentimiento aparte (#66, decisión C).

### Fusionar, desplegar y aplicar

- [x] Fusionar #74, #91, #73, #75, #76, #77, #78, #93 y #97.
- [x] Desplegar `backend` y `relay` (07/11). La imagen anterior quedó como `contextapp-backend:previo`: borrarla cuando ya no haga falta.
- [x] Comprobar que `paradas.q` y `paradas.dlq` queden en 0.
- [x] Aplicar `0016`, `0017`, `0018` y `0019` en dev y en real (07/11), con el día 1 de las 7 cuentas que ya tenían datos.

### Seguridad

- [x] Restringir `infra/.env` y `C:\respaldos\contextapp` a tu cuenta (S3a).
- [x] Desmarcar la condición de corriente alterna de la tarea `ContextApp respaldo`.
- [x] Confirmar que el registro público está apagado en dev y en real (07/11). Punto 2 de #90.
- [ ] Poner contraseña o deshabilitar las otras cuentas de Windows (S3).
- [ ] Borrar las colas v1 (S4). En `http://127.0.0.1:15672` → **Queues**, abrir cada una → **Delete**: `historial.q`, `contexto.q`, `recomendaciones.q`, `prediccion.q` y sus `.dlq`. Antes, comprobar que tengan 0 consumidores.
- [ ] Cambiar las horas activas de Windows, que siguen en 8–17.
- [ ] Revisar qué hace la PC al cerrar la tapa.
- [ ] Cerrar #90: los puntos 1 y 3 están resueltos, el 4 se resolvió con la decisión E y el 5 no aplica. Solo queda el 6, de prioridad baja.
- [ ] Marcar lo hecho en #40, #42 y #43, y corregir la fecha en el título de #42.

## Steven

- [x] Revisar `mobile/` de #97. Sin nada urgente. Se corrigió en `main` que la pantalla de estado y el inicio esperaban la respuesta del servidor sin límite: sale con la próxima APK, no antes.
- [ ] Probar los simulacros contra la `0017`, con Elvis, antes del 26/11.
- [ ] Pasos de Samsung y Huawei en la guía, y los 8 paquetes del catálogo por ADB (#40).
- [x] `Features.kt` y su paridad desde los eventos (M7, #95): los 128 vectores de Juan coinciden (< 1e-4). Falta conectarlo al launcher en S8.
- [ ] Medir la latencia en un celular de gama media.
- [x] Tratar un `NaN` del modelo como riesgo alto en el launcher (M4).

## Juan

- [ ] Revisar `ml/` de #97: reparto 16/7/7, recorte al inicio y `extraccion.py`.
- [x] Preparar los vectores sintéticos de datos crudos a variables (#95): [100 casos y 128 vectores](../ml/paridad/FEATURES.md). La implementación y paridad de `Features.kt` siguen pendientes de Steven.
- [ ] Decidir con Elvis el rango del puntaje (#96).
- [ ] Marcar en #43 lo que ya está hecho: `exportar_onnx.py` y `ml/paridad/` ya existen.
- [ ] Filtrar a los participantes no válidos en `evaluar_todos` (M3).
- [ ] Al congelar el 03/12, repetir con datos reales el reparto 16/7/7 (M11), la calibración (M2), la categoría anterior (M6) y la comparación del bosque (M8).
- [x] Revisar #77 y decidir la configuración del bosque (M8).

## Todos

- [ ] Correr `extraccion` en cada máquina con el dataset si alguien se retira, y no dejar `ml/datos/` al alcance de otras cuentas.
- [ ] Lista de quién termina y cuándo (S7 del plan).
- [ ] Ver en real, el 02/12, que el corte detenga la captura en la versión de los participantes.

## Lo que hace Claude cuando se le pida

- [x] Consentimiento `2026-11`, corte de captura y aviso en la app (A y B), en una sola APK.
- [x] Texto del botón de copia en la app, en esa misma APK.
- [x] Migración del catálogo de apps comunes (F).
- [ ] Comando de reducción de coordenadas. Ya existe `reducir_precision()` en `ingesta` y `paradas`, pero falta el comando que las llame: hace falta antes del 31/12.
- [ ] Empezar `registro_modelos`, cuando tenga el visto bueno.

## Decisiones

### Tomadas el 06/11

| Letra | Tema | Decisión |
|---|---|---|
| A | Consentimiento `2026-11` | Sí. Publicado el 07/11 |
| B | Corte automático de la captura | Sí, a los 30 días desde el primer envío, con tope el 15/12. Publicado el 07/11 |
| C | Consentimiento aparte para los voluntarios de la prueba de campo | Sí. Falta redactarlo (#66) |
| D | Parquet después del 31/12 | Sí: se borran y quedan las variables calculadas y los resultados |
| E | Revocar un permiso | **No borra.** Se deja de capturar desde esa fecha y lo anterior se conserva |
| F | Apps comunes en el catálogo | Sí. Aplicado el 07/11 |
| G | Protección de ramas con GitHub Pro | No: la cuenta institucional usa otro correo. Riesgo aceptado (S7) |
| I | Sesión de Windows del servidor | Basta con entrar tras cada reinicio. Riesgo aceptado (S8) |

### Falta confirmar

- [ ] **H. Cómo entrega `ml/` el modelo a `registro_modelos`.** Juan se lo encargó a Elvis. Propuesta: una carpeta con `modelo.onnx` y `manifiesto.json`, y el comando `registro_svc.publicar` en la PC; `registro.q` queda para borrar al retirarse. Antes hay que resolver: el umbral máximo de 1 en el contrato (#96), la falta de `sha256`, un par de umbrales frente a dos, y el bucket `modelos`, que no existe.

## 31/12

- [ ] Correr el comando de reducción en la PC.
- [ ] Correr `select fn_reducir_precision_ubicaciones();` en el proyecto real.
- [ ] Limpiar los parquet de cada máquina, según la decisión D.

## Opcional

- [ ] Copia de respaldo en OneDrive, por si falla el disco. **Solo cifrada antes de subirla**, porque lleva coordenadas: 7-Zip con AES-256 y la clave fuera de OneDrive. Esas copias también hay que borrarlas el 31/12, incluida la papelera.
- [ ] Cifrar el disco. La PC no sale de casa, así que no es urgente.
- [ ] Revisar las dependencias de Gradle.
