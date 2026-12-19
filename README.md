# UrbanMove 🚲🛴

Sistema distribuido de movilidad urbana (bicicletas y patinetes eléctricos) para la asignatura **Computación en la Nube** del Grado en Ingeniería Informática (ULPGC).

## ▶️ Cómo ejecutarlo

Solo necesitas **Docker Desktop** abierto (con al menos 8 GB de RAM asignados). No hace falta
instalar Java, Maven, Python ni Terraform.

> **Estado (2026-11-24):** la arquitectura vigente es el **Prototipo 1** (13 microservicios +
> 5 Lambdas); `core-fleet` queda como legado. Deuda y próximos pasos en
> [DEUDA-Y-ROADMAP-2026-11-24.md](docs/00-gestion/DEUDA-Y-ROADMAP-2026-11-24.md) y plan de
> plataforma completa en [TERRAFORM-FULL.md](docs/03-operacion/TERRAFORM-FULL.md).

```bash
docker compose up -d --build
```

La primera vez tarda varios minutos (compila los 13 servicios y descarga imágenes). Compose lo
hace todo en orden: PostgreSQL, LocalStack y Keycloak → empaquetado de Lambdas → Terraform
(bus de eventos, colas, Lambdas, S3) → microservicios y gateway. Está listo cuando
`docker compose ps` muestra los servicios como `healthy`.

Abre **http://localhost:8080** (contraseña `urbanmove` en todas las cuentas de prueba):

| App | URL | Usuario |
|---|---|---|
| Usuario | http://localhost:8080/usuario/ | `ana` o `luis` (o regístrate) |
| Operaciones | http://localhost:8080/operaciones/ | `operador` |
| Dashboard | http://localhost:8080/dashboard/ | `gerencia` |

### 📄 OpenAPI 3.0 / Swagger

Todos los microservicios exponen su especificación **OpenAPI 3.0** (vía SpringDoc, configurada en `libs/platform-common`) en `/v3/api-docs` y su interfaz **Swagger UI** en `/swagger-ui.html`. Con el entorno levantado, el gateway publica cada contrato JSON en:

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

Parar: `docker compose down` · Parar y borrar datos: `docker compose down -v`

Demos guiadas (viaje, mantenimiento, recolocación, expiración, fallo parcial) y diferencias con
el diseño en [PROTOTIPO-1.md](docs/02-desarrollo/PROTOTIPO-1.md).

> **Estado:** Prototipo 1 (rama `prototipo1`): 13 microservicios, EventBridge + SQS, 5 Lambdas,
> Data Lake, 7 data marts y tres interfaces (usuario, operaciones y dashboard).
> El MVP anterior (`core-fleet`) sigue documentado en el [manual de pruebas del MVP](docs/02-desarrollo/MANUAL-PRUEBAS-MVP.md).

---

## 🎯 Objetivo

Diseñar, implementar y desplegar una arquitectura académica que demuestre:

- 10 microservicios atómicos con responsabilidades y datos propios.
- 3 interfaces diferenciadas: usuario, mantenimiento/operaciones y dashboard.
- Comunicación asíncrona por eventos.
- 3 funciones Lambda conectadas a eventos reales.
- Data Lake con capas raw / trusted / curated.
- Al menos 4 data marts y dashboard operativo.
- Generación de órdenes de recolocación a partir de la demanda.
- Tolerancia a fallos, escalabilidad y observabilidad.
- CI/CD reproducible con GitHub Actions.
- Infraestructura como código.

---

## 📚 Documentación

- [Índice de documentación](docs/README.md): estructura de `docs/`, orden de lectura y cómo actualizarla.
- [Manual de pruebas del MVP](docs/02-desarrollo/MANUAL-PRUEBAS-MVP.md): cómo levantar el entorno local, usar la UI/API y verificar el flujo (reserva → viaje → SQS → Lambda → S3).
- [Plan de acción](docs/00-gestion/ACTION-PLAN.md): qué se hace cada semana, en qué orden y qué entregable lo cierra.
- [Flujo de trabajo en GitHub](docs/00-gestion/GITHUB-WORKFLOW.md): cuándo abrir una issue, etiquetas mínimas y comandos `gh`.
- [Plan maestro](docs/00-gestion/PLAN.md): alcance, requisitos, arquitectura, roadmap, equipo de 3, checklist, demo y rúbrica.
- [Reunión de arranque](docs/00-gestion/KICKOFF.md): agenda, decisiones clave, reparto, checkboxes y acta para la primera reunión del equipo.
- [Arquitectura](docs/01-arquitectura/ARCHITECTURE.md): C4, catálogo de servicios, propiedad de datos, estados y despliegue.
- [Roadmap de servicios](docs/01-arquitectura/SERVICE-ROADMAP.md): orden, dependencias, camino crítico, reparto semanal y recortes.
- [Arquitectura de datos](docs/01-arquitectura/DATA-ARCHITECTURE.md): S3, PostgreSQL, DynamoDB, Parquet, eventos, inmutabilidad, dos instancias RDS y plan B.
- [Modelo de datos](docs/01-arquitectura/DATA-MODEL.md): diagrama de relaciones, cardinalidades y grano de cada capa.
- [Diccionario de datos](docs/01-arquitectura/DATA-DICTIONARY.md): atributos, tipos y nulabilidad de todas las tablas; documento vivo.
- [Event sourcing](docs/01-arquitectura/EVENT-SOURCING.md): event store append-only, proyecciones, snapshots y capas RAW/TRUSTED/CURATED.
- [Clasificación OLTP/OLAP](docs/01-arquitectura/SERVICE-CLASSIFICATION.md): qué microservicio es transaccional y cuál analítico, con diagrama.
- [OLTP y OLAP](docs/01-arquitectura/OLTP-OLAP.md): separación de carga transaccional y analítica, flujo de datos, topología local y AWS, consistencia y rendimiento.
- [Entorno local](docs/02-desarrollo/LOCAL-DEV.md): herramientas, versiones, instalación, arranque de Docker, TDD y checklist de incorporación.
- [Estándares de código](docs/02-desarrollo/CODE-STANDARDS.md): nomenclatura, legibilidad, SOLID, Ley de Deméter, inmutabilidad y reglas de arquitectura hexagonal.
- [Pruebas](docs/02-desarrollo/TESTING.md): pirámide, Testcontainers, LocalStack, idempotencia, contratos y cobertura.
- [Contenedores](docs/02-desarrollo/CONTAINERS.md): Dockerfile multi-stage, JVM, probes, Compose y seguridad de imagen.
- [Eventos](docs/01-arquitectura/EVENTS.md): sobre de evento, catálogo por capa, publicación append-only, idempotencia y DLQ.
- [CI/CD](docs/03-operacion/CI-CD.md): pipelines, quality gates, evidencias y gestión de secretos.
- [ADRs](docs/01-arquitectura/adr/): decisiones arquitectónicas iniciales.
- [Enunciado original](docs/04-enunciado/urbanmove.pdf).

