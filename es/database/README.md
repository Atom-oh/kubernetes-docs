# Descripción general de las bases de datos en Kubernetes

> **Última actualización**: 11 de septiembre de 2026

«¿Deberías ejecutar bases de datos en Kubernetes?» ya no es una pregunta que se responda con un sí o un no. La pregunta real es **qué base de datos, gestionada por qué operador y sobre qué almacenamiento**. En esta sección se aborda ese marco de decisión con datos medidos, no solo con especificaciones técnicas.

## Qué incluye esta sección

| Documento | Contenido |
|----------|----------------|
| [Prueba de rendimiento medida de ClickHouse en EKS](./01-clickhouse-on-eks.md) | Un nodo de ClickHouse en EKS con 100 millones de filas de registros cargadas: rendimiento de ingesta medido, proporciones de compresión, latencia de consultas y efecto de un índice de omisión |
| [Búsqueda vectorial de DynamoDB y S3 Vectors](./02-vector-search-recall.md) | Recuperación, latencia, filtrado y costo estimado con 100 000 vectores |
| [Conmutación por error y caché de Aurora PostgreSQL](./03-aurora-failover-cold-cache.md) | Recuperación de la latencia con y sin CCM y carga de lectura |

## Servicios gestionados frente a bases de datos autogestionadas en Kubernetes

| Criterio | Ventajas de los servicios gestionados (RDS/Aurora/ElastiCache) | Ventajas de la autogestión en K8s |
|-----------|---------------------------------------|----------------------|
| Personal de operaciones | No se necesita un equipo dedicado de DBA/plataforma | Un equipo de plataforma se encarga del ciclo de vida |
| Disponibilidad de motores | PostgreSQL/MySQL/Redis con servicios gestionados consolidados | Regiones/extensiones/versiones requeridas que los servicios gestionados disponibles no pueden satisfacer; compara también con ClickHouse Cloud |
| Estructura de costos | Precio del servicio más ahorro en operaciones | Infraestructura, alta disponibilidad, copias de seguridad, actualizaciones y personal en conjunto |
| Densidad de despliegue | Pocos inquilinos | Decenas de bases de datos por inquilino aprovisionadas mediante GitOps |
| Requisitos de control | Comprueba las regiones ofrecidas y las capacidades de cifrado y auditoría | Asume tanto el control adicional como la responsabilidad operativa |

La pregunta clave es **quién se hace cargo del ciclo de vida de la base de datos y de las responsabilidades de recuperación**. Un operador validado puede automatizar parte de ese trabajo, pero la instalación por sí sola no establece alta disponibilidad ni copias de seguridad. Verifica las combinaciones compatibles de motor y Kubernetes, así como las funciones de recuperación. Un equipo que use StatefulSets sin procesar debe implementar la automatización correspondiente y asumir por sí mismo las responsabilidades operativas.

## El ecosistema de operadores (2026)

| Base de datos | Operadores principales | Notas sobre la madurez |
|----------|-------------------|----------------|
| PostgreSQL | CloudNativePG, Crunchy PGO, Zalando | Compara las versiones compatibles de PostgreSQL/Kubernetes y el comportamiento de recuperación |
| MySQL | Percona Operator, Vitess (fragmentación), MySQL Operator (Oracle) | Vitess es una plataforma de fragmentación; compara la compatibilidad de motores y funciones de Percona/Oracle |
| Redis/Valkey | OT-CONTAINER-KIT redis-operator y alternativas; verifica la compatibilidad con el motor | Para uso como caché, compara siempre primero con los precios de ElastiCache |
| ClickHouse | Altinity clickhouse-operator | Base de datos Apache-2.0 con un operador comunitario consolidado; la alternativa gestionada es ClickHouse Cloud |
| MongoDB | MongoDB Controllers for Kubernetes, Percona | El antiguo Community Operator está obsoleto; usa el repositorio actual o la guía de migración |
| Kafka | Strimzi | La transmisión de datos se trata en la [sección de canalizaciones de datos](../data-on-eks/kafka/README.md) |

## Cuatro pilares operativos de las bases de datos en K8s

1. **Almacenamiento**: el tipo de volumen determina tu presupuesto de rendimiento. Como muestra la [prueba de rendimiento de EBS gp2 frente a gp3](../storage/01-ebs-gp2-gp3-benchmark.md), capacidades idénticas pueden diferir 10 veces en IOPS. Empieza con gp3 para las bases de datos y considera IOPS aprovisionadas.
2. **Topología**: distribuye las réplicas entre AZ con `topologySpreadConstraints` y ten en cuenta también el costo de transferencia entre AZ y la demora de replicación.
3. **Aislamiento de recursos**: cuando se desea QoS Guaranteed, todos los contenedores necesitan solicitudes y límites iguales de CPU/memoria. Esto no elimina los OOM, la limitación de CPU ni los fallos de nodos. Dimensiona los límites de CPU, las cachés, el trabajo en segundo plano y el margen de memoria para consultas según la carga de trabajo medida.
4. **Copias de seguridad que hayas restaurado realmente**: habilitar las copias de seguridad del operador (por ejemplo, el complemento Barman Cloud compatible con CloudNativePG para S3) es un requisito mínimo; los ensayos de restauración programados son lo que lo hace realidad.

## Lecturas relacionadas

- [ClickHouse como backend de registros](../observability/logging/04-clickhouse.md): ClickHouse desde la perspectiva de una canalización de observabilidad
- [Almacenamiento en Kubernetes](../core/04-storage.md) / [Sección de almacenamiento](../storage/README.md)
- [Almacenamiento en EKS, parte 1](../eks/04-eks-storage-part1.md)

## Referencias

- [Migración del operador de MongoDB](https://github.com/mongodb/mongodb-kubernetes/blob/master/docs/migration/community-operator-migration.md)
- [CloudNativePG](https://cloudnative-pg.io/docs/)
- [ClickHouse Cloud](https://clickhouse.com/cloud)
- [Altinity ClickHouse Operator](https://github.com/Altinity/clickhouse-operator)
