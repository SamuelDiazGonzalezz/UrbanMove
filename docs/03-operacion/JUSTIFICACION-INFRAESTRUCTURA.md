# Justificación Estratégica: Enfoque Prioritario en Infraestructura, Cloud y DevOps

> **Audiencia:** Equipo de desarrollo UrbanMove  
> **Rama:** `prototipo1`  
> **Referencia:** [`docs/04-enunciado/urbanmove.pdf`](../04-enunciado/urbanmove.pdf) (§9, §10, §13–§18)

---

## 1. Por qué priorizamos Infraestructura y DevOps sobre refactorizar código interno

Analizando la rúbrica oficial de la asignatura (`urbanmove.pdf` §16) y las preguntas de la defensa (§18), **la nota no premia la perfección interna de las clases Java, sino la arquitectura distribuida, la infraestructura como código, la tolerancia a fallos, la escalabilidad y la automatización DevOps**.

| Criterio de la Rúbrica | Peso | Qué evalúa realmente |
|---|---|---|
| **Arquitectura** | 16% | Separación en microservicios atómicos, Lambdas, bus de eventos, Data Lake y data marts. |
| **Implementación** | 16% | Servicios funcionales de extremo a extremo, gestión de estados y empaquetado reproducible. |
| **Capa analítica** | 14% | Data Lake (`raw/trusted`), data marts útiles y generación real de órdenes de recolocación. |
| **Eventos y serverless** | 12% | EventBridge, colas SQS, consumidores asíncronos, Lambdas integradas y trazabilidad. |
| **Tolerancia a fallos** | 10% | Reintentos, colas, idempotencia, DLQ, degradación funcional y 2 fallos simulados/probados. |
| **DevOps y despliegue** | 10% | CI/CD, tests automáticos, **construcción de imágenes Docker**, **Terraform** e infraestructura reproducible. |
| **Escalabilidad** | 9% | Escalado horizontal en servicios críticos, procesamiento paralelo en Lambdas y particionado S3. |
| **Documentación y defensa** | 7% | PDF final, diagramas C4, contratos, ADRs, limpieza de recursos y defensa de 10 minutos. |
| **Observabilidad** | 6% | Logs con `correlationId`, métricas, alarmas, dashboard y diagnóstico extremo a extremo. |

**Conclusión:** El código actual de los 13 microservicios **ya funciona de punta a punta** y cuenta con tests unitarios en los 13 servicios + Testcontainers en `zones`. Invertir más tiempo en refactorizar código interno (por ejemplo, reescribir capas hexagonales internas) aporta poco retorno frente a **completar y justificar la infraestructura real de AWS, las redes, el CI/CD con Docker y la observabilidad**.

---

## 2. Qué tenemos ya cubierto en `prototipo1`

1. **Producto funcional completo:**
   - 13 microservicios Java 21 / Spring Boot 3+ independientes (supera el mínimo de 10).
   - 3 interfaces separadas (`usuario`, `operaciones`, `dashboard`).
   - 5 Lambdas Python (supera el mínimo de 3) conectadas a eventos reales.
   - Data Lake S3 con capas `raw/`, `trusted/` y `quarantine/` + 7 data marts en `analytics_db`.
2. **Mensajería e IaC base (`infra/terraform/`):**
   - EventBridge (`urbanmove-bus`), 11 colas SQS + 11 Dead-Letter Queues (DLQ) con `redrive_policy`.
   - Bucket S3 con versionado, cifrado AES-256 y `Public Access Block`.
   - Roles y políticas IAM mínimas para Lambdas (`AWSLambdaBasicExecutionRole`, SQS, S3, EventBridge).
   - Soporte dual **LocalStack / AWS real** (`is_localstack = true/false`, `environments/local.tfvars` y `staging.tfvars`).
3. **CI automatizada (`.github/workflows/ci.yml`):**
   - Compilación y ejecución de tests de los 13 servicios + Testcontainers PostgreSQL.
   - Empaquetado de Lambdas + `terraform fmt -check`, `terraform validate` y `terraform plan`.

---

## 3. Qué nos falta en Infraestructura para cerrar la nota y poder migrar a AWS

