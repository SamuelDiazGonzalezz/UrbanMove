# Bitácora: OpenAPI, Structurizr C4, JaCoCo, Contratos y CI/CD

> **Rama:** `feature/ci-structurizr-c4` (PR #1 hacia `prototipo1`)  
> **Fecha:** 2026-12-24  
> **Objetivo:** Dejar documentadas todas las mejoras de arquitectura visible, calidad automatizada y CI/CD añadidas en esta iteración.

---

## 1. OpenAPI 3.0 y Swagger UI unificado
- Añadido `springdoc-openapi-starter-webmvc-ui:2.6.0` en `libs/platform-common/pom.xml` (heredado por los 13 microservicios).
- Creado [`OpenApiConfig.java`](../../libs/platform-common/src/main/java/com/urbanmove/common/config/OpenApiConfig.java) con título dinámico por servicio y esquema JWT Bearer (`bearerAuth`) de Keycloak.
- Permitido acceso público en `SecurityConfig.java` a `/v3/api-docs/**`, `/swagger-ui/**` y `/swagger-ui.html`.
- Añadida interfaz visual unificada en **http://localhost:8080/swagger/** ([`clients/swagger/index.html`](../../clients/swagger/index.html)) y rutas `/openapi/<servicio>/v3/api-docs` en `infra/gateway/nginx.conf`.

## 2. Arquitectura C4 como código (Structurizr vNext)
- Creado [`docs/01-arquitectura/workspace.dsl`](../01-arquitectura/workspace.dsl) modelando:
  - 3 actores, 3 apps web, Nginx Gateway, Keycloak, **13 microservicios**, PostgreSQL (14 bases), EventBridge, 11 colas SQS + DLQ, **5 Lambdas Python** y Data Lake S3 (`raw/trusted/quarantine`).
  - Vistas `SystemContext`, `Containers`, `LocalDeployment` y **2 vistas automáticas de componentes (`!components`)** para **`reservations`** y **`rides`** (cumple `urbanmove.pdf` §4.2).
- Añadido servicio opcional `structurizr` en `docker-compose.yml` usando la imagen consolidada **`structurizr/structurizr:latest`** (`command: ["local"]`, perfil `docs`, puerto `8090`).
- Ignorados los archivos de caché runtime (`docs/01-arquitectura/.structurizr/` y `workspace.json`) en `.gitignore`.

## 3. Cobertura de tests con JaCoCo y puerta de calidad en PRs
- Configurado `org.jacoco:jacoco-maven-plugin:0.8.12` en el `pom.xml` padre (`prepare-agent`, `report`, `check` en fase `verify`, excluyendo `*Application.class`).
- Línea base real medida en los 13 servicios (`mvn -B -ntp test -pl "!services/core-fleet"`):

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

- Umbral inicial en `pom.xml`: `<jacoco.line.minimum>0.06</jacoco.line.minimum>` (6%). Objetivo recomendado al ampliar tests de `identity`: subir progresivamente a `0.20` → `0.40` → `0.60`.

## 4. Contratos de eventos
- Creado [`contracts/events/envelope.v1.json`](../../contracts/events/envelope.v1.json) (JSON Schema draft 2020-12 del sobre canónico validado por `analytics-ingest`) y [`contracts/README.md`](../../contracts/README.md).

## 5. Mejoras de CI/CD en GitHub Actions (`.github/workflows/ci.yml`)
- `concurrency` para cancelar ejecuciones obsoletas al actualizar PRs.
- Job **`test`**: ejecuta `mvn -B -ntp clean verify` (tests + puerta JaCoCo) y sube el artefacto `jacoco-coverage-reports`.
- Job **`terraform`**: lee `TF_VAR_db_password`, `TF_VAR_aws_access_key` y `TF_VAR_aws_secret_key` desde **GitHub Secrets** (con fallback seguro para que no falle en PRs sin secretos configurados).
- Job **`structurizr`**: compila `reservations` y `rides`, ejecuta [`scripts/tests/test_workspace_dsl.py`](../../scripts/tests/test_workspace_dsl.py) (6/6 OK), valida `workspace.dsl` con `structurizr/structurizr:latest`, exporta diagramas en **Mermaid y PlantUML C4** (con `chmod -R 777 build/structurizr` para usuario no-root) y los sube como artefacto `structurizr-architecture-diagrams`.
- Eliminada la rama ya fusionada `feature/openapi-swagger` (local y remota) para mantener una única rama activa y una única PR (#1).

## 6. Documentos añadidos y verificados sin secretos
- [`docs/00-gestion/DEUDA-Y-RECOMENDACION-LOCALSTACK.pdf`](../00-gestion/DEUDA-Y-RECOMENDACION-LOCALSTACK.pdf)
- [`docs/03-operacion/JUSTIFICACION-INFRAESTRUCTURA.md`](../03-operacion/JUSTIFICACION-INFRAESTRUCTURA.md)
