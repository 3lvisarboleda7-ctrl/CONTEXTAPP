# 0005. Identificar a los participantes con UUID aleatorio y código, no con el IMEI

- **Estado:** Aceptada
- **Fecha:** 2026-10-11
- **Autor:** Elvis Arboleda

## Contexto

En la revisión del 06/10/2026 el profesor pidió que cada participante tuviera un identificador anónimo y sugirió el **IMEI** del celular. El requisito de fondo —identificar a cada persona sin guardar su nombre— es correcto y el proyecto lo necesita, porque todo el análisis es por participante. El medio propuesto no se puede usar.

## Decisión

Cada participante se identifica con dos cosas:

1. **UUID aleatorio** de Supabase Auth (`auth.uid()`), que es lo único que viaja en los eventos como `subject`.
2. **Código de participante** (`P01`, `P02`…) para hablar de él en el informe, en las tablas y entre el equipo.

La correspondencia `código ↔ contacto` se guarda **fuera de Supabase**, en una hoja a la que solo accede el equipo, y no entra al repositorio. El IMEI no se lee, no se guarda y se dice explícitamente en el consentimiento que no se recoge.

## Alternativas consideradas

- **IMEI.** Dos motivos independientes, cada uno suficiente:
  1. **No es técnicamente posible.** Desde Android 10, `getImei()` lanza `SecurityException` para cualquier app que no sea del sistema o el operador; `READ_PRIVILEGED_PHONE_STATE` no se concede a apps normales (*Privacy changes in Android 10*). La APK apunta a Android 10+, así que no habría forma de obtenerlo en ningún celular del estudio.
  2. **No sería anónimo.** El IMEI es un identificador permanente del aparato, no reasignable ni revocable. Cruzado con la ubicación que sí se recoge, permite reidentificar a la persona (Mayrhofer et al., amenaza T.D1). Bajo la Ley 29733 sería un dato personal, no un seudónimo, y arrastraría al resto del dataset.
- **ANDROID_ID (`Settings.Secure.ANDROID_ID`):** legible, pero desde Android 8 es por app y por usuario, así que no aporta nada que el UUID de Auth no dé, y sigue siendo un identificador del aparato.
- **Solo el código `P01`, sin UUID:** el servidor necesita una identidad verificable para RLS. Sin ella, cualquier participante podría publicar eventos a nombre de otro.

## Consecuencias

- `fn_publicar_evento` toma la identidad de `auth.uid()` y rechaza un `subject` ajeno: la identidad no la decide el celular.
- Si un participante reinstala la app y entra con su misma cuenta, conserva su UUID y su historial. Si se perdiera la cuenta, sus datos anteriores quedarían huérfanos; por eso el equipo guarda la correspondencia con el código.
- Un mismo participante en dos celulares contaría como dos. Se evita con el criterio de inclusión: celular propio y de uso personal ([PLAN §6.1](../PLAN.md#61-muestra)).
- Hay que presentar y defender este cambio ante el profesor; la respuesta de 30 segundos está en [PLAN §14.2](../PLAN.md#142-qué-responder-en-los-dos-puntos-sensibles).

## Fuentes

- Android Developers, *Privacy changes in Android 10* — restricción de identificadores no reasignables.
- Android Developers, *Best practices for unique identifiers*.
- Mayrhofer, R. et al. The Android platform security model. *ACM TOPS* (2021); arXiv:1904.05572v3 — amenaza T.D1.
- Ley N.° 29733 y D.S. 016-2024-JUS — datos personales y seudonimización.
- [PLAN §7.3](../PLAN.md#73-por-qué-no-se-usa-el-imei).
