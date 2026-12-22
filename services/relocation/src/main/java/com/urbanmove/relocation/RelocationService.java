package com.urbanmove.relocation;

import com.fasterxml.jackson.databind.JsonNode;
import com.urbanmove.common.events.EventEnvelope;
import com.urbanmove.common.events.EventHandler;
import com.urbanmove.common.events.EventStore;
import com.urbanmove.common.web.ApiException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.client.RestClient;

import java.sql.Timestamp;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Órdenes de recolocación: se crean a partir de {@code DemandHotspotDetected} (Lambda
 * demand-relocation) o a mano, y operaciones las asigna, inicia y completa.
 * <p>
 * Ciclo de los vehículos: se eligen al crear la orden (manual) o al iniciarla (automática); al
 * iniciarla quedan bloqueados en availability (RELOCATING); al completarla, los marcados como movidos
 * aparecen en la zona destino y el resto se libera. Un vehículo no puede estar en dos órdenes abiertas.
 */
@Service
public class RelocationService implements EventHandler {

    private static final Set<String> OPEN = Set.of("CREATED", "ASSIGNED", "IN_PROGRESS");
    private static final Set<String> MOVABLE = Set.of("AVAILABLE", "LOW_BATTERY");

    private final JdbcTemplate jdbc;
    private final EventStore events;
    private final RestClient availability;

    public RelocationService(JdbcTemplate jdbc, EventStore events) {
        this(jdbc, events, RestClient.builder(), "http://availability:8080");
    }

    @Autowired
    public RelocationService(JdbcTemplate jdbc, EventStore events, RestClient.Builder builder,
                             @Value("${AVAILABILITY_URL:http://availability:8080}") String availabilityUrl) {
        this.jdbc = jdbc;
        this.events = events;
        this.availability = builder.baseUrl(availabilityUrl).build();
    }

    public List<Map<String, Object>> list() {
        return jdbc.queryForList("""
                SELECT * FROM relocation_order
                ORDER BY CASE WHEN status IN ('COMPLETED','CANCELLED') THEN 1 ELSE 0 END, created_at DESC LIMIT 200
                """);
    }

    public Map<String, Object> get(String orderId) {
        return jdbc.queryForList("SELECT * FROM relocation_order WHERE order_id = ?::uuid", orderId).stream().findFirst()
                .orElseThrow(() -> ApiException.notFound("Orden de recolocación " + orderId));
    }

    @Transactional
    public Map<String, Object> create(String fromZone, String toZone, int quantity, String origin, String reason, String sourceEventId) {
        return create(fromZone, toZone, quantity, origin, reason, sourceEventId, List.of());
    }

