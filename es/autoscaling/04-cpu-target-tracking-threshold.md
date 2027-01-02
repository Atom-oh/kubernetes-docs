# Establecer un umbral de seguimiento de objetivo de CPU mediante mediciones

> **Serie re:Invent 2026 · Parte 25**\
> **Entorno de prueba**: Región de Seúl, `m7g`, `m8g`, `m9g`, `m7i` xlarge (5 servidores nuevos por tipo), lecturas de PostgreSQL 18.7 y carga web en Go\
> **Mediciones**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Un objetivo de CPU no es una constante fija: depende de un **límite de latencia**, del **tiempo hasta que la nueva capacidad empieza a responder** y de la **tasa de crecimiento de las solicitudes**. Esta página usa grupos de EC2 Auto Scaling; para señales de escalado de Kubernetes, consulta [KEDA](./01-keda.md) y [Karpenter](./02-karpenter.md).

## 1. vCPU y utilización

Una vCPU de Intel `m7i` es un hilo SMT; una vCPU de Graviton es un núcleo físico (`lscpu | grep 'Thread(s) per core'`). Dos hilos de un núcleo ofrecieron entre 1.26 y 1.29× el rendimiento en una prueba con `taskset`. Al 50% de CPU en PostgreSQL, `m7i` ya alcanzaba el 57% de su rendimiento máximo y `m9g` el 50% (en la carga web, 52% y 47%, respectivamente). **Mide en solicitudes en lugar de interpretar el porcentaje de CPU como capacidad restante.**

## 2. Rendimiento y latencia

| Rendimiento máximo | m8g → m9g | Por dólar |
|---|---|---|
| Aplicación web | +33% | +22% |
| Lecturas de PostgreSQL | +35% | +24% |

| p99 de la aplicación web (mediana de 3) | CPU 50% | 70% | 85% | 90% |
|---|---|---|---|---|
| `m7i` | 4.6 ms | 8.4 ms | 16.7 ms | 24.2 ms |
| `m9g` | 2.6 ms | 5.9 ms | 11.0 ms | 13.4 ms |

`m9g` tuvo menor latencia hasta el 80% de CPU; a partir del 85%, los rangos se solaparon. El uso de CPU más alto que cumplió un p99 de 10 ms para la aplicación web fue del 80% (`m9g`) y del 61–69% (`m7i`); para 5 ms, fue del 60–61% y del 48–49%. Son cargas de solo lectura limitadas por CPU, no una clasificación de productos.

## 3. Tiempo hasta que responde un servidor nuevo

```mermaid
flowchart LR
    M[3 one-minute<br/>or 3 ten-second points] --> A[Alarm] --> E[Instance starts] --> R[First response]
```

| Métrica (3 ejecuciones cada una) | Mediana desde el inicio de la carga hasta la primera respuesta |
|---|---|
| 1 minuto | 5 min 4 s |
| [CPU de 10 segundos](https://aws.amazon.com/about-aws/whats-new/2026/11/ec2-performance-status-checks/) | 1 min 12 s |

La mayor parte del tiempo correspondió a la detección; desde la alarma hasta la primera respuesta transcurrieron entre 12 y 20 s (en una aplicación de un solo binario). Añade el tiempo de inicio de tu aplicación. Condiciones: objetivo del 50%, una `m9g`, carga cercana a poco más del 80% de CPU (estimada); la detección puede tardar más cuando la carga apenas supera el objetivo. Al empezar con un 85% de CPU y crecer las solicitudes un 5% por minuto, el p99 de `m9g` se duplicó a los 90–150 s y llegó a entre 0.4 y 1.9 s después de cinco minutos.

```bash
aws ec2 create-metric-category --metrics CPUUtilization10Sec   # returns mc-...
# launch template: "Monitoring": {"Enabled": true, "MetricCategoryIds": ["mc-..."]}
# Attach to instances already running (documented method; not run in the post)
aws ec2 monitor-instances --instance-ids i-... --metric-category-ids mc-...
aws autoscaling put-scaling-policy --auto-scaling-group-name my-asg \
  --policy-name cpu --policy-type TargetTrackingScaling \
  --target-tracking-configuration '{"PredefinedMetricSpecification":
    {"PredefinedMetricType":"ASGAverageCPUUtilizationHighResolution"},"TargetValue":75}'
aws cloudwatch describe-alarms --alarm-name-prefix TargetTracking-my-asg \
  --query 'MetricAlarms[].[MetricName,StateValue]' --output text
```

`instance.cpu.utilization` es el nombre de OpenTelemetry; al elegirlo, la alarma quedó en `INSUFFICIENT_DATA` y no se produjo ningún escalado. Comprueba el estado de la alarma después de crear una política. La monitorización detallada y las alarmas de alta resolución añaden [cargos de CloudWatch](https://aws.amazon.com/cloudwatch/pricing/). El [calentamiento de instancias](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html) no está habilitado de forma predeterminada.

## 4. Cómo elegir el umbral

1. Establece un límite de p99.
2. Mide la CPU entre el 50% y el 95% con un bucle abierto (llegadas de Poisson y latencia medida desde la hora programada) y encuentra la **tasa de solicitudes** más alta que se mantenga dentro del límite.
3. Calcula `min(R ÷ (1 + g×t), R × (N−1)/N)`: R es la tasa de solicitudes más alta que se mantiene dentro del límite, g es el crecimiento por minuto, t son los minutos de espera y el segundo término contempla la pérdida de uno de N servidores.
4. La CPU correspondiente a esa tasa es tu objetivo.

Ejemplo (una solicitud menos exigente que la carga web de la §2, en una `m9g`): de siete pasos (50–95%), la tasa más alta que cumplió un p99 de 10 ms fue de 13,754 req/s (85% de CPU); con 5 minutos de crecimiento al 5% por minuto, equivale a 11,003 req/s, lo que da un objetivo del **69%**. Con la métrica de 10 segundos (1.3 min), el objetivo fue del 80%, y con un límite de 5 ms, del 49%. Para la carga web de la §2 (`m9g`, p99 de 10 ms), el objetivo fue del 65% con la métrica de 1 minuto y del 75% con la métrica de 10 segundos.

Verifica también el generador de carga. Un generador en Go enviaba solicitudes con un retraso de 1.8–2.3 ms en el p99 hasta que se aumentó `GOMAXPROCS`, lo que parecía latencia del servidor. Registra la **entrega según lo programado**, no solo el margen de CPU disponible en el generador. No ejecutes pruebas de carga máxima en servidores de producción.

## 5. Cuándo no usar el 85%

En re:Invent 2026, AWS [CMP358](https://youtu.be/vXMzY7Bjr34) sugirió que las flotas de Graviton pueden esperar hasta alcanzar entre el 85% y el 90% de CPU para escalar. No apliques esa recomendación sin más en estos casos:

- límites de latencia estrictos
- arranques lentos o picos repentinos
- muy pocos servidores
- disco, red o conexiones saturados antes que la CPU
- carga de un solo hilo
- grupos que mezclan servidores SMT y de núcleo físico

Los tres primeros casos se basan en mediciones y cálculos; los tres últimos, en principios generales.

## Referencias

- [Artículo de origen (coreano)](https://blog.atomai.click/graviton5-cpu-threshold/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/graviton5-cpu-threshold)
- [Disponibilidad de M9g](https://aws.amazon.com/about-aws/whats-new/2026/06/ec2-m9g-m9gd-instances-graviton5-processors-available/) · [Escalado de alta resolución](https://docs.aws.amazon.com/autoscaling/ec2/userguide/policy-creating-high-resolution-metrics.html)
- [Cuestionario](../quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)
