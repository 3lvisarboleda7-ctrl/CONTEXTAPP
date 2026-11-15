# Prende, apaga o revisa la Fase 1 de la PC (RabbitMQ, Postgres, Grafana, relay y backend).
#
#   powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender
#   powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 apagar
#   powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 estado
#
# prender: abre Docker Desktop si hace falta, arranca los contenedores, espera a que
#          estén sanos, sigue el vaciado del outbox de Supabase hasta la PC, compara
#          conteos y respalda si el último respaldo tiene más de 12 h.
# apagar:  respalda si hace falta y detiene todo con `stop` (conserva datos y colas),
#          para que Postgres no arranque en recuperación la próxima vez.
# estado:  el chequeo diario, sin cambiar nada.
#
# Detalle y fallas conocidas: infra/README.md -> «Arrancar y parar».

# Write-Host a propósito: es un script interactivo con colores, no una función que devuelve datos.
[Diagnostics.CodeAnalysis.SuppressMessageAttribute('PSAvoidUsingWriteHost', '')]
param(
    [Parameter(Position = 0)]
    [ValidateSet('prender', 'apagar', 'estado')]
    [string]$Accion = 'estado',
    [int]$MinutosVaciado = 20
)

$raiz = Split-Path -Parent $PSScriptRoot
$compose = Join-Path $raiz 'infra\docker-compose.fase1.yml'
$proyectoReal = 'yjzbktkovfjwdsxdmhst'      # al que apunta SUPABASE_DB_URL del relay
$carpetaRespaldos = 'C:\respaldos\contextapp'
$bashGit = 'C:\Program Files\Git\bin\bash.exe' # explícito: el bash del PATH puede ser el de WSL
$horasRespaldo = 12

function Paso($texto) { Write-Host ''; Write-Host "== $texto" -ForegroundColor Cyan }
function Bien($texto) { Write-Host "   OK  $texto" -ForegroundColor Green }
function Aviso($texto) { Write-Host "   !!  $texto" -ForegroundColor Yellow }
function Mal($texto) { Write-Host "   XX  $texto" -ForegroundColor Red }
function Info($texto) { Write-Host "       $texto" }

function Dc { & docker compose -f $compose --profile servicios @args }

# `docker ps` se cuelga sin error cuando Docker Desktop está trabado: se prueba con tiempo límite.
function Test-DockerResponde([int]$segundos = 20) {
    $job = Start-Job { docker info --format '{{.ServerVersion}}' 2>$null; $LASTEXITCODE }
    $listo = Wait-Job $job -Timeout $segundos
    $salida = if ($listo) { Receive-Job $job } else { $null }
    Remove-Job $job -Force
    return ($listo -and $salida -and ($salida[-1] -eq 0))
}

function Get-RutaDockerDesktop {
    $cli = (Get-Command docker -ErrorAction SilentlyContinue).Source
    $candidatos = @()
    if ($cli) { $candidatos += Join-Path (Split-Path (Split-Path (Split-Path $cli))) 'Docker Desktop.exe' }
    $candidatos += 'D:\Docker\Desktop\Docker Desktop.exe', 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
    return $candidatos | Where-Object { Test-Path $_ } | Select-Object -First 1
}

function Confirm-Docker {
    Paso 'Docker Desktop'
    if (Test-DockerResponde) { Bien 'responde'; return $true }
    $proceso = Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue
    if ($proceso) {
        Aviso 'está abierto pero no responde (lo de siempre tras días abierto). Esperando 2 min por si está arrancando...'
    } else {
        $exe = Get-RutaDockerDesktop
        if (-not $exe) { Mal 'no encuentro Docker Desktop.exe: ábrelo a mano y vuelve a correr esto.'; return $false }
        Info "abriendo $exe"
        Start-Process $exe
    }
    $limite = (Get-Date).AddMinutes(4)
    while ((Get-Date) -lt $limite) {
        Start-Sleep -Seconds 10
        if (Test-DockerResponde 15) { Bien 'responde'; return $true }
        Info 'todavía no...'
    }
    Mal 'Docker no respondió en 4 min. Reinícialo: ícono de la bandeja -> Restart (o ciérralo y ábrelo) y vuelve a correr esto.'
    return $false
}

