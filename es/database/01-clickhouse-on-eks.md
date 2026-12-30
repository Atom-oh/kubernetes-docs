# Benchmark medido de ClickHouse en EKS

> **Entorno de prueba registrado**: ClickHouse 24.8 (según la medición; la serie 24.x ya está fuera de soporte, consulta la nota sobre la versión en Entorno de prueba), Kubernetes 1.36 (Amazon EKS)
> **Última actualización**: 19 de diciembre de 2026

Todos los informes de benchmarks dicen «ClickHouse es rápido», pero es sorprendentemente difícil encontrar cifras medidas **en un nodo EKS normal con un volumen gp3 predeterminado**. Este documento carga 100 millones de filas de registros de Kubernetes en un entorno deliberadamente modesto (un nodo de 4 vCPU y un volumen gp3 de 100 GiB con la configuración predeterminada) y mide qué ocurre. Estos son resultados históricos comunicados. Esta página no incluye el `query_log` original completo, todas las consultas exactas ni todos los estados de la caché, por lo que no se garantiza que se obtengan cifras idénticas. Conserva el SQL exacto, la configuración, las versiones y los resultados sin procesar de los ejemplos de nuevas ejecuciones que aparecen a continuación.

![Diagrama de arquitectura que muestra la ruta de ingesta desde el generador numbers_mt hasta la tabla MergeTree, y la ruta de consulta a través de la poda del índice primario, el índice bloom filter de omisión y las lecturas de columnas, atendidas desde la caché de páginas o directamente desde gp3.](../.gitbook/assets/en-database-01-clickhouse-on-eks-0.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-database-01-clickhouse-on-eks-0.html)

## Resumen: resultados medidos

| Medición | Resultado |
|-------------|--------|
| Ingesta (generación en el servidor + inserción) | 100M filas / 106.7 s = **~940K filas/s** |
| Tamaño del almacenamiento (LZ4 predeterminado) | 15.37 GiB → **7.82 GiB (1.97×)** |
| Tamaño del almacenamiento (ZSTD(3)) | 15.37 GiB → **4.16 GiB (3.7×)**, 47% menos que LZ4 |
| Recuento en un intervalo de claves ORDER BY (ventana de 1 hora) | **4 ms** (cuenta 59,916 filas y lee solo 16,385 de 100M) |
| Recuento de ERROR por GROUP BY de pod (ventana de 2 días) | **0.36 s** (se recorren 28M filas) |
| Recorrido completo con `LIKE '%timeout%'` | caché caliente **2.63 s** / Direct I/O solicitado **31.5 s** (12×) |
| Búsqueda puntual de trace_id | recorrido completo 1.13 s → **0.036 s con un índice bloom filter (31×)** |

## Entorno de prueba

| Elemento | Valor |
|------|-------|
| Clúster | Amazon EKS, Kubernetes 1.36, ap-northeast-2 |
| Nodo | **m5.xlarge** (4 vCPU, 16 GiB), un nodo dedicado aprovisionado por Karpenter (el pod del benchmark se ejecutó solo en él) |
| Recursos del Pod | solicitudes de 2.5 vCPU / 9 Gi, límites de 3.5 vCPU / 12 Gi |
| Almacenamiento | EBS **gp3 100 GiB, configuración predeterminada** (3,000 IOPS / 125 MiB/s de referencia), controlador EBS CSI |
| ClickHouse | imagen oficial `clickhouse/clickhouse-server:24.8` (24.8.14.39), configuración predeterminada |
| Costo por hora | m5.xlarge bajo demanda a $0.236/h + gp3 de 100 GiB a $0.0912/GB-mes (región de Seúl, consultado mediante la API de precios, 2026-09) |

> **Nota sobre la versión.** 24.8 era la versión LTS en la que se realizó la medición, pero la [política de seguridad](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md) de ClickHouse ya no incluye ninguna versión 24.x entre las admitidas (al 12 de octubre de 2026, las líneas admitidas son 26.9, 26.8 LTS, 26.7 y 26.3 LTS). Usa una etiqueta LTS actual para cualquier implementación nueva. Los mecanismos medidos a continuación (poda de la clave primaria, códecs LZ4/ZSTD e índices bloom filter de omisión) están presentes en las versiones actuales, pero vuelve a ejecutar las mediciones en la versión que implementes antes de usarlas para dimensionar.

