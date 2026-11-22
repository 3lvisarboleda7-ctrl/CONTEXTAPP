# Consentimiento informado — Prueba del launcher de ContextApp

**BORRADOR EDITABLE, versión provisional `launcher-2026-12`** · Universidad Nacional de Ingeniería, Facultad de Ingeniería Industrial y de Sistemas
Curso *Desarrollo Adaptativo e Integración con Software*

> **Para el equipo, no para el voluntario.** Esta nota se borra al pasarlo a PDF.
>
> - Es un documento **aparte** del [consentimiento del estudio](CONSENTIMIENTO.md) (decisión C, 06/11): no se puede tocar ese, que es el que firmaron los participantes.
> - Lo que está entre corchetes, como **[POR CONFIRMAR]**, falta decidirlo. Antes de imprimirlo: revisarlo los tres, validarlo con el profesor y sacar esta nota.
> - Se basa en lo acordado en #66 y en las decisiones J y K de [PENDIENTES](PENDIENTES.md#decisiones): prueba en dev, día 1 en sombra, días 2 a 5 activo si la tasa de PIN no pasa del 10 %, botón de pausa.

---

## Qué es esto

Ya participaste en el estudio de ContextApp, y con tus datos se entrenó un modelo que aprendió **cómo usas tu celular**: a qué hora, en qué lugares y qué tipo de apps abres. Ahora te invitamos a **probar ese modelo en tu propio celular durante 5 días**, con el *launcher* de ContextApp: una pantalla de inicio que protege tus apps de banca y billeteras cuando el uso no se parece al tuyo.

**Participar es voluntario y aparte del estudio.** Puedes decir que no sin ninguna consecuencia, y tus datos del estudio no cambian si dices que no.

## Quiénes somos

Elvis Arboleda, Steven Cadillo y Juan Medina, estudiantes de la FIIS–UNI.
Responsables del tratamiento de datos: **Elvis Arboleda, Steven Cadillo y Juan Medina (FIIS–UNI)**.
Para cualquier cosa: **elvis.arboleda.t@uni.pe**, **steven.cadillo.s@uni.pe**, **juan.medina.l@uni.pe**.

## Qué hace el launcher

Cada vez que abres una **app crítica** (banca, billeteras, pagos y las que tú marcaste), el launcher calcula, **dentro de tu celular**, si ese uso se parece al tuyo. Según el resultado:

| Nivel | Qué pasa |
|---|---|
| Bajo | La app se abre normal |
| Medio | Te pide el **PIN del launcher**: un código propio, distinto del de tu celular y del de tu banco |
| Alto | Las apps críticas quedan **ocultas** hasta que ingreses ese PIN |

Las apps que no son críticas se abren siempre, sin pasar por el modelo.

El modelo se equivoca a veces. Está ajustado para que **a ti** te pida el PIN en pocas ocasiones: en nuestras mediciones, alrededor de una vez al día como máximo. Después de un PIN correcto puedes tocar **«Fui yo»**, y esa apertura se cuenta como tuya.

## Cómo será la prueba

1. **Del [POR CONFIRMAR: 15 al 19] de diciembre de 2026, 5 días.** Instalamos el launcher contigo.
2. **El día 1, solo observa.** El launcher calcula y anota lo que habría hecho, pero no te pide nada. Sirve para comprobar que no te va a molestar más de la cuenta.
3. **Desde el día 2, protege**, siempre que el día 1 haya pedido el PIN en el 10 % de tus aperturas de apps críticas o menos. Si pasó de eso, sigue solo observando y ajustamos el modelo.
4. **Dos botones, que puedes usar cuando quieras, sin explicar por qué:**
   - **«Pausar protección»:** el launcher sigue anotando lo que habría hecho, pero no te pide nada.
   - **«Voy a prestar el celular»:** mientras lo tiene otra persona, el launcher no calcula ni anota nada, para no guardar datos de alguien que no firmó este documento.

   Los dos terminan solos a la medianoche, o antes si los quitas.

## Qué se registra

Por cada vez que abres una **app crítica**:

