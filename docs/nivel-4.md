# Nivel 4: Fase 2 Carrera de Pods

## 1. 4000 RPM

Para soportar 4000 RPM se mantiene la arquitectura actual: API Gateway recibe los requests, una
Lambda con FastAPI los procesa y DynamoDB guarda las lecturas. Las tres escalan solas según la
demanda. 4000 RPM son unos 67 requests por segundo: si hacen falta, Lambda levanta más instancias en
paralelo, y DynamoDB tampoco necesita que se le configure capacidad, porque se paga por cada lectura
y escritura. Además, API Gateway tiene un límite de 100 requests por segundo, que deja margen para
los picos y corta abusos que podrían subir los costos.

Si el tráfico creciera mucho y de forma sostenida, y Lambda dejara de ser conveniente, por costo o
por la demora de levantar instancias nuevas, la API se pasaría a contenedores en ECS Fargate detrás
de un Load Balancer, con mínimo 2 réplicas en zonas distintas y autoscaling según los requests que
recibe cada una. Como la API ya se despliega como imagen Docker, ese cambio usa la misma imagen,
sin tocar el código.

## 2. Protección ante ataques

La protección se arma en capas, para que un ataque tenga que pasar varias barreras antes de llegar
a los datos. Hoy el sistema ya tiene una base: la API exige una API key en cada request, valida todo lo que recibe (tipos, rangos y tamaño máximo, para que no entren datos
maliciosos ni payloads gigantes), limita la cantidad de requests por segundo y la Lambda tiene permisos solo para lo que usa en su tabla de DynamoDB.

En la Fase 2 se suma AWS WAF delante de la API: un filtro que bloquea ataques conocidos (como
inyecciones), bloquea IPs que figuran en listas de IPs maliciosas y corta a las IPs que mandan
demasiados requests, antes de que lleguen al código y generen costos. WAF no sabe qué antenas están
registradas: eso lo resuelve la aplicación con la API key de cada antena. WAF solo se puede asociar a la REST API de API Gateway, no
a la HTTP API que se usa hoy, así que se cambia de tipo de API; el código no cambia. Además, cada
antena pasa a tener su propia API key en lugar de compartir una sola: si se filtra una, se da de
baja solo esa antena, y se puede saber qué antena envió cada lectura. Las claves se guardan
hasheadas en el registro de antenas.

## 3. Escalabilidad de antenas

Hoy las 3 antenas están fijas en la configuración (`core/config.py`), así que sumar, sacar o mover
una implica cambiar el código y volver a deployar. En la Fase 2 las antenas pasan a un registro en
DynamoDB con su nombre, su posición, si está activa o no y su API key. Así se puede agregar una
antena nueva o dar de baja una existente sin tocar el código: el sistema lee el registro y trabaja
con las antenas que estén activas en ese momento.

Para eso también hay que generalizar el cálculo de la posición. Hoy, con 3 antenas, se resuelve un
sistema de 2 ecuaciones con 2 incógnitas. Con más antenas hay más ecuaciones que incógnitas, y se
pasa a resolver por mínimos cuadrados: se busca el punto que mejor cumple todas las distancias. La
verificación final con la tolerancia se mantiene igual. La reconstrucción de métricas no necesita
cambios, porque su algoritmo (alinear los mensajes de cada antena) no depende de cuántas antenas
haya. El único límite es para abajo: se necesitan al menos 3 antenas activas, porque con menos no
hay una única posición posible.

## 4. Entrega garantizada a los 3 jurados

Cuando podhealth_split obtiene un resultado, en lugar de llamar directamente a los jurados lo
publica en SNS, que reparte una copia a 3 colas SQS, una por jurado. Una Lambda notificadora toma
los mensajes de cada cola y hace el POST al servicio de ese jurado. Solo se publican los resultados
exitosos: los errores no se notifican, quedan en los logs. Como cada jurado tiene su propia cola,
no dependen entre sí: si uno está caído, los otros dos siguen recibiendo normalmente. Además, la API
no espera a los jurados, así que sus caídas no afectan el tiempo de respuesta.

El mensaje queda guardado en la cola hasta que el jurado responde OK, así que no se pierde aunque
el jurado no esté disponible. Para manejar las caídas se usa un circuit breaker por jurado: si el
POST falla 3 veces seguidas, se considera que el jurado está caído y se deja
de llamarlo. Mientras tanto, los mensajes esperan en la cola. Cada cierto tiempo se prueba con un solo POST y,
si el jurado responde, se reanuda el envío de lo pendiente, de a pocos mensajes a la vez para no saturar al jurado que
recién vuelve.

Si un mensaje puntual sigue fallando aunque el jurado responde bien a los demás (por ejemplo,
porque lo rechaza), pasa a una cola aparte (DLQ, *Dead Letter Queue*) para revisarlo y reenviarlo a
mano, sin trabar al resto.


## 5. Logs para análisis histórico

Se registra una línea de log por cada request, salga bien o mal, en formato JSON para poder
consultarlos después como si fueran una tabla. Cada línea tiene el id del request, la fecha y hora,
el endpoint, el status, cuánto tardó y el pod y las antenas involucradas. Si hubo un error, se
agrega qué falló y por qué. Los errores se distinguen por tipo, porque cada uno tiene un responsable
distinto: un 400 o 422 es un dato mal enviado por una antena, un 404 significa que los datos no
alcanzan para calcular, y un 500 es una falla del sistema que requiere acción inmediata. Nunca se
loguea la API key ni el payload completo, solo lo necesario para diagnosticar.

