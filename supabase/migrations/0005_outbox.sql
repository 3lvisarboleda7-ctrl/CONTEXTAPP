-- ============================================================================
-- 0005 · Outbox de eventos y fn_publicar_evento (PLAN §5.2, §6.1 y §7)
--
-- La app nunca escribe en eventos_entrada: llama a fn_publicar_evento, que
--   - toma el subject de auth.uid() y rechaza un subject ajeno;
--   - fija recibidoen con el reloj de Supabase (el celular no lo envía);
--   - valida el sobre (contracts/sobre.schema.json) y el type contra la lista
--     blanca tipos_evento;
--   - rechaza el evento si falta el consentimiento que exige su tipo, o el de
--     algún campo sensible que trae (campos_con_consentimiento).
--
-- Cada error lleva un hint estable para que la app decida qué hacer:
--   no_autenticado       renovar la sesión y reintentar
--   sobre_invalido       error de la app: descartar el evento y registrarlo
--   tipo_no_permitido    ídem
--   subject_ajeno        ídem (p. ej. quedó en el outbox local de otra sesión)
--   id_repetido          ídem: ese id ya es de otro usuario
--   sin_consentimiento   descartar: el usuario no autorizó ese dato
-- Reenviar un evento ya recibido (mismo id, mismo usuario) no es error, así
-- la app puede reintentar cuando no sabe si llegó.
--
-- El relay se conecta como postgres por el pooler en modo sesión: escucha el
-- canal 'eventos_entrada', publica las filas con publicado_en nulo en orden de
-- seq y las marca cuando RabbitMQ confirma. NOTIFY solo lo despierta; si la
-- PC estaba apagada, el barrido de publicado_en nulo recupera lo pendiente.
-- ============================================================================

-- Lista blanca --------------------------------------------------------------

create table public.tipos_evento (
  tipo           text primary key
                 check (tipo ~ '^pe\.uni\.contextapp\.[a-z_]+\.[a-z_]+\.v[0-9]+$'),
  desde_app      boolean not null,
  consentimiento public.tipo_consentimiento
);

comment on table public.tipos_evento is
  'Tipos que acepta el outbox. desde_app: la app puede publicarlo. consentimiento: el que exige el evento completo (nulo: ninguno).';

create table public.campos_con_consentimiento (
  tipo           text not null references public.tipos_evento (tipo) on delete cascade,
  campo          text not null,
  consentimiento public.tipo_consentimiento not null,
  primary key (tipo, campo)
);

comment on table public.campos_con_consentimiento is
  'Campos de data que exigen un consentimiento propio. Si el campo viene con un valor no nulo y falta ese consentimiento, se rechaza el evento.';

alter table public.tipos_evento enable row level security;
alter table public.campos_con_consentimiento enable row level security;

-- Los cinco eventos que produce la app (PLAN §6.2). Los que produce Supabase
-- (consentimiento.cambiado, historial.eliminado) se agregan con sus contratos.
insert into public.tipos_evento (tipo, desde_app, consentimiento) values
  ('pe.uni.contextapp.contexto.actualizado.v1',      true, null),
  ('pe.uni.contextapp.uso.registrado.v1',            true, 'uso_apps'),
  ('pe.uni.contextapp.recomendacion.mostrada.v1',    true, null),
  ('pe.uni.contextapp.recomendacion.aceptada.v1',    true, null),
  ('pe.uni.contextapp.recomendacion.descartada.v1',  true, null);

-- contexto.actualizado no exige nada como evento completo: sin ubicación ni
-- movimiento, el contexto con la hora sigue sirviendo para pedir una
-- recomendación (modelo A). Lo que exige consentimiento es cada campo. Los
-- nombres deben coincidir con contracts/eventos/contexto.actualizado.v1.json.
insert into public.campos_con_consentimiento (tipo, campo, consentimiento) values
  ('pe.uni.contextapp.contexto.actualizado.v1', 'zonaId',    'ubicacion'),
  ('pe.uni.contextapp.contexto.actualizado.v1', 'velocidad', 'ubicacion'),
  ('pe.uni.contextapp.contexto.actualizado.v1', 'actividad', 'movimiento');

-- Outbox ---------------------------------------------------------------------

create table public.eventos_entrada (
  id           uuid primary key,
  seq          bigint generated always as identity unique,
  usuario_id   uuid not null references public.perfiles (id) on delete cascade,
  tipo         text not null references public.tipos_evento (tipo),
  sobre        jsonb not null,
  recibido_en  timestamptz not null default now(),
  publicado_en timestamptz
);

comment on table public.eventos_entrada is
  'Outbox: sobre CloudEvents completo, con subject y recibidoen ya fijados. publicado_en nulo hasta que el relay confirma.';

create index eventos_entrada_pendientes
  on public.eventos_entrada (seq)
  where publicado_en is null;

create index eventos_entrada_usuario
  on public.eventos_entrada (usuario_id);

-- Sin políticas ni grants: la app no lee ni escribe aquí directamente, y el
-- relay entra como postgres, dueño de la tabla.
alter table public.eventos_entrada enable row level security;

create function public.fn_avisar_relay()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  perform pg_notify('eventos_entrada', '');
  return null;
end;
$$;

revoke execute on function public.fn_avisar_relay()
  from public, anon, authenticated, service_role;

create trigger avisar_relay
  after insert on public.eventos_entrada
  for each statement execute function public.fn_avisar_relay();

-- fn_publicar_evento ---------------------------------------------------------

