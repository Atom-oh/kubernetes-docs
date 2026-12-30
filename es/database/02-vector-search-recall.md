# Exhaustividad, latencia y costo de la búsqueda vectorial de DynamoDB y S3 Vectors

> **Serie re:Invent 2026 · Parte 20**\
> **Entorno de prueba**: Región de Seúl, 100.000 pasajes de 2.492 artículos de Wikipedia en inglés, bge-m3 (1.024 dimensiones), distancia coseno, top 10\
> **Medido**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

La **exhaustividad@10** de la búsqueda ANN es la proporción de los 10 primeros resultados por fuerza bruta que devuelve el servicio. Se cargaron los mismos 100.000 vectores en [la búsqueda vectorial de DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html) y [S3 Vectors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-best-practices.html) (`ENHANCED`). Estos resultados corresponden a un conjunto de datos, tamaño, modelo y Región; no son una clasificación de productos. Los costos son **estimaciones calculadas, no mediciones**.

## 1. Precisión y latencia (sin filtro)

| | DynamoDB | S3 Vectors |
|---|---|---|
| Exhaustividad, 5.000 consultas de pasajes | 99,94 % | 96,77 % |
| Exhaustividad, 799 preguntas humanas (MIRACL) | 99,61 % | 94,59 % |
| Preguntas humanas en las que no se acertó el puesto 1 | 0 / 799 | 28 / 799 |
| Latencia mediana / p99 | 11 ms / 16,4 ms | 62 ms / 68,3 ms |

Las cifras de DynamoDB provienen de un índice **creado con 10.000 vectores y ampliado hasta 100.000**; no se midió la búsqueda sin filtros en un índice creado después de la carga. Todos los resultados incorrectos que devolvió S3 Vectors para las consultas de pasajes ocupaban realmente los puestos 11–20. De los 200 elementos nuevos, la primera búsqueda mostró 197 en DynamoDB y 200 en S3 Vectors ([las actualizaciones del índice de DynamoDB son eventuales](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)).

## 2. Filtrado: filtro en línea frente a clave de partición

```mermaid
flowchart TD
    Q[SearchVectors + condition] --> F{Condition type}
    F -->|Partition key| P[Search within the partition]
    F -->|Inline filter| I[Keep matches while searching<br/>may return fewer than TopK]
```

Con 100 elementos coincidentes de un total de 100.000, el filtro en línea devolvió **6,8 elementos** de media, con una exhaustividad del 15,7 %, sin errores ni advertencias. La misma condición como clave de partición los encontró todos. Con 5 elementos coincidentes, en un índice creado después de la carga, 944 de 1.000 consultas no devolvieron **nada** (un índice). Esto difiere de la documentación y las charlas de AWS (se devuelven los elementos coincidentes hasta TopK); no se determinó la causa.

```python
import logging, boto3

log = logging.getLogger(__name__)
ddb = boto3.client("dynamodb", region_name="ap-northeast-2")
TABLE, GROUP, MATCHES = "articles", "g5", 5  # g5: 5 of 100,000 items
item = ddb.scan(TableName=TABLE, Limit=1)["Items"][0]  # used as the query vector
r = ddb.search_vectors(
    TableName=TABLE, IndexName="all", TopK=10,  # index with grp and topic as INLINE_FILTER
    SearchVector=item["emb"]["L"],
    SearchConditionExpression="grp = :g",
    ExpressionAttributeValues={":g": {"S": GROUP}},
    ReturnConsumedCapacity="TOTAL",
)
if len(r["SearchResults"]) < min(10, MATCHES):
    log.warning("short result: %s bytes",
                r["ConsumedCapacity"]["VectorSearchRequestBytes"])
```

`VectorSearchRequestBytes` se mantuvo entre aproximadamente 68,1 y 68,9 KB para los filtros en línea, independientemente de la selectividad, mientras que las búsquedas por clave de partición procesaron menos datos en las particiones más pequeñas (25–65 KB; el valor de la partición más pequeña varió entre las creaciones de índices). Un resultado incompleto con una cantidad normal de datos procesados es el síntoma. Filtrar por un tema no relacionado con la pregunta dio una exhaustividad del 49,4 %, incluso con 1.000 coincidencias; las particiones aleatorias del 1 % o más dieron alrededor del 97–100 %. S3 Vectors completó la cantidad, pero tuvo una exhaustividad del 79,2 % con 100 coincidencias.

## 3. Crear un índice con clave de partición

