package com.urbanmove.common.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Configuración compartida de OpenAPI 3.0 / Swagger UI para los 13 microservicios.
 * Expone {@code /v3/api-docs} y {@code /swagger-ui.html} con soporte JWT Bearer (Keycloak).
 */
@Configuration
public class OpenApiConfig {

    private static final String BEARER_AUTH = "bearerAuth";

    @Bean
    public OpenAPI urbanMoveOpenAPI(@Value("${spring.application.name:urbanmove-service}") String appName) {
        return new OpenAPI()
                .info(new Info()
                        .title("UrbanMove — " + appName)
                        .version("0.1.0")
                        .description("Especificación OpenAPI 3.0 generada automáticamente por SpringDoc. "
                                + "Usa el botón Authorize para incluir un JWT de Keycloak."))
                .addSecurityItem(new SecurityRequirement().addList(BEARER_AUTH))
                .components(new Components()
                        .addSecuritySchemes(BEARER_AUTH, new SecurityScheme()
                                .name(BEARER_AUTH)
                                .type(SecurityScheme.Type.HTTP)
                                .scheme("bearer")
                                .bearerFormat("JWT")));
    }
}
