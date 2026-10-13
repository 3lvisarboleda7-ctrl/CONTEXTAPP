# Evidencia del piloto de Juan

**Fecha: 13/10/2026. Variante: ContextApp Dev.** Se revisaron 15 capturas aportadas por Juan en un ZIP, desde ingreso hasta pausa. La [guía visual en un único PDF](../entrega/GUIA_INSTALACION_PILOTO.pdf) reúne las pantallas y los pasos y oculta las credenciales y los códigos identificativos. Los originales permanecen fuera del repositorio.

## Resultado de la prueba manual

Celular: **TECNO KJ5**, registrado por la app como `TECNO TECNO KJ5`; Android **13 / API 33**, flavor `dev`, comprobados mediante consulta de lectura del participante de las capturas. Versión visible en Ajustes: **1.0.0-dev**. El commit de la APK no aparece en las imágenes. Horarios visibles: **10:25-10:35 a. m.**, hora de Lima. [Correspondencia Android 13 / API 33](https://developer.android.com/about/versions/13/setup-sdk).

| Comprobación | Evidencia y alcance |
|---|---|
| Ingreso y consentimiento | Pantalla de ingreso, texto versión 2026-10 y llegada a Estado. Las capturas del formulario preceden a la selección; no acreditan por sí solas cada casilla marcada. |
| Acceso de uso | Interruptor «Permitir acceso de uso» activado para ContextApp Dev. |
| Batería | «Sin restricciones» en Uso de la batería y «No optimizado» en Optimización de la batería. Son dos ajustes diferentes. |
| Desuso | «Pausar actividad en la app si no se usa» desactivado. |
| Envío | Se pasa de un registro pendiente a «Todo en verde / Último envío: hace un momento». Recepción de inicio, ubicación y fin de sesión confirmada en dev. |
| Pausa | Privacidad muestra «En pausa»; al volver, Estado confirma que la captura está pausada y conserva un registro pendiente. |
| Tipos opcionales | Ubicación, movimiento y simulacros activos en Privacidad; Mi perfil desactivado. No se presenta un perfil como completado. |

**Resultado:** recorrido manual documentado en un celular. Faltan las pruebas de segundo plano, ausencia de red, reinicio y los otros dos celulares para completar el piloto.

## Registro de las 15 capturas

Los identificadores C01-C15 siguen el orden de los archivos dentro del ZIP. Algunos son recortes aportados por Juan. No se reconstruyen pantallas ni se inventan pasos intermedios. La guía agrupa las capturas por los pasos de instalación y uso inicial; puede cambiar su orden para facilitar la lectura.

| ID | Pantalla observada | Qué permite comprobar | Página de la guía |
|---|---|---|---|
| C01 | Ingreso | Campos de correo/contraseña y botón Ingresar; credenciales ocultadas | 1 |
| C02 | Consentimiento, primera parte | Texto informado versión 2026-10 y uso de aplicaciones | 1 |
| C03 | Consentimiento, opciones | Datos opcionales y declaración de participación | 2 |
| C04 | Uso de la batería | «Sin restricciones» seleccionado para ContextApp Dev | 4 |
| C05 | Un permiso más | Instrucciones y botón Abrir Ajustes para acceso de uso | 2 |
| C06 | Acceso de uso | Interruptor activado y versión 1.0.0-dev | 3 |
| C07 | Ubicación | Paso que explica «Mientras la app está en uso» y «Todo el tiempo» | 3 |
| C08 | Movimiento | Paso que solicita Actividad física | 4 |
| C09 | Estado inicial | Captura en pausa, optimización activa y aviso de desuso | 5 |
| C10 | Optimización de la batería | «No optimizado» seleccionado; botón Hecho | 5 |
| C11 | Apps sin usar | Pausa por desuso desactivada, en un recorte de Ajustes | 6 |
| C12 | Estado con pendiente | Un registro esperando envío y botón Enviar | 6 |
| C13 | Estado tras enviar | «Todo en verde» y «Último envío: hace un momento» | 7 |
| C14 | Privacidad | Captura en pausa y autorizaciones opcionales visibles | 7 |
| C15 | Estado después de pausar | Pausa confirmada; último envío conservado y un pendiente | 8 |

Las casillas sin marcar de C02/C03 muestran el formulario antes de aceptar. El avance hasta Estado y las autorizaciones de C14 se documentan por separado. C07/C08 no muestran los diálogos nativos de Android con la selección del permiso: esos pasos no se dan por acreditados únicamente por la pantalla de instrucciones.

## Comprobación de recepción en dev

Se consultó únicamente la cuenta que corresponde al código visible en las capturas, sin publicar su código ni UUID. Se leyeron los metadatos técnicos del celular y conteos/horarios por tipo de evento; no se copiaron coordenadas, correos, perfiles ni contenidos personales.

| Evento recibido | Cantidad observada | Hora de recepción en Lima, 13/10 |
|---|---|---|
| Consentimiento cambiado | 4 | 10:26:03 |
| Sesión iniciada | 1 | 10:35:03 |
| Ubicación muestreada | 1 | 10:35:03 |
| Sesión terminada | 1 | 10:35:33 |

La muestra confirma que hubo recepción durante el recorrido manual. No prueba periodicidad de 15 minutos, envío con la app cerrada ni una noche completa de captura. En la consulta de esta cuenta no se observaron eventos de uso de apps ni transiciones de movimiento.

El evento de Yape con `seq = 871`, que Juan había localizado previamente, se comprobó aparte: tipo `pe.uni.contextapp.uso.registrado.v1`, paquete `com.bcp.innovacxion.yapeapp` y `esCritica = true`. **Pertenece a otra cuenta de prueba**, por lo que no se atribuye a la cuenta de las 15 capturas.

## Ajustes incorporados a la guía

1. Identificar **ContextApp Dev** en los ajustes durante el piloto; reanudar manualmente porque dev comienza en pausa.
2. Añadir la ruta observada del TECNO KJ5 y distinguir «Sin restricciones» de «No optimizado». No extrapolarla como ruta validada a otras marcas.
3. Mostrar que un registro pendiente se puede enviar desde Estado y que debe verse un último envío; no basta un indicador verde sin envíos.
4. Explicar que **Privacidad > Captura** pausa registros nuevos. Lo ya capturado queda pendiente y puede enviarse; la pausa no es una orden de borrar datos.
5. Mantener el perfil como opcional y conservar pendientes las pruebas no realizadas.

## Pendientes para cerrar J2

- Prueba de la guía en los celulares de Elvis y Steven, con modelo, Android, rutas y recepción.
- Documentar los ajustes nativos de ubicación/actividad física y comprobar un evento de movimiento cuando ocurra una transición.
- Comprobar recepción sin abrir ContextApp Dev; observarlo en el servidor antes de reabrir, porque abrir la app también sincroniza.
- Probar almacenamiento sin red, envío posterior y continuidad después de reiniciar.
- Confirmar la APK de recolección antes de distribuir a participantes y completar el contacto del consentimiento.

Para J3, dev ya contiene nueve apps críticas tras la carga manual de Juan. El registro de esa migración y la confirmación ADB siguen pendientes: [catálogo](../CATALOGO_APPS_CRITICAS.md).

[Guía visual](../GUIA_INSTALACION.md) · [Ficha de tres celulares](VERIFICACION_PILOTO.md) · [Estado completo de la entrega](ENTREGA_JUAN.md).