```python
ddb.update_table(
    TableName=TABLE,
    AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"},
                          {"AttributeName": "grp", "AttributeType": "S"}],
    VectorIndexUpdates=[{"Create": {
        "IndexName": "by-grp",
        "VectorAttribute": {"AttributeName": "emb"},
        "SearchSchema": [{"AttributeName": "grp", "SearchSchemaElementType": "HASH"}],
        "Projection": {"ProjectionType": "KEYS_ONLY"},
        "Dimensions": 1024,
        "DistanceFunction": "COSINE",
    }}],
)
# wait until IndexStatus == ACTIVE and Backfilling is false
```

- Un índice con clave de partición busca **una partición a la vez**; la búsqueda global requiere otro índice. Los elementos que no tengan la clave quedan excluidos.
- La clave de partición [no es un límite de seguridad](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html); la aplicación aplica el aislamiento entre inquilinos.
- Cambiar las dimensiones, la distancia, la clave, los filtros o la proyección requiere un índice nuevo. La reconstrucción de los 100.000 elementos tardó 25 minutos (clave de partición) y 17 minutos (filtro).
- Solo tablas bajo demanda ([requisitos](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.Requirements.html)). Cada valor de clave de partición está limitado a [1 GB/s de búsqueda y 10 MB/s de escritura](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html), y las búsquedas usan endpoints dedicados ([los SDK enrutan las solicitudes a ellos automáticamente](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchWorkingWith.html)): `<account-id>.search-ddb.<region>.amazonaws.com`, basado en la cuenta, y `search-dynamodb.<region>.api.aws`, de doble pila. El acceso saliente restringido debe permitir el que se use.

## 4. Costo (precios de Seúl consultados el 26 de diciembre de 2026; estimados)

| 1 millón de vectores | DynamoDB | S3 Vectors |
|---|---|---|
| 1 millón de búsquedas | USD 0,17 | USD 11,72 |
| Almacenamiento mensual | USD 2,08 | USD 0,25 |
| Carga inicial (S3 en lotes de 500) | USD 5,57 | USD 0,84 |

Punto de equilibrio mensual estimado para las búsquedas: alrededor de 160.000 si el índice se crea primero, 230.000 si primero se cargan las incrustaciones, y 68.000 si las incrustaciones permanecen en DynamoDB después de trasladar los datos a S3. El nivel gratuito (25 GB), los índices por inquilino y Standard-IA modifican el punto de equilibrio, que puede variar entre aproximadamente 14.000 y 950.000. No se incluye la lectura del contenido de los resultados. S3 Vectors cobra un [mínimo de 128 KB por PUT](https://aws.amazon.com/s3/pricing/), por lo que las escrituras de un solo elemento cuestan USD 26,73 por millón. Consulta los [precios de DynamoDB](https://aws.amazon.com/dynamodb/pricing/).

## 5. Cómo elegir

| Situación | Elegir |
|---|---|
| La tabla debe permanecer aprovisionada | S3 Vectors, o una tabla bajo demanda aparte para las incrustaciones |
| Condición única y específica (inquilino) | Índice de DynamoDB con clave de partición (medido con solo 6 valores) |
| Condición específica que no se puede expresar como clave | Medir primero el filtrado de S3 Vectors |
| Más búsquedas que el punto de equilibrio, o importa el puesto 1 | DynamoDB |
| Almacén grande, búsquedas poco frecuentes | S3 Vectors |

## 6. Verificar con tus propios datos

[`my_recall.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall/scripts) lee toda la tabla para crear respuestas por fuerza bruta y calcula la exhaustividad (solo lectura; boto3 1.45.8 o posterior, Python 3.10 o posterior). Con 100.000 elementos utilizó aproximadamente 2 GB de memoria y 50.792 RRUs. Evalúa por **distancia no peor que la del verdadero puesto 10**, no por igualdad de ID, y excluye el elemento de consulta. Ejecútalo en horas de baja actividad en las tablas de producción. El script no admite índices con clave de partición, más de 1 millón de vectores ni S3 Vectors. También consulta con 200 elementos almacenados, que son más fáciles que las preguntas reales, por lo que la exhaustividad puede parecer optimista; prueba también con incrustaciones de consultas reales.

## Límites

No se midieron la carga simultánea, la precisión y la latencia con 1 millón de vectores o más, las incrustaciones en coreano, decenas de miles de particiones ni los índices de S3 Vectors por inquilino. Las latencias p50 y p99 citadas aquí corresponden a lotes ejecutados con poca carga; la carga en el host del cliente afectó las latencias del filtrado, de la primera llamada y de los elementos nuevos.

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/dynamodb-vector-search-recall/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dynamodb-vector-search-recall)
- [Cuestionario](../quizzes/database/02-vector-search-recall-quiz.md)
