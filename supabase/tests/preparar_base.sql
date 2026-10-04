-- ============================================================================
-- Iguala la base de pruebas a los proyectos de Supabase. Se aplica antes que
-- las migraciones (ver ejecutar.sh).
--
-- Los proyectos se crearon sin "Automatically expose new tables". Con eso, lo
-- que postgres crea en public NO da permisos a anon, authenticated ni
-- service_role: ni SELECT/INSERT/UPDATE/DELETE en tablas, ni uso de
-- secuencias, ni EXECUTE en funciones. La imagen supabase/postgres sí los da,
-- y sin esto una migración a la que le falte un GRANT pasaría aquí y fallaría
-- en la nube.
--
-- Verificado contra pg_default_acl del proyecto real el 2026-10-03.
-- ============================================================================

alter default privileges for role postgres in schema public
  revoke select, insert, update, delete on tables from anon, authenticated, service_role;

alter default privileges for role postgres in schema public
  revoke all on sequences from anon, authenticated, service_role;

alter default privileges for role postgres in schema public
  revoke execute on functions from anon, authenticated, service_role;
