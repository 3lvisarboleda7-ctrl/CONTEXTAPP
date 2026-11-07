-- ============================================================================
-- 0017 · El servidor controla los simulacros y lo que escribe un retirado
--
-- El escaneo del 04/11 mostró que, con su propia sesión y sin pasar por la app,
-- un participante podía abrir un simulacro sin haberlo aceptado, fecharlo 30 días
-- atrás y mover su cierre. Esas filas delimitan los conjuntos de prueba A y B
-- (PLAN §9.4), y el celular nunca es autoridad sobre lo que afecta al modelo.
--
-- Solo se controla a quien entra con sesión de participante. El servicio entra
-- sin usuario en el JWT: ingesta reconcilia con la hora del evento, que puede
-- llegar días después (_simulacro en normalizador.py), y eso tiene que seguir.
--
-- Lo que no se controla, a propósito: un evento con origen = 'simulacro' fuera de
-- estos periodos. ml/conjuntos.py solo le da escenario si cae en un simulacro
-- cerrado de esta tabla, y sin escenario no entra a ningún conjunto.
-- ============================================================================

create function public.fn_controlar_simulacro()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  -- Abrir necesita red y la app manda la hora de su reloj justo antes. La holgura
  -- solo cubre un reloj algo corrido: no permite fechar un simulacro otro día.
  c_holgura constant interval := interval '1 hour';
  -- topeSimulacro de mobile/lib/dominio/modelos/simulacro.dart, con un margen.
  c_tope    constant interval := interval '61 minutes';
  v_uid     uuid := auth.uid();
  v_retirado timestamptz;
begin
  if v_uid is null then
    return new;
  end if;

  if tg_op = 'INSERT' then
    select p.retirado_en into v_retirado
    from public.participantes p where p.id = v_uid;
    if v_retirado is not null then
      raise exception 'El participante se retiró del estudio' using hint = 'participante_retirado';
    end if;

    if not public.fn_consentimiento_vigente(v_uid, 'simulacros') then
      raise exception 'Falta el consentimiento de simulacros' using hint = 'sin_consentimiento';
    end if;

    if new.terminado_en is not null then
      raise exception 'Un simulacro se abre sin hora de cierre' using hint = 'sobre_invalido';
    end if;

    if new.iniciado_en not between now() - c_holgura and now() + c_holgura then
      raise exception 'La hora de inicio de un simulacro tiene que ser la de ahora'
        using hint = 'sobre_invalido';
    end if;

    return new;
  end if;

  -- El primer cierre gana. No es un error porque la app repite el cierre hasta
  -- confirmarlo, y puede que ingesta ya lo haya hecho con la hora del evento.
  if old.terminado_en is not null then
    new.terminado_en := old.terminado_en;
    return new;
  end if;

  if new.terminado_en is not null
     and (new.terminado_en > now() + c_holgura
          or new.terminado_en > old.iniciado_en + c_tope) then
    raise exception 'Un simulacro dura como máximo una hora y no termina en el futuro'
      using hint = 'sobre_invalido';
  end if;

  return new;
end;
$$;

comment on function public.fn_controlar_simulacro() is
  'Quien entra con sesión de participante: abrir exige el consentimiento y la hora de ahora; el primer cierre gana y no pasa del tope. El servicio no pasa por estos controles.';

revoke execute on function public.fn_controlar_simulacro() from public, anon, authenticated;

create trigger controlar_simulacro
  before insert or update on public.simulacros
  for each row execute function public.fn_controlar_simulacro();

-- Quien se retiró no vuelve a dejar datos ---------------------------------------

create function public.fn_rechazar_si_retirado()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := auth.uid();
begin
  if v_uid is not null and exists (
    select 1 from public.participantes p
    where p.id = v_uid and p.retirado_en is not null
  ) then
    raise exception 'El participante se retiró del estudio' using hint = 'participante_retirado';
  end if;
  return new;
end;
$$;

revoke execute on function public.fn_rechazar_si_retirado() from public, anon, authenticated;

create trigger rechazar_si_retirado
  before insert on public.perfil_participante
  for each row execute function public.fn_rechazar_si_retirado();

create trigger rechazar_si_retirado
  before insert on public.apps_criticas_participante
  for each row execute function public.fn_rechazar_si_retirado();

-- Igual a 0010, con el rechazo al principio.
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

  if exists (
    select 1 from public.participantes p
    where p.id = v_uid and p.retirado_en is not null
  ) then
    raise exception 'El participante se retiró del estudio' using hint = 'participante_retirado';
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

-- El código 100 --------------------------------------------------------------

-- lpad también recorta: lpad('100', 2, '0') da '10'. El participante 100 recibiría
-- P10, chocaría con el que ya existe y Auth no podría crear su cuenta. Cada intento
-- de crear una cuenta consume un número, aunque falle. Igual a 0001 por lo demás.
create or replace function public.fn_crear_participante()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_n text := nextval('public.participantes_codigo_seq')::text;
begin
  insert into public.participantes (id, codigo)
  values (new.id, 'P' || lpad(v_n, greatest(2, length(v_n)), '0'))
  on conflict (id) do nothing;
  return new;
end;
$$;

-- Permisos que nadie pidió ------------------------------------------------------

-- Supabase los da por defecto y RLS no frena un TRUNCATE. Hoy no se pueden usar:
-- anon y authenticated no inician sesión, y la API no tiene esa operación. Se
-- quitan para que no dependa de que siga siendo así.
revoke truncate, trigger, references on all tables in schema public from anon, authenticated;
alter default privileges in schema public
  revoke truncate, trigger, references on tables from anon, authenticated;
