# Carrera de Pods

API en Python + FastAPI que determina la posición de un pod por trilateración y reconstruye sus métricas de
salud a partir de lo que recibe cada antena, aunque los mensajes lleguen incompletos o desfasados.

Está desplegada en **https://rt9b5puvkg.execute-api.us-east-2.amazonaws.com**. El diseño de la Fase 2
(Nivel 4) está en [docs/nivel-4.md](docs/nivel-4.md).

## Requisitos

- Python 3.13, o Docker

## Instalación local

```bash
python -m venv .venv
source .venv/bin/activate        
pip install -r requirements-dev.txt

echo "PODS_API_KEY=<clave de al menos 16 caracteres>" > .env
uvicorn app.main:app --reload      # http://localhost:8000
```

En local las lecturas del Nivel 3 se guardan en memoria, así que no hace falta AWS ni una base de datos.

## Con Docker

```bash
docker build -t carrera-de-pods .
docker run -p 8080:8080 -e PODS_API_KEY=<clave de al menos 16 caracteres> carrera-de-pods   # http://localhost:8080
```

## AWS

La infraestructura está definida en `template.yaml` (AWS SAM): una Lambda que corre la misma imagen
Docker, una API de API Gateway con límite de requests por segundo y una tabla de DynamoDB para las
lecturas del Nivel 3. La imagen incluye AWS Lambda Web Adapter, que le pasa a la app los requests que
recibe Lambda, así que corre igual en local y en AWS.

## Configuración

Se configura con variables de entorno o con el archivo `.env`:

| Variable | Default | Para qué |
|---|---|---|
| `PODS_API_KEY` | **obligatoria** | Clave que se exige en el header `X-API-Key` (mínimo 16 caracteres) |
| `PODS_ANTENNAS` | las 3 de la consigna | Antenas y su posición |
| `PODS_LOCATION_TOLERANCE` | `0.01` | Desvío máximo aceptado entre la distancia calculada y la recibida |
| `PODS_READINGS_TABLE` | sin valor | Tabla de DynamoDB del Nivel 3. Sin valor, las lecturas se guardan en memoria |

## Endpoints

