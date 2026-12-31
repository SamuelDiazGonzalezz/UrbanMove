#!/usr/bin/env sh
# Verifica en vivo la segmentación de redes de Docker Compose en UrbanMove.
set -u

failures=0

check_exec() {
  label="$1"
  container="$2"
  host="$3"
  port="$4"
  expected="$5"

  if docker exec "$container" sh -c "nc -z -w 2 $host $port" >/dev/null 2>&1; then
    actual=0
  else
    actual=1
  fi

  if [ "$actual" -eq "$expected" ]; then
    echo "[PASS] $label"
  else
    echo "[FAIL] $label (esperado=$expected, actual=$actual)"
    failures=$((failures + 1))
  fi
}

check_ephemeral() {
  label="$1"
  network="$2"
  host="$3"
  port="$4"
  expected="$5"

  if docker run --rm --network "$network" alpine:3.20 sh -c "nc -z -w 2 $host $port" >/dev/null 2>&1; then
    actual=0
  else
    actual=1
  fi

  if [ "$actual" -eq "$expected" ]; then
    echo "[PASS] $label"
  else
    echo "[FAIL] $label (esperado=$expected, actual=$actual)"
    failures=$((failures + 1))
  fi
}

echo "=== Verificación de segmentación de redes UrbanMove ==="

# Permitidos (expected=0)
check_exec "gateway -> zones:8080 (proxy-net)" urbanmove-gateway zones 8080 0
check_exec "reservations -> postgres:5432 (data-net)" urbanmove-reservations postgres 5432 0
check_exec "identity -> keycloak:8080 (app-net)" urbanmove-identity keycloak 8080 0
check_ephemeral "lambda-net -> postgres:5432" urbanmove-lambda-net postgres 5432 0
check_ephemeral "lambda-net -> reservations:8080" urbanmove-lambda-net reservations 8080 0
check_ephemeral "lambda-net -> maintenance:8080" urbanmove-lambda-net maintenance 8080 0
check_ephemeral "lambda-net -> localstack:4566" urbanmove-lambda-net localstack 4566 0

# Bloqueados (expected=1)
check_exec "gateway X postgres:5432" urbanmove-gateway postgres 5432 1
check_exec "gateway X localstack:4566" urbanmove-gateway localstack 4566 1
check_exec "gateway X keycloak:8080" urbanmove-gateway keycloak 8080 1
check_ephemeral "lambda-net X gateway:80" urbanmove-lambda-net gateway 80 1
check_ephemeral "data-net X Internet (1.1.1.1:443)" urbanmove-data-net 1.1.1.1 443 1

if [ "$failures" -gt 0 ]; then
  echo "Resultado: $failures prueba(s) fallida(s)."
  exit 1
fi
echo "Resultado: todas las pruebas de segmentación pasaron."
