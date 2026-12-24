# Resumen Consolidado de Mejoras — Diciembre 2026

> **Rama actual:** `feature/lambdas-pytest-locust` (PR #2 hacia `prototipo1`)  
> **PR anterior integrada:** PR #1 (`feature/ci-structurizr-c4` → `prototipo1`, commit `dc93b47`)  
> **Fecha:** 2026-12-24

---

## 1. Qué está listo y funcionando

| Área | Implementación | Acceso / Verificación |
|---|---|---|
| **OpenAPI 3.0 & Swagger UI** | SpringDoc `2.6.0` en `libs/platform-common` (JWT Bearer Keycloak) + Swagger UI unificado para los 13 microservicios | `http://localhost:8080/swagger/` · `/openapi/<servicio>/v3/api-docs` |
| **Contratos de eventos** | JSON Schema del sobre canónico (`contracts/events/envelope.v1.json`) | [`contracts/README.md`](../../contracts/README.md) |
| **Arquitectura C4 (Structurizr vNext)** | `docs/01-arquitectura/workspace.dsl` con `SystemContext`, `Containers`, `LocalDeployment` y `!components` de `reservations` y `rides` | `docker compose --profile docs up -d structurizr` → `http://localhost:8090` |
| **Cobertura Java (JaCoCo)** | `jacoco-maven-plugin:0.8.12` con `prepare-agent`, `report` y `check` (`<jacoco.line.minimum>0.06</jacoco.line.minimum>`) | `mvn -B -ntp clean verify` · artefacto `jacoco-coverage-reports` |
| **Tests & Cobertura Python (5 Lambdas)** | `uv` + `pytest` + `pytest-cov` (`--cov-fail-under=80`) + `ruff` | `uv run ruff check infra/lambdas scripts/load` · `uv run pytest` |
| **Pruebas de carga (Locust)** | `scripts/load/locustfile.py` (`RiderUser` y `OpsUser`) + servicio opcional `locust` + botón en el Dashboard | Botón **⚡ Locust** en `/dashboard/` · `docker compose --profile load up -d locust` → `http://localhost:8089` |
| **CI/CD (GitHub Actions)** | 5 jobs con variables `${{ env.* }}`, permisos `contents: read`, `concurrency`, GitHub Secrets con fallback seguro y `$GITHUB_STEP_SUMMARY` | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) |

---

## 2. Cobertura real verificada

### 2.1. Python — 5 Lambdas (`uv run pytest` · **91.88% total**, 12/12 OK)

| Lambda | Sentencias | Falladas | Cobertura |
|---|---:|---:|---:|
| `analytics_ingest` | 38 | 0 | **100%** |
| `reservation_expiration` | 14 | 0 | **100%** |
| `mart_builder` | 71 | 6 | **92%** |
| `maintenance_detection` | 27 | 3 | **89%** |
| `demand_relocation` | 47 | 7 | **85%** |
| **Total** | **197** | **16** | **91.88%** |

### 2.2. Java — 13 Microservicios (JaCoCo)

| Servicio | Líneas cubiertas | Cobertura |
|---|---:|---:|
| `telemetry` | 30 / 31 | **96.8%** |
| `rides` | 87 / 126 | **69.0%** |
| `reservations` | 76 / 126 | **60.3%** |
| `zones` | 28 / 48 | **58.3%** |
| `availability` | 156 / 271 | **57.6%** |
| `analytics` | 30 / 66 | **45.5%** |
| `user-profiles` | 8 / 21 | **38.1%** |
| `history` | 13 / 36 | **36.1%** |
| `maintenance` | 30 / 106 | **28.3%** |
| `inventory` | 25 / 106 | **23.6%** |
| `relocation` | 33 / 150 | **22.0%** |
| `incidents` | 7 / 35 | **20.0%** |
| `identity` | 11 / 168 | **6.5%** |

---

## 3. Próximos pasos recomendados
1. Ampliar tests de `identity` para subir `<jacoco.line.minimum>` en `pom.xml` de `0.06` a `0.20`+.
2. Añadir `scripts/simulate_events.py` (ejecutado con `uv`) para generar telemetría, baterías bajas y picos de demanda en las 7 zonas durante la demo.
3. Añadir **Spotless** en Maven para formateo/estilo Java automático (`mvn spotless:check` / `apply`).
4. Completar los JSON Schema en `contracts/events/` (`VehicleReserved`, `TripRecorded`, `DemandHotspotDetected`, `MaintenanceOrderOpened`).
5. Capturar las evidencias de los 2 fallos controlados (caída de `history` / mensaje en DLQ) y redactar el PDF final unificado (§13 y §17 de `urbanmove.pdf`).
