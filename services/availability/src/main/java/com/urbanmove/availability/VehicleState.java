package com.urbanmove.availability;

/** Ciclo de vida del recurso (enunciado §5, ARCHITECTURE.md §7). */
public enum VehicleState {
    AVAILABLE,
    RESERVED,
    IN_USE,
    LOW_BATTERY,
    WITHDRAWN,
    CHARGING,
    REPAIRING,
    READY_FOR_SERVICE,
    /** Reservado para una orden de recolocación en curso: no se puede reservar ni usar. */
    RELOCATING,
    /** Retirado a mano por operaciones (sin orden de taller): no disponible hasta reactivarlo. */
    OUT_OF_SERVICE,
    RETIRED
}
