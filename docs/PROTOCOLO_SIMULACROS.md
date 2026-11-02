# Protocolo operativo de simulacros — revisión de Juan

Estado: propuesta operativa conforme a PLAN §6.5 y a los contratos existentes. No acredita simulacros ejecutados ni valida el consentimiento de una persona concreta.

## Condiciones previas

El dueño debe haber aceptado específicamente los simulacros y estar presente. Se puede detener la actividad en cualquier momento. Verificar la cuenta y el entorno de la APK: una prueba técnica en dev no se convierte en dato del estudio. No compartir contraseñas ni anotarlas en esta ficha.

El main actualizado ya implementa el modo simulacro. En Estado, pulsar **Iniciar un simulacro**, elegir A o B y después **Terminar simulacro**. Hace falta red para iniciar y consentimiento vigente. El límite automático es de 60 minutos; no reemplaza el cierre manual. Confirmar con Steven que la APK instalada incluye esa versión y conserva el estado durante la captura. Si esa función todavía no está lista, se puede ensayar el procedimiento en dev, pero no etiquetar manualmente eventos reales para hacerlos pasar por un simulacro oficial.

## Escenarios y rondas

| Escenario | Condición | Repeticiones mínimas por participante |
|---|---|---:|
| A | Lugar u hora inusual para el dueño, elegido previamente y seguro | 2 |
| B | Lugar/ruta y hora habituales para el dueño | 2 |

La identidad del usuario cambia en ambos casos; la diferencia entre A y B es el contexto. No se presupone detección alta o baja como resultado observado. Los integrantes alternan el papel de dueño e impostor; el impostor debe ser otra persona. Dos cuentas o celulares de la misma persona no cuentan como impostores distintos.

## Una ronda

1. Comprobar captura activa, hora correcta y permisos autorizados. Registrar el código del participante, escenario, versión y entorno, sin coordenadas ni nombres completos.
2. El dueño selecciona A o B e inicia el modo simulacro antes de entregar el teléfono. Confirmar que se registra el inicio y un identificador de simulacro.
3. Con ayuda del dueño para desbloquear, el impostor abre una o dos apps no críticas y una app crítica hasta la pantalla de inicio de sesión. Nunca iniciar sesión, realizar operaciones ni solicitar claves. Si la app abre una sesión privada ya iniciada, detener esa acción sin navegar ni operar y registrar la incidencia.
4. Finalizar inmediatamente si alguien lo pide o existe un problema. Devolver el teléfono al dueño y cerrar el modo simulacro, también si la ronda se interrumpe.
5. Comprobar el cierre y el retorno al origen normal configurado para ese entorno. No se cambia dev a real. Enviar los registros cuando exista conexión.
6. Revisar recepción e integridad antes de dar la ronda por válida. No prolongar ni modificar retrospectivamente los tiempos para incluir eventos.

No se simula violencia ni se realizan recorridos en zonas de riesgo. El escenario A puede usar un lugar conocido y seguro o un horario distinto acordado.

## Comprobación técnica

- `simulacro.iniciado.v1`: `simulacroId` válido y `escenario` A o B.
- `simulacro.terminado.v1`: el mismo `simulacroId`.
- Durante el intervalo: eventos con `origen=simulacro`. Los identificadores de cuenta, origen y tiempos deben concordar.
- La tabla `simulacros` debe conservar un único periodo abierto por participante, con `terminado_en >= iniciado_en`. El escenario y el inicio no se reescriben después.
- Un periodo sin cierre o con eventos incoherentes se marca incompleto y se investiga; no se incorpora a la evaluación como si fuera válido.
- El evaluador usa los intervalos cerrados y reporta A, B e impostores cruzados por separado. Ningún evento de simulacro entra al entrenamiento o a la calibración.

## Ficha de control sin datos sensibles

| Campo | Registro |
|---|---|
| Código del participante / código del impostor | |
| Entorno y versión APK | |
| Escenario y número de ronda | |
| Identificador del simulacro | |
| Inicio / fin con zona horaria | |
| Número de apps no críticas / crítica hasta login | |
| Recepción, origen y cierre verificados | |
| Válida, interrumpida o incompleta; motivo breve | |

Guardar la ficha identificable en el espacio restringido del estudio, no en Git. Aquí solo se versiona la plantilla vacía. No incluir contraseñas, capturas de cuentas privadas ni recorridos detallados.

## Pendientes que este documento no resuelve

Verificar la pantalla y el circuito de inicio/cierre con Steven; ejecutar las rondas con los participantes que hayan aceptado; comprobar en backend la ingesta y los intervalos; medir los resultados cuando existan datos. El issue #42 del repositorio original no fue accesible desde esta conexión, por lo que no se declara cerrado.

Referencias internas: [PLAN §6.5](PLAN.md), [tabla y restricciones](../supabase/migrations/0007_simulacros.sql), [inicio](../contracts/eventos/simulacro.iniciado.v1.json), [cierre](../contracts/eventos/simulacro.terminado.v1.json), [conjuntos de evaluación](../ml/contextapp_ml/conjuntos.py).
