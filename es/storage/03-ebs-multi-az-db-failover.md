# Conmutación por error de bases de datos autogestionadas en EC2 con volúmenes EBS Multi-AZ

> **Serie re:Invent 2026 · Parte 19**\
> **Entorno de prueba**: Región de Seúl (2a y 2b), `r8g.xlarge`, volumen de datos gp3 de 300 GiB, 6,000 IOPS, 150 MB/s, MySQL 8.4.11, PostgreSQL 17.11\
> **Base de la documentación**: 4 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Un [volumen EBS Multi-AZ](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-multi-az-volumes.html) replica las escrituras en bloques de forma síncrona a otra AZ. Esta página compara **S** (una sola instancia más instantáneas), **M** (volumen Multi-AZ más una instancia en espera) y **R** (replicación síncrona de bases de datos, como referencia) para MySQL y PostgreSQL en EC2. El RTO es el intervalo más largo entre escrituras confirmadas. No se reprodujo una interrupción real de una AZ, y las configuraciones de StatefulSet/CSI de EKS quedan fuera del alcance.

## 1. Cómo funciona

```mermaid
flowchart LR
    P[Primary EC2<br/>AZ a] --> V[(Multi-AZ volume<br/>active a / standby b)]
    W[Watchdog on standby] -->|FailoverVolumes| V
    V --> S[Standby EC2 AZ b:<br/>mount, crash recovery, DNS]
```

- **EBS no realiza la conmutación por error por sí solo.** Tú decides quién llama a `FailoverVolumes` y cuándo.
- La instancia en espera puede tener asociado de antemano el mismo ID de volumen, pero las lecturas fallan con `Remote I/O error`. Después de la conmutación por error, la base de datos se inicia con **recuperación tras un fallo**.
- Para R, `rpl_semi_sync_source_timeout` de MySQL se estableció en un valor efectivamente infinito (4294967295 ms) para evitar el paso silencioso a la replicación asíncrona; el valor predeterminado de 10 s no puede garantizar cero pérdida de datos.

## 2. Fallo no planificado (3 ejecuciones cada una; se detuvo la instancia principal sin apagar el sistema operativo)

| Configuración | RTO mediano de MySQL (rango) | PostgreSQL |
|---|---|---|
| R: promover la réplica | 9.3 s (9.3–9.3) | 10.4 s (9.3–10.4) |
| M: supervisor | 124.3 s (117.9–154.6) | 78.1 s (77.3–78.9) |
| M: EventBridge y Lambda (1 ejecución) | 117.1 s | 74.4 s |
| S: reiniciar la misma instancia | 142.2 s (129.0–188.8) | 89.7 s (87.0–95.0) |

El script reinició S inmediatamente, por lo que su RTO no incluye tiempo de detección. Ninguna configuración perdió una escritura confirmada (una solicitud en curso por ejecución tuvo un resultado desconocido; consulta el registro). El RTO de M consiste en **unos 10 segundos fijos más la recuperación tras un fallo, proporcional a la cantidad restante de redo/WAL**.

| Fase de M (s) | PostgreSQL | MySQL |
|---|---|---|
| Detección / conmutación por error del volumen y dispositivo en espera legible | 2.7 / 2.4 | 2.8 / 2.5 |
| Registro del sistema de archivos | 0.2 | 15.6 |
| Reproducción de redo/WAL | 25.5 | 95.7 |
| Punto de control al finalizar la recuperación | 40.3 | — |
| DNS y reconexión | 6.9 | 7.7 |

