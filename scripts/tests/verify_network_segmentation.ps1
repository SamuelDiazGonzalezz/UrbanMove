<#
.SYNOPSIS
  Verifica en vivo la segmentación de redes de Docker Compose en UrbanMove.
.DESCRIPTION
  Comprueba tanto rutas PERMITIDAS como BLOQUEADAS mediante docker exec y
  contenedores efímeros. Requiere el stack levantado (docker compose up -d).
#>
$ErrorActionPreference = "Continue"
$failures = 0

function Test-FromContainer {
    param(
        [string]$Label,
        [string]$Container,
        [string]$HostTarget,
        [int]$Port,
        [bool]$ExpectSuccess
    )
    docker exec $Container sh -c "nc -z -w 2 $HostTarget $Port" *> $null
    $ok = ($LASTEXITCODE -eq 0)
    if ($ok -eq $ExpectSuccess) {
        $status = if ($ExpectSuccess) { "OK (permitido)" } else { "OK (bloqueado)" }
        Write-Host "[PASS] $Label -> $status" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] $Label (esperado=$ExpectSuccess, actual=$ok)" -ForegroundColor Red
        $script:failures++
    }
}

function Test-FromEphemeral {
    param(
        [string]$Label,
        [string]$Network,
        [string]$HostTarget,
        [int]$Port,
        [bool]$ExpectSuccess
    )
    docker run --rm --network $Network alpine:3.20 sh -c "nc -z -w 2 $HostTarget $Port" *> $null
    $ok = ($LASTEXITCODE -eq 0)
    if ($ok -eq $ExpectSuccess) {
        $status = if ($ExpectSuccess) { "OK (permitido)" } else { "OK (bloqueado)" }
        Write-Host "[PASS] $Label -> $status" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] $Label (esperado=$ExpectSuccess, actual=$ok)" -ForegroundColor Red
        $script:failures++
    }
}

Write-Host "=== Verificación de segmentación de redes UrbanMove ===" -ForegroundColor Cyan

# Permitidos
Test-FromContainer "gateway -> zones:8080 (proxy-net)" "urbanmove-gateway" "zones" 8080 $true
Test-FromContainer "reservations -> postgres:5432 (data-net)" "urbanmove-reservations" "postgres" 5432 $true
Test-FromContainer "identity -> keycloak:8080 (app-net)" "urbanmove-identity" "keycloak" 8080 $true
Test-FromEphemeral "lambda-net -> postgres:5432" "urbanmove-lambda-net" "postgres" 5432 $true
Test-FromEphemeral "lambda-net -> reservations:8080" "urbanmove-lambda-net" "reservations" 8080 $true
Test-FromEphemeral "lambda-net -> maintenance:8080" "urbanmove-lambda-net" "maintenance" 8080 $true
Test-FromEphemeral "lambda-net -> localstack:4566" "urbanmove-lambda-net" "localstack" 4566 $true

# Bloqueados
Test-FromContainer "gateway X postgres:5432" "urbanmove-gateway" "postgres" 5432 $false
Test-FromContainer "gateway X localstack:4566" "urbanmove-gateway" "localstack" 4566 $false
Test-FromContainer "gateway X keycloak:8080" "urbanmove-gateway" "keycloak" 8080 $false
Test-FromEphemeral "lambda-net X gateway:80" "urbanmove-lambda-net" "gateway" 80 $false
Test-FromEphemeral "data-net X Internet (1.1.1.1:443)" "urbanmove-data-net" "1.1.1.1" 443 $false

if ($failures -gt 0) {
    Write-Host "`nResultado: $failures prueba(s) fallida(s)." -ForegroundColor Red
    exit 1
}
Write-Host "`nResultado: todas las pruebas de segmentación pasaron." -ForegroundColor Green
exit 0
