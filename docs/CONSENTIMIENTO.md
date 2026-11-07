# Consentimiento informado — ContextApp

**Versión `2026-11`** · Universidad Nacional de Ingeniería, Facultad de Ingeniería Industrial y de Sistemas
Curso *Desarrollo Adaptativo e Integración con Software*

> **Para el equipo, no para el participante.** Esta nota se borra al pasarlo a PDF.
>
> La versión que figura arriba es la que la app registra en la tabla `consentimientos`. **Si se cambia el texto, hay que cambiar la versión** (`2026-11`, etc.) y la app volverá a pedir el consentimiento a quien ya lo dio. Lo mismo si se agrega un permiso al manifiesto: el workflow `permisos.yml` falla justamente para forzar eso.

---

## Qué es esto

Te invitamos a participar en un estudio universitario sobre **seguridad de celulares**. Queremos saber si es posible darse cuenta de que un teléfono lo está usando otra persona, y no su dueño, mirando **dónde**, **cuándo** y **qué aplicación** se abre. La idea es proteger las apps de banca cuando alguien te roba el celular desbloqueado.

Para eso necesitamos instalar en tu celular una aplicación que **recoge datos en segundo plano durante 30 días**, sin que tengas que hacer nada. Tú usas tu celular como siempre.

**Participar es voluntario.** Puedes decir que no, o decir que sí y arrepentirte después, sin dar explicaciones y sin ninguna consecuencia.

## Quiénes somos

Elvis Arboleda, Steven Cadillo y Juan Medina, estudiantes de la FIIS–UNI.
Responsables del tratamiento de datos: **Elvis Arboleda, Steven Cadillo y Juan Medina (FIIS–UNI)**.
Para cualquier cosa: **elvis.arboleda.t@uni.pe**, **steven.cadillo.s@uni.pe**, **juan.medina.l@uni.pe**.

## Qué recoge la aplicación

| Dato | Qué significa en concreto |
|---|---|
| Uso de apps | Qué **tipo** de app abres (banca, mensajería, redes…), cuándo y por cuánto tiempo. También cuándo desbloqueas y bloqueas la pantalla |
| Ubicación aproximada | Tu posición, redondeada a unos **11 metros**, cada 15 minutos |
| Movimiento | Si estás quieto, caminando o en un vehículo |
| Tu perfil | Rango de edad, estado civil, rango de ingresos y ocupación. **Todas estas preguntas tienen la opción «prefiero no responder»** |
| Estado del celular | Nivel de batería y tipo de conexión, para saber si la app te está gastando la batería |

El nombre exacto de la app solo se guarda si está en una lista pública que preparamos nosotros (bancos, billeteras y apps comunes). **Cualquier otra app se guarda convertida en un código que no se puede revertir**, para que no quede registro de que usas apps de salud, de religión o de citas.

## Qué NO recoge, en ningún caso

- **No** el contenido de tus mensajes, correos, fotos ni llamadas.
- **No** tus contraseñas.
- **No** los montos ni los movimientos de tus cuentas.
- **No** tu nombre, tu número de teléfono ni tu correo.
- **No** el IMEI ni ningún código fijo de tu aparato.
- **No** tu lista de contactos.

En las bases de datos del estudio tú eres un **código** (`P01`, `P02`…) y un número aleatorio. La hoja que conecta ese código con tu nombre la guardamos aparte, fuera del sistema, y solo la vemos los tres.

## Para qué se usa

Solo para este estudio académico: comparar métodos de detección y escribir el informe del curso y, si los resultados dan, un artículo científico. **Los datos no se venden, no se comparten con empresas y no se publican de forma que se te pueda identificar.**

**Aviso importante:** con tus datos se construye un **perfil de tu comportamiento** — a qué hora sueles usar qué, en qué lugares paras habitualmente. Eso es exactamente lo que el estudio necesita medir, y es justo lo que tienes derecho a saber antes de aceptar.

## Cuánto tiempo se guardan

