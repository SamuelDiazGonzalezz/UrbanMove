# Contratos de UrbanMove

- **APIs REST (OpenAPI 3.0):** generados automáticamente por SpringDoc desde los 13 microservicios.
  - Interfaz visual unificada (Swagger UI): `http://localhost:8080/swagger/`
  - Contratos JSON: `http://localhost:8080/openapi/<servicio>/v3/api-docs`
- **Eventos de dominio (JSON Schema):**
  - [`events/envelope.v1.json`](events/envelope.v1.json): sobre canónico obligatorio (validado por la Lambda `analytics-ingest`; los eventos que no lo cumplen van a `quarantine/` en S3).
