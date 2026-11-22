# Protocolo operativo de simulacros

Estado: **propuesta por aprobar**, conforme a PLAN §6.5 y a los contratos existentes; falta validarla con el profesor (PLAN §21). No acredita simulacros ejecutados ni valida el consentimiento de una persona concreta.

## Condiciones previas

El dueño debe haber aceptado específicamente los simulacros y estar presente. Se puede detener la actividad en cualquier momento. Verificar la cuenta y el entorno de la APK: una prueba técnica en dev no se convierte en dato del estudio. No compartir contraseñas ni anotarlas en esta ficha.

El main actualizado ya implementa el modo simulacro. En Estado, pulsar **Iniciar un simulacro**, elegir A o B y después **Terminar simulacro**. Hace falta red para iniciar y consentimiento vigente. El límite automático es de 60 minutos; no reemplaza el cierre manual. **Desde la `0021`, el servidor solo deja abrir un simulacro entre el día 24 y el día 30 del participante; desde la `0024` (22/11), para todos desde el 24/11 hasta el 02/12.** Con la APK actual, el rechazo se ve como «No se pudo iniciar: hace falta internet»: si eso aparece en su semana, revisar primero el día 1 del participante (consulta de abajo), y recién después la conexión. Confirmar con Steven que la APK instalada incluye esa versión y conserva el estado durante la captura. Si esa función todavía no está lista, se puede ensayar el procedimiento en dev, pero no etiquetar manualmente eventos reales para hacerlos pasar por un simulacro oficial.

## Calendario y responsables

- **Cuándo:** desde el 22/11 (presentación final el 08/12, PLAN §13.4), **del martes 24/11 al miércoles 02/12 para todos**, aunque no hayan llegado a su día 24 (`0024`). Antes era entre el 26/11 y el 15/12, en los días 24 a 30 de cada uno.
- **Cuántos:** al menos 2 del escenario A y 2 del B por participante.
- **Cuánto dura una ronda:** *propuesta:* de 5 a 10 minutos. Basta para abrir las apps del guion, y queda lejos del límite automático de 60 minutos.
- **Quién coordina:** Elvis (acordado en #42, 08/11). Agenda las rondas con cada participante, lleva las fichas y comprueba la recepción en Supabase y en la PC.

La semana de cada participante, para agendar (proyecto real, solo lectura):

```bash
supabase db query --linked --project-ref yjzbktkovfjwdsxdmhst "select codigo, (inicio_recoleccion at time zone 'America/Lima')::date as dia_1, (fn_inicio_simulacros(inicio_recoleccion) at time zone 'America/Lima')::date as desde, (fn_fin_recoleccion(inicio_recoleccion) at time zone 'America/Lima')::date - 1 as hasta from participantes where retirado_en is null and inicio_recoleccion is not null order by desde"
```

**Prueba en dev con un celular** (el 23 o el 24/11): la cuenta de prueba necesita un día 1, porque sin él no se abre ninguno. Con la `0024` aplicada, desde el 24/11 abre en cualquier día; el rechazo se prueba sin día 1. Antes del 24/11, la regla es la de la `0021`: día 23 rechaza (`now() - interval '22 days'`), día 24 abre (`now() - interval '23 days'`). Nunca hacerlo en el proyecto real: ahí el día 1 lo fija el primer envío.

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

**Siempre de día y nunca en la vía pública de noche.** El consentimiento firmado promete «en un lugar seguro y de día», así que una «hora inusual» del escenario A tiene que ser una hora inusual **con luz de día**.

**Prohibido, en cualquier escenario:**

- Abrir mensajes, fotos, correos o archivos personales. Si una app no crítica del guion muestra contenido personal al abrirla, se cierra sin leerlo; por eso conviene acordar antes con el dueño qué apps se abren.
- Iniciar sesión, hacer transacciones o pedir claves.
- Hacer cualquier cosa fuera del guion.

**Si alguien olvida cerrar el modo simulacro:** el límite automático lo cierra a los 60 minutos. Lo capturado mientras el dueño ya usaba su celular quedaría marcado como simulacro, así que esa ronda se anota como *incompleta* en la ficha, con el motivo, y no entra a la evaluación. Se repite otro día.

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

Verificar la pantalla y el circuito de inicio/cierre con Steven; ejecutar las rondas con los participantes que hayan aceptado; comprobar en backend la ingesta y los intervalos; medir los resultados cuando existan datos.

Referencias internas: [PLAN §6.5](PLAN.md), [tabla y restricciones](../supabase/migrations/0007_simulacros.sql), [inicio](../contracts/eventos/simulacro.iniciado.v1.json), [cierre](../contracts/eventos/simulacro.terminado.v1.json), [conjuntos de evaluación](../ml/contextapp_ml/conjuntos.py).
