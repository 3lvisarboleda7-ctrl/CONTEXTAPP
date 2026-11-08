-- ============================================================================
-- 0022 · Puntaje sin tope, modo de la prueba de campo y entrega de modelos
--
-- #96: el puntaje de cada modelo queda en su propia escala (mayor = más
-- anómalo). kNN da de 2,7 a 5,6 y el autoencoder no tiene techo, así que
-- numeric(8,6), con su máximo de 99,999999, podía rechazar el evento de un
-- impostor raro. Se comparó con normalizar a 0–1 en ml/ y con emitir el
-- percentil: las tres dan las mismas decisiones en el launcher, que solo compara
-- contra P95 y P99 del dueño en la misma escala, pero esas dos rehacen la
-- paridad ya comprobada y se saturan justo con los impostores.
--
-- Puntaje nulo: JSON no admite NaN. El launcher trata un puntaje no finito como
-- riesgo alto (M4) y lo envía como null; nivel y accion dicen lo que pasó.
--
-- #66: modo de la prueba de campo. Día 1 en sombra (calcula y registra sin
-- actuar), días 2 a 5 activo si la tasa de PIN que habría pedido no pasa del
-- 10 %, y un botón para pausar. En sombra o pausado, accion es siempre
-- 'permitio' y nivel es el que habría tocado.
--
-- Decisión H: cada modelo trae el sha256 de su ONNX (el celular lo comprueba
-- antes de cargarlo, y el artículo puede citar exactamente qué archivo dio cada
-- resultado), y su ruta va dentro de la carpeta del propio participante en el
-- bucket privado `modelos`. Un solo par de umbrales: medido el 08/11, las
-- aperturas en movimiento de 7 días van de 8 a 361 por participante, lejos de
-- las ~1000 que pide un P99.
--
-- Las dos tablas están vacías en dev y en real (comprobado el 08/11): los
-- cambios de tipo y los `not null` nuevos no tocan ninguna fila.
-- ============================================================================

-- eventos_riesgo ------------------------------------------------------------------

alter table public.eventos_riesgo
  alter column puntaje drop not null,
  alter column puntaje type double precision,
  add constraint eventos_riesgo_puntaje_no_negativo check (puntaje >= 0),
  add column modo text not null default 'activo'
    check (modo in ('activo', 'sombra', 'pausado')),
  add constraint eventos_riesgo_accion_segun_modo
    check (modo = 'activo' or accion = 'permitio');

comment on column public.eventos_riesgo.puntaje is
  'Puntaje del modelo en su propia escala: mayor = más anómalo (#96). Nulo si no fue un número finito; el launcher lo trató como riesgo alto.';

comment on column public.eventos_riesgo.modo is
  'activo: el launcher actuó. sombra: solo registró lo que habría hecho. pausado: el voluntario pausó la protección (#66).';

-- modelos -------------------------------------------------------------------------

alter table public.modelos
  alter column umbral_medio type double precision,
  alter column umbral_alto type double precision,
  add constraint modelos_umbrales_no_negativos check (umbral_medio >= 0),
  add column sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  -- Dentro de la carpeta del propio participante: un error del registro no puede
  -- apuntar al modelo de otra persona, y sin `..` no se sale de esa carpeta.
  add constraint modelos_ruta_en_su_carpeta
    check (ruta_onnx ~ '^[0-9a-f-]{36}/[A-Za-z0-9_.-]+\.onnx$'
           and split_part(ruta_onnx, '/', 1) = participante_id::text
           and ruta_onnx !~ '\.\.');

comment on column public.modelos.sha256 is
  'Huella del ONNX en hexadecimal. El launcher la comprueba antes de cargar el modelo.';

comment on column public.modelos.ruta_onnx is
  'Ruta dentro del bucket privado `modelos`: <participante_id>/<archivo>.onnx. La política de Storage deja leer solo la carpeta propia.';

-- Bucket `modelos` ----------------------------------------------------------------
-- El esquema storage lo crea el servicio de Storage, no Postgres, y no existe en
-- la imagen pelada de las pruebas y del CI (por eso 0012 no creó el bucket apk).
-- La función crea el bucket y su política solo si storage existe: en los
-- proyectos de Supabase, sí (comprobado en dev el 08/11 con un rollback: postgres
-- puede insertar el bucket y crear la política). Es una función con el esquema
-- como parámetro para que 22_puntaje_y_modelos.sql la pruebe en un esquema
-- propio: en la imagen, storage es de supabase_admin y postgres no crea nada ahí.

create function public.fn_crear_bucket_modelos(esquema text default 'storage')
returns void
language plpgsql
set search_path = ''
as $$
begin
  if to_regclass(format('%I.buckets', esquema)) is null then
    raise notice 'Sin %.buckets: el bucket modelos no se crea aquí', esquema;
    return;
  end if;

  -- PLAN §9.8: modelo < 5 MB.
  execute format(
    'insert into %I.buckets (id, name, public, file_size_limit)'
    ' values (%L, %L, false, %s) on conflict (id) do nothing',
    esquema, 'modelos', 'modelos', 5 * 1024 * 1024);

  if not exists (
    select 1 from pg_catalog.pg_policies
    where schemaname = esquema and tablename = 'objects'
      and policyname = 'cada participante baja su modelo'
  ) then
    execute format(
      'create policy %I on %I.objects for select to authenticated'
      ' using (bucket_id = %L and (%I.foldername(name))[1] = (select auth.uid())::text)',
      'cada participante baja su modelo', esquema, 'modelos', esquema);
  end if;
end;
$$;

comment on function public.fn_crear_bucket_modelos(text) is
  'Crea el bucket privado modelos y la política que deja a cada participante leer solo su carpeta. Idempotente; sin esquema storage no hace nada.';

select public.fn_crear_bucket_modelos();

revoke execute on function public.fn_crear_bucket_modelos(text) from public, anon, authenticated, service_role;