| Dato | Para qué |
|---|---|
| El resultado del modelo (un número), el nivel y lo que hizo el launcher | Medir cuántas veces te pidió el PIN sin necesidad |
| Si estaba protegiendo, solo observando o en pausa | Separar los días de prueba |
| El **tipo** de app (banca, billetera…), no su nombre | Ver si alguna categoría da más errores |
| Si estabas quieto, caminando o en vehículo | Lo mismo |
| Cuánto tardó el cálculo | Comprobar que no hace lento el celular |
| Tu ubicación aproximada, **solo si en el estudio aceptaste la ubicación** | Ver si los errores dependen del lugar |
| Tu respuesta a «Fui yo» | Corregir el modelo con tus propias respuestas |

Mientras el celular está prestado no se registra nada.

También medimos el **consumo de batería** del launcher.

## Qué NO se registra

- **No** el contenido de ninguna app, ni tus mensajes, fotos o correos.
- **No** tus contraseñas ni el PIN del launcher. El PIN se guarda solo en tu celular.
- **No** tus movimientos de dinero ni tus saldos: la protección actúa **antes** de abrir la app.
- **No** se abre, se usa ni se inicia sesión en ninguna de tus apps.

## Dónde se guarda y cuánto tiempo

- La prueba usa el **proyecto de pruebas de ContextApp** («ContextApp Dev»), separado de la base del estudio. Allí se copia **tu modelo**, que es un archivo con números, no tus datos, y se guardan los registros de la tabla anterior.
- Esos registros se borran **[POR CONFIRMAR: a más tardar el 31 de diciembre de 2026]**, salvo los resultados agregados, que no permiten identificarte.
- La ubicación, si la hay, se guarda redondeada como en el estudio.

## Cómo volver a tu pantalla de inicio de siempre

En cualquier momento, sin avisarnos: **Ajustes → Aplicaciones → Aplicaciones predeterminadas → Aplicación de inicio**, y eliges la que usabas antes. Con eso el launcher deja de proteger. Después puedes desinstalar **ContextApp Dev**; la app del estudio no se toca.

Si **olvidas el PIN del launcher**: **[POR CONFIRMAR con Steven: cómo se recupera, o si basta con cambiar la app de inicio]**. Tus apps de banca **nunca quedan bloqueadas para siempre**: cambiando la pantalla de inicio vuelven a estar a la vista.

## Tus derechos

Igual que en el estudio: puedes **pausar**, **retirarte** de la prueba (borramos sus registros), **pedir una copia** o **reclamar** ante la Autoridad Nacional de Protección de Datos Personales. Retirarte de la prueba no te retira del estudio, salvo que lo pidas.

---

## Tu consentimiento

| | Acepto | |
|---|---|---|
| ☐ | **Usar el launcher de ContextApp durante 5 días**, con el día 1 solo observando | *(sin esto no se puede participar)* |
| ☐ | Que se **registre**, por cada apertura de una app crítica, lo descrito en «Qué se registra» | *(sin esto no se puede participar)* |
| ☐ | Que se registre mi **ubicación aproximada** en esas aperturas *(solo si la acepté en el estudio)* | |

Declaro que:

- Tengo **18 años o más** y participé en el estudio de ContextApp.
- Sé que el launcher puede pedirme un PIN u ocultar mis apps críticas, y sé **cómo volver a mi pantalla de inicio** de siempre.
- Me explicaron que puedo pausar o dejar la prueba cuando quiera, sin dar motivos.
- Me quedo con una copia de esta hoja.

<br>

| Voluntario | Equipo |
|---|---|
| Nombre: ............................................ | Nombre: ............................................ |
| Firma: ............................................... | Firma: ............................................... |
| Fecha: ...... / ...... / 2026 | Código: `P......` |

<br>

---

<sub>Tratamiento de datos personales conforme a la **Ley N.° 29733** y su Reglamento, el **D.S. N.° 016-2024-JUS**. La base legal es tu consentimiento (arts. 5 y 13 de la Ley).</sub>