El entorno es deliberadamente sencillo. La pregunta de este benchmark no es «¿qué velocidad alcanza ClickHouse en una máquina i-family dedicada con NVMe?», sino «¿hasta dónde llegas con el tipo de nodo de propósito general y el volumen gp3 predeterminado que ya tiene tu clúster?».

### Manifiesto de implementación

Este ejemplo de **nueva ejecución** usa la versión LTS admitida 26.3.79.6; las mediciones históricas de 24.8 no cambian. Requiere el aprovisionamiento habitual de EC2 EBS CSI/IAM y PVC. Mantén la restricción de red del usuario predeterminado y ejecuta el benchmark mediante un cliente localhost dentro de `kubectl exec`. Registra el resumen criptográfico de la imagen, la configuración de EBS y el uso real de CPU y memoria.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-database
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-clickhouse-gp3
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
  iops: "3000"
  throughput: "125"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: clickhouse-data
  namespace: bench-database
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-clickhouse-gp3
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: clickhouse
  namespace: bench-database
  annotations:
    karpenter.sh/do-not-disrupt: "true"
spec:
  nodeSelector:
    node.kubernetes.io/instance-type: m5.xlarge
  containers:
    - name: clickhouse
      image: clickhouse/clickhouse-server:26.3.79.6
      resources:
        requests: { cpu: "2500m", memory: 9Gi }
        limits: { cpu: "3500m", memory: 12Gi }
      readinessProbe:
        exec:
          command: ["clickhouse-client", "--host", "127.0.0.1", "--query", "SELECT 1"]
        initialDelaySeconds: 5
        periodSeconds: 5
      volumeMounts:
        - name: data
          mountPath: /var/lib/clickhouse
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: clickhouse-data
```

> Para automatizar el ciclo de vida y la recuperación en producción, una opción es usar un `ClickHouseInstallation` administrado por [Altinity clickhouse-operator](https://github.com/Altinity/clickhouse-operator) en lugar de un Pod independiente. Aquí, un Pod independiente mantiene sencillo el objetivo de la medición.

## El conjunto de datos: 100 millones de filas realistas de registros de Kubernetes

Los datos aleatorios uniformes (`generateRandom`) distorsionan los índices de compresión, por lo que las filas se generan de forma similar a los registros reales: **plantillas repetidas más campos variables**, con 10 espacios de nombres, un nombre de pod por espacio de nombres (el sufijo del pod se calcula mediante un hash del mismo grupo que selecciona el espacio de nombres, por lo que solo hay 10 valores de pod distintos; esta simplificación afecta a las cifras de compresión, consulta la Medición 2), una tasa de ERROR del 0.8% y marcas de tiempo que abarcan 7 días.

```sql
CREATE TABLE logs
(
  timestamp   DateTime64(3),
  namespace   LowCardinality(String),
  pod         String,
  container   LowCardinality(String),
  level       LowCardinality(String),
  message     String,
  trace_id    String,
  duration_ms Float32
)
ENGINE = MergeTree
PARTITION BY toDate(timestamp)
ORDER BY (namespace, timestamp);
```

```sql
INSERT INTO logs (timestamp, namespace, pod, container, level, trace_id, duration_ms, message)
WITH
  ['payment','order','user','search','catalog','cart','shipping','auth','gateway','recommend'] AS nss,
  ['GET /api/v1/orders','POST /api/v1/payments','GET /api/v1/users','GET /api/v1/search',
   'POST /api/v1/cart/items','GET /api/v1/products','POST /api/v1/shipments','POST /oauth/token',
   'GET /healthz','GET /api/v1/recommendations'] AS eps
