# Mediciones en el celular: latencia y batería

**Celular:** motorola edge 50 (gama media, batería de 5000 mAh), de Steven, cuenta P01 de dev. **App:** ContextApp Dev, compilación de CI, que captura los datos y además es el launcher. **Modelo del dueño:** `2026-11-27-criticas-ltm-24bdf80`.
Son mediciones de **un solo celular**, con uso normal. La latencia se completa con la prueba de campo de los tres celulares (resumen del 06/12, #241).

## Latencia de la decisión

**Qué se mide:** desde que se toca una app crítica hasta que el launcher decide. Incluye leer la sesión actual, calcular las 49 variables y correr el modelo ONNX en el celular (`MotorLauncher.recorrer`, PLAN §9.8). Las apps no críticas se abren sin pasar por el modelo.
**Fuente:** el registro del celular (`adb logcat -s MotorLauncher`), sin aperturas de prueba seguidas, para no alterar la tasa de PIN del día (la regla de salida de la sombra).

| Fecha | Aperturas | Latencias (ms) |
|---|---|---|
| 04/12 | 3 | 11, 18, 20 |
| 05/12 | 10 | 13, 11, 12, 18, 9, 16, 15, 30, 36, 30 |

| Resultado (13 aperturas) | ms |
|---|---|
| **Mediana** | **16** |
| Mínimo | 9 |
| Máximo | 36 |

**Con la prueba de campo completa** (resumen del 06/12, #241, `adaptacion_svc.resultados` sobre el outbox de dev, 29/11–05/12): en este celular, **193 aperturas con mediana de 13 ms, P95 de 59 ms y máximo de 89 ms**. Con los celulares de los tres: 241 aperturas, mediana de 13 ms, P95 de 58 ms y máximo de 89 ms. Las 13 de arriba son las que se pudieron leer por cable; la prueba de campo las incluye y es la cifra que se presenta.

- **Incluso 89 ms es imperceptible:** un parpadeo dura unos 100 ms. La decisión no necesita internet: el modelo y los umbrales ya están en el celular.
- **Observación:** 2 de las 10 aperturas del 05/12 no tuvieron un punto de ubicación de los 15 minutos anteriores con 100 m de error o menos, y fueron justo las dos de riesgo alto: una con nivel PIN y otra con nivel ocultar (en sombra, sin aplicarlos). Las 8 con ubicación fueron normales. La ubicación estaba activada en alta precisión y con todos los permisos: el GPS no tenía un punto así en ese momento, por estar bajo techo o con el celular quieto.

## Consumo de batería

**Ventana:** del reinicio de las estadísticas (04/12, 15:26) a la lectura (04/12, 23:31), **7 h 59 min con batería** y uso normal, que incluyó apps que gastan mucho, como juegos. Se midió en una sola ventana del 04/12, no del 03 al 05/12 como estaba previsto: al conectarse a cargar, la ventana se cierra.
**Fuente:** `adb shell dumpsys batterystats`, con el consumo que Android atribuye a cada app.

| Concepto | mAh | % de la batería (5000 mAh) |
|---|---|---|
| Consumo total del celular en la ventana | 2250 | 45 % |
| **ContextApp Dev: CPU y wakelocks** (captura, envíos y modelo) | **9,5** | **0,19 %** |
| ContextApp Dev: pantalla encendida mientras se ve la pantalla de inicio | 43,9 | 0,88 % |
| ContextApp Dev: total que le atribuye Android | 53,4 | 1,07 % |

- **El costo propio de ContextApp es la CPU y los wakelocks: unos 1,2 mAh por hora, alrededor del 0,6 % de la batería al día.** Lo que gastan otras apps no cambia esa cifra, porque Android mide cada app por separado.
- **La pantalla no es un costo extra:** Android se la atribuye a la app que se ve, y en la pantalla de inicio es el launcher. Cualquier launcher, incluido el del fabricante, gastaría lo mismo.
- El GPS de todas las apps juntas gastó 0,98 mAh (6 min 46 s de uso en total). La red de ContextApp Dev: unos 2 MB entre wifi y datos móviles.
- La app de recolección (`pe.uni.contextapp`) seguía instalada, pero no aparece entre las que consumen.
- Los porcentajes se calculan sobre la capacidad de la batería, no sobre lo que se gastó ese día, para que no dependan del uso de otras apps.

## Limitaciones

- Un solo celular: 13 aperturas para la latencia y unas 8 horas para la batería.
- La batería es la estimación de Android a partir del perfil de consumo del fabricante, no una medición con instrumento.