Todos los endpoints salvo `/health` exigen el header `X-API-Key` (la clave se entrega por separado). La
documentación interactiva está en [`/docs`](https://rt9b5puvkg.execute-api.us-east-2.amazonaws.com/docs).

| Endpoint | Qué hace |
|---|---|
| `POST /podhealth/` | Devuelve la posición y las métricas del pod a partir de las lecturas de las 3 antenas |
| `POST /podhealth_split/{antena_name}` | Guarda la lectura de una antena (`201`) |
| `GET /podhealth_split/?pod=<nombre>` | Devuelve la posición y las métricas con las lecturas guardadas. Sin `pod`, usa el último que reportó |
| `GET /health` | `{"status": "ok"}` |

Respuestas de error, todas con el formato `{"detail": "<motivo>"}`:
- `400`: datos incoherentes (antena desconocida o repetida, lecturas de pods distintos).
- `401`: falta la API key o es incorrecta.
- `404`: no se puede determinar la posición o las métricas, o faltan lecturas de alguna antena.
- `422`: payload mal formado (tipos, distancia negativa, campos vacíos o demasiado grandes).

## Ejemplos de uso

Nivel 2, con las lecturas de las 3 antenas juntas:

```bash
curl -X POST https://rt9b5puvkg.execute-api.us-east-2.amazonaws.com/podhealth/ \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" -d '{
  "antenas": [
    {"name": "antena0", "pod": "Anakin Skywalker", "distance": 485.6956, "metrics": ["590C", "1MWh", "110C", ""]},
    {"name": "antena1", "pod": "Anakin Skywalker", "distance": 266.0832, "metrics": ["590C", "", "110C", "60%"]},
    {"name": "antena2", "pod": "Anakin Skywalker", "distance": 600.5,    "metrics": ["1MWh", "", "60%", ""]}
  ]
}'
# {"pod": "Anakin Skywalker", "position": {"x": -100.0, "y": 75.5}, "metrics": "590C,1MWh,110C,60%"}
```

Nivel 3, con una lectura por antena y después la consulta:

```bash
URL=https://rt9b5puvkg.execute-api.us-east-2.amazonaws.com

curl -X POST $URL/podhealth_split/antena0 -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"pod": "Anakin Skywalker", "distance": 485.6956, "message": ["590C", "1MWh", "110C", ""]}'
curl -X POST $URL/podhealth_split/antena1 -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"pod": "Anakin Skywalker", "distance": 266.0832, "message": ["590C", "", "110C", "60%"]}'
curl -X POST $URL/podhealth_split/antena2 -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"pod": "Anakin Skywalker", "distance": 600.5, "message": ["1MWh", "", "60%", ""]}'

curl $URL/podhealth_split/ -H "X-API-Key: $API_KEY"
# {"pod": "Anakin Skywalker", "position": {"x": -100.0, "y": 75.5}, "metrics": "590C,1MWh,110C,60%"}
```

## Arquitectura

```
app/
├── main.py               # app de FastAPI
├── models.py             # modelos de datos y errores
├── core/config.py        # configuración
├── api/                  # endpoints, validación de datos y API key
├── services/
│   ├── location.py       # cálculo de la posición (Nivel 1: get_location)
│   ├── message.py        # reconstrucción de las métricas (Nivel 1: get_message)
│   └── pod_health.py     # Nivel 2 y Nivel 3
└── repositories/         # lecturas del Nivel 3: en memoria (local y tests) o en DynamoDB
tests/
Dockerfile
docs/
├── nivel-4.md            # diseño de la Fase 2
├── arquitectura.png      # diagrama de arquitectura
└── clases.png            # diagrama de clases
```

Las dependencias van en un solo sentido: `api → services → repositories / models`. Los servicios no
conocen HTTP: avisan los problemas con dos errores propios, y los endpoints los traducen a `400` o `404`.

## Tests

```bash
pytest
```

26 tests (47 casos). No usan AWS: DynamoDB se simula con [moto](https://github.com/getmoto/moto). Cubren el
cálculo de la posición, la reconstrucción de las métricas (incluido el ejemplo de la consigna), los
endpoints de los Niveles 2 y 3 con sus errores, la API key, y que los repositorios en memoria y en DynamoDB
se comporten igual.

## Asunciones

- **El ejemplo del Nivel 2 de la consigna es inconsistente.** Sus distancias (210, 225.5, 252.7) no se
  cruzan en ningún punto, así que ese payload devuelve `404`. Los ejemplos y los tests usan uno consistente,
  con el pod en (-100, 75.5).
- **Formato de las métricas.** Se devuelven separadas por `,` sin espacios, y se quitan los espacios sueltos
  de cada métrica (el ejemplo de la consigna mezcla los dos formatos).
- **Métricas ambiguas.** Si hay más de una reconstrucción posible, se responde `404` en lugar de elegir una,
  para no inventar datos.
- **Antenas por nombre.** Se identifican por `name`, sin distinguir mayúsculas, y se necesitan las 3 para
  calcular la posición.
- **`GET /podhealth_split/` sin parámetros** usa el último pod que reportó, como en la llamada de la consigna.
  Con `?pod=` se consulta uno en particular.

## Uso de IA

Utilicé Claude Code como herramienta de asistencia durante el desarrollo.

- **Scaffolding:** configuración inicial de FastAPI, Mangum y el template de AWS SAM, a partir de la
  estructura y decisiones de diseño que definí para el proyecto.
- **Tests:** generación de una base inicial de tests, fixtures y algunos casos parametrizados.
- **Documentación:** asistencia en la redacción y revisión del README y de la documentación técnica,
  incluidos el diseño y los diagramas del Nivel 4.

El código fue revisado, probado y adaptado durante el desarrollo.