SELECT
  toDateTime64('2026-08-25 00:00:00', 3) + toIntervalMillisecond(number * 6) AS timestamp,
  nss[(cityHash64(number) % 10) + 1] AS namespace,
  concat(namespace, '-7c7dd4f9c-', substring(lower(hex(sipHash64(cityHash64(number) % 10))), 1, 5)) AS pod,
  if(cityHash64(number + 2) % 10 < 8, 'app', 'istio-proxy') AS container,
  multiIf(cityHash64(number + 3) % 1000 < 8, 'ERROR',
          cityHash64(number + 3) % 1000 < 50, 'WARN',
          cityHash64(number + 3) % 1000 < 300, 'DEBUG', 'INFO') AS level,
  lower(hex(sipHash128(number))) AS trace_id,
  round(if(level = 'ERROR', 2000 + (cityHash64(number + 4) % 30000) / 10,
           (cityHash64(number + 4) % 20000) / 100), 1) AS duration_ms,
  multiIf(
    level = 'ERROR', concat('upstream request timeout after ', toString(round(duration_ms)),
                            'ms endpoint=', eps[(cityHash64(number + 5) % 10) + 1],
                            ' status=503 trace_id=', trace_id),
    concat(eps[(cityHash64(number + 5) % 10) + 1], ' completed status=200 in ',
           toString(duration_ms), 'ms trace_id=', trace_id)
  ) AS message