    /** Con {@code vehicleIds} la orden nace con vehículos concretos; la cantidad es su número. */
    @Transactional
    public Map<String, Object> create(String fromZone, String toZone, int quantity, String origin, String reason,
                                      String sourceEventId, List<String> vehicleIds) {
        if (fromZone == null || toZone == null || fromZone.equals(toZone)) {
            throw ApiException.badRequest("INVALID_ZONES", "Indica dos zonas distintas");
        }
        Integer open = jdbc.queryForObject("SELECT count(*) FROM relocation_order WHERE to_zone_id = ? AND status IN ('CREATED','ASSIGNED','IN_PROGRESS')",
                Integer.class, toZone);
        if (open != null && open > 0) {
            throw ApiException.conflict("ORDER_ALREADY_OPEN", "Ya hay una orden abierta hacia " + toZone);
        }
        List<String> chosen = distinct(vehicleIds);
        if (!chosen.isEmpty()) {
            checkMovable(chosen, fromZone, null);
        }
        int qty = chosen.isEmpty() ? Math.max(1, quantity) : chosen.size();
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO relocation_order (order_id, from_zone_id, to_zone_id, quantity, status, origin, reason, source_event_id, vehicle_ids)
                VALUES (?, ?, ?, ?, 'CREATED', ?, ?, ?, ?)
                """, id, fromZone, toZone, qty, origin, reason, sourceEventId, chosen.isEmpty() ? null : String.join(",", chosen));
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("orderId", id.toString());
        payload.put("fromZoneId", fromZone);
        payload.put("toZoneId", toZone);
        payload.put("quantity", qty);
        payload.put("vehicleIds", chosen);
        payload.put("origin", origin);
        payload.put("reason", reason);
        events.append("relocation-order", id.toString(), "RelocationOrderCreated", payload);
        return get(id.toString());
    }

    @Transactional
    public Map<String, Object> assign(String orderId, String assignee) {
        Map<String, Object> order = require(orderId, Set.of("CREATED"));
        jdbc.update("UPDATE relocation_order SET status = 'ASSIGNED', assignee = ?, updated_at = now() WHERE order_id = ?::uuid", assignee, orderId);
        emit(order, "RelocationOrderAssigned", Map.of("assignee", assignee));
        return get(orderId);
    }

    /**
     * Inicia la orden y bloquea sus vehículos. Una orden automática todavía no tiene vehículos:
     * se eligen aquí. También se pueden cambiar si alguno dejó de estar disponible.
     */
    @Transactional
    public Map<String, Object> start(String orderId, List<String> vehicleIds) {
        Map<String, Object> order = require(orderId, Set.of("ASSIGNED"));
        List<String> chosen = distinct(vehicleIds);
        if (chosen.isEmpty()) {
            chosen = vehiclesOf(order);
        }
        if (chosen.isEmpty()) {
            throw ApiException.badRequest("VEHICLES_REQUIRED", "Elige los vehículos que se van a mover");
        }
        checkMovable(chosen, (String) order.get("from_zone_id"), orderId);
        jdbc.update("UPDATE relocation_order SET status = 'IN_PROGRESS', vehicle_ids = ?, quantity = ?, updated_at = now() WHERE order_id = ?::uuid",
                String.join(",", chosen), chosen.size(), orderId);
        emit(get(orderId), "RelocationOrderStarted", Map.of("vehicleIds", chosen));
        return get(orderId);
    }

    /** Completa la orden: los movidos van a la zona destino y el resto se libera en su zona. */
    @Transactional
    public Map<String, Object> complete(String orderId, List<String> movedIds) {
        Map<String, Object> order = require(orderId, Set.of("IN_PROGRESS"));
        List<String> assigned = vehiclesOf(order);
        List<String> moved = distinct(movedIds);
        List<String> unknown = moved.stream().filter(v -> !assigned.contains(v)).toList();
        if (!unknown.isEmpty()) {
            throw ApiException.badRequest("VEHICLE_NOT_IN_ORDER", "Solo se pueden marcar vehículos de esta orden");
        }
        List<String> released = assigned.stream().filter(v -> !moved.contains(v)).toList();
        jdbc.update("UPDATE relocation_order SET status = 'COMPLETED', moved_vehicle_ids = ?, completed_at = now(), updated_at = now() WHERE order_id = ?::uuid",
                String.join(",", moved), orderId);
        long minutes = Duration.between(((Timestamp) order.get("created_at")).toInstant(), java.time.Instant.now()).toMinutes();
        Map<String, Object> extra = new LinkedHashMap<>();
        extra.put("vehicleIds", moved);
        extra.put("releasedVehicleIds", released);
        extra.put("quantityMoved", moved.size());
        extra.put("minutesToComplete", minutes);
        emit(order, "RelocationOrderCompleted", extra);
        return get(orderId);
    }

    /** Cancelar una orden en curso libera todos sus vehículos. */
    @Transactional
    public Map<String, Object> cancel(String orderId) {
        Map<String, Object> order = require(orderId, OPEN);
        jdbc.update("UPDATE relocation_order SET status = 'CANCELLED', updated_at = now() WHERE order_id = ?::uuid", orderId);
        List<String> locked = "IN_PROGRESS".equals(order.get("status")) ? vehiclesOf(order) : List.of();
        emit(order, "RelocationOrderCancelled", Map.of("vehicleIds", locked));
        return get(orderId);
    }

    /** Vehículos que se pueden añadir a una orden desde {@code zoneId}: libres y en ninguna otra orden abierta. */
    public List<Map<String, Object>> candidates(String zoneId) {
        Set<String> taken = takenByOpenOrders(null);
        return fleet(zoneId).values().stream()
                .filter(v -> MOVABLE.contains(String.valueOf(v.get("state"))))
                .filter(v -> !taken.contains(String.valueOf(v.get("vehicleId"))))
                .toList();
    }

    private void checkMovable(List<String> vehicleIds, String fromZone, String exceptOrder) {
        Map<String, Map<String, Object>> fleet = fleet(fromZone);
        Set<String> taken = takenByOpenOrders(exceptOrder);
        List<String> problems = new ArrayList<>();
        for (String id : vehicleIds) {
            Map<String, Object> v = fleet.get(id);
            if (v == null) {
                problems.add(id.substring(0, Math.min(8, id.length())) + " no está en la zona de origen");
            } else if (taken.contains(id)) {
                problems.add(v.get("code") + " ya está en otra orden abierta");
            } else if (!MOVABLE.contains(String.valueOf(v.get("state")))) {
                problems.add(v.get("code") + " está " + v.get("state"));
            }
        }
        if (!problems.isEmpty()) {
            throw ApiException.conflict("VEHICLES_NOT_MOVABLE", "No se pueden recolocar: " + String.join("; ", problems));
        }
    }

    private Set<String> takenByOpenOrders(String exceptOrder) {
        return jdbc.queryForList("""
                        SELECT order_id::text AS id, vehicle_ids FROM relocation_order
                        WHERE status IN ('CREATED','ASSIGNED','IN_PROGRESS') AND vehicle_ids IS NOT NULL
                        """).stream()
                .filter(r -> !String.valueOf(r.get("id")).equals(exceptOrder))
                .flatMap(r -> Arrays.stream(String.valueOf(r.get("vehicle_ids")).split(",")))
                .filter(s -> !s.isBlank())
                .collect(Collectors.toSet());
    }

    private Map<String, Map<String, Object>> fleet(String zoneId) {
        try {
            List<Map<String, Object>> vehicles = availability.get().uri("/api/availability?zoneId={z}", zoneId)
                    .retrieve().body(new ParameterizedTypeReference<>() {
                    });
            return vehicles == null ? Map.of() : vehicles.stream()
                    .collect(Collectors.toMap(v -> String.valueOf(v.get("vehicleId")), Function.identity(), (a, b) -> a));
        } catch (Exception e) {
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "AVAILABILITY_DOWN",
                    "No se pudo comprobar el estado de los vehículos; inténtalo de nuevo");
        }
    }

    private static List<String> vehiclesOf(Map<String, Object> order) {
        Object ids = order.get("vehicle_ids");
        return ids == null ? List.of() : Arrays.stream(ids.toString().split(",")).filter(s -> !s.isBlank()).toList();
    }

    private static List<String> distinct(List<String> ids) {
        return ids == null ? List.of() : new ArrayList<>(new LinkedHashSet<>(ids.stream().filter(s -> s != null && !s.isBlank()).toList()));
    }

    private Map<String, Object> require(String orderId, Set<String> allowed) {
        Map<String, Object> order = get(orderId);
        if (!allowed.contains(order.get("status").toString())) {
            throw ApiException.conflict("INVALID_ORDER_STATE", "La orden está en " + order.get("status"));
        }
        return order;
    }

    private void emit(Map<String, Object> order, String type, Map<String, Object> extra) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("orderId", order.get("order_id").toString());
        payload.put("fromZoneId", order.get("from_zone_id"));
        payload.put("toZoneId", order.get("to_zone_id"));
        payload.put("quantity", order.get("quantity"));
        payload.putAll(extra);
        events.append("relocation-order", order.get("order_id").toString(), type, payload);
    }

    @Override
    public Set<String> eventTypes() {
        return Set.of("DemandHotspotDetected");
    }

    @Override
    public void handle(EventEnvelope e) {
        Integer open = jdbc.queryForObject("SELECT count(*) FROM relocation_order WHERE to_zone_id = ? AND status IN ('CREATED','ASSIGNED','IN_PROGRESS')",
                Integer.class, e.text("zoneId"));
        if ((open != null && open > 0) || e.text("sourceZoneId") == null) {
            return;
        }
        List<String> metrics = new ArrayList<>();
        JsonNode p = e.payload();
        metrics.add("disponibles " + p.path("available").asInt());
        metrics.add("demanda última hora " + p.path("demandLastHour").asInt());
        if (p.hasNonNull("reason")) {
            metrics.add(p.get("reason").asText());
        }
        create(e.text("sourceZoneId"), e.text("zoneId"), e.integer("suggestedQuantity") == null ? 1 : e.integer("suggestedQuantity"),
                "AUTOMATIC", "Déficit detectado: " + String.join(", ", metrics), e.eventId());
    }
}
