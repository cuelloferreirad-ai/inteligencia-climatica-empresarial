"""Orquesta la extracción, validación y carga del pronóstico climático."""

from datetime import timedelta, timezone

import pendulum
from airflow.sdk import dag, get_current_context, task

from carga.cargar_clima import ejecutar_proceso


@dag(
    dag_id="pipeline_clima",
    schedule="0 */2 * * *",
    start_date=pendulum.datetime(2026, 12, 20, tz="America/Santo_Domingo"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["clima"],
)
def pipeline_clima():
    """Ejecuta el lote en una tarea para no transferir JSON completos por XCom."""

    @task(task_id="extraer_validar_cargar")
    def procesar_pronosticos():
        contexto = get_current_context()
        fecha_lote_utc = contexto["dag_run"].start_date.astimezone(timezone.utc).isoformat()
        resultado = ejecutar_proceso(fecha_lote_utc=fecha_lote_utc)
        if resultado["extraccion_parcial"] or resultado["fallidos"]:
            raise RuntimeError(
                "El lote no se completó: "
                f"{len(resultado['errores_extraccion'])} errores de extracción y "
                f"{resultado['fallidos']} errores de carga"
            )
        return {
            "insertados": resultado["insertados"],
            "omitidos": resultado["omitidos"],
            "fallidos": resultado["fallidos"],
        }

    procesar_pronosticos()


pipeline_clima()
