# Extracción y carga de pronósticos meteorológicos

Consulta tres días (72 horas) de pronósticos horarios de Open-Meteo para cinco ciudades de República Dominicana y conserva cada respuesta original en PostgreSQL.

## Estructura

```text
configuracion/
  clima.json
extraccion/
  __init__.py
  cliente_open_meteo.py
  extraer_clima.py
carga/
  __init__.py
  conexion_postgres.py
  cargar_clima.py
sql/
  crear_base_datos.sql
  crear_tablas.sql
orquestacion/
  dags/
    pipeline_clima.py
  Dockerfile
  docker-compose.yml
api.py
.env.example
.env                 # local, ignorado por Git
requirements.txt
.gitignore
README.md
```

`clima.json` contiene las ciudades, coordenadas, variables y parámetros. `obtener_json()` en `api.py` realiza la solicitud GET con un timeout de 30 segundos y comprueba los errores HTTP. `consultar_pronostico()` reutiliza esa función. `extraer_clima()` recorre las ciudades, valida las 72 observaciones por variable y devuelve una tupla `(extracciones, errores)`. Cada extracción conserva el JSON original en `respuesta_api`, junto con `ubicacion_id` y `fecha_extraccion_utc`.

`obtener_conexion()` lee la configuración local desde `.env` y abre una conexión que se cierra usando `with`. `cargar_pronosticos()` recibe el lote del extractor, inserta los JSON originales y devuelve cuántos registros se insertaron, omitieron o fallaron. `ejecutar_proceso()` coordina ambas fases. La carga usa una transacción por registro para que un fallo no impida cargar las demás ubicaciones.

## PostgreSQL

1. Instala las dependencias con `python -m pip install -r requirements.txt`.
2. Completa `POSTGRES_PASSWORD` en `.env` local. El archivo está ignorado por Git. `.env.example` muestra las variables requeridas sin secretos.
3. Conectado a la base inicial `postgres`, ejecuta una vez `sql/crear_base_datos.sql`. Si la base ya existe, omite ese paso.
4. Conectado a `dw_inteligencia_climatica`, ejecuta `sql/crear_tablas.sql`.

La tabla `raw.pronosticos_clima` contiene `id` (clave primaria), `id_ubicacion`, `fecha_extraccion` y `datos` (`JSONB`). La combinación de ubicación y fecha de extracción es única: repetir el mismo lote no duplica filas y una extracción posterior conserva el historial.

## Ejecución

```powershell
python -m pip install -r requirements.txt
python -m extraccion.extraer_clima
python -m carga.cargar_clima
```

Ejecutar desde la raíz del proyecto. El comando de carga muestra las horas obtenidas por ciudad y el resumen de inserciones. Si falla alguna extracción o carga, termina con código de salida 1. Para reutilizar las funciones desde Python:

```python
from extraccion.extraer_clima import extraer_clima
from carga.cargar_clima import cargar_pronosticos

extracciones, errores = extraer_clima()
resumen = cargar_pronosticos(extracciones, errores)
```

Para verificar la carga en PostgreSQL:

```sql
SELECT COUNT(*) AS total_registros FROM raw.pronosticos_clima;
SELECT id_ubicacion, fecha_extraccion,
       jsonb_array_length(datos -> 'hourly' -> 'time') AS horas
FROM raw.pronosticos_clima
ORDER BY fecha_extraccion, id_ubicacion;
```

## Orquestación local con Apache Airflow

Airflow 3.4.1 se ejecuta con Docker Compose en la imagen `inteligencia-climatica-empresarial-airflow:3.4.1`. Sus metadatos internos usan SQLite en el volumen `airflow_datos`, separado de `dw_inteligencia_climatica`. El proyecto se monta en modo lectura y el contenedor accede al PostgreSQL de Windows mediante `host.docker.internal:12345`. Las variables de PostgreSQL salen de `.env`; no hay contraseñas en el DAG.

Desde la raíz del proyecto:

```powershell
docker compose -f orquestacion/docker-compose.yml up --build -d
docker compose -f orquestacion/docker-compose.yml ps
docker compose -f orquestacion/docker-compose.yml logs -f airflow
```

La interfaz web está en `http://localhost:8081` (el puerto `8080` del equipo ya lo usa otro proyecto). En el primer inicio, Airflow crea el usuario `admin` y guarda una contraseña generada en su volumen interno. Puedes verla localmente con:

```powershell
docker compose -f orquestacion/docker-compose.yml exec airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated
```

El DAG `pipeline_clima` queda activo para ejecuciones automáticas. También puedes usar **Trigger** en la interfaz para ejecutarlo manualmente. Para detener Airflow sin borrar sus metadatos:

```powershell
docker compose -f orquestacion/docker-compose.yml down
```

El DAG se programa con `0 */2 * * *` en la zona `America/Santo_Domingo`, sin ejecuciones atrasadas, con dos reintentos separados por cinco minutos y un máximo de una ejecución simultánea. Una sola tarea ejecuta extracción, validación y carga para evitar enviar respuestas JSON completas por XCom. Si una ciudad falla, la tarea falla y Airflow reintenta. Cada ejecución usa una fecha UTC fija para que sus reintentos no dupliquen registros; una ejecución nueva conserva el historial.