- Participas **30 días** desde que tu celular envía sus primeros datos, y como máximo hasta el **15 de diciembre de 2026**. La app te muestra tu último día y, al llegar, deja de recoger datos sola.
- Las **ubicaciones detalladas** se vuelven más imprecisas el **31 de diciembre de 2026**: pasan de ~11 metros a ~110 metros, que ya no sirven para saber dónde vives.
- Después del 31 de diciembre se borran los archivos con los datos detallados de trabajo. Se conservan las variables ya calculadas y los resultados.
- El resto de los datos se guardan hasta que termine el curso.
- Todo está en un servidor con acceso restringido. Si alguna vez hubiera una filtración, te avisamos **dentro de 48 horas**.

## Tus derechos

En cualquier momento, sin justificar nada y sin costo, puedes:

| Derecho | Cómo se hace |
|---|---|
| **Pausar** la recolección unos días | Un botón en la app |
| **Retirarte** del estudio | Un botón en la app. Deja de recoger y borramos lo tuyo |
| **Pedir una copia** de lo que tenemos de ti | Un botón en la app, o escribiéndonos |
| **Corregir** tu perfil si te equivocaste | Escribiéndonos |
| **Quitar un solo tipo de dato** (p. ej. la ubicación, y dejar el resto) | En la pantalla de privacidad de la app. Dejamos de recogerlo desde ese momento; lo recogido hasta entonces se conserva. Para borrarlo todo, usa **Retirarte** |

Retirarte no afecta tu nota, tu relación con el curso ni nada más. Si crees que no respetamos estos derechos, puedes reclamar ante la **Autoridad Nacional de Protección de Datos Personales** del Ministerio de Justicia.

## Sobre los simulacros (solo si aceptas esta parte)

Para poder probar si el sistema funciona, necesitamos ejemplos de un celular usado por otra persona. Si aceptas:

1. **Tú estás presente todo el tiempo.** Tú activas el «modo simulacro» en la app y tú lo desactivas.
2. Otra persona del estudio toma tu celular y abre un par de aplicaciones, **incluida una de banca, solo hasta la pantalla de inicio de sesión**.
3. **Nunca se inicia sesión. Nunca se hace ninguna operación. Nadie ve tus contraseñas ni tu dinero.**
4. Se hace en un lugar seguro y de día. Nunca en la calle de noche ni en zonas de riesgo. No se simula ningún tipo de violencia.

Puedes aceptar el estudio y **rechazar** los simulacros. Son cosas separadas.

Si después te invitamos a probar el launcher de ContextApp, será voluntario y con un consentimiento aparte.

---

## Tu consentimiento

Marca **solo** lo que aceptas. Puedes aceptar unas cosas y no otras, y la app funciona igual con lo que marques.

| | Acepto que se recoja | |
|---|---|---|
| ☐ | **Uso de aplicaciones** — tipo de app, cuándo y cuánto tiempo | *(sin esto no se puede participar)* |
| ☐ | **Ubicación aproximada** | |
| ☐ | **Estado de movimiento** — quieto, caminando, en vehículo | |
| ☐ | **Mi perfil** — rango de edad, estado civil, **rango de ingresos** y ocupación | |
| ☐ | **Participar en los simulacros** descritos arriba | |

Declaro que:

- Tengo **18 años o más**.
- El celular es **mío y de uso personal**: no lo comparto con otra persona.
- Leí este documento, entendí qué se recoge y qué no, y **sé que se construye un perfil de mi comportamiento**.
- Me explicaron que puedo retirarme cuando quiera, sin dar motivos.
- Me quedo con una copia de esta hoja.

<br>

| Participante | Equipo |
|---|---|
| Nombre: ............................................ | Nombre: ............................................ |
| Firma: ............................................... | Firma: ............................................... |
| Fecha: ...... / ...... / 2026 | Código asignado: `P......` |

<br>

---

<sub>Tratamiento de datos personales conforme a la **Ley N.° 29733** y su Reglamento, el **D.S. N.° 016-2024-JUS**. La base legal es tu consentimiento (arts. 5 y 13 de la Ley). El detalle técnico de qué se recoge y cómo se protege está en el repositorio del proyecto, a disposición de quien lo pida.</sub>