FROM numbers_mt(100000000)
SETTINGS max_threads = 3, max_insert_threads = 2, max_memory_usage = 9000000000;
```

## Medición 1. Ingesta: 100M filas en 106.7 segundos

```text
Elapsed: 106.747 sec  →  ~936,800 rows/s, 7 daily partitions, 36 active parts
```

**Interpreta esta cifra por lo que es.** Las filas se generaron dentro del servidor y se insertaron directamente (INSERT…SELECT), por lo que no se incluyen los costos de transferencia por red ni de análisis de texto; mide una **ruta dentro del servidor**. También incluye el trabajo de CPU de generar los datos, así que no representa un límite teórico para la ingesta externa. El cliente, el formato, la red, el procesamiento por lotes y la concurrencia pueden cambiar el rendimiento externo en cualquier dirección. La conclusión principal sigue siendo válida: con un límite de 3.5 vCPU, ClickHouse ordenó, comprimió y escribió aproximadamente 940K filas por segundo en un volumen gp3 predeterminado de 125 MiB/s. El tamaño comprimido final dividido por el tiempo transcurrido da unos 75 MiB/s; no es una tasa medida de escritura física en EBS. Comprueba por separado la caché de páginas y la escritura diferida, las fusiones y las condiciones de vaciado duradero.

## Medición 2. Compresión: qué columnas consumen tu presupuesto

En total: 15.37 GiB → 7.82 GiB (**1.97×**, LZ4 predeterminado). El desglose por columna es mucho más interesante:

| Columna | Comprimido | Sin comprimir | Relación |
|--------|-----------|--------------|-------|
| message | 3.97 GiB | 8.75 GiB | 2.2× |
| **trace_id** | **3.08 GiB** | 3.07 GiB | **1.0× (incompresible)** |
| timestamp | 404.07 MiB | 762.94 MiB | 1.89× |
| duration_ms | 289.17 MiB | 381.47 MiB | 1.32× |
| level | 45.88 MiB | 95.72 MiB | 2.09× |
| container | 39.27 MiB | 95.72 MiB | 2.44× |
| pod | 9.32 MiB | 2.15 GiB | **236×** |
| namespace | 488.63 KiB | 95.72 MiB | **201×** |

Los tamaños y las relaciones coinciden exactamente con lo que informó `system.parts_columns` (`formatReadableSize` de las sumas de bytes comprimidos/sin comprimir); las relaciones se calculan a partir de los recuentos de bytes sin procesar, no de los tamaños redondeados.

Destacan dos lecciones:

1. **La combinación de LowCardinality y la localidad de ORDER BY es enorme**: namespace es la primera clave de ORDER BY, por lo que los valores idénticos aparecen en largas secuencias: 95.7 MiB se reducen a 489 KiB. pod se comprime 236× por la misma razón, con una salvedad: este generador emite exactamente un nombre de pod por espacio de nombres (10 valores distintos), así que pod se comporta como una segunda copia de namespace. En un clúster real, con decenas de pods por espacio de nombres y nombres nuevos en cada reinicio, pod se comprimirá bastante menos.
2. **Los ID de alta entropía consumen ~40% del almacenamiento**: en esta ejecución, trace_id, una cadena hexadecimal de 32 caracteres, apenas se comprimió con LZ4 (1.0×) y representa 3.08 GiB de los 7.82 GiB totales (39.4%). Al diseñar un esquema de registros, la decisión «¿almacenamos los ID como cadenas?» es la variable que más influye en el costo de almacenamiento. La codificación hexadecimal representa cuatro bits de información por byte, lo que deja margen para que otros códecs compriman. La representación binaria UUID/FixedString(16) reduce el ancho sin procesar, pero mide el almacenamiento final y los efectos sobre códecs, índices y compatibilidad de consultas.

### LZ4 frente a ZSTD(3): 47% menos almacenamiento y recorridos 1.9× más lentos

Se volvieron a insertar los mismos datos en una tabla `CODEC(ZSTD(3))`:

| | LZ4 (predeterminado) | ZSTD(3) |
|---|--------------|---------|
| Tamaño comprimido | 7.82 GiB (1.97×) | **4.16 GiB (3.7×)** |
| Inserción con recompresión (100M filas) | - | 120.0 s |
| Recorrido completo con `LIKE '%timeout%'` (caché caliente) | **2.63 s** | 4.9 s |

El almacenamiento se reduce un 47%, pero el recorrido completo, limitado por CPU, tarda 1.9× más. **Usar LZ4 para datos activos y volver a comprimir con ZSTD mediante TTL** es una opción que conviene evaluar. El códec más adecuado depende de los datos reales y de las restricciones de CPU y E/S.

## Medición 3. Consultas: qué es rápido, qué es lento y por qué

Cada consulta se ejecutó después de vaciar las cachés de marcas y de datos sin comprimir: ① una vez con `min_bytes_to_use_direct_io=1` para omitir la caché de páginas (Direct I/O solicitado), ② tres ejecuciones con la caché caliente (se informa el mínimo).

| # | Patrón de consulta | Directo desde disco | Caliente | Filas leídas (`read_rows`) |
|---|--------------|----------------|------|-----------|
| Q1 | `WHERE namespace='payment' AND timestamp BETWEEN …` (recuento de 1 hora) | 13 ms | **4 ms** | 16,385 (0.016%), resultado: 59,916 |
| Q2 | Recuento de ERROR por pod, GROUP BY de 2 días (aquí, `LIMIT 10` no tiene efecto: el conjunto de datos solo tiene 10 pods) | 0.57 s | **0.36 s** | 28M |
| Q3 | `message LIKE '%timeout%'`, recorrido completo de todo el intervalo | **31.5 s** | 2.63 s | 100M |
| Q4 | p50/p99 de duration por espacio de nombres, todo el intervalo | 1.34 s | **1.03 s** | 100M (sin filtro) |
| Q5 | Búsqueda puntual de `trace_id = '…'` (sin índice) | 24.3 s | 1.13 s | 100M |

Cómo interpretar los resultados:

- **Por qué Q1 tarda 4 ms**: PARTITION BY (día) y ORDER BY (namespace, timestamp) coinciden, por lo que la ventana de una hora de `payment` es un único intervalo contiguo de claves. La consulta cuenta 59,916 filas, pero `system.query_log` muestra que solo se leyeron 16,385: desde la versión 24.6, ClickHouse cuenta directamente desde el índice los granos que están completamente dentro de un intervalo de clave primaria y descomprime solo los granos parciales en los extremos del intervalo (aproximadamente dos granos de 8,192 filas). Comprueba si esta optimización se aplica con `EXPLAIN indexes = 1` y el valor real de read_rows; no se aplica incondicionalmente a todas las consultas de recuento.
- **Q3: 31.5 s (directo) frente a 2.63 s (caliente)**: leer del disco la columna message comprimida (~4 GiB) equivale a 4 GiB ÷ 31.5 s ≈ **130 MiB/s, justo en el estrecho rango en el que se sitúan el límite del volumen gp3 (125 MiB/s) y la referencia EBS de esta m5.xlarge (1,150 Mbps ≈ 137 MiB/s)**; los dos límites están demasiado cerca para determinar cuál fue el primero en limitar esta ejecución. La misma consulta servida desde la caché de páginas pasa a estar limitada por CPU (~38M filas/s). Prueba medida de que el rendimiento de un recorrido completo puede depender de un **ajuste del rendimiento del volumen**, no de una propiedad de la base de datos. (Consulta el [benchmark de EBS gp2 frente a gp3](../storage/01-ebs-gp2-gp3-benchmark.md)). La ejecución sin índice de Q5 cuenta la misma historia: 3.08 GiB de trace_id en 24.3 s ≈ 130 MiB/s.
- **Por qué Q4 recorre 100M filas en ~1 s**: orientación por columnas en su forma más pura: según el tamaño de las columnas, solo accede a duration_ms (289 MiB) y namespace (0.5 MiB), no a 7.8 GiB, y la ejecución con caché caliente está limitada por la CPU al calcular cuantiles de 100M valores Float32.
- **Las mediciones breves de Q2/Q4 no aíslan el rendimiento físico del disco.** Una relación entre tamaño final y tiempo superior a 125 MiB/s no demuestra por sí sola que haya habido un acierto en la caché de páginas. Vaciar las cachés de marcas y de datos sin comprimir tampoco vacía la caché de páginas del sistema operativo. La ejecución original terminó antes de que se investigaran los efectos de la caché, el método de lectura y la brevedad de las ventanas; en las nuevas ejecuciones, conserva los ProfileEvents de `query_log` junto con las métricas de E/S del nodo/EBS.

## Medición 4. Índice bloom filter de omisión: de 1.13 s a 0.036 s

La clave ORDER BY no cubre las búsquedas puntuales de trace_id, así que, de forma predeterminada, se hace un recorrido completo (1.13 s). Añade un índice de omisión:

```sql
ALTER TABLE logs ADD INDEX trace_bf trace_id TYPE bloom_filter(0.01) GRANULARITY 4;
ALTER TABLE logs MATERIALIZE INDEX trace_bf;  -- asynchronous; wait for system.mutations.is_done
```

| | Sin índice | bloom_filter(0.01) |
|---|---------|-------------------|
| Tiempo de búsqueda con caché caliente | 1.13 s | **0.036 s (31×)** |
| Filas leídas | 100M | **1.08M (se omite el 98.9%)** |
| Datos leídos | 3.82 GiB | 42.6 MiB |
| Tamaño del índice | - | 119.7 MiB (1.5% de la tabla) |

«Saltar a un ID de traza» es la consulta más habitual en un almacén de registros de observabilidad, y cuesta un 1.5% de almacenamiento adicional más una materialización de 20 segundos para obtener una mejora de 31×. Si ejecutas Grafana sobre un backend de registros de ClickHouse, evalúa este índice con la selectividad real, los falsos positivos, los costos de escritura/fusión y los planes de consulta.

## En términos de costos

La consulta a la API de precios del 11 de septiembre de 2026 confirma que m5.xlarge con Linux bajo demanda en Seúl cuesta `$0.236/h` y gp3 cuesta `$0.0912/GB-month`. EBS factura la **capacidad aprovisionada**. Tanto si el conjunto de datos ocupa 7.82 como 4.16 GiB, el volumen de 100 GiB de este ejemplo cuesta **$9.12/mes**; `$0.71/$0.38` calculados a partir de los bytes usados no son el costo real del volumen.

A 100M filas al día durante 30 días, esta relación sintética de LZ4 implica unos 235 GiB de datos por sí solos. No caben en el volumen de 100 GiB del ejemplo. Al dimensionar, añade espacio de trabajo para fusiones, índices, réplicas, copias de seguridad y margen adicional. Aprovisionar solo 235 GiB cuesta unos `$21.43/mes`, sin contar los nodos, EKS, la red ni las operaciones. Comparar únicamente el almacenamiento de EBS con la ingesta de CloudWatch Logs no demuestra una ventaja en el costo total.

## Cómo reproducirlo

Estos ejemplos de nuevas ejecuciones sirven para comparar patrones. Aquí no se conservan las ventanas históricas exactas de Q1/Q2 ni el ID de Q5, por lo que no se afirma que reproduzcan los recuentos o tiempos originales. Guarda juntos el SQL exacto, las versiones, la zona horaria, la configuración de lectura y los resultados sin procesar.

```sql
-- Q1: explicit example window for a new run, not recovered historical SQL.
SELECT count() FROM logs
WHERE namespace = 'payment'
  AND timestamp >= toDateTime64('2026-08-26 00:00:00', 3)
  AND timestamp < toDateTime64('2026-08-26 01:00:00', 3);