- El redo restante fue de 432–540 MB (MySQL) y el WAL de 2.0–2.2 GB (PostgreSQL). Aumentar `max_wal_size`, `checkpoint_timeout` o `innodb_redo_log_capacity` también incrementa el peor caso para M y S. El punto de control final estuvo limitado por las IOPS del volumen.
- En S, una solicitud a `StartInstances` fue rechazada con `InsufficientInstanceCapacity`.
- Al restaurar S desde una instantánea después de perder una AZ, se obtuvieron datos correspondientes al momento de la **llamada a `CreateSnapshot`**; la creación tardó entre 16 y 32 minutos, y ese tiempo se perdió. Las escrituras se reanudaron entre 194 y 275 s después de la pérdida de la AZ (PostgreSQL). La carga diferida ralentiza el volumen restaurado (se puede establecer la [velocidad de inicialización](https://docs.aws.amazon.com/ebs/latest/userguide/initalize-volume.html)).

## 3. Coste en estado estable

| fio (base de datos detenida) | Una sola AZ | Multi-AZ |
|---|---|---|
| Escritura de 4 KiB + fsync, QD1 (por s) | 559 | 325 (−42%) |
| Escritura de 16 KiB, IOPS QD16 | 6,100 | 6,091 |

Ping entre AZ: 1.17 ms. En comparación con S (una sola AZ), el TPS de MySQL `oltp_write_only` con 16 subprocesos fue: M −25%, R −11% (con 64 subprocesos, M −11%). En pgbench de PostgreSQL con 16 subprocesos: M −7%, R −38% (se excluyó el resultado con 1 subproceso debido a una inversión inexplicable). **Mide con tu propia carga de trabajo.**

Precio en Seúl (consultado el 4 de diciembre de 2026): el volumen anterior cuesta USD 45.60 al mes en una sola AZ y USD 91.20 en Multi-AZ ([precios](https://aws.amazon.com/ebs/pricing/)). [TRIM](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-trim.html) y Adaptive Volumes (gp3a, io2a) no están disponibles para Multi-AZ.

## 4. Trabajo planificado

`ModifyInstanceAttribute` no puede cambiar el tipo de una instancia con un volumen Multi-AZ conectado. Interrupción de las escrituras al trasladar el volumen a otra instancia en espera:

| Operación | M (traslado) | S (en el mismo sitio) |
|---|---|---|
| Cambio de tipo (2 ejecuciones) | 13–26 s | 28–47 s |
| Actualización menor (1 ejecución) | MySQL 30.5 s, PostgreSQL 18.8 s | 19.6 s, 4.8 s |
| Reversión (1 ejecución) | 20.5 s, 16.5 s | 16.7 s, 7.9 s |

La ventaja de M para las actualizaciones no es la velocidad, sino poder volver a una **instancia original sin modificar** ([reversión de versión de MySQL](https://dev.mysql.com/doc/refman/8.4/en/downgrading.html), [versiones de PostgreSQL](https://www.postgresql.org/support/versioning/); no se aplica a actualizaciones de versión principal). Vacía las páginas sucias antes de detener la instancia con `CHECKPOINT` (PostgreSQL) o `innodb_max_dirty_pages_pct=0` (MySQL): el punto de control de apagado de PostgreSQL, de 67 s, se redujo a una detención de 1.6–10.7 s.

## 5. Detección y cercado

- **Una comprobación TCP no es suficiente.** PostgreSQL sigue escuchando mientras rechaza conexiones con `57P03` durante el punto de control de apagado. Enviar un StartupMessage y esperar una solicitud de autenticación (`R`) redujo la detección de 33 s a 2.5 s.
- `StopInstances` con solo `Force` sigue intentando un apagado limpio del sistema operativo; usa [`SkipOsShutdown`](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-stop-methods.html) para provocar un fallo.
- Tras 3 fallos consecutivos, el supervisor consulta a un **testigo en otro host**; en producción, colócalo en una tercera AZ. Desactiva el supervisor y la ruta de Lambda durante el trabajo planificado.

```python
def maz_failover(ec2, instance_id, source_az, retry_s=60):
    # pin source_az to the primary's original AZ in configuration
    if source_az not in _active_azs(ec2, instance_id):
        return "already"
    end = time.monotonic() + retry_s
    while True:
        try:
            ec2.failover_volumes(InstanceId=instance_id, SourceActiveAvailabilityZone=source_az)
            return "done"
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code == "IncorrectState":
                return "already"
            if code != "FailoverNotReady":
                raise
            if time.monotonic() >= end:
                return "not_ready_timeout"
            time.sleep(1)
```

Leer `SourceActiveAvailabilityZone` de `DescribeVolumes` cada vez **trasladaría de vuelta un volumen cuya conmutación por error ya se hubiera realizado.** Al pasar el ID de la instancia, se conmutan por error todos los volúmenes Multi-AZ conectados, de forma coherente ante un fallo.

- Ruta alternativa de respaldo: evento de cambio de estado de EC2 → Lambda → `FailoverVolumes` → SSM Run Command. Conecta también una alarma `StatusCheckFailed` para los fallos que solo se detectan como comprobaciones de estado (no medido; más lento).

```json
{"source": ["aws.ec2"], "detail-type": ["EC2 Instance State-change Notification"],
 "detail": {"instance-id": ["<instance-id>"], "state": ["stopping", "stopped", "shutting-down"]}}
```

- Usa `EBS Failover Notification` (`completed`/`stalled`) solo para el seguimiento.
- **Cercado**: en una falsa conmutación por error, las operaciones de E/S de la instancia principal anterior fallaron con errores de NVMe (`sc 0x82`), por lo que los datos no divergieron. **Sin embargo, las conexiones no se cortan**: una comprobación de PostgreSQL esperó 300 s. Establece tiempos de espera para las consultas de los clientes y detén la base de datos anterior.
- Haz `UPSERT` de un registro DNS con TTL de 1 s. Crea los nombres nuevos antes de que los clientes los resuelvan (la caché negativa SOA predeterminada es de 900 s).

El rol de la instancia en espera necesita `ec2:FailoverVolumes` para los volúmenes e instancias etiquetados, `ec2:DescribeVolumes` para leer el estado y `route53:ChangeResourceRecordSets`, limitado al nombre del registro.

## 6. Restaurar la redundancia

Después de un fallo del host, M informó `in-sync` y `ready` en 3.2–5.3 s. Para R, reiniciar la conexión síncrona de la instancia principal anterior tardó entre 121 y 468 s (MySQL) y entre 141 y 319 s (PostgreSQL, `pg_rewind`), una base de comparación distinta de la de M. `AFTER_SYNC` de MySQL puede dejar GTID errantes, lo que obliga a realizar un clon completo en 2 de 4 ejecuciones. `WAIT_FOR_EXECUTED_GTID_SET()` **devuelve 1** cuando se agota el tiempo de espera, así que compruébalo antes de promover. El retraso de aplicación es el límite mínimo del RTO de R (una promoción tardó 447 s); desactiva `rpl_semi_sync_source_enabled` antes de volver a unir la instancia.

## 7. Cómo elegir

| Situación | Elegir |
|---|---|
| Ya hay una instancia en espera activa, o el RTO debe ser inferior a 1 minuto | R |
| Base de datos única, sin replicación, que debe sobrevivir a la pérdida de una AZ | M (no se reprodujo una interrupción de AZ) |
| Cambios frecuentes del tipo de instancia | M |
| Mayormente actualizaciones menores | S es suficiente |
| Muchas escrituras y sensibilidad a la latencia de confirmación | S |

## Diferencias durante una interrupción de AZ (documentación; no se reprodujo)

- Un testigo en la AZ principal impide la conmutación por error.
- Si la AZ anterior sigue inactiva, el volumen pasa a `out-of-sync` y las operaciones de E/S pueden pausarse, normalmente hasta 60 s.
- Cambiar la AZ en espera con `ModifyVolume` vuelve a copiar desde cero (hasta 6 horas para los primeros 1 TiB); durante ese tiempo, la conmutación por error tiene el estado `FailoverNotAllowed`. Primero desconecta una instancia en espera o usa `ForceDetachStandby`.

## Referencias

- [Artículo original (coreano)](https://blog.atomai.click/ebs-multi-az-db-failover/) · [Código de conmutación por error, IAM y resultados](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ebs-multi-az-db-failover)
- [Prueba de rendimiento de EBS gp2/gp3](./01-ebs-gp2-gp3-benchmark.md) · [Cuestionario](../quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