### 3.1. Por qué LocalStack no basta por sí solo
En local, `docker-compose.yml` usa **LocalStack Community**, que **no simula VPC, subredes, Security Groups, RDS ni ECS Fargate**. En local, la red es `urbanmove-network` de Docker y la base de datos es un contenedor `postgres` único.

Si mañana queremos desplegar en **AWS Academy / AWS real** (o justificar cómo funcionaría en producción sin pasos manuales en consola), faltan estas piezas en Terraform:

| Bloque en AWS | Por qué es obligatorio para migrar y defender | Estado actual |
|---|---|---|
| **Red (`VPC`, Subredes, IGW, NAT, Security Groups)** | 4 de las 5 Lambdas acceden a PostgreSQL o a microservicios internos. En AWS real, sin VPC y Security Groups las Lambdas no pueden conectar con la BD ni con ECS. | **Pendiente** (`modules/network`) |
| **Base de datos gestionada (`RDS PostgreSQL` + `Secrets Manager`)** | Sustituye al contenedor `postgres` único con backups, cifrado y credenciales fuera del repositorio. | **Pendiente** (`modules/data`) |
| **Registro y Cómputo (`ECR` + `ECS Fargate` + `ALB` + `Cloud Map`)** | Permite escalado horizontal de `reservations`/`rides`, health checks con reinicio automático y DNS privado (`reservations.urbanmove.local`) sin IPs fijas. | **Pendiente** (`modules/compute`) |
| **Parametrización de `lambda.tf`** | Actualmente `DB_HOST`, `RESERVATIONS_URL` y `MAINTENANCE_URL` apuntan fijo a nombres de Docker Compose (`postgres`, `http://reservations:8080`). | **Pendiente** (variables `.tfvars`) |
| **Backend remoto (`S3` + `DynamoDB`) y `OIDC` en GitHub** | Evita perder el `tfstate` y elimina credenciales estáticas de AWS en GitHub Actions. | Plantilla comentada en `main.tf` |

### 3.2. Lo que exige el enunciado en DevOps, Observabilidad y Tolerancia a Fallos
1. **Construcción de imágenes Docker en CI (`urbanmove.pdf` §10):**
   - El pipeline `.github/workflows/ci.yml` debe construir las imágenes Docker de los microservicios (y quedar listo para publicarlas en **ECR**).
2. **Observabilidad (§10 — 6%):**
   - Definir `CloudWatch Log Groups` y alarmas en Terraform (por ejemplo, alarma cuando una **DLQ** reciba > 0 mensajes o cuando haya errores 5xx en el ALB).
3. **Resiliencia y Pruebas de Fallo (§7.1 y §11.5 — 10%):**
   - Documentar y demostrar los **2 escenarios de fallo controlado** (ej. caída temporal de `history` o fallo en una Lambda que envía a la DLQ y luego se reprocesa sin perder eventos) y añadir timeouts/reintentos explícitos (`Resilience4j`) en las llamadas HTTP entre servicios.
4. **Contratos explícitos (§4.2 y §14 — requisito mínimo para aprobar):**
   - Exportar/mantener los contratos OpenAPI y esquemas de eventos en `contracts/` vinculados a los diagramas de arquitectura.

---

## 4. Plan de Acción Recomendado para el Equipo

Para maximizar la nota con el menor esfuerzo posible y sin romper lo que ya funciona en local:

1. **Separar Terraform en entorno Local vs AWS** (sin romper `docker compose up`):
   - Mantener `is_localstack = true` para el desarrollo diario en local (mensajería + S3 + Lambdas).
   - Añadir la infraestructura AWS (`network`, `data`, `registry`, `compute`, `observability`) condicionada a `is_localstack == false` (o en `stacks/aws/`), validada en cada push por GitHub Actions (`terraform validate` / `plan`).
2. **Completar el Pipeline CI/CD (`.github/workflows/ci.yml`):**
   - Añadir job de build de imágenes Docker (`docker build`) y tests `pytest` de las 5 Lambdas.
3. **Preparar las evidencias para la defensa (§13 y §17):**
   - Capturas de CI/CD en verde, `terraform plan`, flujo de fallo controlado (mensaje en DLQ + recuperación por `correlationId`), dashboard operativo y sección de limpieza de recursos / coste 0 € (LocalStack) o presupuesto controlado (AWS Academy).
