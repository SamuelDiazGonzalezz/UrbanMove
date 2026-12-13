package com.urbanmove.availability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

/**
 * Al arrancar corrige vehículos cuyo estado no cuadra con su batería (por ejemplo LOW_BATTERY con
 * más del 20 %, de antes de que la telemetría recalculara el estado). Publica el cambio como evento,
 * así reservations, rides y analítica también se enteran.
 */
@Component
public class BatteryReconciliation implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(BatteryReconciliation.class);

    private final AvailabilityService availability;

    public BatteryReconciliation(AvailabilityService availability) {
        this.availability = availability;
    }

    @Override
    public void run(ApplicationArguments args) {
        try {
            int fixed = availability.reconcileBatteryStates();
            if (fixed > 0) {
                log.info("Estados de batería corregidos: {}", fixed);
            }
        } catch (Exception e) {
            log.warn("No se pudo reconciliar el estado de batería: {}", e.getMessage());
        }
    }
}
