# UrbanMove 🚲🛴

Sistema distribuido de movilidad urbana (bicicletas y patinetes eléctricos compartidos en Las
Palmas de Gran Canaria) para la asignatura **Computación en la Nube** del Grado en Ingeniería
Informática (ULPGC). Enunciado: [urbanmove.pdf](docs/04-enunciado/urbanmove.pdf).

> **Estado (2026-12-13):** rama `prototipo1`. El sistema funciona de punta a punta en local
> (13 microservicios, 5 Lambdas, EventBridge + SQS, Data Lake, 7 data marts y 3 interfaces).
> Para aprobar falta sobre todo **documentación y evidencias**: ver [Pendiente para aprobar](#-pendiente-para-aprobar).

---

## ▶️ Cómo ejecutarlo

Solo hace falta **Docker Desktop** abierto (8 GB de RAM asignados como mínimo). No hay que
instalar Java, Maven, Python ni Terraform.

```bash
docker compose up -d --build
```

La primera vez tarda varios minutos. Compose lo hace todo en orden: PostgreSQL, LocalStack y
Keycloak → empaquetado de Lambdas → Terraform (bus de eventos, colas, Lambdas, S3) →
microservicios y gateway. Está listo cuando `docker compose ps` muestra los servicios `healthy`.

Abre **http://localhost:8080**. Contraseña `urbanmove` en todas las cuentas de prueba:

| App | URL | Usuario | Para qué |
|---|---|---|---|
| Usuario | http://localhost:8080/usuario/ | `ana`, `luis` (o registro) | Mapa, reservar, viajar, historial, perfil, incidencias |
| Operaciones | http://localhost:8080/operaciones/ | `operador` | Flota, mantenimiento, incidencias, recolocación, telemetría, eventos |
| Dashboard | http://localhost:8080/dashboard/ | `gerencia` | Indicadores de flota, reservas, viajes, demanda y salud del sistema |

### 📄 OpenAPI 3.0 / Swagger

- **Interfaz visual unificada (Swagger UI):** **http://localhost:8080/swagger/** (desplegable con los 13 microservicios, botón *Authorize* para JWT de Keycloak y *Try it out*).

Todos los microservicios exponen también su especificación **OpenAPI 3.0** (vía SpringDoc, configurada en `libs/platform-common`) en JSON bruto a través del gateway:

| Servicio | OpenAPI JSON |
|---|---|
| `identity` | http://localhost:8080/openapi/identity/v3/api-docs |
| `user-profiles` | http://localhost:8080/openapi/user-profiles/v3/api-docs |
| `zones` | http://localhost:8080/openapi/zones/v3/api-docs |
| `inventory` | http://localhost:8080/openapi/inventory/v3/api-docs |
| `availability` | http://localhost:8080/openapi/availability/v3/api-docs |
| `telemetry` | http://localhost:8080/openapi/telemetry/v3/api-docs |
| `reservations` | http://localhost:8080/openapi/reservations/v3/api-docs |
| `rides` | http://localhost:8080/openapi/rides/v3/api-docs |
| `incidents` | http://localhost:8080/openapi/incidents/v3/api-docs |
| `maintenance` | http://localhost:8080/openapi/maintenance/v3/api-docs |
| `relocation` | http://localhost:8080/openapi/relocation/v3/api-docs |
| `history` | http://localhost:8080/openapi/history/v3/api-docs |
| `analytics` | http://localhost:8080/openapi/analytics/v3/api-docs |

### 📐 Arquitectura C4 (Structurizr) y Contratos

- **Visor interactivo C4 (Structurizr vNext):**
  ```bash
  docker compose --profile docs up -d structurizr
  ```
  Abre **http://localhost:8090** para explorar las vistas `SystemContext`, `Containers`, `LocalDeployment` y los diagramas de componentes extraídos automáticamente (`!components`) de `reservations` y `rides`. Fuente: [workspace.dsl](docs/01-arquitectura/workspace.dsl).
- **Contratos de eventos (JSON Schema):** [contracts/](contracts/README.md) (`envelope.v1.json`).

### ✅ Calidad, Cobertura (JaCoCo & pytest-cov) y CI

- **Java — tests + puerta de cobertura JaCoCo:** `mvn -B -ntp clean verify` genera los informes HTML en `services/<nombre>/target/site/jacoco/index.html` y bloquea PRs si la cobertura de líneas cae por debajo de `<jacoco.line.minimum>` en [pom.xml](pom.xml).
- **Python (5 Lambdas) — `uv` + `ruff` + `pytest-cov` (`--cov-fail-under=80`):**
  ```bash
  uv run ruff check infra/lambdas scripts/load
  uv run pytest
  ```
  Cobertura actual verificada (**91.88% total**, 12/12 tests OK):

  | Lambda | Cobertura |
  |---|---:|
  | `analytics_ingest` | **100%** |
  | `reservation_expiration` | **100%** |
  | `mart_builder` | **92%** |
  | `maintenance_detection` | **89%** |
  | `demand_relocation` | **85%** |
  | **Total** | **91.88%** |

- **Pruebas de carga (Locust):** botón **⚡ Locust** en `/dashboard/` o:
  ```bash
  docker compose --profile load up -d locust   # http://localhost:8089
  ```
- **Tests DSL / CI:** `python -m unittest discover -s scripts/tests -p "test_*.py" -v`.
- **GitHub Actions (`.github/workflows/ci.yml`):** usa variables centralizadas (`${{ env.* }}`), permisos mínimos (`contents: read`) y ejecuta en cada push/PR:
  1. `test`: `mvn clean verify` (tests + puerta JaCoCo + artefacto `jacoco-coverage-reports`).
  2. `docker-build`: matriz de build de imágenes Docker (`reservations`, `rides`, `availability`, `zones`) con caché Buildx.
  3. `terraform`: empaquetado de Lambdas + `fmt/validate/plan` (GitHub Secrets con fallback seguro).
  4. `structurizr`: compila `reservations` y `rides`, valida `workspace.dsl` y exporta Mermaid/PlantUML (`structurizr-architecture-diagrams`).
  5. `lambdas`: `ruff check` + `pytest-cov` (resumen en `$GITHUB_STEP_SUMMARY` + artefacto `coverage-lambdas.xml`).
- **Resumen detallado de estas mejoras:** [BITACORA-CALIDAD-CI-Y-ARQUITECTURA.md](docs/02-desarrollo/BITACORA-CALIDAD-CI-Y-ARQUITECTURA.md).

Parar: `docker compose down` · Parar y borrar datos: `docker compose down -v`

Tests (en contenedor, sin JDK local):

```bash
docker run --rm -v "${PWD}:/app" -v /var/run/docker.sock:/var/run/docker.sock -w /app maven:3.9.9-eclipse-temurin-21 mvn -q test
```

Demos guiadas de los 5 flujos del enunciado (§11) en [PROTOTIPO-1.md](docs/02-desarrollo/PROTOTIPO-1.md#3-demos-guiadas).

---

## 🏗️ Qué hay construido

```text
Apps (usuario · operaciones · dashboard) ──► Gateway nginx ──► 13 microservicios Spring Boot
                                                                 │ (una BD PostgreSQL por servicio)
                                                                 │ outbox → EventBridge
                                                                 ▼
                              SQS por consumidor (+ DLQ) ──► servicios consumidores y 5 Lambdas
                                                                 │
                                            S3 Data Lake (raw / trusted) + analytics_db (7 marts)
```

| Pieza | Implementación |
|---|---|
| Interfaces | 3 apps web en blanco y negro con vídeo de fondo (`clients/`), servidas por nginx |
| Identidad | Keycloak (roles `USER`, `MAINTENANCE`, `ADMIN`) + servicio `identity` como fachada |
| Microservicios | `identity`, `user-profiles`, `zones`, `inventory`, `availability`, `telemetry`, `reservations`, `rides`, `incidents`, `maintenance`, `relocation`, `history`, `analytics` |
| Librería común | `libs/platform-common`: sobre de evento, event store + outbox, consumidor SQS idempotente, JWT, correlation id, errores RFC 7807 |
| Eventos | EventBridge `urbanmove-bus` + 11 colas SQS con DLQ, una por consumidor |
| Lambdas | `reservation-expiration`, `maintenance-detection`, `analytics-ingest`, `mart-builder`, `demand-relocation` |
| Data Lake | S3: `raw/`, `trusted/` y `quarantine/`, particionado por productor, tipo y fecha |
| Data marts | `mart_flota`, `mart_reservas`, `mart_viajes`, `mart_demanda`, `mart_mantenimiento`, `mart_operaciones`, `mart_usuarios` |
| Decisión analítica | Déficit en `mart_demanda` → `DemandHotspotDetected` → orden de recolocación automática |
| Infraestructura | Docker Compose + LocalStack; Terraform para EventBridge, SQS, DLQ, Lambda y S3 |
| CI | GitHub Actions: tests Maven, empaquetado de Lambdas y `terraform fmt/validate/plan` |

Flujos verificados de punta a punta: reserva → viaje → Data Lake; batería baja → orden
automática → taller → vuelta a la calle; incidencia → orden de reparación; déficit de demanda →
recolocación; expiración automática de reservas; caída de un servicio sin perder eventos.
Tests: 48 en verde (13 servicios + `platform-common`).

---

## ☁️ ¿LocalStack o AWS?

El enunciado permite LocalStack (§9: «AWS Academy, AWS real, LocalStack o un entorno local»)
siempre que se justifique en el PDF. **Decisión actual: LocalStack + Docker Compose** para
desarrollo y defensa, por coste cero, reproducibilidad con un solo comando y cobertura completa
de EventBridge, SQS, DLQ, Lambda y S3. AWS Academy queda como opción si sobra tiempo; la guía
está en [AWS-MIGRATION-GUIDE.md](docs/03-operacion/AWS-MIGRATION-GUIDE.md). Desplegar en ECS
con ECR, o usar CloudWatch, DynamoDB y SNS, suma como ampliación (§15), pero no es necesario
para aprobar.

---

## ✅ Mínimos para aprobar (§14)

| Requisito | Estado |
|---|---|
| 3 interfaces diferenciadas | ✅ |
| ≥ 10 microservicios atómicos con los obligatorios | ✅ 13 (Adquisiciones fusionada en `inventory`: justificar en el PDF) |
| Historial como servicio independiente | ✅ `history` |
| ≥ 3 Lambdas | ✅ 5 |
| Bus, cola o tópico asíncrono | ✅ EventBridge + SQS |
| Data Lake raw / trusted / curated | ✅ raw y trusted en S3, curated en `analytics_db` |
| ≥ 4 data marts | ✅ 7 |
| Recolocación a partir de la demanda | ✅ |
| Dashboard con flota, reservas, viajes, mantenimiento, recolocación y salud | ✅ |
| Tolerancia a fallos (≥ 4 mecanismos) | ✅ colas, DLQ, idempotencia, timeouts, reintentos, health checks, outbox |
| Dos fallos simulados o probados **con evidencia** | ⚠️ funcionan, faltan capturas y documentarlos |
| Justificación de escalabilidad | ⚠️ falta redactarla (2 cuellos de botella y su mitigación) |
| Documentación: diagramas, contratos API y eventos, propiedad de datos, ≥ 2 ADRs | ⚠️ existe, pero incompleta y desactualizada (ver abajo) |
| Pipeline con pruebas, **construcción de artefactos o imágenes** y evidencias | ⚠️ falta `docker build` / `mvn package` en el CI y su captura |
| PDF final y defensa de todos los miembros | ❌ falta el PDF |

---

## 📋 Pendiente para aprobar

Por orden de prioridad:

1. **PDF final** (§13, §17): reparto de trabajo, arquitectura, decisiones, justificación de
   LocalStack y de la fusión de Adquisiciones, pruebas, evidencias, problemas encontrados y
   sección de recursos, coste y credenciales.
2. **Documentación coherente con el código** (§4.2):
   - 4 diagramas de secuencia: reserva, inicio de viaje, retirada por mantenimiento y recolocación.
   - Vista de componentes de 2 servicios críticos (por ejemplo `reservations` y `rides`).
   - Actualizar `ARCHITECTURE.md`: todavía menciona Grafana, Prometheus, Resilience4j y
     `MaintenanceStarted`. El diagrama de estados correcto está en `PROTOTIPO-1.md`.
   - Marcar como sustituidos los ADR 0005 (Grafana) y 0007 (event sourcing en todo).
   - Documentar los endpoints (método, payload, códigos) y actualizar `EVENTS.md` con los
     eventos que se publican de verdad.
3. **Evidencias de dos fallos** (§7.1, §11.5): por ejemplo, parar `history` y ver que los
   eventos esperan en SQS y se procesan al volver; una Lambda que falla y deja el mensaje en la DLQ.
4. **CI:** añadir la construcción de imágenes Docker y guardar la captura del pipeline en verde.

Mejoras opcionales que suben nota (§15): OpenAPI y AsyncAPI, pruebas de carga con Locust,
Checkstyle o Spotless en el CI, tests de las Lambdas, Resilience4j, Prometheus y despliegue en AWS Academy.

---

## 🗂️ Estructura del repositorio

```text
clients/                 usuario/ · operaciones/ · dashboard/ · shared/ (estilo, vídeo, cliente API)
libs/platform-common/    código común de los microservicios
services/<servicio>/     13 microservicios (+ core-fleet, MVP anterior, fuera de Compose)
infra/gateway/           nginx: sirve las apps y enruta /api/*
infra/keycloak/          realm, roles y usuarios de prueba
infra/lambdas/           5 Lambdas en Python y su script de empaquetado
infra/terraform/         EventBridge, SQS, DLQ, Lambda, S3 (LocalStack o AWS)
scripts/                 atajos de arranque
docs/                    gestión, arquitectura, desarrollo, operación y enunciado
.github/workflows/       CI
docker-compose.yml       plataforma local completa
```

---

## 📚 Documentación

- [PROTOTIPO-1.md](docs/02-desarrollo/PROTOTIPO-1.md): **empezar aquí**. Qué hay, servicios y eventos reales, Lambdas, estados, demos y diferencias con el diseño.
- [Deuda y roadmap](docs/00-gestion/DEUDA-Y-ROADMAP-2026-11-24.md) y [traspaso de sesión](docs/02-desarrollo/SESSION-HANDOFF-PROTOTIPO-1.md).
- [Arquitectura](docs/01-arquitectura/ARCHITECTURE.md), [eventos](docs/01-arquitectura/EVENTS.md), [arquitectura de datos](docs/01-arquitectura/DATA-ARCHITECTURE.md), [modelo](docs/01-arquitectura/DATA-MODEL.md) y [diccionario de datos](docs/01-arquitectura/DATA-DICTIONARY.md). Diseño original: parte está desactualizada respecto al prototipo.
- [ADRs](docs/01-arquitectura/adr/): 13 decisiones arquitectónicas.
- [CI/CD](docs/03-operacion/CI-CD.md), [Terraform completo](docs/03-operacion/TERRAFORM-FULL.md) y [migración a AWS](docs/03-operacion/AWS-MIGRATION-GUIDE.md).
- [Estándares de código](docs/02-desarrollo/CODE-STANDARDS.md), [pruebas](docs/02-desarrollo/TESTING.md), [contenedores](docs/02-desarrollo/CONTAINERS.md) y [entorno local](docs/02-desarrollo/LOCAL-DEV.md).
- [Plan maestro](docs/00-gestion/PLAN.md), [plan de acción](docs/00-gestion/ACTION-PLAN.md), [kickoff](docs/00-gestion/KICKOFF.md) y [flujo de GitHub](docs/00-gestion/GITHUB-WORKFLOW.md).
- [Índice de toda la documentación](docs/README.md).

---

## 🔐 Seguridad

- `.env` está ignorado; solo se versiona `.env.example`. Compose tiene valores por defecto de
  desarrollo para que funcione sin `.env`.
- Las cuentas de prueba y las credenciales de LocalStack (`test`/`test`) son solo para local.
- La API pública no expone `/internal/*` (solo lo usan las Lambdas dentro de la red de Docker),
  y cada servicio valida el JWT de Keycloak y los roles.
- El vídeo de fondo (`clients/shared/bg.mp4`) es de un autor externo: si el repositorio se hace
  público, hay que sustituirlo por uno propio o con licencia libre.

---

## 👥 Equipo

Proyecto de 3 personas. Reparto propuesto en [PLAN.md](docs/00-gestion/PLAN.md#20-reparto-del-equipo);
el reparto real debe constar en el PDF final (§12).

## 📄 Licencia

Proyecto académico. Uso educativo.
