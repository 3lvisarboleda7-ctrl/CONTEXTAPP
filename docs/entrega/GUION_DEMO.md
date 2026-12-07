# Guion de la demo: los dos casos

**Para:** la presentación final del 08/12. **Expone:** Steven. **Duración:** 4 a 5 minutos.
**Pedido del profesor (demo del 01/12):** mostrar qué decide ContextApp después del desbloqueo, qué evidencia respalda esa decisión y cómo sigue funcionando cuando cambian los hábitos del dueño.

---

## Antes de la presentación (el 07/12 y el mismo 08/12)

1. **App:** en ContextApp Dev → Estado, comprobar que la compilación sea la más reciente.
2. **Modelo final:** comprobar que el launcher bajó el modelo final publicado el 07/12. En Ajustes del launcher (mantener presionado el fondo y poner el PIN), el estado debe decir **«Protección activa»**. Si dice «En observación» (la sombra: Steven no salió de ella, sus días tuvieron 27 %, 18 % y 15 % de PIN y hacía falta uno con 10 % o menos), la demo va con el plan B, y se dice con naturalidad: «mi modelo todavía está en observación, así que fuerzo el nivel para mostrarlo».
3. **Nivel:** en Ajustes, **Pruebas: forzar nivel → Lo que diga el modelo**.
4. **Pantalla de inicio:** **ContextApp Dev · Inicio**.
5. **Celular cargado** y con la pantalla duplicada en el proyector.
6. **Un voluntario:** un compañero que haga de «tercero».
7. **App crítica de la demo:** comprobar que **Gmail** está entre tus críticas. Si no, usar Yape o el banco, y cambiar el nombre en el guion.
8. **Ubicación activada** y el celular junto a una ventana unos minutos antes: sin un punto de GPS reciente, el modelo te puede desconocer a ti mismo (ver preguntas).
9. **Cerrar los juegos y las apps pesadas** antes de empezar, para que Android no cierre el launcher por falta de memoria (#235).
10. **Reiniciar el celular la mañana del 08/12** (M21). El launcher no devuelve toda la memoria que reserva en cada sincronización: tras unas 33 h con el proceso vivo deja de abrir apps y Android lo cierra. Después de reiniciar, comprobar que el inicio carga y que una app crítica abre.

---

## Introducción (30 segundos)

> «El bloqueo de pantalla de Android es de todo o nada: una vez que alguien desbloquea el celular, todo queda a la vista, aunque lo haya desbloqueado obligándote. ContextApp agrega una segunda capa: el launcher, la pantalla de inicio, decide **antes de abrir una app crítica** si el uso se parece al del dueño. Voy a mostrar dos casos.»

---

## Caso 1: un tercero ya desbloqueó el celular y abre el correo (2 minutos)

**Qué se muestra:** cuándo interviene ContextApp, qué hace y cuánto tarda.

| Paso | Quién | Qué se hace | Qué decir |
|---|---|---|---|
| 1 | Steven | Desbloquea el celular y se lo entrega al «tercero» | «Supongamos que alguien ya tiene mi celular desbloqueado.» |
| 2 | Tercero | Abre el cajón (desliza hacia arriba) y toca **Gmail** | «No hay ninguna señal de qué apps son críticas: todas se ven iguales. Así nadie sabe qué está protegido.» |
| 3 | — | El launcher evalúa la apertura | «Al tocar el ícono, el launcher calcula las 49 variables de este momento y corre **mi** modelo, **dentro del celular**, sin consultar al servidor. Tarda unos milisegundos: en la prueba de campo, la mediana fue de **13 ms** en 241 aperturas, y la más lenta, 89 ms. Un parpadeo dura 100.» |
| 4 | — | Según el nivel: **abre**, **pide el PIN** o **oculta las críticas** | Explicar lo que pasó (ver abajo) |
| 5 | Tercero | Intenta poner un PIN cualquiera | «El PIN es del launcher, no del celular. Sin él, no entra.» |

**Qué decir según lo que pase:**

- **Pide el PIN (nivel medio):** «El uso no se parecía al mío: la hora, el orden en que se abrió y el lugar no encajan con mi historial. Por eso pide un PIN adicional.»
- **Oculta las críticas (nivel alto):** «El riesgo era alto: desaparecieron del cajón **todas** las apps críticas, no solo el correo, también el banco y Yape. Ni siquiera aparecen en el buscador.»
- **Abre (nivel bajo):** «Aquí el modelo no vio nada raro: estamos en un lugar y a una hora en que yo uso el celular, y el modelo no puede distinguir quién lo tiene en la mano solo por eso. Es el escenario C del estudio, una persona cercana en el mismo lugar, que declaramos como limitación.» Después, pasar al plan B para mostrar el PIN.
- **No pasa nada visible** (ni abre ni pide PIN): volver al inicio y tocar de nuevo. Android pudo cerrar el launcher por falta de memoria: es la fuga M21, y el cierre del 04/12 (#235) tuvo el mismo mensaje. Por eso se reinicia el celular esa mañana.

---

## Caso 2: el dueño en un lugar nuevo (1,5 minutos)

**Qué se muestra:** que el sistema no castiga al dueño por cambiar de rutina y que se adapta.

En clase no podemos ir a otro lugar, así que este caso se **explica** y, si hace falta, se muestra con el plan B.

> «Ahora el caso contrario: **soy yo** y voy por primera vez a otro supermercado. El lugar es nuevo, pero la hora, la app y mi forma de usar el celular siguen siendo las mías. El modelo pesa todas las señales a la vez: un lugar nuevo no basta para bloquearme.»

| Paso | Qué pasa | Qué decir |
|---|---|---|
| 1 | Si aun así pide el PIN | «Lo ingreso. Es una molestia pequeña: está pensada para que ocurra en pocas de mis aperturas.» |
| 2 | Aparece **«¿Fuiste tú?»** | «Respondo **Fui yo**. Esa respuesta viaja al servidor como `riesgo.confirmado`.» |
| 3 | Si las críticas estaban ocultas | «El mismo PIN las muestra hasta que salgo del launcher.» |
| 4 | Adaptación | «Las aperturas que confirmo pasan a mi historial. Si el PIN aparece en más del 10 % de mis aperturas críticas 3 días seguidos, el sistema detecta que cambiaron mis hábitos y propone umbrales nuevos con mis "Fui yo" de los últimos 30 días. El equipo los revisa y los publica: el modelo no cambia solo, sin control.» |

---

## Plan B: niveles forzados (si el modelo no muestra lo que queremos)

> «Para mostrar los dos comportamientos de forma reproducible, voy a activar un **nivel forzado de prueba**. Es una opción solo para la demostración: no cuenta como evaluación del modelo.»

1. Mantener presionado el fondo → PIN → **Pruebas: forzar nivel → Medio: pedir PIN**. Tocar Gmail: pide el PIN.
2. **Alto: ocultar las críticas**. Volver al inicio y abrir el cajón: las críticas desaparecieron, también del buscador.
3. **Al terminar, volver a «Lo que diga el modelo».**

---

## Cierre (30 segundos)

> «En resumen: ContextApp interviene **antes** de abrir una app crítica, decide con un modelo propio de cada persona que corre en el celular en milisegundos, y cuando se equivoca con el dueño, este lo corrige con su PIN y "Fui yo". Si se equivoca seguido, el sistema propone umbrales nuevos y el equipo los revisa antes de publicarlos.»

---

## Preguntas que pueden hacer en la demo

**¿Por qué no bloquea la app del banco directamente?**
Una app normal de Android no puede bloquear ni modificar otras apps. Lo único legítimo es lo que hace un launcher: decidir qué íconos muestra y pedir su propio PIN.

**¿Y si el ladrón usa la pantalla de inicio del fabricante?**
Es una limitación del prototipo: el launcher protege mientras es la pantalla de inicio. Cambiarla pide entrar a Ajustes de Android, y en el estudio el launcher solo lo usan el equipo y voluntarios.

**¿Necesita internet para decidir?**
No. El modelo y los umbrales ya están en el celular; el servidor solo recibe el registro de la decisión después.

**¿Qué tan seguido le pide el PIN al dueño?**
Los umbrales salen de los puntajes del propio dueño en sus días de validación (desde el 01/12, P92 y P95 de sus aperturas críticas), así que el PIN está pensado para una parte pequeña de sus aperturas. En la prueba de campo fue más de lo previsto: **16,2 %** de las aperturas de los tres dueños (IC 95 %: 12,1–21,4 %). Con la protección activa se pidieron 5 PIN: 3 respondieron «Fui yo» y ninguno «No fui yo». Es una muestra chica (3 personas, 241 aperturas), y bajar esa cifra es justo para lo que está la recalibración.

**¿Cuánta batería gasta?**
Medido en mi celular durante 8 horas: unos 1,2 mAh por hora, alrededor del **0,6 % de la batería al día**. La pantalla de inicio gasta pantalla como cualquier launcher, pero eso no es un costo extra.

**¿Qué pasa si no hay GPS?**
El modelo pierde una de sus señales y se vuelve más estricto. En mi celular, de 13 aperturas medidas por cable, las 2 que no tenían un punto de ubicación reciente fueron justo las 2 de riesgo alto. Es una limitación real, y a la vez muestra que la ubicación pesa en el modelo, que es lo que pregunta la hipótesis H1.

**¿El modelo aprende solo con el uso?**
No del todo, a propósito. El servicio de adaptación detecta si el PIN pasa del 10 % 3 días seguidos y propone umbrales nuevos con los «Fui yo»; una persona los revisa y los publica. Así un impostor no puede «enseñarle» al modelo con su propio uso. En la prueba de campo, el juicio detectó a 1 de 3 (a mí: 27 %, 18 % y 15 % de PIN), y fue una falsa alarma: no cambié de hábitos, mi modelo anterior pedía el PIN demasiado (M16). Por eso la revisión humana antes de publicar.

**¿Dónde está la app ContextApp?**
No aparece en el cajón, a propósito: un tercero no debe saber que hay protección. El dueño entra manteniendo presionado el fondo y poniendo su PIN.

**¿Y si es alguien cercano, en mi casa?**
Es el escenario C: mismo lugar, hábitos parecidos. La detección es baja y lo declaramos como limitación.

---

## Cifras de la prueba de campo (resumen de Elvis del 06/12, #241)

- [x] Evaluaciones de la prueba de campo (29/11–05/12): 241 en total; Elvis 38, Steven 193 y Juan 10 (#241)
- [x] Tasa de PIN real del dueño (FRR): 16,2 % en total; Elvis 13,2 %, Steven 17,6 % y Juan 0 %
- [x] Protección activa: Elvis desde el 29/11 y Juan desde el 04/12; Steven siguió en sombra
- [x] Juicio de hábitos (al 05/12): detectó a 1 de 3, Steven, y fue una falsa alarma por el FRR de su modelo anterior (M16)
- [x] Modelo final en el launcher de Steven: `2026-12-06-ltm-a73c44b`, comprobado el 07/12 (3 a 6 ms por evaluación)
- [x] Latencia de la prueba de campo: mediana de 13 ms, P95 de 58 ms y máximo de 89 ms en 241 aperturas. En el celular de Steven, 13, 59 y 89 ms en 193
- [x] Batería atribuible a ContextApp: ≈ 0,6 % al día (`docs/entrega/MEDICIONES_CELULAR.md`)