-- Q2: a two-day example window.
SELECT namespace, pod, count() AS errors FROM logs
WHERE level = 'ERROR'
  AND timestamp >= toDateTime64('2026-08-26 00:00:00', 3)
  AND timestamp < toDateTime64('2026-08-28 00:00:00', 3)
GROUP BY namespace, pod ORDER BY errors DESC LIMIT 10;

-- Q3: full-range message scan.
SELECT count() FROM logs WHERE message LIKE '%timeout%';

-- Q4: approximate quantiles; all candidate rows are still processed.
SELECT namespace, quantiles(0.5, 0.99)(duration_ms) AS p50_p99
FROM logs GROUP BY namespace;

-- Q5: a trace ID that the generator creates for number=42.
SELECT * FROM logs
WHERE trace_id = lower(hex(sipHash128(toUInt64(42))));
```

```bash
kubectl apply -f clickhouse.yaml
kubectl wait -n bench-database pod/clickhouse --for=condition=Ready --timeout=300s
kubectl exec -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --query 'SELECT version(), timezone()'
# Save the CREATE TABLE block as schema.sql and INSERT block as insert.sql.
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --multiquery < schema.sql
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --time --multiquery < insert.sql
# Run the selected query with a unique ID; store its exact SQL with the results.
kubectl exec -i -n bench-database clickhouse -- \
  clickhouse-client --host 127.0.0.1 --query_id benchmark-q3-run1 \
  --time --multiquery < q3.sql
