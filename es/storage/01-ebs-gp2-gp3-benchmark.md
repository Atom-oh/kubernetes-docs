# Benchmark medido de EBS gp2 frente a gp3

> **Entorno de prueba registrado**: Kubernetes 1.36 (Amazon EKS), controlador EBS CSI, fio 3.36
> **Última actualización**: 16 de octubre de 2026

La frase breve de AWS, «pasa de gp2 a gp3, ahorra un 20 % y obtén un rendimiento igual o mejor», es muy conocida, pero cuesta encontrar un gráfico que muestre **cuándo y de qué forma** aparece esa diferencia en un PVC de Kubernetes. En este artículo se conectan **un PVC gp2 de 100 GiB y un PVC gp3 de 100 GiB** a un único nodo EKS y se somete a ambos a una prueba intensiva con fio durante 45 minutos. La idea no es que «gp2 sea lento». Es esta: **gp2 es indistinguible de gp3 durante 33 minutos y, después, cae a una décima parte en un solo segundo.** Estos son resultados registrados en la ejecución original, no resultados garantizados al repetirla. Al comparar ejecuciones, registra los créditos iniciales, las versiones del controlador y de la imagen, y las condiciones del nodo.

![Diagrama de arquitectura: un Pod de fio envía operaciones de E/S aleatorias de 4k a través de un dispositivo de bloques conectado mediante EBS CSI a gp3 (3.000 IOPS fijas) y gp2 (300 IOPS de referencia más un depósito de créditos de E/S), y el saldo del depósito se informa a CloudWatch BurstBalance.](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-benchmark-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-storage-01-ebs-gp2-gp3-benchmark-0.html)

## TL;DR: Qué medimos

| Métrica (100 GiB, m5.xlarge) | gp3 | gp2 |
|-----------------------------|-----|-----|
| IOPS de lectura aleatoria de 4k (qd32) | **3.001** de promedio, constantes durante 600 s (mín. 2.991) | **3.001 → 300**, caída abrupta a los 1.999 s |
| Latencia p99 de lectura aleatoria de 4k (qd32) | 12,9 ms | 109,6 ms (predomina el período posterior a la caída abrupta) |
| IOPS de escritura aleatoria de 4k (qd32, tras agotar los créditos) | **3.025** | 601 (incluye un depósito parcialmente recargado) |
| Latencia de lectura aleatoria de 4k (qd1) | prom. **0,56 ms** / p99 0,87 ms | prom. 1,65 ms, bimodal: p50 0,60 / p95 3,39 ms |
| Lectura / escritura secuencial de 1 MiB | 127 / 126 MiB/s (referencia de 125 MiB/s) | 130 / 129 MiB/s (límite de 128 MiB/s para ≤170 GiB) |
| Coste mensual (región de Seúl, 100 GiB) | **$9.12** | $11.40 |

En una frase: **con la misma capacidad, gp2 te ofrece 33 minutos a 3.000 IOPS por un precio un 25 % mayor.**

