-- ============================================================================
-- 0021 · Los simulacros solo se abren en los días 24 a 30 de cada participante
--
-- El protocolo (docs/PROTOCOLO_SIMULACROS.md, PLAN §6.2) los fija en la semana de
-- prueba de cada uno: así el impostor se compara con lo que hizo el dueño en esos
-- mismos días. Hasta ahora nada lo controlaba. El 06 y el 07/11, P15, P21 y P22
-- abrieron 4 simulacros en su día 1 o 2, probando la app. El de P21 quedó
-- abierto 60 minutos, y ml/conjuntos.py habría puesto sus usos en prueba_B como
-- si fueran de un impostor.
--
-- Se comparó con filtrar solo en ml/, borrar las filas y ocultar el botón en la
-- app. Esta es la única opción que evita que se repita sin APK nueva: la app espera
-- el id del servidor antes de etiquetar nada (simulacros.dart), así que, si aquí
-- se rechaza, no queda ningún evento con origen = 'simulacro'. Los 4 que ya
-- existen los saca ml/, con la misma ventana.
--
-- Mismos días que 0019, en hora de Lima: el día 1 es el de inicio_recoleccion, y
-- la ventana va desde las 00:00 del día 24 hasta fn_fin_recoleccion (fin del
-- día 30, o el tope si llega antes). Sin día 1 no hay ventana.
--
-- El servicio sigue sin pasar por los controles: ingesta reconcilia con la hora
-- del evento, y un simulacro.iniciado solo existe si este trigger ya aceptó la
-- fila (la app necesita su id).
--
-- Con la APK actual, el rechazo se ve como «No se pudo iniciar: hace falta
-- internet» (seccion_simulacro.dart trata cualquier error igual). Se avisó al
-- grupo, y en un simulacro siempre hay alguien del equipo presente.
-- ============================================================================

-- El primer instante del día 24: desde ahí se puede abrir un simulacro.
create function public.fn_inicio_simulacros(inicio timestamptz)
returns timestamptz
language sql
stable
set search_path = ''
as $$
  select ((inicio at time zone 'America/Lima')::date + 23)::timestamp
         at time zone 'America/Lima';
$$;

comment on function public.fn_inicio_simulacros(timestamptz) is
  'Primer instante del día 24 en hora de Lima. Los simulacros van de aquí a fn_fin_recoleccion (PLAN §6.2).';

create or replace function public.fn_controlar_simulacro()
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
  v_inicio  timestamptz;
begin
  if v_uid is null then
    return new;
  end if;

  if tg_op = 'INSERT' then
    select p.retirado_en, p.inicio_recoleccion into v_retirado, v_inicio
    from public.participantes p where p.id = v_uid;
    if v_retirado is not null then
      raise exception 'El participante se retiró del estudio' using hint = 'participante_retirado';
    end if;

    if not public.fn_consentimiento_vigente(v_uid, 'simulacros') then
      raise exception 'Falta el consentimiento de simulacros' using hint = 'sin_consentimiento';
    end if;

    -- La hora es la del servidor, no la que manda la app.
    if v_inicio is null
       or now() < public.fn_inicio_simulacros(v_inicio)
       or now() >= public.fn_fin_recoleccion(v_inicio) then
      raise exception 'Los simulacros se abren solo entre el día 24 y el día 30 de la recolección'
        using hint = 'fuera_de_ventana_simulacros';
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
  -- Cerrar no mira la ventana: uno abierto el día 30 a las 23:50 se cierra igual.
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
  'Quien entra con sesión de participante: abrir exige el consentimiento, la hora de ahora y estar entre el día 24 y el 30 (0021); el primer cierre gana y no pasa del tope. El servicio no pasa por estos controles.';

revoke execute on function public.fn_inicio_simulacros(timestamptz) from public, anon, authenticated, service_role;
revoke execute on function public.fn_controlar_simulacro() from public, anon, authenticated, service_role;
