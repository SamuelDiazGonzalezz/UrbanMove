-- Vehículos concretos asignados a la orden (ids separados por comas). Se bloquean al iniciarla
-- y, al completarla, los que no se movieron se liberan.
ALTER TABLE relocation_order ADD COLUMN IF NOT EXISTS vehicle_ids TEXT;