---

## 🧭 Decisiones que el equipo debe revisar

Antes de implementar nada, conviene validar estas decisiones:

1. **Local-first con Docker Compose + LocalStack**, dejando AWS para una fase posterior.
2. **PostgreSQL por microservicio** como base operacional; S3 solo para el Data Lake.
3. **Dos instancias RDS** (operacional y analítica) como objetivo, con **plan B de una
   sola instancia** si AWS o el crédito lo complican. Ver
   [`docs/01-arquitectura/DATA-ARCHITECTURE.md`](docs/01-arquitectura/DATA-ARCHITECTURE.md).
4. **Kappa + Medallón** para la capa analítica.
5. **Keycloak en local y Cognito en AWS** para el login.
6. **Swagger/Postman + Grafana** como interfaces iniciales, sin frontend propio.
7. **EventBridge + SQS + DLQ** como mecanismo de mensajería.
8. **Event sourcing inmutable**: `event_store` append-only como única verdad, proyecciones
   con vistas `*_current` y capas RAW / TRUSTED / CURATED. Ver
   [`docs/01-arquitectura/EVENT-SOURCING.md`](docs/01-arquitectura/EVENT-SOURCING.md).
9. **Terraform + GitHub Actions** para infraestructura y CI/CD.

Cada decisión está justificada en su ADR correspondiente dentro de [`docs/01-arquitectura/adr/`](docs/01-arquitectura/adr/).

---

## 💻 Entorno local

Antes de instalar nada, ten en cuenta el hardware:

| Recurso | Mínimo | Recomendado |
|---|---|---|
| RAM | 8 GB | **16 GB** |
| CPU | 4 núcleos | 6-8 núcleos |
| Disco libre | 15 GB | 30 GB |

Con 16 GB se pueden levantar la infraestructura y los 13 microservicios a la vez. Con
8 GB hay que usar los perfiles de Docker Compose y no arrancar todo. La guía completa de
herramientas, versiones, instalación y orden de arranque está en
[`docs/02-desarrollo/LOCAL-DEV.md`](docs/02-desarrollo/LOCAL-DEV.md).

---

## 🗂️ Estructura prevista (aún no creada)

Cuando el equipo apruebe el plan, la Fase 0 creará esta estructura:

```text
urbanmobility/
├── services/          # Microservicios Spring Boot independientes
├── lambdas/           # Funciones serverless
├── infra/             # Terraform y configuración de LocalStack
├── contracts/         # OpenAPI, AsyncAPI y JSON Schema
├── clients/           # Swagger/Postman y Grafana
├── docs/              # Documentación organizada por carpetas (ver docs/README.md)
├── scripts/           # Seed, demo y utilidades
├── .github/workflows/ # CI/CD
├── docker-compose.yml # Plataforma local
└── pom.xml            # POM padre del monorepo
```

---

## 🚦 Estado

- [x] Analizar el enunciado completo.
- [x] Identificar los mínimos obligatorios y la rúbrica.
- [x] Documentar la arquitectura y las decisiones iniciales.
- [x] Reiniciar el repositorio y dejar solo la documentación.
- [ ] Revisar y validar las decisiones con el equipo.
- [ ] Empezar la Fase 0: plataforma local, POM padre, Keycloak, LocalStack y CI.

---

## 👥 Equipo

Proyecto de 3 personas. El reparto propuesto está en [`docs/00-gestion/PLAN.md`](docs/00-gestion/PLAN.md#20-reparto-del-equipo).

---

## 🔐 Seguridad

- No se versionan credenciales ni secretos.
- Cuando exista código, `.env` estará ignorado y solo se versionará `.env.example`.
- En AWS se usarán roles IAM y OIDC para GitHub Actions.
- Las credenciales de LocalStack serán de desarrollo (`test`/`test`).

---

## 📄 Licencia

Proyecto académico. Uso educativo.
