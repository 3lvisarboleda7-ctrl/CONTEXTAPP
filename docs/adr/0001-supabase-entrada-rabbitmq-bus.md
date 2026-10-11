# 0001. Supabase como entrada del celular y RabbitMQ como bus entre servicios

- **Estado:** Aceptada. Sin cambios en la v2
- **Fecha:** 2026-10-03 · revisada el 2026-10-11
- **Autor:** Elvis Arboleda

## Contexto

El curso exige una arquitectura orientada a eventos entre servicios. Los celulares capturan datos en cualquier punto de Lima, pero los servicios corren en una PC del equipo que no siempre está encendida ni es alcanzable desde internet. El proyecto anterior ya validó Supabase (Auth, RLS, RPC, Realtime) como autoridad.

## Decisión

El celular solo habla con Supabase: publica eventos con `fn_publicar_evento` (que valida identidad y consentimiento) en la tabla outbox `eventos_entrada`, y recibe de vuelta por Realtime lo que necesita (en la v2, su modelo y sus umbrales). Un relay en la PC lleva el outbox a RabbitMQ (exchange *topic* `contextapp.eventos`) y escribe los resultados de vuelta en Supabase.

## Alternativas consideradas

- Exponer RabbitMQ al celular: obliga a abrir la PC a internet y a repartir credenciales del bus.
- Solo Supabase, sin bus: no cumple la arquitectura orientada a eventos entre servicios.

## Consecuencias

- La PC solo hace conexiones de salida; el celular nunca conoce RabbitMQ.
- Entrega al menos una vez: los consumidores deben ser idempotentes.
- Con la PC apagada no se procesa nada en el servidor; el celular acumula en su buffer y, en la v2, el launcher sigue evaluando con el modelo ONNX que ya tiene descargado.
- El relay se conecta a Postgres de Supabase por el pooler en modo sesión (IPv4, admite `LISTEN`). `NOTIFY` solo despierta al relay: el relay debe leer las filas pendientes al arrancar.

## Fuentes

- Richardson, *Transactional Outbox* e *Idempotent Consumer* (microservices.io).
- Documentación de RabbitMQ: *Quorum Queues*, *Dead Letter Exchanges*.
- Sesión 3.1 del curso.
