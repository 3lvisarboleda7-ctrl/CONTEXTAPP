# ContextApp: guía de instalación y uso inicial

Para los participantes de la recolección: 30 días desde tu primer envío de datos, a más tardar hasta el 15/12/2026. La app te muestra tu último día y, al llegar, deja de recoger datos sola. Basada en las 15 capturas de Juan en un **TECNO KJ5 / Android 13** con la versión de prueba: [PDF con los pasos y las capturas](entrega/GUIA_INSTALACION_PILOTO.pdf). En esas capturas la app se llama «ContextApp Dev» y lleva una cinta «DEV»; la de los participantes se llama **ContextApp**, sin cinta, y los pasos son los mismos.

## Antes de comenzar

Descarga e instala la APK desde el QR de la clase o desde este [enlace (arm64)](https://yjzbktkovfjwdsxdmhst.supabase.co/storage/v1/object/public/apk/recoleccion/ultima/ContextApp-recoleccion-arm64-v8a.apk). Ten a mano el correo y la contraseña que te dio el equipo. En los ajustes del teléfono, la app aparece como **ContextApp**.

Si Android avisa que la app es de origen desconocido, permite instalar desde el navegador que usaste para descargarla.

**Equipo:** para probar con la versión dev, la APK está en [este enlace](https://lkuetwpkobgjukeekkyq.supabase.co/storage/v1/object/public/apk/main/ultima/ContextApp-main-arm64-v8a.apk), con cuentas de `contextapp-dev`, y la app se llama **ContextApp Dev**.

## 1. Ingresar

Introduce el correo y la contraseña de la tarjeta que te dio el equipo. Pulsa **Ingresar**.

## 2. Leer y elegir el consentimiento

Lee el texto y desliza para ver las opciones. Marca únicamente los datos que aceptas compartir. El uso de aplicaciones es necesario para participar; ubicación, movimiento, perfil y simulacros son opcionales.

Si estás de acuerdo, marca la declaración y pulsa **Aceptar**. Si aceptas Mi perfil, completa el formulario y pulsa **Enviar perfil**; puedes elegir «prefiero no responder».

## 3. Activar el acceso de uso

En la pantalla del acceso a datos de uso, pulsa **Abrir Ajustes**. Busca **ContextApp**, activa **Permitir acceso de uso** y vuelve a la app con el botón Atrás.

## 4. Permitir ubicación, si la autorizaste

Pulsa **Permitir** y elige **Mientras la app está en uso**. Después, en Ajustes, selecciona **Permitir todo el tiempo**. Activa la ubicación del teléfono y regresa a ContextApp. **Ahora no** permite continuar dejando ese permiso pendiente.

## 5. Permitir movimiento, si lo autorizaste

Pulsa **Permitir**, acepta el permiso de **Actividad física** y vuelve a la app. También puedes dejarlo pendiente con **Ahora no**.

## 6. Ajustar la batería

En información de **ContextApp > Uso de la batería**, selecciona **Sin restricciones**.

Si Estado muestra **La optimización de batería está activa**, pulsa **Ajustes**. En **Optimización de la batería**, selecciona **Todas las aplicaciones**, busca **ContextApp**, marca **No optimizado** y pulsa **Hecho**. Son dos ajustes distintos.

## 7. Desactivar la pausa por desuso

En información de la app, busca **Configuración de apps sin usar**. Desactiva **Pausar actividad en la app si no se usa** y vuelve a ContextApp.

## Variaciones por marca

Los pasos 3 a 7 cambian de nombre según el fabricante, y Xiaomi agrega uno más. Esta sección reúne lo ya confirmado; se completa marca por marca durante la recolección.

**Motorola Edge 50, Android 16** (confirmado, issue #28):

- **Paso 3:** ContextApp → **«Permitir acceso al uso»** → volver con Atrás. La app lo detecta sola al volver.
- **Pasos 4 y 5:** igual que arriba. Para movimiento, Android pide aceptar **«Actividad física»**.
- **Paso 6:** en **«Uso de batería de las apps»** (lista larga), tocar la **lupa** y escribir **ContextApp**. **No tocar «Forzar detención»**: cancela la captura. Activar **«Permitir uso en segundo plano»** tocando el **texto** (no solo el interruptor) y elegir **«Sin restricciones»**, no «Optimizada».
- **Paso 7:** en **«Información de la aplicación»**, bajar hasta el final, a **«Ajustes de aplicaciones sin usar»**, y desactivar **«Administrar la app si no se usa»**. No tocar «Archivar» ni «Forzar detención».

**Xiaomi Redmi 9, MIUI 13, Android 12** (confirmado el 27/10):

- **Instalar:** si el navegador no abre la APK, búscala en la app **Archivos** → **Download** y tócala. MIUI pide **«Permitir desde esta fuente»** la primera vez.
- **Pasos 3 a 5:** igual que arriba.
- **Paso 6:** en **«Info. de la aplicación»** → **«Batería»**, elegir **«Sin restricciones»**.
- **Paso 7:** en la misma **«Info. de la aplicación»**, desactivar **«Pausar la actividad de la aplicación si no se utiliza»**.
- **Paso extra, solo Xiaomi:** activar **«Autoencendido en segundo plano»** para ContextApp. Viene apagado y la app no lo detecta: sin él, la captura se detiene al reiniciar el celular. Para encontrarlo, en **Ajustes** toca la lupa, escribe **«Autoencendido»**, busca **ContextApp** en la lista y activa su interruptor.

**Samsung, Huawei:** se anotan durante la recolección. Si algún nombre no coincide, avisa al equipo.

**En cualquier marca:** nunca toques **«Forzar detención»** en ContextApp: detiene la captura hasta que vuelvas a abrir la app.

## 8. Marcar tus apps críticas

Una app crítica es la que te preocuparía que otra persona abra en tu celular. Los bancos y billeteras de nuestra lista ya vienen marcados.

1. Toca el **escudo** (arriba a la derecha) para abrir **Privacidad**.
2. Pulsa **Marcar mis apps críticas**.
3. Marca las que te importen: correo, fotos, redes, mensajes, trabajo. Usa **Buscar una app** si la lista es larga. El visto aparece al tocar y se guarda solo.

Hazlo el primer día: la marca vale para lo que se registre desde ese momento, no para lo anterior. La lista de tus apps no sale del celular; de las que marques, el servidor solo guarda el nombre de las que están en nuestra lista pública.

## 9. Comprobar que ya está recolectando

La captura comienza sola al terminar los pasos anteriores; no hay que pulsar nada. (En la versión dev del equipo comienza en pausa y se activa con **Reanudar**.)

1. Abre ContextApp y desliza hacia abajo para actualizar.
2. Arriba debe decir **Capturando** y **Todo en verde**. Si dice **Hay algo que revisar**, cada punto rojo tiene abajo un enlace que te lleva directo al ajuste que falta.
3. Usa el teléfono un rato. Si Estado muestra registros pendientes, pulsa **Enviar** con internet y comprueba que aparezca **Último envío: hace un momento**. Un indicador verde con «Todavía no se envió nada» no confirma un envío.

Listo: desde aquí no necesitas abrir la app. Usa tu celular como siempre.

## 10. Actualizaciones y cierre de sesión

- **Si aparece «Hay una versión nueva»**, pulsa **Actualizar**. Se descarga en el navegador; al terminar, ábrela e instálala **encima**. **No desinstales** ContextApp: perderías los registros que aún no se enviaron. Al actualizar no se pierde nada y la captura sigue sola.
- **Si la app te pide ingresar otra vez**, usa la misma tarjeta. Mientras tanto la app sigue registrando y guarda todo en el celular; al ingresar, pulsa **Enviar**.
- **Una cuenta, un celular:** no ingreses con tu tarjeta en otro teléfono, ni con la de otra persona en el tuyo.

## 11. Pausar y retomar cuando quieras

Toca el escudo para abrir **Privacidad**. En **Captura**, desactiva el interruptor y comprueba que diga **En pausa**. Al volver a Estado aparecerá **La captura está en pausa**.

Para retomar, activa el interruptor en Privacidad o pulsa **Reanudar** en Estado. La pausa detiene registros nuevos; los registros que ya estaban guardados pueden enviarse.

## 12. Comprobar que la app no puede leer tus mensajes ni tus fotos

ContextApp no viene de Play Store, así que es razonable preguntarse si es un virus. Puedes comprobarlo tú mismo en tu celular, sin confiar en nuestra palabra:

1. Abre **Ajustes → Aplicaciones → ContextApp → Permisos**.
2. Android solo muestra los permisos que la app pide. En ContextApp verás como mucho **Ubicación** y **Actividad física**, y solo si los aceptaste en el consentimiento.
3. **No aparecen** SMS, Contactos, Cámara, Micrófono, Teléfono ni Archivos y multimedia: la app no los pide y Android no se los puede dar. Son los que usan las apps maliciosas para robar cuentas bancarias.
4. Abre **Ajustes → Accesibilidad**. ContextApp **no aparece** entre los servicios instalados: no puede leer ni tocar lo que ves en la pantalla.

El **Acceso a datos de uso** del paso 3 está en otra pantalla (**Acceso especial**) y solo deja saber qué app se abrió y cuánto tiempo, no lo que haces dentro de ella. La lista de permisos de la app está fija desde el inicio del estudio: una actualización no puede agregar uno nuevo sin pedirte otra vez el consentimiento.

## 13. Ver lo que el servidor tiene de ti

En cualquier momento puedes pedir una copia de lo que el servidor guarda a tu nombre:

1. En ContextApp, toca el **escudo** (arriba a la derecha) para abrir **Privacidad**.
2. Pulsa **Ver una copia de mis datos en la nube**.
3. Verás tu código de participante y el modelo de tu celular, tu perfil, tus consentimientos (con la fecha de cada cambio), las apps que marcaste como críticas, tus ubicaciones (redondeadas a unos 110 metros) y cuántos eventos de cada tipo llegaron en los últimos días.
4. Con **Copiar** puedes guardarla o enviárnosla si tienes dudas.

No aparece tu nombre ni tu correo personal: en el estudio eres un código. En la misma pantalla de Privacidad puedes pausar la captura, quitar un tipo de dato o retirarte del estudio, sin dar explicaciones.
