-- ============================================================================
-- 0025 · El perfil del dueño viaja con su modelo (#172)
--
-- Features.kt calcula las cinco variables de ubicación de cada apertura contra
-- el perfil del dueño: sus lugares habituales y hasta 500 puntos de su
-- historial, armados solo con sus días de entrenamiento (features.construir_
-- perfil). El paquete del modelo no lo traía, y sin él el celular calcularía
-- contra un perfil vacío: el dueño estaría siempre «lejos de sus lugares», el
-- launcher pediría el PIN de más y el FRR de la prueba de campo no valdría.
--
-- registro_svc sube el perfil junto al ONNX, en la carpeta del participante
-- (`<participante_id>/<version>.perfil.json`, contrato perfil_dueno.v1), y
-- modelo.publicado trae su ruta y su sha256, que el launcher comprueba antes
-- de usarlo. Aquí se guardan los dos, juntos o ninguno, y la ruta solo puede
-- apuntar a la carpeta del propio participante, como la del ONNX (0022).
--
-- Que un modelo LT o LTM lo tenga lo exigen los contratos (manifiesto y
-- evento), que el relay valida antes de escribir esta tabla. No va aquí
-- porque un modelo T no usa la ubicación y no lo necesita.
--
-- Son coordenadas del dueño, con 4 decimales como en el resto del servidor
-- (lo comprueba registro_svc). Viajan solo a su carpeta del bucket privado:
-- la política de Storage de la 0022 ya deja leer solo la carpeta propia, y el
-- borrado al retirarse (registro_svc, S15) se lleva la carpeta entera.
-- ============================================================================

alter table public.modelos
  add column ruta_perfil text,
  add column sha256_perfil text check (sha256_perfil ~ '^[0-9a-f]{64}$'),
  add constraint modelos_perfil_completo
    check ((ruta_perfil is null) = (sha256_perfil is null)),
  add constraint modelos_perfil_en_su_carpeta
    check (ruta_perfil is null
           or (ruta_perfil ~ '^[0-9a-f-]{36}/[A-Za-z0-9_.-]+\.perfil\.json$'
               and split_part(ruta_perfil, '/', 1) = participante_id::text
               and ruta_perfil !~ '\.\.'));

comment on column public.modelos.ruta_perfil is
  'Ruta del perfil del dueño (contrato perfil_dueno.v1) en el bucket privado `modelos`: <participante_id>/<version>.perfil.json. Nula en un modelo T, que no usa la ubicación (#172).';

comment on column public.modelos.sha256_perfil is
  'Huella del perfil en hexadecimal. El launcher la comprueba antes de pasárselo a Features.kt.';

-- Los permisos de la tabla (0008) ya cubren las columnas nuevas: el
-- participante lee su fila por RLS y el servicio la escribe.