Los logs se guardan en dos lugares según para qué se usan. En CloudWatch quedan 30 días, para
buscar rápido qué pasó ante un problema reciente.
Además, se copian automáticamente a S3, donde se guardan un año para el análisis histórico.


## 6. Indicadores (monitoreo 7x24)

Para monitorear el sistema 7x24 se usa el stack de observabilidad del equipo: OpenTelemetry en el
código para emitir métricas propias (por ejemplo, errores por antena), Prometheus para guardarlas y
Grafana para el tablero y las alertas. Grafana también lee de CloudWatch las métricas que AWS
registra solo, como las de API Gateway, Lambda y las colas. Así, en un solo tablero se ven los dos
tipos de métricas: las de AWS (requests, latencia, mensajes en cola) y las propias del sistema
(errores por antena, estado del circuit breaker de cada jurado). Cada indicador tiene dos alertas: una
amarilla, para anticipar un problema y mirarlo antes de que se agrave, y una roja, que le llega al
responsable de guardia para actuar en el momento.

En la API se vigilan cinco indicadores. El porcentaje de respuestas 500 muestra que algo del
sistema se rompió: si supera el 1% durante 5 minutos, se avisa a la guardia. La latencia se mide con
el p99 (lo que tarda el 99% de los requests), porque el promedio esconde los requests lentos: la
alerta amarilla salta si pasa de 1 segundo durante 5 minutos, y la roja si pasa de 5 segundos, cerca
del corte de la Lambda a los 10. Los requests por minuto sirven para anticipar que se llega al límite
de 6000: la amarilla salta al 80% (4800 durante 10 minutos) y la roja cuando ya aparecen requests
rechazados (429). También se alerta si los requests caen casi a cero durante una carrera, porque es
una falla silenciosa: no hay errores, pero las antenas o la red están caídas. Por último, si una
antena tiene más de un 10% de respuestas 422 o 401, se avisa que está mandando datos inválidos o
tiene la clave vencida.

En la entrega a los jurados se vigila cada jurado por separado. Si los mensajes de su cola crecen
durante 15 minutos seguidos, el jurado no está recibiendo. La antigüedad del mensaje más viejo
indica cuánto lleva esperando el resultado más demorado: la amarilla salta a los 5 minutos y la roja
a los 30. Si el circuit breaker se abre, salta la amarilla, y si sigue abierto más de 30 minutos, la
roja. Y cualquier mensaje en la DLQ dispara la roja, porque es un mensaje que no se pudo entregar,
justo lo que la consigna dice que no puede pasar.

Los umbrales son iniciales: se ajustan con los datos reales de las primeras semanas.

## Diagramas

### Arquitectura de componentes

![Diagrama de arquitectura](arquitectura.png)

`docs/arquitectura.png`

### Clases

![Diagrama de clases](clases.png)

`docs/clases.png`

## Lineamientos para el equipo

Reglas que todo cambio tiene que cumplir. El code review las usa para revisar cada cambio.

### Generales

- CI en cada push: tests, Ruff, mypy. Si algo falla, no se mergea.
- Code review: todo cambio entra por Pull Request revisado por otra persona.
- Definición de terminado: el cambio tiene tests, logs con el formato acordado y, si suma
  algo crítico, su indicador en Grafana.

### 1. Rendimiento (4000 RPM)

- Nada lento dentro del request: lo que puede esperar (notificar a los jurados) es asincrónico.
- El límite de throttling de API Gateway siempre por encima de la carga esperada.

### 2. Seguridad

- Todo lo que entra se valida con modelos de Pydantic: tipos, rangos, tamaño máximo y solo
  antenas registradas.
- Nunca hay secretos en el código, en el repo ni en los logs.
- Mínimo privilegio: cada función tiene permiso solo para las acciones y recursos que usa.

### 3. Antenas

- Ningún servicio asume una cantidad fija de antenas: siempre se lee el registro.
- El registro se cachea unos minutos en la Lambda para no consultarlo en cada request.
- Los tests cubren 3, 4 y N antenas.

### 4. Entrega a los jurados

- Todo POST a un jurado tiene timeout (por ejemplo 5 s).
- Circuit breaker por jurado: tras 3 fallas seguidas se deja de llamarlo y se reintenta más tarde 
con un solo POST; si responde, se reanuda el envío.
- Cada mensaje lleva un id único, para que el jurado descarte duplicados (idempotencia).
- Un mensaje de la DLQ nunca se borra: se revisa y se reenvía a mano.

### 5. Logs

- Una línea JSON por request con los campos base: id, fecha y hora, endpoint, status,
  latencia, pod y antenas.
- Nunca se loguean el header `X-API-Key` ni el payload completo: solo lo necesario para
  diagnosticar.
- El id del request viaja en el mensaje a los jurados, para seguir un resultado de punta a
  punta.

### 6. Monitoreo

- Toda alarma roja tiene un responsable de guardia y un procedimiento escrito:
  qué mirar primero y cómo actuar.
- Las métricas propias se emiten con OpenTelemetry y se envían a Prometheus.
- Todo indicador nuevo se suma al tablero de Grafana.
