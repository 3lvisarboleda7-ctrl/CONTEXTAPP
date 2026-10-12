-- ============================================================================
-- 0012 · Distribución de la APK por Storage, con historial (issue #20)
--
-- El problema: apk.yml escribía en app_config.apk_url la URL de una release de
-- GitHub. El repo es privado, así que el participante que pulsaba "Actualizar"
-- recibía un 404. Steven lo confirmó en un Motorola Edge 50 con Android 16.
-- La APK pasa a publicarse en un bucket público de Storage del mismo proyecto.
--
-- Por qué el bucket NO se crea aquí: `storage` lo crea el servicio de Storage,
-- no Postgres, y supabase/tests/ejecutar.sh y el CI de SQL aplican estas
-- migraciones contra la imagen `supabase/postgres` pelada, que no lo tiene. Un
-- `insert into storage.buckets` las pondría en rojo a las dos. El bucket lo
-- crea supabase/publicar_apk.sh por API, de forma idempotente, en cada
-- publicación: así tampoco hay un paso manual en el dashboard al estrenar un
-- proyecto. Lo que sí vive aquí es lo que se puede probar: el registro.
--
-- Lo que esto añade sobre "subir la APK y sobrescribirla":
--
--   1. Cada binario se guarda en una ruta propia por commit y no se
--      sobrescribe nunca, así que la URL de una versión siempre sirve.
--   2. app_config.apk_url es un PUNTERO a una de ellas. Volver atrás es mover
--      el puntero —una llamada a fn_apk_vigente— sin recompilar ni esperar al
--      CI. Si el martes 13 sale una APK que se cae al abrir, el arreglo son
--      treinta segundos desde el dashboard, no una hora.
--   3. Publicar y volver atrás son el MISMO camino, así que el de volver atrás
--      se prueba en cada compilación en vez de estrenarse el día que urge.
--   4. Queda constancia de qué binario exacto pudo instalar cada participante
--      (sha256 y tamaño), que es lo que hace reproducible el dataset.
-- ============================================================================

-- Historial de binarios publicados -------------------------------------------

create table public.apk_publicadas (
  rama      text not null,
  build_sha text not null,
  abi       text not null check (abi in ('arm64-v8a', 'armeabi-v7a')),

  -- Tiene que ser una URL pública de Storage, y no cualquier https. Este check
  -- ES el issue #20 escrito como invariante: una release de GitHub o una URL
  -- firmada que caduca pasarían el `^https://` de app_config y volverían a
  -- dejar al participante con un 404. Si algún día se cambia de hosting, se
  -- cambia aquí a propósito y las pruebas lo dicen.
  url text not null check (url ~ '^https://.+/storage/v1/object/public/apk/'),

  -- Para saber si el participante bajó el binario entero y cuál era. Con esto
  -- una incidencia se puede atribuir a una versión concreta.
  bytes  bigint not null check (bytes > 0),
  sha256 text   not null check (sha256 ~ '^[0-9a-f]{64}$'),

  publicado_en timestamptz not null default now(),

  -- Un commit produce un binario por arquitectura, y solo uno.
  primary key (rama, build_sha, abi)
);

comment on table public.apk_publicadas is
  'Historial de APK publicadas en Storage. La escribe apk.yml; app_config.apk_url apunta a una de estas filas.';

-- Sin políticas a propósito: RLS activo y ninguna política significa que solo
-- service_role (que la salta) la ve. La app no necesita el historial —lee
-- app_config— y publicarlo sería ofrecerle a cualquiera la lista de versiones
-- viejas, incluida la que se acabó de retirar por estar rota.
alter table public.apk_publicadas enable row level security;

grant select, insert, delete on public.apk_publicadas to service_role;

-- Registrar un binario -------------------------------------------------------

-- La llama publicar_apk.sh después de subir cada archivo al bucket. No toca
-- app_config: subir no es publicar. Reintentar con los mismos datos no falla
-- (el CI puede repetir un paso), pero cambiar la URL o el hash de un commit ya
-- registrado sí: sería reescribir la historia de algo que ya se pudo instalar.
create function public.fn_registrar_apk(
  p_rama      text,
  p_build_sha text,
  p_abi       text,
  p_url       text,
  p_bytes     bigint,
  p_sha256    text
)
returns void
language plpgsql
security invoker
set search_path = ''
as $$
begin
  insert into public.apk_publicadas (rama, build_sha, abi, url, bytes, sha256)
  values (p_rama, p_build_sha, p_abi, p_url, p_bytes, p_sha256)
  on conflict (rama, build_sha, abi) do nothing;

  if not exists (
    select 1 from public.apk_publicadas
     where rama = p_rama and build_sha = p_build_sha and abi = p_abi
       and url = p_url and sha256 = p_sha256
  ) then
    raise exception 'ese commit ya tiene una APK % registrada, con otra URL o otro hash', p_abi
      using hint = 'apk_ya_registrada';
  end if;
end;
$$;

-- Mover el puntero -----------------------------------------------------------

-- Lo que la app ve. Dos usos, el mismo código:
--
--   publicar:      select fn_apk_vigente('recoleccion', '<sha recién compilado>');
--   volver atrás:  select fn_apk_vigente('recoleccion', '<sha de la buena>');
--
-- Solo acepta un commit que esté registrado, así que no se puede dejar a los
-- participantes apuntando a algo que no se subió: ese es el 404 del issue #20.
-- Devuelve la URL para que quien la llame la pueda comprobar.
create function public.fn_apk_vigente(
  p_rama      text,
  p_build_sha text
)
returns text
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_url text;
begin
  -- arm64-v8a es la que ofrece el aviso: cualquier celular actual es de 64
  -- bits. La de 32 bits se sube igual y queda en el historial para pasarla a
  -- mano si aparece un celular viejo.
  select url into v_url
    from public.apk_publicadas
   where rama = p_rama and build_sha = p_build_sha and abi = 'arm64-v8a';

  if v_url is null then
    raise exception 'no hay una APK arm64-v8a registrada para % en el commit %',
      p_rama, p_build_sha
      using hint = 'apk_no_registrada';
  end if;

  insert into public.app_config (rama, build_sha, apk_url)
  values (p_rama, p_build_sha, v_url)
  on conflict (rama) do update
    set build_sha = excluded.build_sha,
        apk_url   = excluded.apk_url;

  return v_url;
end;
$$;

-- Como en el resto del esquema: las funciones nacen con EXECUTE para public y
-- aquí se quita. Solo el CI, con la clave secreta, publica una versión.
revoke execute on function
  public.fn_registrar_apk(text, text, text, text, bigint, text),
  public.fn_apk_vigente(text, text)
  from public, anon, authenticated;

grant execute on function
  public.fn_registrar_apk(text, text, text, text, bigint, text),
  public.fn_apk_vigente(text, text)
  to service_role;

-- Retención -------------------------------------------------------------------

-- Guardar cada versión para siempre tiene un límite: el plan gratuito da 1 GB
-- de Storage y un par de APK por commit pesan unos 40 MB, así que unas 25
-- versiones lo llenan. Si se llena en plena recolección, el CI deja de poder
-- publicar y nadie se enteraría hasta que un participante no pueda actualizar.
--
-- En vez de borrar a mano cuando duela, publicar_apk.sh retira en cada
-- compilación lo que ya no hace falta. La decisión se toma aquí y no
-- recorriendo el bucket porque la lista de objetos de Storage no trae fecha
-- para las carpetas, y aquí sí está `publicado_en`.
--
-- Nunca se retira la versión vigente, ni aunque sea vieja: es justo el caso de
-- una rama que lleva semanas sin tocarse, donde borrarla rompería el aviso de
-- actualización de quien todavía no se actualizó.
create function public.fn_apk_a_retirar(
  p_rama      text,
  p_conservar integer default 5
)
returns table (build_sha text, objeto text)
language sql
security invoker
set search_path = ''
as $$
  with commits as (
    select a.build_sha, max(a.publicado_en) as publicado_en
      from public.apk_publicadas a
     where a.rama = p_rama
     group by a.build_sha
  ),
  conservar as (
    -- Los parentesis hacen falta: sin ellos el `order by`/`limit` se liga a
    -- toda la union y Postgres lo rechaza.
    (select c.build_sha from commits c
      order by c.publicado_en desc
      limit greatest(p_conservar, 1))
    union
    (select c.build_sha from public.app_config c where c.rama = p_rama)
  )
  select a.build_sha,
         -- La ruta dentro del bucket, que es lo que pide la API de Storage
         -- para borrar. Se deriva de la URL para no guardarla dos veces.
         split_part(a.url, '/storage/v1/object/public/apk/', 2)
    from public.apk_publicadas a
   where a.rama = p_rama
     and a.build_sha not in (select build_sha from conservar)
   order by a.build_sha, a.abi;
$$;

-- Se llama DESPUÉS de borrar los objetos: si se borrara la fila primero y la
-- llamada a Storage fallara, el binario quedaría ocupando espacio sin que nada
-- lo recuerde.
create function public.fn_apk_retirar(
  p_rama      text,
  p_build_sha text
)
returns integer
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_borradas integer;
begin
  if exists (
    select 1 from public.app_config
     where rama = p_rama and build_sha = p_build_sha
  ) then
    raise exception 'el commit % es la versión vigente de %: no se retira', p_build_sha, p_rama
      using hint = 'apk_vigente';
  end if;

  delete from public.apk_publicadas
   where rama = p_rama and build_sha = p_build_sha;

  get diagnostics v_borradas = row_count;
  return v_borradas;
end;
$$;

revoke execute on function
  public.fn_apk_a_retirar(text, integer),
  public.fn_apk_retirar(text, text)
  from public, anon, authenticated;

grant execute on function
  public.fn_apk_a_retirar(text, integer),
  public.fn_apk_retirar(text, text)
  to service_role;
