-- ============================================================================
-- 0010 · Derechos del participante (Ley 29733, D.S. 016-2024-JUS)
--
-- El consentimiento promete tres cosas que tienen que existir en el servidor,
-- no solo en la app (PLAN §6.3, punto 6): pedir copia, pedir borrado y que lo
-- revocado deje de usarse. Aquí están las tres.
--
--   fn_exportar_datos        derecho de acceso: una copia de lo suyo
--   fn_retirar_participante  derecho de cancelación: deja de capturar, borra
--                            lo pendiente y avisa a los servicios
--   consentimiento.cambiado  derecho de oposición: los consumidores dejan de
--                            usar ese tipo de dato en cuanto llega el evento
--
-- Se hace al final porque las tres necesitan el outbox de 0005 y las tablas de
-- 0007 a 0009, que no existían cuando se creó cada una.
-- ============================================================================

-- Avisar al bus cuando cambia un consentimiento ------------------------------

-- Reemplazan a las de 0001 para que además emitan consentimiento.cambiado.v1.
-- El evento se emite DENTRO de la misma transacción que el cambio: o se
-- registra el consentimiento y se avisa, o no pasa ninguna de las dos cosas.
create or replace function public.fn_otorgar_consentimiento(
  tipo public.tipo_consentimiento,
  version_texto text
)
returns void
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

  -- Ya vigente con esta misma versión: no hay cambio, no se emite evento.
  if exists (
    select 1
    from public.consentimientos c
    where c.participante_id = v_uid
      and c.tipo = fn_otorgar_consentimiento.tipo
      and c.version_texto = fn_otorgar_consentimiento.version_texto
      and c.revocado_en is null
  ) then
    return;
  end if;

  update public.consentimientos c
  set revocado_en = now()
  where c.participante_id = v_uid
    and c.tipo = fn_otorgar_consentimiento.tipo
    and c.revocado_en is null;

  insert into public.consentimientos (participante_id, tipo, version_texto)
  values (v_uid, fn_otorgar_consentimiento.tipo, fn_otorgar_consentimiento.version_texto);

  perform public.fn_emitir_evento_servidor(
    'pe.uni.contextapp.consentimiento.cambiado.v1',
    v_uid,
    jsonb_build_object(
      'tipo', fn_otorgar_consentimiento.tipo,
      'vigente', true,
      'versionTexto', fn_otorgar_consentimiento.version_texto
    )
  );
end;
$$;

create or replace function public.fn_revocar_consentimiento(tipo public.tipo_consentimiento)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid   uuid := auth.uid();
  v_filas int;
begin
  if v_uid is null then
    raise exception 'Hace falta una sesión iniciada' using hint = 'no_autenticado';
  end if;

  update public.consentimientos c
  set revocado_en = now()
  where c.participante_id = v_uid
    and c.tipo = fn_revocar_consentimiento.tipo
    and c.revocado_en is null;

  get diagnostics v_filas = row_count;

  -- Sin consentimiento vigente no hubo cambio: no se emite evento, para que
  -- pulsar "Revocar" dos veces no mande dos avisos al bus.
  if v_filas = 0 then
    return;
  end if;

  perform public.fn_emitir_evento_servidor(
    'pe.uni.contextapp.consentimiento.cambiado.v1',
    v_uid,
    jsonb_build_object(
      'tipo', fn_revocar_consentimiento.tipo,
      'vigente', false
    )
  );
end;
$$;

-- Derecho de acceso ------------------------------------------------------------

-- Devuelve lo que el servidor tiene del participante que llama. Incluye el
-- perfil de control, que la app no puede leer por RLS (0002): el derecho de
-- acceso de la Ley 29733 está por encima de esa restricción, y aquí la copia
-- se entrega a quien la pide sobre sí mismo.
--
-- Las coordenadas van redondeadas a 3 decimales: es la misma minimización que
-- se aplica al dataset el 22/12 y evita que una exportación deje un historial
-- de ubicación detallado fuera del servidor.
create function public.fn_exportar_datos()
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
  'Derecho de acceso (Ley 29733): copia de lo que el servidor tiene del participante que llama. Coordenadas a 3 decimales.';

revoke execute on function public.fn_exportar_datos() from public, anon;
grant execute on function public.fn_exportar_datos() to authenticated;

-- Derecho de cancelación -------------------------------------------------------

-- Retirarse del estudio. Deja la marca, borra lo que todavía no salió del
-- outbox y publica participante.retirado.v1 para que cada servicio borre lo
-- suyo (coreografía, PLAN §8.3).
--
-- Lo que NO hace: borrar las filas de datos ya normalizadas. Eso lo hacen los
-- consumidores al recibir el evento, cada uno en su esquema, porque el borrado
-- tiene que llegar también a la PC y a los parquet de ml/. Si se borraran aquí
-- de golpe, el evento saldría después de que ya no hay nada que lo justifique
-- y los servicios se quedarían con copias huérfanas.
--
-- Es idempotente: retirarse dos veces no emite dos eventos.
create function public.fn_retirar_participante()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
  v_ya  timestamptz;
begin
  if v_uid is null then
    raise exception 'Hace falta una sesión iniciada' using hint = 'no_autenticado';
  end if;

  select p.retirado_en into v_ya
  from public.participantes p where p.id = v_uid;

  if v_ya is not null then
    return;
  end if;

  update public.participantes
  set retirado_en = now()
  where id = v_uid;

  -- Lo pendiente de publicar no llega a salir: ya no hay consentimiento que lo
  -- respalde. Lo ya publicado lo borran los consumidores con el evento.
  delete from public.eventos_entrada
  where participante_id = v_uid
    and publicado_en is null;

  -- Cierra todos sus consentimientos, sin emitir un evento por cada uno: el
  -- de retiro ya le dice a los servicios que borren todo lo de este subject.
  update public.consentimientos
  set revocado_en = now()
  where participante_id = v_uid
    and revocado_en is null;

  perform public.fn_emitir_evento_servidor(
    'pe.uni.contextapp.participante.retirado.v1',
    v_uid,
    jsonb_build_object('retiradoEn', now())
  );
end;
$$;

comment on function public.fn_retirar_participante() is
  'Derecho de cancelación (Ley 29733): marca el retiro, borra el outbox pendiente y publica participante.retirado.v1. Idempotente.';

revoke execute on function public.fn_retirar_participante() from public, anon;
grant execute on function public.fn_retirar_participante() to authenticated;
