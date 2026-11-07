-- ============================================================================
-- 0016 · La copia de la app avisa lo que no incluye
--
-- Desde el plan 2.2 (PLAN §8.5), usos, sesiones, movimiento y estado del celular
-- viven en la PC, y fn_exportar_datos solo alcanza lo que está en Supabase. El
-- consentimiento promete una copia de todo, «un botón en la app, o
-- escribiéndonos». La copia completa la arma el equipo en la PC
-- (backend/ingesta/ingesta_svc/copia.py); aquí la app dice cómo pedirla.
--
-- El aviso va en el JSON y no en una pantalla para no necesitar una APK nueva
-- (PLAN §8.5: como máximo una actualización al mes). Y va de primero: jsonb
-- ordena las claves por longitud, y `aviso` es la más corta.
--
-- Lo demás es igual a 0010. Los comentarios de allá dicen 22/12: la fecha de la
-- reducción de coordenadas se corrió al 31/12.
-- ============================================================================

create or replace function public.fn_exportar_datos()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
begin
  if v_uid is null then
    raise exception 'Hace falta una sesión iniciada' using hint = 'no_autenticado';
  end if;

  return jsonb_build_object(
    'aviso', 'Esta copia tiene lo que está en el servicio en la nube. Tu historial de uso de apps, '
             'sesiones, movimiento y estado del celular está en la computadora del equipo. Para '
             'recibir la copia completa, escríbenos a elvis.arboleda.t@uni.pe, '
             'steven.cadillo.s@uni.pe o juan.medina.l@uni.pe.',
    'generadoEn', now(),
    'participante', (
      select to_jsonb(p) - 'id'
      from public.participantes p where p.id = v_uid
    ),
    'perfil', (
      select to_jsonb(f) - 'participante_id'
      from public.perfil_participante f where f.participante_id = v_uid
    ),
    'consentimientos', coalesce((
      select jsonb_agg(to_jsonb(c) - 'participante_id' - 'id' order by c.otorgado_en)
      from public.consentimientos c where c.participante_id = v_uid
    ), '[]'::jsonb),
    'appsCriticas', coalesce((
      select jsonb_agg(a.paquete order by a.paquete)
      from public.apps_criticas_participante a where a.participante_id = v_uid
    ), '[]'::jsonb),
    'simulacros', coalesce((
      select jsonb_agg(to_jsonb(s) - 'participante_id' order by s.iniciado_en)
      from public.simulacros s where s.participante_id = v_uid
    ), '[]'::jsonb),
    'eventosRiesgo', coalesce((
      select jsonb_agg(to_jsonb(r) - 'participante_id' - 'id' order by r.ocurrido_en)
      from public.eventos_riesgo r where r.participante_id = v_uid
    ), '[]'::jsonb),
    'ubicaciones', coalesce((
      select jsonb_agg(
        jsonb_build_object(
          'capturadoEn', u.capturado_en,
          'latitud', round(u.latitud, 3),
          'longitud', round(u.longitud, 3),
          'fuente', u.fuente
        ) order by u.capturado_en)
      from public.ubicaciones u where u.participante_id = v_uid
    ), '[]'::jsonb),
    'eventosCapturados', coalesce((
      select jsonb_object_agg(e.tipo, e.n)
      from (
        select tipo, count(*) as n
        from public.eventos_entrada
        where participante_id = v_uid
        group by tipo
      ) e
    ), '{}'::jsonb)
  );
end;
$$;

comment on function public.fn_exportar_datos() is
  'Derecho de acceso (Ley 29733): lo que Supabase tiene del participante que llama, con el aviso de cómo pedir lo que está en la PC. Coordenadas a 3 decimales.';

-- create or replace conserva los permisos de 0010; se repiten para que esta
-- migración se pueda leer sola.
revoke execute on function public.fn_exportar_datos() from public, anon;
grant execute on function public.fn_exportar_datos() to authenticated;