```

Para la variante con Direct I/O solicitado, añade `SETTINGS min_bytes_to_use_direct_io=1` a ese SELECT. Repite la prueba con la configuración de lectura predeterminada y conserva todas las muestras junto con la mediana, no solo el mínimo. Después de `SYSTEM FLUSH LOGS`, exporta las filas correspondientes de query_log; antes de comparar, espera a que termine la materialización del índice en `system.mutations`. Registra también las condiciones de caché de consultas/sistema de archivos/sistema operativo y las fusiones en segundo plano.

Exporta los resultados fuera del clúster antes de eliminar el espacio de nombres dedicado `bench-database` y la StorageClass `bench-clickhouse-gp3`. La política de recuperación `Delete` del ejemplo elimina los datos del benchmark junto con el PVC.

## Advertencias

- **Un solo nodo y un solo entorno de ejecución.** Los valores absolutos serán distintos con replicación o fragmentación, o en otros tipos de instancia. Lo que sí se puede generalizar son los patrones relativos: poda, orientación por columnas, efectos de la caché y efectos de los índices.
- La cifra de ingesta mide la generación e inserción dentro del servidor, no el rendimiento de la recopilación externa (consulta la Medición 1).
- Las relaciones de compresión de datos sintéticos dependen de la composición de los campos. Incluir el trace_id de alta entropía dentro de message hace que esta estimación sea prudente, pero la columna pod (solo 10 nombres distintos; consulta la Medición 2) ofrece un resultado optimista; los registros reales pueden comprimirse mejor o peor según el esquema.
- La primera ejecución con la caché caliente es más lenta mientras esta se llena (Q3: 8.7 s en la primera ejecución, luego 2.6 s). Los valores con caché caliente de las tablas son el mínimo de tres ejecuciones.

## Lecturas relacionadas

- [ClickHouse como backend de registros](../observability/logging/04-clickhouse.md): integración con canalizaciones de recopilación (Fluent Bit/Vector)
- [Benchmark medido de EBS gp2 frente a gp3](../storage/01-ebs-gp2-gp3-benchmark.md): límites de rendimiento del volumen/la instancia pertinentes para interpretar Q3
- [Descripción general de las bases de datos en Kubernetes](./README.md): panorama del ecosistema de Operators y marco para decidir entre soluciones administradas y autogestionadas

## Fuentes de revisión

- [Política de soporte de ClickHouse](https://github.com/ClickHouse/ClickHouse/blob/master/SECURITY.md)
- [Comportamiento de la imagen oficial de Docker](https://github.com/ClickHouse/ClickHouse/blob/master/docker/server/README.md)
- [Muestreo de cuantiles](https://clickhouse.com/docs/sql-reference/aggregate-functions/reference/quantile)
- [Índices de omisión de datos](https://clickhouse.com/docs/optimize/skipping-indexes)
- [Optimización de recuentos parciales](https://github.com/ClickHouse/ClickHouse/pull/60463)
- [Precios de EBS](https://aws.amazon.com/ebs/pricing/)
- [Versión LTS de ClickHouse 26.3: v26.3.79.6-lts](https://github.com/ClickHouse/ClickHouse/releases/tag/v26.3.79.6-lts) (consultado el 19 de diciembre de 2026)