function Get-Contenedor {
    $lineas = Dc ps -a --format json 2>$null
    if (-not $lineas) { return @() }
    $texto = ($lineas -join "`n").Trim()
    if ($texto.StartsWith('[')) { return $texto | ConvertFrom-Json }
    return $lineas | Where-Object { $_.Trim() } | ForEach-Object { $_ | ConvertFrom-Json }
}

function Show-Contenedor {
    foreach ($c in Get-Contenedor) {
        $salud = if ($c.Health) { " ($($c.Health))" } else { '' }
        Info ('{0,-20} {1}{2}' -f $c.Service, $c.State, $salud)
    }
}

function Get-Cola {
    $json = Dc exec -T rabbitmq rabbitmqctl -q -p contextapp list_queues name messages messages_unacknowledged consumers --formatter json 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $json) { return $null }
    # Entre paréntesis: en PowerShell 5.1, ConvertFrom-Json entrega el arreglo como UN objeto
    # y `Get-Cola | Where-Object name -eq ...` devolvía la lista entera (ingesta.q salía vacío).
    return (($json -join "`n") | ConvertFrom-Json)
}

function Invoke-SqlPC([string]$sql) {
    $r = Dc exec -T postgres-servicios psql -U contextapp -d contextapp_servicios -tAc $sql 2>$null
    if ($LASTEXITCODE -ne 0) { return $null }
    return ($r -join '').Trim()
}

# Supabase se consulta por internet: un corte pasajero dejaba la cifra en blanco
# sin explicar nada (07/11). Se reintenta 3 veces antes de rendirse.
function Invoke-SqlSupabase([string]$sql) {
    Push-Location $raiz
    try {
        foreach ($intento in 1..3) {
            $r = & supabase db query --linked --project-ref $proyectoReal -o json $sql 2>$null
            if ($LASTEXITCODE -eq 0 -and $r) {
                try { return (($r -join "`n") | ConvertFrom-Json).rows } catch { $null = $_ }
            }
            if ($intento -lt 3) { Start-Sleep -Seconds 3 }
        }
        return $null
    } finally { Pop-Location }
}

# Participantes en recolección cuya sesión revocó Supabase entera: el celular
# sigue capturando, pero no envía nada hasta que la persona vuelve a entrar
# (docs/HALLAZGOS.md → sesiones revocadas). Al 14/11 nadie se enteraba: P02
# estuvo 40 h sin enviar. Se mira solo la sesión más reciente de cada uno: una
# sesión vieja abandonada (de un ingreso anterior, o de antes de borrar datos)
# puede conservar tokens sin revocar y ocultaba a quien quedó sin la actual.
# Siempre devuelve una fila, aunque no haya nadie, porque PowerShell convierte
# una lista vacía en $null y eso se leería como "no pude leer Supabase".
# La prueba es infra/test_sesiones_caidas.sh.
$sqlSesionesCaidas = @"
with ultima as (
  select distinct on (s.user_id) s.user_id, s.id
  from auth.sessions s
  order by s.user_id, s.created_at desc, s.id
),
caidas as (
  select p.codigo, max(r.updated_at) as desde
  from public.participantes p
  join ultima u on u.user_id = p.id
  join auth.refresh_tokens r on r.session_id = u.id
  where p.retirado_en is null
    and (p.inicio_recoleccion is null or now() < public.fn_fin_recoleccion(p.inicio_recoleccion))
  group by p.id, p.codigo
  having bool_and(r.revoked)
)
select count(*) as n,
       coalesce(string_agg(codigo || ' desde ' || to_char(desde at time zone 'America/Lima', 'DD/MM HH24:MI'),
                           ', ' order by codigo), '') as lista
from caidas
"@

