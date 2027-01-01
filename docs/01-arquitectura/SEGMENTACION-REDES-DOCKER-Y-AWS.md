# Segmentación de redes en Docker Compose y equivalencia con AWS

Este documento recoge el análisis de seguridad de la red local en [`docker-compose.yml`](../../docker-compose.yml), la topología segmentada implementada en la rama `feature/docker-network-segmentation`, la estrategia de pruebas (estáticas y en vivo) y su correspondencia con una arquitectura VPC real en AWS.

---

## 1. Problema original

Inicialmente todos los contenedores (`gateway`, los 13 microservicios, `postgres`, `keycloak`, `localstack`, `terraform` y las 5 Lambdas vía `LAMBDA_DOCKER_NETWORK`) compartían una única red `bridge` plana llamada `urbanmove-network`:

- Cualquier contenedor comprometido (incluido el `gateway` expuesto) podía alcanzar directamente `postgres:5432` y `localstack:4566`.
- No existía aislamiento entre capas ni bloqueo de salida a Internet en contenedores internos.
- Los puertos internos (`5432`, `4566`, `8081`) se publicaban en `0.0.0.0` en lugar de `127.0.0.1`.

> **Nota sobre LocalStack:** LocalStack Community no emula VPC, subredes, Security Groups ni NAT Gateways reales. La segmentación en Docker Compose no sustituye una VPC real en AWS, pero sí aplica el principio de mínimo privilegio en el entorno local y sirve como diseño demostrable en la defensa.

---

## 2. Topología segmentada (5 redes)

Se divide `urbanmove-network` en 5 redes Docker según el tráfico real de cada componente (incluidas las 5 funciones Lambda en `infra/lambdas/`):

| Red Docker | Nombre real | `internal` | Equivalente AWS | Servicios conectados |
|---|---|---|---|---|
| `edge-net` | `urbanmove-edge-net` | `false` | Subred pública / DMZ | `gateway`, `locust`, `terraform` (solo bootstrap `terraform init`) |
| `proxy-net` | `urbanmove-proxy-net` | **`true`** | Red interna ALB → servicios | `gateway`, 13 microservicios |
| `app-net` | `urbanmove-app-net` | **`true`** | Subred privada de aplicación | 13 microservicios, `keycloak`, `localstack`, `terraform` |
| `data-net` | `urbanmove-data-net` | **`true`** | Subred privada aislada de datos | `postgres`, 13 microservicios, `keycloak` |
| `lambda-net` | `urbanmove-lambda-net` | **`true`** | Subred privada de Lambdas | `localstack`, `postgres`, `reservations`, `maintenance` |

### Por qué 5 redes (y no 4)
Separar `proxy-net` de `app-net` impide además que el `gateway` alcance directamente `localstack:4566` o `keycloak:8080`. El `gateway` solo puede enrutar tráfico HTTP hacia los 13 microservicios.

### Por qué existe `lambda-net` y `LAMBDA_DOCKER_NETWORK`
En local, LocalStack no ejecuta el código Python dentro de su propio contenedor: lanza contenedores hijos usando `/var/run/docker.sock`. La variable `LAMBDA_DOCKER_NETWORK: urbanmove-lambda-net` indica a LocalStack en qué red debe arrancar esos contenedores.

Tráfico real verificado en `infra/lambdas/`:
- `analytics_ingest` → `localstack:4566` (S3)
- `mart_builder` → `postgres:5432` (`analytics_db`) y `localstack:4566`
- `demand_relocation` → `postgres:5432` (`analytics_db`) y `localstack:4566`
- `maintenance_detection` → `http://maintenance:8080`
- `reservation_expiration` → `http://reservations:8080`

Con `lambda-net`, las Lambdas alcanzan únicamente esos 4 servicios y no tienen acceso a `gateway`, `keycloak` ni a los otros 11 microservicios.

---

## 3. Endurecimiento de puertos publicados