Dos publicaciones calculan el coste de gp3a, la siguiente opción después de gp3: [EBS gp3 frente a gp3a: tiempo adquirido y punto de equilibrio del coste cuando aumentan los registros de los nodos EKS](https://blog.atomai.click/ebs-gp3a-eks-logs/) (en coreano) y [cuándo gp3a reduce el coste de EBS en los volúmenes de StatefulSet de EKS](https://blog.atomai.click/eks-statefulset-gp3a/) (en coreano).

## Entorno de prueba

| Elemento | Valor |
|------|-------|
| Clúster | Amazon EKS, Kubernetes 1.36, ap-northeast-2 |
| Nodo | **m5.xlarge** (4 vCPU, 16 GiB), aprovisionado por Karpenter; límites de EBS de la instancia: referencia de 6.000 IOPS / 1.150 Mbps (143,75 MB/s ≈137 MiB/s), ráfaga de 18.750 IOPS / 4.750 Mbps |
| Volúmenes | un EBS **gp2 de 100 GiB** y un **gp3 de 100 GiB**, con la configuración predeterminada (`StorageClass` `gp2` / `gp3`, controlador EBS CSI) |
| Pod | `alpine:3.20` + `fio 3.36`, `direct=1` (evita la caché de páginas), motor `libaio`, archivo de prueba de 8 GiB |
| Ejecución | **los dos volúmenes nunca se midieron simultáneamente**; varios volúmenes comparten el presupuesto sostenido/de ráfaga de E/S de la instancia, por lo que las pruebas simultáneas introducirían interferencias |
| Precios | gp2 $0.114/GB-mes, gp3 $0.0912/GB-mes + IOPS adicionales $0.0057/IOPS-mes + rendimiento adicional $0.0456/MiB/s-mes (región de Seúl, API de precios, septiembre de 2026) |

El `nodeSelector` fija m5.xlarge por una sola razón: su límite de EBS a nivel de instancia (6.000 IOPS) está holgadamente por encima del límite del volumen (3.000), para dejar margen al observar el volumen. Confirma también el cuello de botella con la E/S total del nodo y las métricas de excedente de la instancia y del volumen. En una instancia más pequeña (m5.large tiene una referencia de 3.600 IOPS), los dos límites se confunden y los resultados son difíciles de interpretar.

### Manifiesto de Deployment

La ejecución registrada usó `alpine:3.20` / fio 3.36. Alpine 3.20 ya no cuenta con soporte normal, por lo que el ejemplo de **repetición** a continuación usa 3.24.2. La versión del paquete puede cambiar: guarda la versión de fio y el digest de la imagen que se imprimen, y mantén los resultados nuevos separados de las mediciones históricas. Esto es para nodos EC2 normales con `ebs.csi.aws.com` y sus permisos IAM configurados, no para el aprovisionador de EKS Auto Mode.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-storage
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-gp2
provisioner: ebs.csi.aws.com
parameters:
  type: gp2
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: bench-gp3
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
  name: bench-gp2
  namespace: bench-storage
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-gp2
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: bench-gp3
  namespace: bench-storage
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: bench-gp3
  resources:
    requests:
      storage: 100Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: fio
  namespace: bench-storage
  annotations:
    karpenter.sh/do-not-disrupt: "true"   # keep consolidation from evicting a 45-minute measurement
spec:
  nodeSelector:
    node.kubernetes.io/instance-type: m5.xlarge
  containers:
    - name: fio
      image: alpine:3.24.2
      command: ["sh", "-c", "apk add --no-cache fio && fio --version && sleep infinity"]
      resources:
        requests: { cpu: "1", memory: 1Gi }
        limits: { cpu: "2", memory: 2Gi }
      volumeMounts:
        - { name: gp2, mountPath: /mnt/gp2 }
        - { name: gp3, mountPath: /mnt/gp3 }
  volumes:
    - name: gp2
      persistentVolumeClaim: { claimName: bench-gp2 }
    - name: gp3
      persistentVolumeClaim: { claimName: bench-gp3 }
  restartPolicy: Never
```

> La anotación `karpenter.sh/do-not-disrupt` está aquí porque el primer intento de este benchmark falló precisamente por no tenerla. Cuando terminó la otra carga de trabajo del nodo, Karpenter consideró que el nodo estaba «Underutilized», inició la consolidación y desalojó el Pod de fio (salida 137) a mitad de la ejecución de 45 minutos. La anotación bloquea ciertas interrupciones voluntarias. No garantiza protección frente a fallos del nodo, interrupciones de Spot, terminaciones forzadas ni el vencimiento de `terminationGracePeriod`; además, un PDB tampoco puede evitar fallos involuntarios. Persiste los resultados y haz que la ejecución se pueda reiniciar.

### Comandos de fio

Todas las fases usan las opciones comunes que aparecen a continuación y se ejecutaron de una en una, en este orden.

```bash
COMMON="--ioengine=libaio --direct=1 --group_reporting --output-format=json"

# 0. lay out the test files (8 GiB, sequential write)
fio --name=layout --filename=/mnt/gp3/testfile --size=8G --rw=write --bs=1M $COMMON
fio --name=layout --filename=/mnt/gp2/testfile --size=8G --rw=write --bs=1M $COMMON

# 1. 4k random read, qd32: gp3 for 600 s, gp2 for 2,700 s (45 minutes, to catch the credit cliff)
fio --name=gp3-randread --filename=/mnt/gp3/testfile --size=8G --rw=randread --bs=4k \
    --iodepth=32 --runtime=600  --time_based --write_iops_log=gp3_rr --log_avg_msec=1000 $COMMON
fio --name=gp2-randread --filename=/mnt/gp2/testfile --size=8G --rw=randread --bs=4k \
    --iodepth=32 --runtime=2700 --time_based --write_iops_log=gp2_rr --log_avg_msec=1000 $COMMON

# 2. 4k random write, qd32, 120 s (gp2 has exhausted its credits by now)
fio --name=gp3-randwrite --filename=/mnt/gp3/testfile --size=8G --rw=randwrite --bs=4k --iodepth=32 --runtime=120 --time_based $COMMON
fio --name=gp2-randwrite --filename=/mnt/gp2/testfile --size=8G --rw=randwrite --bs=4k --iodepth=32 --runtime=120 --time_based $COMMON

# 3. 4k random read, qd1, 60 s: end-to-end completion latency at low concurrency
fio --name=gp3-lat --filename=/mnt/gp3/testfile --size=8G --rw=randread --bs=4k --iodepth=1 --runtime=60 --time_based $COMMON
fio --name=gp2-lat --filename=/mnt/gp2/testfile --size=8G --rw=randread --bs=4k --iodepth=1 --runtime=60 --time_based $COMMON

# 4. 1 MiB sequential read/write, qd8, 60 s: throughput ceiling
fio --name=gp3-seqread  --filename=/mnt/gp3/testfile --size=8G --rw=read  --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp3-seqwrite --filename=/mnt/gp3/testfile --size=8G --rw=write --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp2-seqread  --filename=/mnt/gp2/testfile --size=8G --rw=read  --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
fio --name=gp2-seqwrite --filename=/mnt/gp2/testfile --size=8G --rw=write --bs=1M --iodepth=8 --runtime=60 --time_based $COMMON
```

## Medición 1. 45 minutos de lecturas aleatorias de 4k: la caída abrupta de créditos

![Serie temporal de IOPS: gp3 mantiene unas 3.000 IOPS constantes durante 10 minutos; gp2 mantiene 3.000 IOPS y luego cae verticalmente a 300 IOPS a los 1.999 segundos.](../.gitbook/assets/en-storage-01-ebs-gp2-gp3-iops-timeline.svg)

Este es el registro de IOPS por segundo que fio grabó (2.699 muestras para gp2, 600 para gp3), representado tal cual. La tabla siguiente excluye la primera muestra de un segundo de cada registro (5.997 en ambos volúmenes, un transitorio inicial cuya causa requiere un análisis aparte; incluirla puede cambiar el promedio resumido).

| | gp3 (600 s) | gp2 antes de la caída abrupta (0–1.999 s) | gp2 después de la caída abrupta (2.000–2.700 s) |
|---|---|---|---|
| IOPS promedio | **3.001** | **3.001** | **300** |
| Mín. / máx. | 2.991 / 3.004 | 2.997 / 3.005 | 297 / 304 |
| Latencia promedio (qd32) | 10,4 ms | ≈10,4 ms | ≈106 ms |

Cómo interpretarlo:

- **Antes de la caída abrupta, gp2 es indistinguible de gp3.** Ambos ofrecen 3.001 IOPS; ambos se mantienen en un p50 de 10,0–10,2 ms. Aquí, «gp2 es lento» sencillamente no es cierto: un volumen gp2 con créditos es un volumen de 3.000 IOPS.
- **La caída abrupta duró un segundo.** 3.001 IOPS a los 1.998 s, 2.659 a los 1.999 s, 300 a los 2.000 s. No se degrada gradualmente; desaparece el 90 % de la capacidad como si se accionara un interruptor. Desde el punto de vista de la aplicación, este es el patrón del incidente «las consultas de la base de datos de pronto tardan 10 veces más y nadie desplegó nada».
- **Las cifras coinciden con la documentación de AWS con un margen de un segundo.** Un volumen gp2 de 100 GiB tiene una referencia de 3 IOPS/GiB × 100 = **300 IOPS**, un depósito de 5,4 M de créditos y una duración de ráfaga de `5,400,000 ÷ (3,000 − 300) = 2,000 s`. La tabla de AWS indica «100 GiB → 2.000 segundos»; medimos 1.999.
- **La latencia de 106 ms no significa que el volumen sea lento.** La ley de Little (latencia promedio = E/S pendientes ÷ rendimiento) da 32 ÷ 300 = 106,7 ms. Mantenemos 32 E/S en curso mientras solo se completan 300 por segundo, así que la cola crece. Los 10,4 ms a 3.000 IOPS se obtienen con el mismo cálculo (32 ÷ 3.000 = 10,7 ms). **Esto aproxima el tiempo de respuesta total cuando hay unas 32 E/S en curso como promedio; no separa el tiempo en cola del tiempo de servicio.** Compara la misma métrica de fio `slat`, `clat` o `lat` entre ejecuciones.

> **Divulgación de las condiciones de prueba**: unos 13 minutos antes de la ejecución registrada, el primer intento (interrumpido por el desalojo de Karpenter) ya había sometido este mismo volumen gp2 a una carga de 3.000 IOPS durante unos 8 minutos (14:55–15:03 UTC). Un modelo de créditos simplista indica que ese consumo previo debería haber adelantado la caída abrupta con respecto a los 2.000 s; la observamos a los 2.000 s. No pudimos determinar la causa (la duración real de la E/S antes del desalojo no se conoce con certeza). Considera **la forma de la caída abrupta (un descenso del 90 % en un segundo) y el mínimo (300 IOPS) como resultados registrados en esta ejecución**, y **usa la fórmula de AWS (2.000 s) como cifra de planificación para la duración exacta**.

## Medición 2. Escrituras aleatorias tras agotar los créditos: 3.025 frente a 601 IOPS

| Escritura aleatoria de 4k, qd32, 120 s | gp3 | gp2 (justo después de agotarse los créditos) |
|---|---|---|
| IOPS | **3.025** | **601** |
| Latencia promedio | 10,3 ms | 52,0 ms |
| p50 / p95 / p99 | 10,2 / 11,2 / 12,0 ms | 11,1 / 109,6 / 133,7 ms |

La lección importante aquí es por qué gp2 dio 601 IOPS y no su referencia de 300. Durante los 120 segundos inmediatamente anteriores a la prueba de escritura de gp2 (mientras se ejecutaba la prueba de escritura de gp3), gp2 estuvo inactivo y acumuló **300 créditos/s × 120 s = 36.000 créditos**. Gastar esos 36.000 créditos durante una prueba de 120 segundos añade 300 IOPS a las 300 de referencia, es decir, exactamente **600 IOPS**. Resultado medido: 601.

Así que el depósito de créditos de gp2 no queda «vacío para siempre una vez agotado»; es **una cuenta bancaria que se recarga lentamente cada vez que el volumen descansa**. Por eso gp2 con tráfico intermitente es «a veces rápido, a veces lento», un patrón difícil de depurar porque rara vez se reproduce a demanda. La distribución bimodal (p50 de 11 ms, p95 de 110 ms) es la huella: los segundos en que quedan créditos son rápidos; los segundos sin créditos se quedan en la cola.

## Medición 3. Latencia qd1: distribución con baja concurrencia

La profundidad de cola 1 reduce la concurrencia generada por la aplicación. El kernel, la virtualización, el servicio EBS y las demoras por limitación de rendimiento también pueden contribuir; no es una medición exclusiva de la SSD física.

| Lectura aleatoria de 4k, qd1, 60 s | gp3 | gp2 (con rendimiento limitado) |
|---|---|---|
| Latencia promedio | **0,564 ms** | 1,651 ms |
| p50 | 0,569 ms | **0,602 ms** |
| p95 | 0,627 ms | 3,391 ms |
| p99 | 0,872 ms | 3,555 ms |
| IOPS alcanzadas | 1.759 | 603 |

- **Los 0,56 ms de gp3 (p99 de 0,87 ms) son el tiempo real de ida y vuelta de una SSD de uso general de EBS en este entorno.** Con qd1, 1.759 IOPS se mantienen por debajo del límite de 3.000, así que no hubo limitación del rendimiento y la latencia por sí sola determinó el rendimiento (1 ÷ 0,564 ms ≈ 1.773).
- **Observa el p50 de gp2: 0,602 ms.** La mitad de sus E/S son igual de rápidas que las de gp3. Unos valores de p50 similares no demuestran que los dispositivos físicos o sus procesos internos de servicio sean idénticos. La otra mitad alcanzó 3,4–3,6 ms porque las E/S que superaban la cuota por segundo (603 IOPS; el mismo cálculo que en la Medición 2: 18.000 créditos acumulados durante los 60 segundos de reposo, más las 300 IOPS de referencia) quedaron retenidas en la cola de limitación.
- Conclusión práctica: **la limitación del rendimiento se aprecia en la forma de la distribución, no en el promedio.** Un panel que solo muestra la latencia media indica 1,6 ms («algo más lento»), mientras que el p95 se ha multiplicado por 6. Por eso los paneles de almacenamiento deben mostrar el p50 junto al p95/p99.

## Medición 4. Secuencial de 1 MiB: ambos tienen un límite de 125–128 MiB/s

| Secuencial de 1 MiB, qd8, 60 s | Lectura gp3 | Escritura gp3 | Lectura gp2 | Escritura gp2 |
|---|---|---|---|---|
| Rendimiento | 127,3 MiB/s | 126,0 MiB/s | 130,3 MiB/s | 128,9 MiB/s |
| Latencia promedio | 58,0 ms | 58,5 ms | 56,7 ms | 57,3 ms |

En este aspecto, gp2 y gp3 son prácticamente idénticos. gp3 se detiene en su referencia de 125 MiB/s; gp2 se detiene en 128 MiB/s, el límite para volúmenes de 170 GiB o menos. El cálculo también explica por qué la prueba secuencial de gp2 no se ralentizó pese a que su depósito de créditos estaba vacío: EBS cuenta una E/S de 1 MiB como cuatro operaciones de 256 KiB, así que 130 MiB/s ≈ 520 IOPS, muy por debajo de los 36.000 créditos acumulados durante los 120 segundos de reposo anteriores. El límite de rendimiento se alcanzó antes que el límite de IOPS.

Un detalle más: la referencia de ancho de banda de EBS a nivel de instancia de este nodo (m5.xlarge) es 1.150 Mbps ≈ **137 MiB/s**. Un volumen gp3 configurado a 250 MiB/s puede superar los 137 MiB/s mientras haya capacidad de ráfaga disponible en la instancia. **Planifica la demanda sostenida a largo plazo en función de la referencia de aproximadamente 137 MiB/s.** AWS especifica el rendimiento máximo durante 30 minutos al menos una vez cada 24 horas, no una asignación invariable de exactamente 30 minutos. Consulta la columna de ancho de banda de EBS de la ficha técnica de la instancia antes de actualizar un volumen. El análisis completo del [benchmark de ClickHouse](../database/01-clickhouse-on-eks.md) se atascó exactamente en esta franja de 125–137 MiB/s por la misma razón.

## En dólares

Con los precios de la región de Seúl (API de precios, septiembre de 2026), la pregunta «¿cómo obtengo 3.000 IOPS?» no da ningún motivo para seguir con gp2.

| Configuración | Coste mensual | IOPS sostenidas | Rendimiento |
|---------------|--------------|------------------|------------|
| gp2 100 GiB | $11.40 | **300** (ráfaga de 3.000 durante un máximo de 33 minutos) | 128 MiB/s |
| gp3 100 GiB (predeterminado) | **$9.12** | **3.000**, sin límite de tiempo | 125 MiB/s |
| gp3 100 GiB + 6.000 IOPS | $26.22 ($9.12 + 3,000 × $0.0057) | 6.000 | 125 MiB/s |
| gp3 100 GiB + 250 MiB/s | $14.82 ($9.12 + 125 × $0.0456) | 3.000 | 250 MiB/s |
| gp2 1.000 GiB (un volumen «dimensionado para IOPS») | $114.00 | 3.000 | 250 MiB/s |

La última fila representa el desperdicio más habitual en la práctica. En la época de gp2, lo normal para un conjunto de datos de 100 GiB que necesitaba IOPS era asignarle 1.000 GiB. gp3 de 100 GiB ofrece las mismas 3.000 IOPS por **$9.12**, 12,5 veces más barato ($114.00 ÷ $9.12). Desacoplar las IOPS de la capacidad es la esencia de gp3, y esta tabla muestra la consecuencia.

## Pasar a gp3 en Kubernetes

### Volúmenes nuevos: establecer gp3 como StorageClass predeterminado

Los valores predeterminados de StorageClass varían según la versión del clúster y el método de aprovisionamiento. Inspecciona el aprovisionador, el tipo y las anotaciones de clase predeterminada con `kubectl get storageclass -o yaml`. El siguiente es un ejemplo de EBS CSI normal; ajusta explícitamente cualquier clase predeterminada existente.

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: gp3
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
```

```bash
# Run only if gp2 actually exists and is the default.
kubectl annotate storageclass gp2 storageclass.kubernetes.io/is-default-class="false" --overwrite
kubectl apply -f gp3-storageclass.yaml
```

### PVC existentes: cambiar el tipo sin reemplazarlos mediante VolumeAttributesClass

`VolumeAttributesClass` (`storage.k8s.io/v1`, GA desde Kubernetes 1.34) cambia el tipo de un volumen sin eliminar el PVC. El controlador EBS CSI admite los parámetros `type`, `iops` y `throughput`, y en segundo plano llama a EBS Elastic Volumes (`ModifyVolume`), por lo que el Pod sigue en ejecución.

```yaml
apiVersion: storage.k8s.io/v1
kind: VolumeAttributesClass
metadata:
  name: gp3-baseline
driverName: ebs.csi.aws.com
parameters:
  type: gp3
```

Guarda el VAC anterior como `gp3-baseline-volumeattributesclass.yaml`. Comprueba el descubrimiento de la API con `kubectl api-resources --api-group=storage.k8s.io` e instala versiones compatibles de EBS CSI/external-provisioner/resizer. Selecciona el namespace del PVC. Especificar solo el tipo puede conservar un rendimiento mayor del que ofrece gp3 como referencia, en lugar de reducirlo al nivel de referencia de gp3, lo que supone un coste adicional.

```bash
kubectl apply -f gp3-baseline-volumeattributesclass.yaml
kubectl patch pvc data-postgres-0 --type=merge -p '{"spec":{"volumeAttributesClassName":"gp3-baseline"}}'
kubectl get pvc data-postgres-0 -o jsonpath='{.status.currentVolumeAttributesClassName}'
```

Dos advertencias: EBS requiere que cada modificación alcance el estado `completed` antes de la siguiente en el mismo volumen (un volumen de 1 TiB suele tardar hasta seis horas, pero la finalización se hace con los mejores esfuerzos posibles) y permite **un máximo de cuatro modificaciones por volumen en un período móvil de 24 horas**, así que agrupa los cambios de tipo, IOPS y rendimiento en una sola solicitud; además, en Kubernetes 1.31–1.33, verifica la API `v1beta1` de la distribución y la configuración de puertas de características del plano de control y los sidecars. Ni `ModifyVolume` directamente ni un VAC cambian automáticamente el `storageClassName` existente. Gestiona los atributos deseados mediante PVC/VAC y comprueba tanto el estado de modificación del PVC como el tipo/IOPS/rendimiento real de EBS.

### Configurar una alarma para los volúmenes gp2 que queden

Hasta que finalice la migración, configura una alarma para la métrica de EBS de CloudWatch **`BurstBalance`** (créditos restantes, en porcentaje). Para el volumen gp2 de este artículo, el 15 % corresponde a unos cinco minutos a 3.000 IOPS constantes; ten en cuenta el consumo real, los períodos de evaluación de la alarma y los datos faltantes. La caída abrupta llega sin aviso; el saldo de créditos es el aviso.

## Cómo reproducirlo

1. Aplica el manifiesto anterior: `kubectl apply -f bench-storage.yaml`, y luego `kubectl wait -n bench-storage pod/fio --for=condition=Ready --timeout=300s`.
2. Coloca el bloque de comandos de fio en un script de shell dentro del Pod y **ejecútalo con `nohup`**, escribiendo los resultados en un volumen (`/mnt/gp3/results`). No des por hecho que `kubectl exec` seguirá activo durante 45 minutos, y recuerda que `/tmp` del Pod desaparece con él.
3. Representa directamente la salida de `--write_iops_log` (`*_iops.1.log`, formato `time_ms, iops, ...`) para obtener la serie temporal de IOPS.
4. Exporta los JSON sin procesar, los registros de IOPS, las series de CloudWatch y la configuración de PVC/EBS fuera del clúster antes de eliminar el namespace dedicado `bench-storage`. Este ejemplo utiliza la política de recuperación Delete, así que los datos también se eliminan. Elimina por separado las StorageClass del ámbito del clúster `bench-gp2`/`bench-gp3`. Los cargos dependen del uso real de nodos, volúmenes, plano de control de EKS y red, incluido el tiempo durante el que los recursos permanezcan después de la ejecución.

## Advertencias

- **Un solo volumen, una sola ejecución.** AWS diseña tanto gp2 como gp3 para «ofrecer el rendimiento aprovisionado el 99 % del tiempo», así que un volumen distinto en otro día puede desviarse algunos puntos porcentuales en las IOPS. El tema de este artículo es **la forma del modelo de créditos**, no los valores absolutos.
- Consulta la divulgación de la Medición 1 sobre la carga previa del volumen gp2 antes de medir la caída abrupta.
- `direct=1` evita la caché de páginas. Una base de datos real, gracias a su grupo de búferes y a la caché del sistema operativo, funciona con muchas menos IOPS, y precisamente por eso la caída abrupta de gp2 aparece «solo a veces» y tarda tanto en diagnosticarse.
- Los volúmenes gp2 de más de 100 GiB tienen referencias proporcionalmente mayores (334 GiB → 1.002 IOPS), y a partir de 1.000 GiB la referencia es de al menos 3.000 IOPS, así que no hay caída abrupta. Las conclusiones de este artículo se aplican a **volúmenes gp2 cuya referencia es inferior a 3.000 IOPS**.

## Lecturas relacionadas

- [Descripción general del almacenamiento](./README.md): cómo elegir el almacenamiento de EKS y dónde encaja este benchmark
- [Almacenamiento de EKS, parte 1](../eks/04-eks-storage-part1.md): instalación del controlador EBS CSI y fundamentos de StorageClass
- [Benchmark medido de ClickHouse en EKS](../database/01-clickhouse-on-eks.md): cómo se manifiesta en un análisis completo de una base de datos el límite de rendimiento de 125 MiB/s de este artículo

## Fuentes de consulta

- [Rendimiento de EBS gp2/gp3](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [Ancho de banda optimizado para EBS de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ebs-optimized.html)
- [Consideraciones sobre las modificaciones de EBS](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-modify-volume.html)
- [VolumeAttributesClass](https://kubernetes.io/docs/concepts/storage/volume-attributes-classes/)
- [Modificación de volúmenes con EBS CSI](https://github.com/kubernetes-sigs/aws-ebs-csi-driver/blob/master/docs/modify-volume.md)
- [Interrupciones de Karpenter](https://karpenter.sh/docs/concepts/disruption/)
- [Definiciones de latencia de fio](https://github.com/axboe/fio/blob/master/HOWTO.rst)
- [Soporte de versiones de Alpine](https://alpinelinux.org/releases/)
