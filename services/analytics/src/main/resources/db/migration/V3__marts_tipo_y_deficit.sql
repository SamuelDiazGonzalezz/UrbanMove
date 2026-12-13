-- Reservas por tipo de vehículo (filtro del dashboard) y motivo de cada déficit de demanda.
ALTER TABLE mart_reservas ADD COLUMN IF NOT EXISTS vehicle_type TEXT;
ALTER TABLE mart_demanda ADD COLUMN IF NOT EXISTS deficit_reason TEXT;

-- Las vistas con * fijan sus columnas al crearse: se recrean para incluir las nuevas.
CREATE OR REPLACE VIEW mart_reservas_current AS SELECT * FROM mart_reservas WHERE build_id = (SELECT build_id FROM mart_build_current);
CREATE OR REPLACE VIEW mart_demanda_current AS SELECT * FROM mart_demanda WHERE build_id = (SELECT build_id FROM mart_build_current);