function Test-SesionesCaidas {
    Paso 'Sesiones de los participantes en recolección'
    $f = Invoke-SqlSupabase $sqlSesionesCaidas
    if ($null -eq $f) { Aviso 'no pude leer Supabase tras 3 intentos (¿internet?). Vuelve a correr estado en un rato.'; return }
    $n = [int]$f[0].n
    if ($n -eq 0) { Bien 'todos los que tuvieron sesión la tienen activa'; return }
    Aviso ("{0} sin sesión: {1}" -f $n, $f[0].lista)
    Info 'Su celular captura pero no envía. Pídeles que abran ContextApp y vuelvan a iniciar sesión con su misma cuenta.'
}

function Get-PendienteSupabase {
    $f = Invoke-SqlSupabase 'select count(*) as n from public.eventos_entrada where publicado_en is null'
    if ($null -eq $f) { return $null }
    return [int]$f[0].n
}

function Wait-ContenedorSano {
    Paso 'Esperando a que los contenedores estén sanos (Postgres puede tardar ~3 min si se apagó mal)'
    $limite = (Get-Date).AddMinutes(6)
    while ((Get-Date) -lt $limite) {
        $cs = Get-Contenedor
        $pg = $cs | Where-Object Service -eq 'postgres-servicios'
        $rb = $cs | Where-Object Service -eq 'rabbitmq'
        $bk = $cs | Where-Object Service -eq 'backend'
        $rl = $cs | Where-Object Service -eq 'relay'
        if ($pg.Health -eq 'healthy' -and $rb.Health -eq 'healthy' -and $bk.State -eq 'running' -and $rl.State -eq 'running') {
            Show-Contenedor; Bien 'todo arriba'; return $true
        }
        Info ("postgres={0}/{1}  rabbitmq={2}/{3}  backend={4}  relay={5}" -f $pg.State, $pg.Health, $rb.State, $rb.Health, $bk.State, $rl.State)
        Start-Sleep -Seconds 15
    }
    Show-Contenedor
    Mal 'no quedaron sanos en 6 min. Mira infra/README.md -> «Fallas conocidas» (postgres en recuperación: esperar; nunca down -v).'
    return $false
}

# Sigue el vaciado tramo por tramo: outbox de Supabase -> ingesta.q -> ingesta.eventos.
# «Healthy» no basta: el 06/11 el consumidor estaba cancelado con el contenedor sano.
function Wait-Vaciado([int]$Minutos) {
    Paso "Siguiendo el vaciado de lo acumulado (hasta $Minutos min)"
    $limite = (Get-Date).AddMinutes($Minutos)
    $antCola = $null; $antPend = $null; $quietaCola = 0; $quietoOutbox = 0; $reiniciados = @()
    while ((Get-Date) -lt $limite) {
        $pend = Get-PendienteSupabase
        $q = Get-Cola | Where-Object name -eq 'ingesta.q'
        $cola = if ($q) { [int]$q.messages } else { $null }
        $ult = Invoke-SqlPC "select to_char(max(guardado_en) at time zone 'America/Lima', 'DD/MM HH24:MI:SS') from ingesta.eventos"
        Info ("{0}  outbox sin publicar={1}  ingesta.q={2}  último guardado en la PC={3}" -f (Get-Date -Format 'HH:mm:ss'), $pend, $cola, $ult)
        if ($pend -eq 0 -and $cola -eq 0) { Bien 'lo acumulado ya llegó a la PC'; return $true }

        # Un tramo «quieto» 4 vueltas seguidas (~1,5 min) con trabajo pendiente = trabado.
        if ($null -ne $cola -and $cola -gt 0 -and $cola -eq $antCola) { $quietaCola++ } else { $quietaCola = 0 }
        if ($null -ne $pend -and $pend -gt 0 -and $pend -eq $antPend) { $quietoOutbox++ } else { $quietoOutbox = 0 }
        $trabado = if ($quietaCola -ge 4) { 'backend' } elseif ($quietoOutbox -ge 4) { 'relay' } else { $null }
        if ($trabado) {
            if ($reiniciados -notcontains $trabado) {
                Aviso "$trabado no avanza hace ~1,5 min (p. ej. consumidor cancelado). Lo reinicio una vez: deduplica por id, no se pierde nada."
                Dc restart $trabado | Out-Null
                $reiniciados += $trabado; $quietaCola = 0; $quietoOutbox = 0
            } else {
                Mal "$trabado sigue sin avanzar tras reiniciarlo. Revisa: docker logs --since 10m contextapp-fase1-$trabado-1"
                return $false
            }
        }
        $antCola = $cola; $antPend = $pend
        Start-Sleep -Seconds 15
    }
    Aviso "no terminó en $Minutos min; si los números bajaban, va bien: vuelve a mirar con 'estado'."
    return $false
}