create function public.fn_publicar_evento(evento jsonb)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  c_uuid  constant text := '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$';
  c_campos constant text[] := array[
    'specversion', 'id', 'source', 'type', 'time', 'subject', 'datacontenttype',
    'dataschema', 'correlationid', 'origen', 'recibidoen', 'data'
  ];
  v_uid    uuid := auth.uid();
  v_ahora  timestamptz := now();
  v_id     uuid;
  v_dueno  uuid;
  v_tipo   public.tipos_evento;
  v_extra  text;
  v_campo  record;
begin
  if v_uid is null then
    raise exception 'fn_publicar_evento necesita una sesión iniciada' using hint = 'no_autenticado';
  end if;

  if jsonb_typeof(evento) is distinct from 'object' then
    raise exception 'El evento debe ser un objeto JSON' using hint = 'sobre_invalido';
  end if;

  if octet_length(evento::text) > 16384 then
    raise exception 'El evento pasa de 16 KB' using hint = 'sobre_invalido';
  end if;

  if coalesce(evento ->> 'id', '') !~ c_uuid then
    raise exception 'id debe ser un UUID en minúsculas' using hint = 'sobre_invalido';
  end if;
  v_id := (evento ->> 'id')::uuid;

  -- Reintento de la app: si ya llegó, no se valida de nuevo.
  select e.usuario_id into v_dueno from public.eventos_entrada e where e.id = v_id;
  if found then
    if v_dueno = v_uid then
      return;
    end if;
    raise exception 'Ya existe un evento con el id %', v_id using hint = 'id_repetido';
  end if;

  -- Sobre (contracts/sobre.schema.json, additionalProperties: false) ---------

  select string_agg(k, ', ') into v_extra
  from jsonb_object_keys(evento) k
  where k <> all (c_campos);
  if v_extra is not null then
    raise exception 'Campos que el sobre no admite: %', v_extra using hint = 'sobre_invalido';
  end if;

  if evento ? 'recibidoen' then
    raise exception 'recibidoen lo fija Supabase; el celular no lo envía' using hint = 'sobre_invalido';
  end if;

  if evento -> 'specversion' is distinct from '"1.0"'
     or evento -> 'source' is distinct from '"/contextapp/mobile"'
     or evento -> 'datacontenttype' is distinct from '"application/json"' then
    raise exception 'specversion, source o datacontenttype no son los de la app' using hint = 'sobre_invalido';
  end if;

  if coalesce(evento ->> 'correlationid', '') !~ c_uuid then
    raise exception 'correlationid debe ser un UUID en minúsculas' using hint = 'sobre_invalido';
  end if;

  if jsonb_typeof(evento -> 'origen') is distinct from 'string'
     or evento ->> 'origen' not in ('real', 'manual', 'simulado') then
    raise exception 'origen debe ser real, manual o simulado' using hint = 'sobre_invalido';
  end if;

  if jsonb_typeof(evento -> 'data') is distinct from 'object' then
    raise exception 'data debe ser un objeto JSON' using hint = 'sobre_invalido';
  end if;

  -- RFC 3339 con zona horaria: sin ella, la hora se leería como UTC y las
  -- franjas horarias saldrían corridas cinco horas.
  if jsonb_typeof(evento -> 'time') is distinct from 'string'
     or evento ->> 'time' !~ '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:\d{2})$' then
    raise exception 'time debe ser RFC 3339 con zona horaria' using hint = 'sobre_invalido';
  end if;
  begin
    perform (evento ->> 'time')::timestamptz;
  exception when others then
    raise exception 'time no es una fecha válida: %', evento ->> 'time' using hint = 'sobre_invalido';
  end;

  -- Tipo ----------------------------------------------------------------------

  select t.* into v_tipo
  from public.tipos_evento t
  where t.tipo = evento ->> 'type'
    and t.desde_app;
  if not found then
    raise exception 'La app no puede publicar eventos de tipo %', coalesce(evento ->> 'type', '(sin type)')
      using hint = 'tipo_no_permitido';
  end if;

  if evento ->> 'dataschema' is distinct from
     'contracts/eventos/' || substr(v_tipo.tipo, length('pe.uni.contextapp.') + 1) || '.json' then
    raise exception 'dataschema no corresponde al type %', v_tipo.tipo using hint = 'sobre_invalido';
  end if;

  -- Identidad -----------------------------------------------------------------

  if evento ? 'subject' and evento ->> 'subject' is distinct from v_uid::text then
    raise exception 'subject no coincide con el usuario de la sesión' using hint = 'subject_ajeno';
  end if;

  -- Consentimiento ------------------------------------------------------------

  if v_tipo.consentimiento is not null
     and not public.fn_consentimiento_vigente(v_uid, v_tipo.consentimiento) then
    raise exception 'Falta el consentimiento de % para %', v_tipo.consentimiento, v_tipo.tipo
      using hint = 'sin_consentimiento';
  end if;

  for v_campo in
    select c.campo, c.consentimiento
    from public.campos_con_consentimiento c
    where c.tipo = v_tipo.tipo
  loop
    if coalesce(jsonb_typeof(evento -> 'data' -> v_campo.campo), 'null') <> 'null'
       and not public.fn_consentimiento_vigente(v_uid, v_campo.consentimiento) then
      raise exception 'El campo % necesita el consentimiento de %', v_campo.campo, v_campo.consentimiento
        using hint = 'sin_consentimiento';
    end if;
  end loop;

  insert into public.eventos_entrada (id, usuario_id, tipo, sobre, recibido_en)
  values (
    v_id,
    v_uid,
    v_tipo.tipo,
    evento || jsonb_build_object('subject', v_uid, 'recibidoen', v_ahora),
    v_ahora
  );
end;
$$;

revoke execute on function public.fn_publicar_evento(jsonb) from public, anon;
grant execute on function public.fn_publicar_evento(jsonb) to authenticated;
