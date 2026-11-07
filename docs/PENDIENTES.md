# Pendientes

La lista viva del proyecto. Se marca `[x]` al terminar, y lo terminado se queda para ver el avance. El detalle de cada hallazgo (`S1`, `M2`…) está en [HALLAZGOS.md](HALLAZGOS.md).

Marcar una casilla cambia este archivo, así que entra con el siguiente PR o directo en la rama de trabajo. Última revisión: 04/11/2026.

## Fechas que no se mueven

| Fecha | Qué pasa |
|---|---|
| **10/11** | Cierra la instalación |
| **17/11** | Empiezan los simulacros |
| **02/12** | Se congela el grupo principal |
| **15/12** | Tope de la recolección |
| **16/12** | Se congela a todos |
| **31/12** | Reducción de coordenadas |

## Esta semana

### Fusionar y desplegar (Elvis)

- [ ] Fusionar #74, el registro del incidente.
- [ ] Fusionar #73, el consumidor de `paradas`.
- [ ] Fusionar #75, retiro y copia completa.
- [ ] Fusionar #76, controles de simulacros (puede chocar con #75 en `supabase/README.md`: dejar las dos filas).
- [ ] Fusionar #77, controles de modelos, después de que Juan lo revise.
- [ ] Reconstruir el backend, sin purgar `paradas.q` antes: `docker compose -f infra/docker-compose.fase1.yml --profile servicios up -d --build backend`.
- [ ] Comprobar que `paradas.q` y `paradas.dlq` queden en 0.
- [ ] Aplicar `0016` y `0017` en dev.
- [ ] Probar en un celular con la APK dev: iniciar y terminar un simulacro, y abrir la copia de datos.
- [ ] Aplicar `0016` y `0017` en el proyecto real, antes del 17/11.

### Seguridad de la PC (Elvis)

- [x] Restringir `infra/.env` y `C:\respaldos\contextapp` a tu cuenta (S3a).
- [ ] Poner contraseña o deshabilitar las otras cuentas de Windows (S3).
- [ ] Borrar las colas v1 (S4). En `http://127.0.0.1:15672` → **Queues**, abrir cada una → **Delete**: `historial.q`, `contexto.q`, `recomendaciones.q`, `prediccion.q` y sus `.dlq`. Antes, comprobar que tengan 0 consumidores.
- [ ] Desmarcar la condición de corriente alterna de la tarea `ContextApp respaldo`.
- [ ] Cambiar las horas activas de Windows, que siguen en 8–17.

### Participantes (Elvis)

- [ ] Publicar antes la APK con el consentimiento nuevo, si se aprueba (ver Decisiones).
- [ ] Comprobar la contraseña de cada cuenta antes de entregarla.
- [ ] Repartir las cuentas.
- [ ] Crear de P20 a P25, si hacen falta.
- [ ] Revisar el mensaje para P11: volvió a enviar el 04/11, así que quizá ya no haga falta.
- [ ] Hablar con el profesor: carta, recolección extendida y simulacros.

### Equipo

- [ ] **Elvis:** responder a Steven en #66, si usa dev o real.
- [ ] **Elvis:** definir el coordinador de simulacros (#42), antes del 17/11.
- [ ] **Juan:** revisar #77 y decidir la configuración del bosque (M8).
- [ ] **Juan:** revisar el cambio en `extraccion.py` de #75.
- [ ] **Steven:** revisar los flujos de `Simulacros` contra #76.
- [ ] **Steven:** probar los pasos de Samsung y Huawei, y la comprobación por ADB.

## Decisiones que hacen falta

Se puede responder solo con la letra y la opción.

- [ ] **A. Consentimiento `2026-11`.** Corrige las fechas. La línea 60 («un servidor») se queda como está. *Recomendado: sí; lo preparo con tu «hazlo».*
- [ ] **B. Corte automático de la captura a los 35 días.** *Recomendado: sí, en la misma APK que A.* Quien no actualice seguirá capturando en su celular, aunque el servidor ya no lo guarde.
- [ ] **C. Voluntarios de la prueba de campo.** ¿Consentimiento aparte para seguir hasta el 21/12? *Recomendado: sí.*
- [ ] **D. Parquet después del 31/12.** ¿Se borran y quedan solo las variables calculadas y los resultados? *Recomendado: sí.* La contra es que ya no se podrán recalcular variables a 11 m.
- [ ] **E. Revocar un permiso (S5).** ¿Borra lo ya capturado o solo deja de capturar? *Recomendado: borrar; coincide con #73.*
- [ ] **F. Cargar apps comunes en el catálogo (M1).** Serviría para separar mensajería, redes, correo y navegador. No necesita APK. *Recomendado: sí, antes del 10/11.*
- [ ] **G. Protección de ramas (S7).** ¿Activas GitHub Pro con GitHub Education? *Recomendado: sí.*
- [ ] **H. Cómo entrega `ml/` el modelo a `registro_modelos`.** Hace falta para empezar ese servicio, que toca desde el 10/11.
- [ ] **I. Sesión de Windows del servidor (S8).** ¿Basta con entrar tras cada reinicio? *Recomendado: sí, dejándolo anotado.*

## Lo que hago yo cuando me lo pidas

- [ ] Consentimiento `2026-11`, corte de captura y aviso en la app (A y B), en una sola APK: sería la única de noviembre para todos.
- [ ] Texto del botón de copia en la app, en esa misma APK.
- [ ] Migración del catálogo de apps comunes (F).
- [ ] `ml/` respeta las revocaciones (E).
- [ ] Comando de reducción de coordenadas: cuando se fusione #73.

## Noviembre y diciembre

- [ ] **Steven:** tratar un `NaN` del modelo como riesgo alto en el launcher (M4).
- [ ] **Steven:** `Features.kt` y su paridad desde los eventos (M7).
- [ ] **Steven:** medir la latencia en un celular de gama media.
- [ ] **Juan:** filtrar a los participantes no válidos en `evaluar_todos` (M3).
- [ ] **Juan:** al congelar el 02/12, repetir la calibración (M2), la categoría anterior (M6) y la comparación del bosque (M8).
- [ ] **Todos:** correr `extraccion` en cada máquina con el dataset si alguien se retira, y no dejar `ml/datos/` al alcance de otras cuentas.
- [ ] **Equipo:** lista de quién termina y cuándo (S7 del plan).

## 31/12

- [ ] Correr el comando de reducción en la PC.
- [ ] Correr `select fn_reducir_precision_ubicaciones();` en el proyecto real.
- [ ] Limpiar los parquet de cada máquina, según la decisión D.

## Opcional

- [ ] Copia de respaldo en OneDrive, por si falla el disco. **Solo cifrada antes de subirla**, porque lleva coordenadas: 7-Zip con AES-256 y la clave fuera de OneDrive. Esas copias también hay que borrarlas el 31/12, incluida la papelera.
- [ ] Cifrar el disco. La PC no sale de casa, así que no es urgente.
- [ ] Revisar las dependencias de Gradle.
