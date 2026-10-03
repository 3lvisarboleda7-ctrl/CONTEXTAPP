-- Se ejecuta una sola vez, al crear el volumen de postgres-servicios.
-- Fase 1: una base compartida, pero cada servicio escribe SOLO en su esquema.
-- Así la Fase 2 (una base por servicio) es mover un esquema, no reescribir código.
CREATE SCHEMA IF NOT EXISTS contexto;
CREATE SCHEMA IF NOT EXISTS prediccion;
CREATE SCHEMA IF NOT EXISTS recomendaciones;
CREATE SCHEMA IF NOT EXISTS historial;