# Mismo intervalo en las dos bases: últimas 48 h hasta hace 5 min (el barrido del outbox
# solo borra lo de más de 3 días, así que en esta ventana tienen que coincidir).
function Compare-Conteo {
    Paso 'Comparando conteos Supabase (outbox) vs PC (ingesta.eventos), últimas 48 h'
    $inv = [Globalization.CultureInfo]::InvariantCulture
    $hasta = (Get-Date).ToUniversalTime().AddMinutes(-5).ToString('yyyy-MM-dd HH:mm:ss', $inv) + '+00'
    $desde = (Get-Date).ToUniversalTime().AddHours(-48).ToString('yyyy-MM-dd HH:mm:ss', $inv) + '+00'
    $donde = "recibido_en >= '$desde' and recibido_en < '$hasta'"
    $f = Invoke-SqlSupabase "select count(*) as n from public.eventos_entrada where $donde"
    $sb = if ($f) { [int]$f[0].n } else { $null }
    $pc = Invoke-SqlPC "select count(*) from ingesta.eventos where $donde"
    Info "Supabase=$sb  PC=$pc"
    if ($null -eq $sb) { Aviso 'no pude leer Supabase tras 3 intentos (¿internet?). Vuelve a correr estado en un rato.'; return }
    if (-not $pc) { Aviso 'no pude leer la base de la PC: ¿está corriendo postgres-servicios?'; return }
    if ([int]$pc -eq $sb) { Bien 'coinciden' }
    else { Aviso ("difieren en {0}. Si el outbox aún tenía pendientes, repite con 'estado' en unos minutos; si no, revisa las DLQ y el log del backend." -f ($sb - [int]$pc)) }
}

function Test-DLQ {
    $colas = Get-Cola
    if ($null -eq $colas) { Aviso 'no pude leer las colas de RabbitMQ'; return }
    $con = $colas | Where-Object { $_.name -like '*.dlq' -and $_.messages -gt 0 }
    if ($con) { $con | ForEach-Object { Aviso "$($_.name) tiene $($_.messages) mensaje(s): ver el log del servicio (README -> DLQ)" } }
    else { Bien 'todas las DLQ en 0' }
}

function Get-UltimoRespaldo {
    Get-ChildItem (Join-Path $carpetaRespaldos 'servicios_*.dump') -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
}

function Backup-SiHaceFalta {
    Paso 'Respaldo del histórico'
    $u = Get-UltimoRespaldo
    if ($u -and $u.LastWriteTime -gt (Get-Date).AddHours(-$horasRespaldo)) {
        Bien ("el último es de hace {0:N1} h ({1}): no hace falta" -f ((Get-Date) - $u.LastWriteTime).TotalHours, $u.Name)
        return
    }
    if ($u) { Info "el último es $($u.Name): tiene más de $horasRespaldo h, respaldo ahora" } else { Info 'no hay respaldos: respaldo ahora' }
    if (-not (Test-Path $bashGit)) { Mal "no encuentro $bashGit"; return }
    $script = (Join-Path $raiz 'infra\respaldos\respaldar.sh') -replace '\\', '/'
    & $bashGit -lc "bash '$script'"
    if ($LASTEXITCODE -eq 0) { Bien 'respaldo hecho' } else { Mal 'el respaldo falló: mira la salida de arriba' }
}

