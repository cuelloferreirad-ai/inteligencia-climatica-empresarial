-- Ejecutar conectado a dw_inteligencia_climatica.
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.pronosticos_clima (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_ubicacion TEXT NOT NULL,
    fecha_extraccion TIMESTAMPTZ NOT NULL,
    datos JSONB NOT NULL,
    CONSTRAINT pronosticos_clima_ubicacion_fecha_unica
        UNIQUE (id_ubicacion, fecha_extraccion)
);
