# ContextApp: comprobación del piloto

**Entrega: 13/10/2026. Actualizada: 13/10/2026.** Prueba manual de Juan documentada con 15 capturas; Elvis y Steven pendientes. La recepción se confirmó mediante consulta de lectura en dev.

## Antes de instalar

- [ ] Responsable y correo del consentimiento completos: no acreditado por estas capturas.
- [x] APK dev instalada y cuenta de prueba utilizada.
- [x] Variante y proyecto coinciden: **ContextApp Dev / dev**.

Versión visible: **1.0.0-dev**. Commit de la APK: no visible. Horarios de las capturas: **10:25-10:35 a. m.**, 13/10/2026.

## Registrar los tres celulares

| Celular del equipo | Marca / modelo | Android | Resultado y ajuste de la guía |
|---|---|---|---|
| Juan | TECNO KJ5 | 13 / API 33 | Prueba manual; dos ajustes de batería |
| Elvis | Pendiente | Pendiente | Sin prueba registrada |
| Steven | Pendiente | Pendiente | Sin prueba registrada |

Anotar **sí / no / no aplica / parcial**. «No aplica» corresponde a un tipo de dato no autorizado o a un ajuste ausente en esa versión.

| Comprobación | Juan | Elvis | Steven |
|---|---|---|---|
| Ingreso y flujo de consentimiento | Sí | Pendiente | Pendiente |
| Perfil opcional | No aplica | Pendiente | Pendiente |
| Acceso a datos de uso | Sí | Pendiente | Pendiente |
| Ubicación: permiso y recepción | Parcial (1) | Pendiente | Pendiente |
| Movimiento: permiso y evento | Parcial (2) | Pendiente | Pendiente |
| Ajustes de batería y pausa por desuso | Sí | Pendiente | Pendiente |
| Captura activa, envío y recepción en dev | Sí, manual | Pendiente | Pendiente |
| Pausar: interruptor y estado en pausa | Sí | Pendiente | Pendiente |
| Sin red: guarda; al volver: envía | Pendiente | Pendiente | Pendiente |
| Reinicio, pantalla apagada y captura nocturna | Pendiente | Pendiente | Pendiente |

(1) Pantalla de permiso observada y una ubicación recibida; falta documentar el ajuste nativo «todo el tiempo» y la periodicidad. (2) Pantalla de permiso y autorización visibles; falta observar una transición recibida.

Recepción en dev: inicio de sesión y una ubicación a **10:35:03**; fin de sesión a **10:35:33**. En el celular: «Último envío: hace un momento».

## Resultado y próximos pasos

Se documentaron instalación ya realizada, ingreso, acceso de uso, ajustes de batería, desuso, envío manual y pausa. Mi perfil está desactivado en Privacidad: es opcional. La pausa deja un registro pendiente y no borra lo ya capturado.

Faltan los otros dos celulares, pruebas de ausencia de red y reinicio/segundo plano. Antes de distribuir a participantes, comprobar la variante de recolección.

## Seguimiento técnico (fuera de la hoja impresa)

- Evidencia completa: [informe de Juan](EVIDENCIA_PILOTO_JUAN.md) y [guía visual con las 15 capturas](../entrega/GUIA_INSTALACION_PILOTO.pdf). Correo, contraseña y código ocultados en el PDF; originales conservados fuera del repositorio.
- La ficha corresponde a la cuenta de las capturas. El evento de Yape con `seq = 871`, revisado aparte, pertenece a otra cuenta de prueba y no se atribuye a esta secuencia.
- Dev contiene nueve apps críticas al 13/10 tras la carga manual de Juan. Falta registrar la migración en el historial y comprobar los paquetes con ADB: [catálogo](../CATALOGO_APPS_CRITICAS.md).
- Para completar J2, los tres siguen la [guía](../GUIA_INSTALACION.md), registran sus rutas y confirman recepción. Las coordenadas y los datos reales no se copian a esta ficha.
- [PDF A4 de la ficha](VERIFICACION_PILOTO.pdf). [Estado de J1-J5](ENTREGA_JUAN.md).