# ---------------------------------------------------------------------------

Write-Host "ContextApp - $Accion ($(Get-Date -Format 'dd/MM/yyyy HH:mm'))" -ForegroundColor White

switch ($Accion) {
    'prender' {
        if (-not (Confirm-Docker)) { exit 1 }
        Paso 'Arrancando contenedores'
        if (-not (Get-Contenedor)) {
            Aviso 'no hay contenedores (¿se hizo down?): los creo con up -d --no-build'
            Dc up -d --no-build
        } else {
            Dc start
        }
        if ($LASTEXITCODE -ne 0) { Mal 'docker compose falló: mira el mensaje de arriba'; exit 1 }
        if (-not (Wait-ContenedorSano)) { exit 1 }
        $ok = Wait-Vaciado $MinutosVaciado
        Compare-Conteo
        Test-DLQ
        Test-SesionesCaidas
        Backup-SiHaceFalta
        Paso 'Listo'
        if ($ok) { Info 'Grafana: http://127.0.0.1:3000   RabbitMQ: http://127.0.0.1:15672' }
        else { Aviso 'quedó prendido, pero revisa los avisos de arriba' }
    }
    'apagar' {
        if (-not (Test-DockerResponde)) {
            Aviso 'Docker no responde: no hay nada que detener con orden. Si lo estaba, reinícialo antes de apagar para no dejar Postgres a medias.'
            exit 1
        }
        $q = Get-Cola | Where-Object name -eq 'ingesta.q'
        if ($q -and $q.messages -gt 0) { Info "ingesta.q tiene $($q.messages) mensaje(s): esperan en la cola, no se pierden" }
        $pg = Get-Contenedor | Where-Object Service -eq 'postgres-servicios'
        if ($pg.State -eq 'running') { Backup-SiHaceFalta }
        Paso 'Deteniendo contenedores (stop: conserva datos, volúmenes y colas)'
        Dc stop -t 30
        $vivos = Get-Contenedor | Where-Object State -eq 'running'
        if ($vivos) { Mal ("siguen corriendo: {0}" -f (($vivos.Service) -join ', ')); exit 1 }
        Bien 'todo detenido. Ya puedes apagar la PC.'
        Info 'Lo que envíen los celulares se acumula en el outbox de Supabase (~7 días de margen con 80 participantes).'
        Info "Al volver: powershell -ExecutionPolicy Bypass -File infra\proyecto.ps1 prender"
    }
    'estado' {
        if (-not (Test-DockerResponde)) { Aviso 'Docker no responde (cerrado o colgado)'; exit 1 }
        Paso 'Contenedores'
        Show-Contenedor
        Paso 'Colas'
        $colas = Get-Cola
        if ($colas) { $colas | Where-Object { $_.messages -gt 0 -or $_.name -in 'ingesta.q', 'calidad.q', 'paradas.q' } | ForEach-Object { Info ('{0,-16} mensajes={1} sin_confirmar={2} consumidores={3}' -f $_.name, $_.messages, $_.messages_unacknowledged, $_.consumers) } }
        Test-DLQ
        Paso 'Outbox de Supabase y PC'
        $pend = Get-PendienteSupabase
        if ($null -eq $pend) { Aviso 'no pude leer Supabase tras 3 intentos (¿internet?). Vuelve a correr estado en un rato.' }
        else { Info "sin publicar en Supabase: $pend" }
        Info "último guardado en la PC: $(Invoke-SqlPC "select to_char(max(guardado_en) at time zone 'America/Lima', 'DD/MM HH24:MI:SS') from ingesta.eventos")"
        Compare-Conteo
        Test-SesionesCaidas
        Paso 'Respaldo'
        $u = Get-UltimoRespaldo
        if ($u) { Info ("último: {0} (hace {1:N1} h)" -f $u.Name, ((Get-Date) - $u.LastWriteTime).TotalHours) } else { Aviso 'no hay respaldos' }
    }
}
