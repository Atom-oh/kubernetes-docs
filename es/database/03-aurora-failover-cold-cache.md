# Gestión de la caché de búfer y la caché del clúster después de una conmutación por error de Aurora PostgreSQL

> **Serie re:Invent 2026 · Parte 22**\
> **Entorno de prueba**: Región de Seúl, Aurora PostgreSQL 17.9, escritor y lector `db.r8g.large` en una AZ, tabla orders de aproximadamente 8 GB, carga abierta de 3.000 solicitudes/s (95 % de lecturas)\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

El escritor y el lector comparten el almacenamiento, pero **no la caché de búfer**. Las escrituras pueden completarse justo después de la conmutación por error mientras la caché del nuevo escritor está fría y las lecturas se dirigen al almacenamiento. Por lo tanto, un simulacro debe medir por separado el **tiempo de inactividad de las escrituras** y el **tiempo hasta que se recupera la latencia**. No se probaron fallos reales ni conmutaciones por error entre AZ.

Para Aurora MySQL, consulta [la conmutación por error manual y automática de Aurora MySQL, la reconexión al punto de enlace del escritor y qué protege Multi-AZ](https://blog.atomai.click/aurora-mysql-failover/) (en coreano).

## 1. Cómo funciona la gestión de la caché del clúster (CCM)

```mermaid
sequenceDiagram
    participant W as Writer
    participant D as Designated reader
    D->>W: summary of held pages (Bloom filter)
    W->>D: addresses of frequently used pages (by usage count)
    D->>D: reads them from storage
```

[CCM](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.cluster-cache-mgmt.html) mantiene caliente la caché de un futuro escritor. Las condiciones documentadas son un nivel de promoción del escritor de 0, **exactamente un lector de nivel 0** y la misma clase y tamaño de instancia. Consulta primero las restricciones de Aurora Global Database.

```bash
aws rds modify-db-cluster-parameter-group --db-cluster-parameter-group-name my-cluster-params \
  --parameters ParameterName=apg_ccm_enabled,ParameterValue=1,ApplyMethod=immediate
for i in my-db-1 my-db-2; do
  aws rds modify-db-instance --db-instance-identifier $i --promotion-tier 0 --apply-immediately
done
```

## 2. Resultados (mediana de 6 ejecuciones cada uno)

| | CCM desactivada | CCM activada |
|---|---|---|
| Tiempo de inactividad de las escrituras | 0,5 s | 0,7 s |
| Recuperación de p50 (línea base de aproximadamente 0,4 ms) | 118 s (110–127) | 3,0 s (2,5–3,5) |
| Recuperación de la tasa de aciertos de la tabla | 210 s | inmediatamente |
| Solicitudes fallidas después del comando | 11.018 | 2.863 |

- Con CCM desactivada, durante los primeros 10 s la tasa de aciertos de la tabla fue del 8 % y la p50 fue de 1.017 ms (las solicitudes que esperaron más de 1 s se contaron como fallidas y se excluyeron). La tasa de aciertos de toda la base de datos fue del 73 %, así que supervisa **cada tabla** (`pg_statio_user_tables`).
- Con 8 páginas por consulta, todas aciertan con probabilidad h⁸; por lo tanto, para la p50 se necesita h ≈ 91,7 %, lo que coincide con el 91–94 % medido durante la recuperación.
- Las condiciones favorecían a CCM (los datos cabían en la caché y las páginas se habían preparado como de uso frecuente).

## 3. Activada, pero sin calentamiento

Cuando `shared_buffers` del lector era entre un 0,1 y un 0,15 % menor que el del escritor, no logró calentarse en 6 de 7 ensayos, y el porcentaje de calentamiento obtenido de `aurora_ccm_status()` a veces indicaba **100 %**. Comprueba directamente el lector.

```sql
SHOW shared_buffers;  -- compare writer and reader
SELECT c.relname, count(*) AS pages,
       round(100.0 * count(*) / greatest(c.relpages, 1), 1) AS percent_of_table
FROM pg_buffercache b JOIN pg_class c ON b.relfilenode = pg_relation_filenode(c.oid)
 AND b.reldatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
WHERE c.relkind IN ('r','i','m')
GROUP BY c.relname, c.relpages ORDER BY pages DESC LIMIT 10;
```

El lector es de solo lectura, así que primero ejecuta `CREATE EXTENSION pg_buffercache` una vez en el escritor. La consulta recorre toda la caché, por lo que debes ejecutarla fuera de las horas punta. Con CCM desactivada, `aurora_ccm_status()` genera un error; no lo conviertas en cero en la supervisión.

## 4. Un lector que atiende otra carga

| Lector antes de la conmutación por error (3.000 solicitudes/s) | CCM desactivada, misma tabla (3 ejecuciones) | CCM activada, otra tabla (4 ejecuciones) |
|---|---|---|
| Páginas de orders retenidas | 97 % | 73 % |
| Recuperación de p50 | 3,6 s | 116 s |
| Solicitudes fallidas | 1.450 | 4.276 |

Un lector que atendía la misma tabla ya estaba caliente sin CCM. Cuando leía otra tabla (16 GB en total, aproximadamente 10 GB de caché), CCM apenas acortó la recuperación (no se midió CCM desactivada con otra tabla, por lo que se desconoce la contribución de CCM). La documentación recomienda no cargar el lector designado.

## 5. Estimación de la recuperación

En el escritor, mide la tasa de crecimiento r (páginas/s) de `heap_blks_hit + heap_blks_read` y el número N de páginas de lectura frecuente.

- Para llegar a una tasa de aciertos del 99 % ≈ 4,6 × N ÷ r (3,0 para el 95 %). En este caso: 207 s calculados, 210 s medidos.
- Para llegar a la p50 ≈ ln(1 ÷ (1 − 0.5^(1/k))) × N ÷ r (k páginas por consulta). Con k=8: 112 s calculados, 118 s medidos.

Validado únicamente con una carga de acceso uniforme; no se ajustó a un lector parcialmente caliente (53 s calculados, 116 s medidos).

## 6. Decisión y simulacros

- Si ya mantienes un lector de reserva dedicado, está bien justificado activar CCM. Añadir uno cuesta aproximadamente 316 USD al mes (`db.r8g.large`, I/O Optimized, precios al 26 de diciembre de 2026). En Aurora Standard se facturan las lecturas de calentamiento del lector ([precios](https://aws.amazon.com/rds/aurora/pricing/)).
- Ejecuta `aws rds failover-db-cluster` en un entorno de prueba y registra conjuntamente el éxito de las escrituras, la p50, las solicitudes fallidas y la tasa de aciertos de la tabla. El punto de enlace del clúster puede tener un retraso respecto a una conexión directa (de 0,1 s o más en 7 de 12 ejecuciones).
- CCM es una función de Aurora PostgreSQL; no se aplica a la conmutación por error de Aurora MySQL.

## Límites

Una AZ, `db.r8g.large`, datos que caben en la caché, acceso uniforme y 64 conexiones. No se probaron varios lectores, datos que superen la capacidad de la caché, fallos reales ni otras versiones del motor.

## Referencias

- [Artículo de origen (coreano)](https://blog.atomai.click/aurora-failover-cold-cache/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/aurora-cold-cache)
- [Recomendaciones de CCM](https://docs.aws.amazon.com/prescriptive-guidance/latest/ccm-and-qpm-aurora-postgresql/cluster-cache-management.html) · [pg_buffercache](https://www.postgresql.org/docs/17/pgbuffercache.html)
- [Cuestionario](../quizzes/database/03-aurora-failover-cold-cache-quiz.md)
