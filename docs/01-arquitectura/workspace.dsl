workspace "UrbanMove" "Sistema distribuido de movilidad urbana (ULPGC - Computación en la Nube)" {

    model {
        # Actores
        user = person "Usuario final" "Se registra, consulta vehículos disponibles, reserva, inicia y finaliza viajes."
        operator = person "Operador de mantenimiento" "Retira vehículos con batería baja o avería, gestiona órdenes de mantenimiento y recolocación."
        admin = person "Gerencia / Administrador" "Supervisa KPIs globales, demanda por zona, flota y salud del sistema."

        # Sistema principal
        urbanmove = softwareSystem "UrbanMove" "Plataforma distribuida de movilidad compartida (bicicletas y patinetes eléctricos) basada en microservicios y eventos." {

            # Aplicaciones cliente
            usuarioApp = container "App Usuario" "Consulta de flota, reservas, viajes e historial personal." "HTML / CSS / JS" "WebApp"
            operacionesApp = container "App Operaciones" "Gestión de incidencias, telemetría, mantenimiento y recolocación." "HTML / CSS / JS" "WebApp"
            dashboardApp = container "Dashboard Operativo" "Visualización agregada de flota, demanda, órdenes y salud." "HTML / CSS / JS" "WebApp"

            # Entrada y seguridad
            gateway = container "API Gateway" "Enruta /api/* y /openapi/* a cada microservicio y sirve las tres interfaces web. Bloquea /internal/*." "Nginx 1.27" "Gateway"
            keycloak = container "Keycloak" "Proveedor de identidad OIDC/JWT con roles USER, MAINTENANCE y ADMIN." "Keycloak 25" "Security"

            # Microservicios operacionales (13)
            group "Microservicios (Java 21 / Spring Boot 3.3.5)" {
                identity = container "identity" "Autenticación, registro, emisión/renovación de sesión y asignación de roles." "Spring Boot" "Service"
                userProfiles = container "user-profiles" "Perfil de usuario, preferencias y baja lógica." "Spring Boot" "Service"
                zones = container "zones" "Catálogo de zonas permitidas y geolocalización de la zona más cercana." "Spring Boot" "Service"
                inventory = container "inventory" "Activos de movilidad (altas/adquisiciones y bajas)." "Spring Boot" "Service"
                availability = container "availability" "Máquina de estados y disponibilidad operativa de cada vehículo." "Spring Boot" "Service"
                telemetry = container "telemetry" "Ingesta de lecturas de batería/ubicación y detección de batería baja." "Spring Boot" "Service"
                reservations = container "reservations" "Creación, cancelación y expiración de reservas." "Spring Boot" "Service" {
                    !components {
                        classes "../../services/reservations/target/classes"
                        strategy {
                            technology "Spring RestController"
                            matcher annotation "org.springframework.web.bind.annotation.RestController"
                        }
                        strategy {
                            technology "Spring Service"
                            matcher annotation "org.springframework.stereotype.Service"
                        }
                    }
                }
                rides = container "rides" "Inicio/fin de viaje, duración, distancia y coste preliminar." "Spring Boot" "Service" {
                    !components {
                        classes "../../services/rides/target/classes"
                        strategy {
                            technology "Spring RestController"
                            matcher annotation "org.springframework.web.bind.annotation.RestController"
                        }
                        strategy {
                            technology "Spring Service"
                            matcher annotation "org.springframework.stereotype.Service"
                        }
                    }
                }
                incidents = container "incidents" "Registro y resolución de incidencias reportadas." "Spring Boot" "Service"
                maintenance = container "maintenance" "Órdenes de mantenimiento (retirada, carga, reparación, reincorporación)." "Spring Boot" "Service"
                relocation = container "relocation" "Órdenes de recolocación entre zonas." "Spring Boot" "Service"
                history = container "history" "Histórico independiente de eventos de usuario, vehículo y trazas." "Spring Boot" "Service"
                analytics = container "analytics" "API del dashboard que consulta los data marts y la salud del sistema." "Spring Boot" "Service"
            }

            # Almacenamiento operacional y analítico
            postgres = container "PostgreSQL" "14 bases de datos aisladas: una por microservicio operacional, keycloak_db y analytics_db (7 data marts)." "PostgreSQL 16" "Database"
            dataLake = container "Data Lake (S3)" "Eventos inmutables particionados en capas raw/, trusted/ y quarantine/." "Amazon S3 / LocalStack" "Storage"

            # Mensajería asíncrona
            eventBus = container "Event Bus" "Bus de eventos de dominio con reglas de enrutado por fuente y detail-type." "EventBridge / LocalStack" "Messaging"
            sqsQueues = container "Colas SQS + DLQ" "11 colas por consumidor con Dead-Letter Queues para tolerancia a fallos." "Amazon SQS / LocalStack" "Messaging"

            # Funciones Lambda (5)
            group "Funciones Serverless (Python 3.11)" {
                lambdaAnalyticsIngest = container "analytics-ingest" "Ingesta de eventos al Data Lake S3 (raw/trusted/quarantine)." "AWS Lambda" "Lambda"
                lambdaMartBuilder = container "mart-builder" "Construye los 7 data marts incrementales en analytics_db." "AWS Lambda" "Lambda"
                lambdaReservationExp = container "reservation-expiration" "Expira reservas vencidas mediante cola SQS con delay." "AWS Lambda" "Lambda"
                lambdaMaintenanceDet = container "maintenance-detection" "Detecta batería baja, averías o exceso de uso y abre orden." "AWS Lambda" "Lambda"
                lambdaDemandRelocation = container "demand-relocation" "Evalúa déficit/exceso de demanda y emite DemandHotspotDetected." "AWS Lambda" "Lambda"
            }
        }

        # Relaciones de actores
        user -> usuarioApp "Usa"
        operator -> operacionesApp "Usa"
        admin -> dashboardApp "Consulta KPIs"

        # Interfaces -> Gateway
        usuarioApp -> gateway "Llama API REST" "HTTPS/HTTP"
        operacionesApp -> gateway "Llama API REST" "HTTPS/HTTP"
        dashboardApp -> gateway "Consulta métricas" "HTTPS/HTTP"

        # Gateway -> Servicios
        gateway -> identity "/api/auth, /api/users"
        gateway -> userProfiles "/api/profiles"
        gateway -> zones "/api/zones"
        gateway -> inventory "/api/vehicles"
        gateway -> availability "/api/availability"
        gateway -> telemetry "/api/telemetry"
        gateway -> reservations "/api/reservations"
        gateway -> rides "/api/rides"
        gateway -> incidents "/api/incidents"
        gateway -> maintenance "/api/maintenance-orders"
        gateway -> relocation "/api/relocation-orders"
        gateway -> history "/api/history"
        gateway -> analytics "/api/analytics"

        # Identidad y persistencia
        identity -> keycloak "Valida credenciales y gestiona usuarios" "OIDC/REST"
        keycloak -> postgres "Persiste realm y usuarios (keycloak_db)" "JDBC"

        identity -> postgres "Espejo admin" "JDBC"
        userProfiles -> postgres "user_profile" "JDBC"
        zones -> postgres "zone" "JDBC"
        inventory -> postgres "vehicle_asset" "JDBC"
        availability -> postgres "vehicle_state" "JDBC"
        telemetry -> postgres "telemetry_reading" "JDBC"
        reservations -> postgres "reservation" "JDBC"
        rides -> postgres "trip" "JDBC"
        incidents -> postgres "incident" "JDBC"
        maintenance -> postgres "maintenance_order" "JDBC"
        relocation -> postgres "relocation_order" "JDBC"
        history -> postgres "history_entry" "JDBC"
        analytics -> postgres "Lee vistas mart_*_current" "JDBC"

        # Comunicación síncrona mínima
        inventory -> zones "Consulta coordenadas de zona" "REST"
        maintenance -> availability "Consulta estado del vehículo" "REST"

        # Eventos y Lambdas
        identity -> eventBus "Publica UserRegistered" "Outbox"
        zones -> eventBus "Publica ZoneCreated" "Outbox"
        inventory -> eventBus "Publica VehiclePurchased/Retired" "Outbox"
        availability -> eventBus "Publica VehicleAvailabilityChanged" "Outbox"
        telemetry -> eventBus "Publica TelemetryReceived/BatteryLow" "Outbox"
        reservations -> eventBus "Publica VehicleReserved/Cancelled/Expired" "Outbox"
        rides -> eventBus "Publica VehiclePickedUp/DroppedOff/TripRecorded" "Outbox"
        incidents -> eventBus "Publica IncidentReported" "Outbox"
        maintenance -> eventBus "Publica MaintenanceOrder*" "Outbox"
        relocation -> eventBus "Publica RelocationOrder*" "Outbox"

        eventBus -> sqsQueues "Enruta según patrón"
        sqsQueues -> userProfiles "UserRegistered"
        sqsQueues -> availability "Eventos de ciclo de vida"
        sqsQueues -> reservations "Cambios de disponibilidad"
        sqsQueues -> rides "Cambios de zona/estado"
        sqsQueues -> relocation "DemandHotspotDetected"
        sqsQueues -> history "Todos los eventos"

        sqsQueues -> lambdaAnalyticsIngest "Dispara"
        sqsQueues -> lambdaMartBuilder "Dispara"
        sqsQueues -> lambdaReservationExp "Dispara (con TTL delay)"
        sqsQueues -> lambdaMaintenanceDet "Dispara"
        sqsQueues -> lambdaDemandRelocation "Dispara (MartBuildCompleted)"

        lambdaAnalyticsIngest -> dataLake "Escribe JSON particionado" "S3 API"
        lambdaMartBuilder -> postgres "Actualiza 7 data marts" "pg8000"
        lambdaMartBuilder -> eventBus "Publica MartBuildCompleted"
        lambdaDemandRelocation -> postgres "Lee mart_demanda_current" "pg8000"
        lambdaDemandRelocation -> eventBus "Publica DemandHotspotDetected"
        lambdaReservationExp -> reservations "Expira reserva vencida" "HTTP /internal"
        lambdaMaintenanceDet -> maintenance "Abre orden automática" "HTTP /internal"

        # Entorno de despliegue local (Docker Compose + LocalStack)
        deploymentEnvironment "Local" {
            deploymentNode "Docker Host (urbanmove-network)" "Entorno local reproducible con docker compose up" "Docker Engine" {
                deploymentNode "Gateway & Apps" "Nginx + interfaces estáticas" "nginx:1.27-alpine" {
                    containerInstance gateway
                    containerInstance usuarioApp
                    containerInstance operacionesApp
                    containerInstance dashboardApp
                }
                deploymentNode "Keycloak" "Identidad local" "quay.io/keycloak/keycloak:25.0.6" {
                    containerInstance keycloak
                }
                deploymentNode "PostgreSQL" "Motor relacional local" "postgres:16-alpine" {
                    containerInstance postgres
                }
                deploymentNode "LocalStack" "Emulación AWS (EventBridge, SQS, S3, Lambda)" "localstack/localstack:3.0" {
                    containerInstance eventBus
                    containerInstance sqsQueues
                    containerInstance dataLake
                    containerInstance lambdaAnalyticsIngest
                    containerInstance lambdaMartBuilder
                    containerInstance lambdaReservationExp
                    containerInstance lambdaMaintenanceDet
                    containerInstance lambdaDemandRelocation
                }
                deploymentNode "Microservicios Java" "Contenedores JVM (Temurin 21)" "Docker" {
                    containerInstance identity
                    containerInstance userProfiles
                    containerInstance zones
                    containerInstance inventory
                    containerInstance availability
                    containerInstance telemetry
                    containerInstance reservations
                    containerInstance rides
                    containerInstance incidents
                    containerInstance maintenance
                    containerInstance relocation
                    containerInstance history
                    containerInstance analytics
                }
            }
        }
    }

    views {
        systemContext urbanmove "SystemContext" "Vista de contexto de UrbanMove (actores y sistema)." {
            include *
            autoLayout
        }

        container urbanmove "Containers" "Vista de contenedores: apps, gateway, 13 microservicios, mensajería, 5 Lambdas, Data Lake y PostgreSQL." {
            include *
            autoLayout
        }

        deployment urbanmove "Local" "LocalDeployment" "Vista de despliegue local con Docker Compose y LocalStack." {
            include *
            autoLayout
        }

        component reservations "ReservationsComponents" "Vista de componentes de reservations (extraída automáticamente del bytecode Java)." {
            include *
            autoLayout
        }

        component rides "RidesComponents" "Vista de componentes de rides (extraída automáticamente del bytecode Java)." {
            include *
            autoLayout
        }

        styles {
            element "Person" {
                shape Person
                background #0f766e
                color #ffffff
            }
            element "Software System" {
                background #115e59
                color #ffffff
            }
            element "WebApp" {
                shape WebBrowser
                background #0284c7
                color #ffffff
            }
            element "Gateway" {
                background #334155
                color #ffffff
            }
            element "Security" {
                background #7c3aed
                color #ffffff
            }
            element "Service" {
                background #0f766e
                color #ffffff
            }
            element "Database" {
                shape Cylinder
                background #1d4ed8
                color #ffffff
            }
            element "Storage" {
                shape Folder
                background #d97706
                color #ffffff
            }
            element "Messaging" {
                shape Pipe
                background #db2777
                color #ffffff
            }
            element "Lambda" {
                shape Hexagon
                background #ea580c
                color #ffffff
            }
        }
    }
}