- `gateway`: `${GATEWAY_PORT:-8080}:80` (punto de entrada público de la plataforma).
- `postgres`: `127.0.0.1:${POSTGRES_PORT:-5432}:5432`
- `localstack`: `127.0.0.1:${LOCALSTACK_PORT:-4566}:4566`
- `keycloak`: `127.0.0.1:${KEYCLOAK_PORT:-8081}:8080`
- `lambda-build`: permanece fuera de las redes internas porque necesita acceso a Internet para instalar dependencias con `pip`.

---

## 4. Limitaciones de Docker Compose frente a AWS

Docker Compose permite segmentar capas con redes y bloquear salida a Internet con `internal: true`, pero **no ofrece firewalls L3/L4 granulares por servicio y puerto** dentro de una misma red (por ejemplo: *"solo `reservations` puede hablar con `inventory:8080`, `history` no"*).

| Aspecto | Local (`docker-compose.yml`) | AWS producción |
|---|---|---|
| Segmentación | 5 redes Docker (`bridge` + `internal: true`) | VPC con subredes públicas, privadas y aisladas |
| Firewall por puerto/origen | Aislamiento por pertenencia a red | Security Groups + NACLs de mínimo privilegio |
| Acceso a BD | `data-net` + `127.0.0.1:5432` | RDS en subred privada sin IP pública |
| Cifrado en tránsito | HTTP/TCP interno en local | TLS en ALB (ACM), RDS y servicios |
| Credenciales | Variables de entorno / defaults de dev | IAM Roles + AWS Secrets Manager |
| Acceso a AWS APIs | `localstack:4566` | VPC Endpoints (S3, SQS, EventBridge, Secrets Manager) |
| Lambdas en red | `LAMBDA_DOCKER_NETWORK` | `vpc_config` (`subnet_ids`, `security_group_ids`) |

---

## 5. Estrategia de pruebas

### A. Tests estáticos de CI (sin Docker en ejecución)
Archivo: [`scripts/tests/test_docker_networks.py`](../../scripts/tests/test_docker_networks.py)

Se ejecuta mediante `python -m unittest discover -s scripts/tests -p "test_*.py" -v` y usa `docker compose config --format json` para validar la configuración **resuelta** (incluidos anclajes YAML `&service`):
1. Existen las 5 redes esperadas (`edge-net`, `proxy-net`, `app-net`, `data-net`, `lambda-net`).
2. `proxy-net`, `app-net`, `data-net` y `lambda-net` tienen `internal: true`.
3. `gateway` y `locust` **no** están en `data-net`, `app-net` ni `lambda-net`.
4. `locust` solo está en `edge-net`.
5. `postgres` **no** está en `edge-net`, `proxy-net` ni `app-net`.
6. `terraform` solo está en `app-net`.
7. Los 13 microservicios están en `proxy-net`, `app-net` y `data-net`.
8. `reservations` y `maintenance` (y solo ellos entre los microservicios) están además en `lambda-net`.
9. `LAMBDA_DOCKER_NETWORK` coincide exactamente con el nombre de `lambda-net` (`urbanmove-lambda-net`).
10. Los puertos de `postgres`, `localstack` y `keycloak` están ligados a `127.0.0.1`.

### B. Tests de conectividad en vivo (con el stack levantado)
Scripts:
- Windows PowerShell: [`scripts/tests/verify_network_segmentation.ps1`](../../scripts/tests/verify_network_segmentation.ps1)
- Linux / macOS: [`scripts/tests/verify_network_segmentation.sh`](../../scripts/tests/verify_network_segmentation.sh)

Comprueban con `docker exec` y contenedores efímeros:
- **Permitido:** `gateway → zones:8080`, `reservations → postgres:5432`, `identity → keycloak:8080`, `lambda-net → postgres:5432 / reservations:8080 / maintenance:8080 / localstack:4566`.
- **Bloqueado:** `gateway ✗ postgres:5432`, `gateway ✗ localstack:4566`, `lambda-net ✗ gateway:80`, `data-net ✗ Internet`.

---

## 6. Ejecución rápida

```bash
# Validar configuración y tests estáticos
docker compose config --quiet
python -m unittest discover -s scripts/tests -p "test_*.py" -v

# Verificar aislamiento real con el stack levantado (PowerShell)
./scripts/tests/verify_network_segmentation.ps1
```
