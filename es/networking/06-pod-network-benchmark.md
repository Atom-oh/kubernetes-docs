# Referencia de red de Pod: mismo nodo, misma AZ, entre AZ y ndots de DNS

> **Entorno de prueba registrado**: Kubernetes 1.36 (Amazon EKS), Amazon VPC CNI v1.21.1, kube-proxy en modo iptables  
> **Fecha de medición**: 2 de septiembre de 2026 · **Revisión del contenido**: 12 de septiembre de 2026

Esta página conserva el informe de referencia del 2 de septiembre de 2026 de `fsi-demo-cluster` (Seúl): RTT entre Pods, latencia HTTP/gRPC, rendimiento de iperf3 y recuentos de consultas DNS. En estas ejecuciones, cruzar una AZ aumentó la latencia, mientras que las dos rutas entre nodos alcanzaron un rendimiento similar. Eso no demuestra que exista una garantía de ancho de banda independiente de la AZ. El tráfico de la aplicación en las mediciones 1–2 usó directamente las IP de los Pods; la medición 3 modela su costo, mientras que la medición 4 usó el ClusterIP `kube-dns` existente. Las 10 consultas DNS notificadas dependen de este resolver, de la lista de búsqueda y de la secuencia de respuestas; no se aplican a todos los Pods de EKS. Se conservan las versiones y mediciones históricas; la auditoría no volvió a ejecutar la prueba de referencia de EKS ni verificó una factura.

![Un Pod cliente en el nodo A (ap-northeast-2a) llega a un Pod servidor en el mismo nodo, en el nodo B de la misma AZ y en el nodo C de ap-northeast-2b (RTT de 0.040 / 0.339 / 0.544 ms, flujo único de 29.97 / 4.96 / 4.96 Gbps).](../.gitbook/assets/en-networking-06-pod-network-benchmark-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-0.html)

El diagrama muestra la topología de esta prueba. Los +0.21 ms son una diferencia entre estas ejecuciones, y los $4.47 corresponden al modelo histórico de costo en GB decimales explicado a continuación; no son un cargo verificado ni un costo universal por AZ.

## Resumen: qué medimos

1. **RTT notificado**: mismo nodo **0.040 ms** → misma AZ **0.339 ms** → entre AZ **0.544 ms** (ping, promedio de 200 sondeos). Las diferencias observadas son de +0.21 ms entre las dos rutas entre nodos y de +0.50 ms respecto al mismo nodo.
2. **HTTP p50 / p99** (fortio, 100 qps, 4 conexiones, keepalive, 60 s): 0.259 / 0.350 ms → 0.461 / 0.667 ms → 0.704 / 0.812 ms; la misma progresión que se observa desde la aplicación.
3. **Ancho de banda notificado**: un flujo TCP alcanzó **4.96 Gbps** en ambas rutas entre nodos; ocho flujos alcanzaron **9.94 Gbps**, cerca del pico de ráfaga de 10 Gbps de m5.xlarge. Esto concuerda con el límite habitual de 5 Gbps para un solo flujo fuera de un grupo de ubicación de clúster; otras características de instancias y rutas pueden tener límites distintos.
4. **De Pod a Pod en el mismo nodo**: **29.97 Gbps** con un flujo (CPU del proceso cliente al 99.8 %, en consonancia con presión de CPU) y **48.15 Gbps** con ocho. En esta configuración de VPC CNI, el tráfico atraviesa los pares veth de los Pods y la pila de red del host, sin usar la NIC física.
5. **Modelo de costo**: la ejecución entre AZ de 180 s envió **223.4 GB decimales**. El modelo histórico basado en la carga útil estima **$4.47** a $0.01/GB en cada extremo; no es una factura. No se observó una caída gradual hacia la línea base de 1.25 Gbps durante los 180 s.
6. **DNS notificado**: este Pod con glibc, al resolver `sts.ap-northeast-2.amazonaws.com` con `ndots:5`, envió **10 consultas** (8 NXDOMAIN); la mediana en caliente fue de **3.78 ms**. Un punto final produjo **2 consultas** / 0.80 ms; `ndots:1` produjo 2 / 0.54 ms. Estos tiempos son muestras, no garantías.
7. **Conexiones nuevas**: desactivar keepalive cambió p50 de 0.259 → 0.664, de 0.461 → 1.079 y de 0.704 → **1.517 ms**. El establecimiento de TCP contribuye a este aumento, pero la prueba no aisló los costos del protocolo de enlace, del socket y de la aplicación.

## Entorno de prueba

| Elemento | Valor |
|---|---|
| Clúster | Amazon EKS `fsi-demo-cluster`, ap-northeast-2 (Seúl), plano de control `v1.36.2-eks-bca9cf6`, se usaron dos AZ (2a, 2b) |
| Nodos | **3 × m5.xlarge** lanzados desde cero por el NodePool `system` de Karpenter para esta prueba: un nodo cliente en 2a, un nodo servidor en 2a y un nodo servidor en 2b. 4 vCPU, Intel Xeon Platinum 8175M @ 2.50GHz |
| SO del nodo | Amazon Linux 2023.12.20260817, kernel `6.18.41-94.142.amzn2023.x86_64`, containerd 2.2.5, kubelet v1.36.3-eks-cb19647 |
| CNI | Amazon VPC CNI `v1.21.1-eksbuild.8` (+ network-policy-agent v1.3.4); `ENABLE_PREFIX_DELEGATION=false`, `ENABLE_POD_ENI=false`, `AWS_VPC_K8S_CNI_EXTERNALSNAT=false`, `NETWORK_POLICY_ENFORCING_MODE=standard`, `WARM_ENI_TARGET=1`, `WARM_IP_TARGET=3` |
| kube-proxy | `v1.35.3-eksbuild.5`, `mode: "iptables"` |
| CoreDNS | `v1.14.2-eksbuild.4`, 2 réplicas, uno por AZ (`10.0.x.x` / 2a, `10.0.x.x` / 2b); ClusterIP del Service `kube-dns`: `172.20.0.10`; Corefile `kubernetes cluster.local … { pods insecure }`, `forward . /etc/resolv.conf`, `cache 30`, `loadbalance`; **sin NodeLocal DNSCache** ni plugin `autopath` |
| resolv.conf del Pod (predeterminado) | `search bench-net.svc.cluster.local svc.cluster.local cluster.local ap-northeast-2.compute.internal` / `nameserver 172.20.0.10` / `options ndots:5` |
| NIC del Pod | MTU de eth0 **9001** (tramas jumbo), control de congestión TCP `cubic`, `tcp_mss_default: 8949` de iperf3 |
| Especificación de red de EC2 | m5.xlarge «Hasta 10 Gigabit»: línea base de **1.25 Gbps**, pico de **10 Gbps**, 4 vCPU (a modo de comparación: línea base de m5.large de 0.75 Gbps, pico de 10 Gbps, 2 vCPU). Verificado con `aws ec2 describe-instance-types`; se requiere ENA |
| Precios | usagetype `APN2-DataTransfer-Regional-Bytes`, «Transferencia de datos regional: entrada/salida/entre AZ o al usar direcciones IP públicas o direcciones IP elásticas», **$0.01/GB** (`aws pricing get-products --region us-east-1`, consulta de 2026-09) |
| Herramientas | `nicolaka/netshoot:v0.14` (iperf **3.19**, fortio **1.69.5**, iputils ping 20250605, tcpdump 4.99.5); cliente DNS `python:3.12-slim` (Debian 13, **glibc 2.41**, Python 3.12.14) |
| Ventana de prueba | 2026-09-02 07:58–08:40 UTC (primer Pod a las 07:58:22Z, Pods DNS a las 08:16:24Z) |

AWS describe el ancho de banda en ráfaga como de mejor esfuerzo, incluso mientras queden créditos de E/S de red; el tráfico entrante y saliente tiene pools de créditos separados. Una instancia nueva comienza con el máximo de créditos, pero la disponibilidad del pico y la duración de la ráfaga varían. Esta ejecución de 180 s solo demuestra que no se observó una caída a la línea base durante su ventana. La línea base de 1.25 Gbps y el pico de 10 Gbps registrados para m5.xlarge también aparecen en las [especificaciones oficiales de red de M5](https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html); el comportamiento actual de los créditos se describe en la [guía de ancho de banda de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html).

Ubicación de los Pods de la prueba durante la ejecución:

| Pod | IP | Nodo | Zona | Función / solicitudes |
|---|---|---|---|---|
| `cli` | 10.0.2.109 | ip-10-0-2-128 (nodeclaim `system-76r87`) | ap-northeast-2a | cliente; 2500m / 1Gi |
| `srv-same` | 10.0.2.72 | ip-10-0-2-128, mismo nodo que `cli` (podAffinity obligatoria) | ap-northeast-2a | servidor; 200m / 256Mi |
| `srv-a` | 10.0.2.37 | ip-10-0-2-20 (nodeclaim `system-ksrbg`, podAntiAffinity respecto a `cli`) | ap-northeast-2a | servidor; 2800m / 1Gi |
| `srv-b` | 10.0.3.65 | ip-10-0-3-32 (nodeclaim `system-svdvk`) | ap-northeast-2b | servidor; 2500m / 1Gi |
| `dns-default` | 10.0.2.5 | ip-10-0-2-20 (podAffinity respecto a `srv-a`) | ap-northeast-2a | resolver glibc, `ndots:5` predeterminado |
| `dns-ndots1` | 10.0.2.143 | ip-10-0-2-20 | ap-northeast-2a | resolver glibc, `dnsConfig.options ndots=1` |

Los Pods servidor ejecutan `sh -c "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"`, y cada Pod de prueba lleva `karpenter.sh/do-not-disrupt: "true"`. Primero se solicitó `srv-a` como m5.large / 1500m, pero Karpenter informó `no instance type has enough resources` (la sobrecarga de DaemonSet consume 821m de los 1930m asignables de una m5.large), así que se cambió a m5.xlarge / 2800m.

### Manifiesto de la prueba

Lo siguiente es la prueba registrada, con sus selectores, solicitudes, imágenes, comandos y anotaciones históricas conservados. No contiene objetos Service de la aplicación. Sus selectores no garantizan por sí solos que se usen nodos nuevos o aislados. Antes de una nueva ejecución, adapte una copia a un NodePool de prueba aprobado, a las AZ disponibles y al presupuesto de recursos; no la implemente a ciegas en un pool `system` compartido. Registre los resúmenes criptográficos de las imágenes y las versiones de las herramientas: las etiquetas de imagen mutables y las descargas de herramientas durante la compilación de netshoot no garantizan que se usen los binarios originales. El procedimiento revisado que aparece más adelante es independiente de este artefacto histórico.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-net
  labels:
    bench: net
---
# client: fresh m5.xlarge in ap-northeast-2a
apiVersion: v1
kind: Pod
metadata:
  name: cli
  namespace: bench-net
  labels: { app: cli, role: client }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
---
# same-node: co-located with cli through required podAffinity
apiVersion: v1
kind: Pod
metadata:
  name: srv-same
  namespace: bench-net
  labels: { app: srv-same, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "200m", memory: "256Mi" }
---
# same-AZ: same AZ as cli, different node (podAntiAffinity). m5.large did not fit because of DaemonSet overhead, hence m5.xlarge
apiVersion: v1
kind: Pod
metadata:
  name: srv-a
  namespace: bench-net
  labels: { app: srv-a, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2800m", memory: "1Gi" }
---
# cross-AZ: fresh m5.xlarge in ap-northeast-2b
apiVersion: v1
kind: Pod
metadata:
  name: srv-b
  namespace: bench-net
  labels: { app: srv-b, role: server, zone: b }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2b
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
```

Se notificó que los dos Pods DNS estaban en el mismo nodo que `srv-a`. Se informó que la imagen `app` era Debian 13 / glibc 2.41; no se midieron musl ni otros resolvers. `sniffer` comparte el espacio de nombres de red de su Pod, así que puede capturar paquetes DNS de la aplicación que coincidan si el clúster permite la captura de paquetes. Para crear los dos objetos DNS del siguiente ejemplo, duplíquelo: cambie el segundo nombre y la etiqueta `app` a `dns-ndots1` y quite los comentarios de `dnsConfig` solo en ese segundo objeto. Mantenga idénticas ambas imágenes y fije los resúmenes criptográficos registrados en una nueva ejecución.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-default          # the second Pod is name: dns-ndots1 plus the dnsConfig block below
  namespace: bench-net
  labels: { app: dns-default, role: dns }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: srv-a } }
          topologyKey: kubernetes.io/hostname
  # present only in dns-ndots1:
  # dnsConfig:
  #   options:
  #     - name: ndots
  #       value: "1"
  terminationGracePeriodSeconds: 5
  containers:
    - name: app
      image: python:3.12-slim
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
    - name: sniffer
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
```

## Medición 1. RTT y latencia HTTP: mismo nodo → misma AZ → entre AZ

Los sondeos ICMP (`ping -c 200 -i 0.05 -q`) caracterizan la ruta inactiva, incluido el procesamiento del kernel de los extremos y la planificación. Después se usaron las mismas rutas con HTTP/1.1 y gRPC. Se muestra como referencia el tiempo de conexión / tiempo total de un único `curl` con una conexión nueva.

| Ruta | RTT mín. / **prom.** / máx. / mdev (ms) | Pérdida | curl, 1 solicitud sin conexión previa: conexión / total |
|---|---|---|---|
| mismo nodo → 10.0.2.72 | 0.021 / **0.040** / 0.089 / 0.007 | 0/200 | 0.194 ms / 0.497 ms |
| misma AZ → 10.0.2.37 | 0.300 / **0.339** / 0.450 / 0.017 | 0/200 | 0.497 ms / 2.333 ms |
| entre AZ → 10.0.3.65 | 0.504 / **0.544** / 0.625 / 0.015 | 0/200 | 0.694 ms / 4.038 ms |

Diferencias observadas: misma AZ − mismo nodo = +0.30 ms; entre AZ − misma AZ = **+0.21 ms**; entre AZ − mismo nodo = +0.50 ms. Los valores mdev notificados son como máximo de 0.017 ms en esta muestra. `time_total` de curl mide la operación de transferencia, no el inicio del proceso; una sola observación no basta para caracterizar su distribución. Consulte las [definiciones de tiempos de curl](https://curl.se/docs/manpage.html).

### HTTP/1.1: 100 qps, 4 conexiones, keepalive, 60 s (6000 solicitudes), ms

| Ruta | prom. | **p50** | p90 | p99 | p99.9 | máx. | mín. |
|---|---|---|---|---|---|---|---|
| mismo nodo | 0.260 | **0.259** | 0.299 | 0.350 | 1.267 | 2.080 | 0.111 |
| misma AZ | 0.468 | **0.461** | 0.560 | 0.667 | 0.783 | 2.823 | 0.336 |
| entre AZ | 0.706 | **0.704** | 0.782 | 0.812 | 1.150 | 4.581 | 0.551 |

### Ping gRPC: 100 qps, 4 conexiones, 30 s (3000 solicitudes), ms

| Ruta | prom. | **p50** | p90 | p99 | p99.9 | máx. | mín. |
|---|---|---|---|---|---|---|---|
| mismo nodo | 0.410 | **0.397** | 0.449 | 0.869 | 1.187 | 1.314 | 0.241 |
| misma AZ | 0.601 | **0.592** | 0.687 | 0.889 | 1.052 | 1.105 | 0.448 |
| entre AZ | 0.878 | **0.865** | 0.967 | 1.209 | 2.582 | 2.826 | 0.692 |

El informe describe un cuerpo de respuesta HTTP de aproximadamente 75 bytes, una carga útil de solicitud vacía y cero errores en todas las ejecuciones. Compruebe por separado los contadores de resultados de cada protocolo: el estado HTTP 200, los resultados de Ping de gRPC y `SERVING` de la comprobación de estado de gRPC son respuestas distintas; `-grpc -ping` selecciona Ping en vez de la carga de trabajo predeterminada de comprobación de estado.

**Cómo interpretarlo.** El p50 de HTTP supera la media de ping en aproximadamente 0.22 / 0.12 / 0.16 ms, pero restar estadísticas distintas de protocolos diferentes no aísla la sobrecarga del espacio de usuario. Los incrementos observados de p50 de HTTP son +0.202 ms y +0.243 ms; no son costos constantes por nodo ni por AZ. El p50 de gRPC supera el p50 de HTTP en 0.138 / 0.131 / 0.161 ms en estas implementaciones, sin demostrar cuánto corresponde a HTTP/2, la serialización, la planificación o el código del cliente/servidor. El p99 de HTTP es 0.350 → 0.667 → 0.812 ms; el p99.9 de gRPC es 1.187 → 1.052 → **2.582 ms**. Estas son distribuciones notificadas de una ejecución por celda.

> **Comparación con la prueba de referencia de la malla.** El [informe de sidecar de Istio frente a ambient](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md) registra una diferencia de p50 de **+1.29 ms** (2.11 − 0.82 ms) para todo su escenario con sidecar, no para un proxy aislado. El hardware Graviton, 200 qps, 16 conexiones y Fortio 1.69.4 que usó difieren de esta prueba con M5 / 100 qps / cuatro conexiones. No se pueden sumar ni clasificar estas cifras como costos universales de un «salto de malla» frente a un «salto de AZ».

### El costo de una conexión nueva: keepalive=false, 100 qps, 4 conexiones, 30 s (3000 solicitudes), ms

¿Qué ocurre con la latencia cuando cada solicitud abre una conexión TCP nueva (fortio `-keepalive=false`)?

| Ruta | prom. | **p50** | p90 | p99 | p99.9 | máx. | mín. | frente al p50 con keepalive |
|---|---|---|---|---|---|---|---|---|
| mismo nodo | 0.672 | **0.664** | 0.782 | 0.957 | 1.253 | 1.306 | 0.364 | **+0.405 ms** |
| misma AZ | 1.066 | **1.079** | 1.185 | 1.369 | 1.582 | 1.795 | 0.769 | **+0.618 ms** |
| entre AZ | 1.530 | **1.517** | 1.678 | 1.796 | 1.981 | 2.009 | 1.300 | **+0.813 ms** |

Los aumentos observados son **+0.405 / +0.618 / +0.813 ms**. Una conexión TCP nueva añade trabajo de establecimiento, pero estas mediciones no demuestran una descomposición fija de «1 RTT + 0.3 ms». La reutilización de conexiones es una optimización útil para medir con la carga de trabajo real; no es un requisito para que las comunicaciones entre AZ sean correctas. La rotación frecuente de conexiones también puede aumentar el estado TIME_WAIT en el extremo que cierra activamente la conexión, según cómo se cierren las conexiones; aquí no se midieron sockets ni TIME_WAIT.

### qps máximos de un pool fijo de conexiones: la latencia es rendimiento (bucle cerrado, 16 conexiones, 20 s)

Con `-qps 0` (ilimitado, bucle cerrado), la tasa máxima de solicitudes que pueden sostener 16 conexiones convierte la diferencia de latencia en una diferencia de rendimiento.

| Ruta | Solicitudes | **qps alcanzados** | prom. ms | p50 | p90 | p99 | p99.9 | máx. |
|---|---|---|---|---|---|---|---|---|
| mismo nodo | 899,827 | **44,991** | 0.355 | 0.249 | 0.733 | 1.695 | 3.389 | 13.593 |
| misma AZ | 770,156 | **38,507** | 0.415 | 0.396 | 0.537 | 0.728 | 1.147 | 4.502 |
| entre AZ | 512,060 | **25,602** | 0.624 | 0.597 | 0.770 | 0.949 | 1.293 | 4.725 |

En un bucle cerrado estable con unas 16 solicitudes en curso y poco tiempo de reflexión del cliente, la ley de Little da rendimiento ≈ concurrencia / latencia media: 16 / 0.000355 = 45,070 (44,991 según lo notificado), 16 / 0.000415 = 38,554 (38,507) y 16 / 0.000624 = 25,641 (25,602). La tasa entre AZ notificada es **un 33.5 % menor** que la de la misma AZ en esta prueba. Esta relación no identifica la causa exclusiva de la latencia ni predice una penalización universal por AZ. La contención compartida de CPU es una explicación plausible de la cola más lenta en el mismo nodo, pero aquí no se hizo ningún perfilado que establezca esa causa.

## Medición 2. Rendimiento: límite de 5 Gbps por flujo único y límite de 10 Gbps de la instancia

iperf3 3.19, TCP, 20 s por ejecución, `-J`, cliente `cli`. Las columnas de CPU son las cifras del propio proceso de iperf3, donde 100 % = un vCPU.

| Ruta | Flujos (-P) | Envío Gbps | Recepción Gbps | Retransmisiones | Bytes enviados | CPU del cliente | CPU del servidor | RTT TCP medio del emisor (flujo 1) | snd_cwnd máx. |
|---|---|---|---|---|---|---|---|---|---|
| mismo nodo (cli→srv-same) | 1 | **29.97** | 29.97 | 13 | 74,921,541,632 | **99.8 %** | 80.9 % | 34 µs | 1,861,392 B |
| mismo nodo | 8 | **48.15** | 48.08 | 14,567 | 120,375,083,008 | 179.0 % | 186.9 % | 201 µs / 767 µs (flujos 1, 2) | 5,888,442 B |
| misma AZ (cli→srv-a, 2a→2a) | 1 | **4.96** | 4.96 | 4 | 12,411,731,968 | 19.5 % | 15.4 % | **5,641 µs** | 4,349,214 B |
| misma AZ | 8 | **9.94** | 9.93 | 5,874 | 24,846,139,392 | 36.3 % | 159.3 % | 2,720 µs / 1,626 µs | 1,163,370 B |
| entre AZ (cli→srv-b, 2a→2b) | 1 | **4.96** | 4.96 | 2 | 12,411,994,112 | 20.0 % | 22.5 % | **5,420 µs** | 4,304,469 B |
| entre AZ | 8 | **9.94** | 9.93 | 5,979 | 24,845,090,816 | 36.7 % | 138.2 % | 3,671 µs / 3,237 µs | 1,226,013 B |

Hay cuatro aspectos que conviene observar.

1. **El tráfico en el mismo nodo evitó la NIC física.** El resultado de un solo flujo fue de 29.97 Gbps, con un 99.8 % de CPU del proceso cliente; ocho flujos alcanzaron 48.15 Gbps. El enrutamiento del host, las rutas veth de ambos Pods, el procesamiento del kernel y la planificación de CPU siguen siendo importantes. Esta es una prueba de red con indicios de presión de CPU, no una medición de la velocidad pura de copia en memoria.
2. **Ambas ejecuciones entre nodos con un solo flujo alcanzaron 4.96 Gbps.** Esto concuerda con el límite habitual de 5 Gbps fuera de un grupo de ubicación de clúster. AWS también documenta hasta 10 Gbps para flujos dentro de un grupo de ubicación de clúster y hasta 25 Gbps con rutas ENA Express aptas dentro de la misma AZ. Un bajo consumo de CPU del proceso iperf3 por sí solo no descarta todos los límites de procesamiento del host o de red.
3. **Ambas ejecuciones con ocho flujos alcanzaron 9.94 Gbps.** Esto respalda que el rendimiento observado de estas rutas fue similar durante esta ventana. Hubo retransmisiones incluso con un solo flujo (4 / 2 en las rutas entre nodos), que aumentaron con ocho flujos (5874 / 5979); los recuentos de retransmisiones por sí solos no permiten identificar la limitación de ENA ni el punto donde se produjo la pérdida. No se recopilaron los contadores de límites de ENA.
4. **El RTT de TCP con carga fue mayor que el RTT ICMP en reposo.** El emisor de un solo flujo notificó unos **5.6 / 5.4 ms** y una ventana de congestión de aproximadamente 4.3 MB, frente a medias de ping en reposo de 0.34 / 0.54 ms. El encolamiento es una posible explicación, pero los protocolos, el muestreo y la carga son distintos. No se midió ni la ubicación de la cola ni un aumento garantizado de 5 ms para cada RPC multiplexada.

El MSS notificado de 8949 concuerda con una MTU de 9001 bytes y la sobrecarga IPv4/TCP observada; el MSS efectivo también depende de las cabeceras y de la MTU de la ruta. La columna de bytes enviados a continuación representa el volumen de transferencia de la aplicación, no un volumen facturable verificado de forma independiente.

> En esta ruta EC2 ordinaria, varios flujos paralelos aprovecharon más del ancho de banda disponible en ráfaga de la instancia que un solo flujo. Aumentar el paralelismo también cambia la carga de CPU, la congestión y el costo. Compruebe los límites de la instancia y de la ruta reales antes de cambiar los fetchers de Kafka o la concurrencia de transferencia; las mediciones no respaldan ni «cada conexión está limitada a 5 Gbps» ni «una AZ siempre duplica el ancho de banda».

### La ejecución sostenida de 3 minutos y los créditos de ráfaga

La línea base notificada de m5.xlarge es de 1.25 Gbps, con un pico de mejor esfuerzo de hasta 10 Gbps. La prueba histórica de cuatro flujos entre AZ se ejecutó durante 180 s, con intervalos de 10 s (`iperf3 -c 10.0.3.65 -p 5201 -t 180 -P 4 -i 10 -J`). Esa IP pertenece a la prueba registrada; obtenga las IP actuales de los Pods antes de realizar una nueva prueba.

| Elemento | Valor |
|---|---|
| Gbps por intervalo de 10 s (18 intervalos) | 9.94, 9.93 ×12, 9.92, 9.93 ×4 (**mín. 9.92, máx. 9.94**) |
| Total enviado | 223,376,179,200 B = **223.4 GB** en 180.0 s (9.93 Gbps) |
| Retransmisiones | 44,842 (≈ 249/s; 2273–2669 por intervalo de 10 s) |
| CPU | cliente 30.7 % (sistema 30.1 %), servidor 54.2 % (sistema 52.2 %) |

**No se observó una caída hacia 1.25 Gbps durante los 180 s.** Esto no demuestra que los créditos sean ilimitados ni que el ancho de banda máximo sostenido esté garantizado. AWS documenta ráfagas variables y de mejor esfuerzo, así como una limitación hacia la línea base cuando se agotan los créditos. Dimensione las copias de seguridad y los rebalanceos de larga duración según la línea base aplicable y los requisitos medidos de la carga de trabajo, en vez de extrapolar a partir de esta ejecución breve.

## Medición 3. Modelo del costo de transferencia de datos entre AZ

Esta sección conserva como estimación las operaciones aritméticas del costo del informe. La prueba de referencia aportó recuentos de bytes de carga útil y un precio de lista público, no un Cost and Usage Report (CUR) ni una factura.

Para transferencias directas entre AZ de direcciones IP privadas de EC2 en la misma Región, la [página de precios de EC2](https://aws.amazon.com/ec2/pricing/on-demand/) documenta $0.01/GB en cada extremo. El elemento notificado de la API pública de Pricing fue `APN2-DataTransfer-Regional-Bytes`, **$0.0100000000 USD/GB**. `get-products` devuelve precios de catálogo, no una tarifa pagada específica de una cuenta. Una dirección de transferencia de carga útil puede incurrir en cargos de «salida» del extremo emisor y de «entrada» del extremo receptor; no requiere una transferencia inversa de igual tamaño. Otras rutas de servicios de AWS pueden tener reglas de cobro diferentes.

| Escenario | Volumen de carga útil en el modelo histórico de GB decimales | Costo estimado (GB del modelo × $0.01 × 2) |
|---|---|---|
| La ejecución de 180 s (carga útil medida; costo estimado) | 223.4 GB | 223.4 × $0.01 ≈ **$2.23 en cada extremo, $4.47 en total** |
| Transferencias iperf3 entre AZ de la medición 2 (12.41 + 24.85 + 223.38 GB) | 260.6 GB | ≈ $2.61 en cada extremo, **≈ $5.21 en total** (se excluye otro tráfico) |
| Un promedio de 1 Gbps entre AZ durante 30 días (**supuesto**) | 0.125 GB/s × 86,400 s × 30 días = 324,000 GB ≈ **324 TB** | 324,000 × $0.02 ≈ **$6480 / mes** |
| Un StatefulSet RF3 distribuido en 3 AZ con ingestión del líder de 100 MiB/s (**supuesto**, solo tráfico de replicación) | dos seguidores, cada uno en otra AZ → 2 × 100 MiB/s = 209,715,200 B/s × 2,592,000 s ≈ 543,600 GB ≈ **544 TB / mes** | 543,600 × $0.02 ≈ **$10,870 / mes** |

Las cuatro filas de costos usan la **conversión decimal original, 1 GB = 10⁹ bytes de carga útil**, como supuesto del modelo. Esta auditoría no estableció que la cantidad facturada por EC2 equivalga a esa conversión. Los totales sin redondear son 223,376,179,200 B para la ejecución sostenida y 260,633,264,128 B para las tres ejecuciones iperf3 entre AZ. Concilie las unidades realmente contabilizadas, las tarifas, ambos extremos sujetos a cargos, la sobrecarga y las retransmisiones del protocolo, y los créditos o descuentos aplicables con los [registros de transferencia de datos del CUR](https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html). Las dos últimas filas también suponen tráfico continuo durante 30 días; el volumen de replicación excluye el tráfico de productores/consumidores. **$4.47 y $5.21 son estimaciones, no importes cuya facturación se haya comprobado.**

**Qué debe hacer un operador.**

- **Prefiera extremos locales adecuados cuando sea posible.** La documentación actual de Kubernetes usa `Service.spec.trafficDistribution: PreferSameZone`; `PreferClose` es su alias obsoleto. Es una preferencia con alternativa, no una restricción estricta por zona. Compruebe el servidor de API, la versión de kube-proxy y la compatibilidad con la característica; este clúster registrado usó kube-proxy 1.35 con un plano de control 1.36. No se midieron esta preferencia ni una ruta de Service de la aplicación, y no afecta al tráfico directo entre IP de Pods.
- **Equilibre la localidad con la tolerancia a fallos.** Las lecturas o los clientes con conocimiento de la zona pueden reducir transferencias evitables, pero trasladar todas las réplicas RF3 a una AZ sacrifica la protección frente a fallos de AZ. Mantenga el diseño requerido de réplicas y conmutación por error; consulte [Operaciones de clúster zonal](../ops/15-zonal-operations-guide.md).
- **Mida ambos extremos facturados.** Haga un seguimiento de las AZ de origen y destino y del volumen contabilizado para copias de seguridad, rebalanceos y repeticiones. Sume los registros de uso pertinentes de «entrada» y «salida», que pueden pertenecer a cuentas distintas; no deduzca la factura final solo a partir de los bytes de carga útil.

## Medición 4. DNS: amplificación de consultas de ndots:5

![Una resolución glibc con ndots:5 recorre los cuatro sufijos de búsqueda con pares A+AAAA (8 NXDOMAIN, 10 consultas) antes de que responda el nombre absoluto; una consulta con punto final termina en 2 consultas.](../.gitbook/assets/en-networking-06-pod-network-benchmark-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-1.html)

Este diagrama ilustra la secuencia de búsqueda de glibc registrada. Sus 4.37 ms terminan en la respuesta A notificada, no en la llamada completa a `getaddrinfo`; las flechas hacia los servidores ascendentes son explicativas, ya que la captura del Pod no observó ese tramo. «cache 30» es un límite máximo de TTL, no una garantía de acierto durante 30 segundos.

El Pod registrado tenía cuatro dominios de búsqueda y `ndots:5`; esta configuración no es universal en EKS, ni entre políticas DNS, sistemas operativos o ajustes de nodo. Para esta búsqueda glibc `AF_UNSPEC`, se solicitaron A y AAAA para cada candidato, y los cuatro candidatos de búsqueda devolvieron NXDOMAIN antes de que el nombre absoluto de STS tuviera éxito. La concurrencia de A/AAAA y el número de consultas pueden cambiar con las opciones del resolver, la familia de direcciones, los aciertos tempranos, los reintentos y la conmutación a TCP. La captura histórica usó `tcpdump -i eth0 -nn udp port 53`, que solo observa DNS sobre UDP. El informe describe una primera búsqueda en el proceso y luego 20 repeticiones cronometradas; una llamada en el primer proceso no demuestra que las cachés de CoreDNS o de los servidores ascendentes estuvieran vacías. Consulte la [configuración DNS de los Pods de Kubernetes](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

### Consultas enviadas para una resolución y latencia en caliente (20 repeticiones), ms

| Pod / ndots | Nombre (puntos) | Consultas enviadas | Respuestas NXDOMAIN | mín. en caliente | **mediana** | p90 | máx. |
|---|---|---|---|---|---|---|---|
| predeterminado / 5 | `kubernetes.default` (1) | 4 | 2 | 0.87 | **1.71** | 1.97 | 2.61 |
| predeterminado / 5 | `kubernetes.default.svc.cluster.local` (4) | **10** | 8 | 1.53 | **3.63** | 4.45 | 6.41 |
| predeterminado / 5 | `kubernetes.default.svc.cluster.local.` (punto final) | 2 | 0 | 0.33 | **0.46** | 1.09 | 1.58 |
| predeterminado / 5 | `sts.ap-northeast-2.amazonaws.com` (3) | **10** | 8 | 3.08 | **3.78** | 4.66 | 4.84 |
| predeterminado / 5 | `sts.ap-northeast-2.amazonaws.com.` (punto final) | 2 | 0 | 0.42 | **0.80** | 1.25 | 2.17 |
| predeterminado / 5 | `www.amazon.com` (2) | **10** | 8 | 2.51 | **3.46** | 3.74 | 5.86 |
| ndots1 / 1 | `kubernetes.default` (1) | **6** | 4 | 1.16 | **2.04** | 2.80 | 4.54 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local` (4) | 2 | 0 | 0.35 | **0.97** | 1.08 | 1.35 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local.` | 2 | 0 | 0.34 | **0.40** | 0.97 | 1.17 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com` (3) | 2 | 0 | 0.45 | **0.54** | 1.22 | 1.42 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com.` | 2 | 0 | 0.47 | **0.75** | 1.20 | 1.30 |
| ndots1 / 1 | `www.amazon.com` (2) | 2 | 0 | 0.63 | **0.90** | 1.27 | 2.74 |

Los tiempos notificados del primer proceso fueron: predeterminado / `sts` 6.22 ms, predeterminado / `sts.` 2.87 ms, predeterminado / `www.amazon.com` 9.58 ms, predeterminado / `kubernetes.default.svc.cluster.local` 7.40 ms, ndots1 / `kubernetes.default` 10.52 ms y ndots1 / `sts` 2.84 ms. Incluyen trabajo de inicialización del resolver y no son lo mismo que las cronologías de tráfico que aparecen a continuación.

**Cómo interpretarlo.** En estas muestras, los nombres externos y el FQDN del clúster sin punto final produjeron **10 consultas / 8 NXDOMAIN**. La mediana de STS con punto final bajó de 3.78 a 0.80 ms, y la mediana del FQDN del clúster, de 3.63 a 0.46 ms. `kubernetes.default` tuvo éxito con el segundo candidato de búsqueda, así que solo necesitó cuatro consultas: la expansión de búsqueda no siempre recorre toda la lista. [La caché de CoreDNS](https://coredns.io/plugins/cache/) puede almacenar respuestas negativas, pero `cache 30` establece un TTL máximo; se siguen aplicando los TTL y mínimos de las respuestas, y cada réplica tiene su propia caché. El TTL predeterminado del plugin de Kubernetes es de 5 s, salvo que se configure otro. Las consultas secuenciales siguen produciéndose incluso cuando hay aciertos de caché, pero esta captura no demuestra que todas las búsquedas en caliente evitaran el tráfico hacia servidores ascendentes.

### El recorrido en sí: una resolución en frío de `sts.ap-northeast-2.amazonaws.com` (ndots:5, tcpdump, ms desde el primer paquete)

| t (ms) | Candidato enviado a 172.20.0.10 (A + AAAA en paralelo) | Respuesta |
|---|---|---|
| 0.00 | `sts.ap-northeast-2.amazonaws.com.bench-net.svc.cluster.local.` | NXDomain (autoritativa, plugin kubernetes de CoreDNS) a 0.92 / 1.14 |
| 1.21 | `sts.ap-northeast-2.amazonaws.com.svc.cluster.local.` | NXDomain a 2.01 / 2.26 |
| 2.32 | `sts.ap-northeast-2.amazonaws.com.cluster.local.` | NXDomain a 3.15 / 3.41 |
| 3.47 | `sts.ap-northeast-2.amazonaws.com.ap-northeast-2.compute.internal.` | NXDomain (reenviada al resolver de VPC, no autoritativa) a 3.68 / 3.93 |
| 3.99 | `sts.ap-northeast-2.amazonaws.com.` | **A 10.0.x.x, A 10.0.x.x** a 4.37 (AAAA: sin datos) |

La tabla registra 10 consultas y 8 NXDOMAIN. Los **4.37 ms** transcurren desde la primera consulta hasta la respuesta A notificada; no se indica el tiempo de finalización de AAAA, así que no representa la llamada completa de 6.22 ms del primer proceso. Los RTT de los candidatos no son uniformemente de 0.8–1.1 ms: el cuarto par tardó 0.21 / 0.46 ms y el A final, 0.38 ms. kube-proxy en modo iptables elige un extremo para un nuevo flujo de conntrack, no de forma independiente para cada paquete; las solicitudes A/AAAA pueden compartir ese flujo. Si se seleccionan dos extremos con la misma probabilidad, que la mitad de los nuevos flujos vaya a cada uno sería una expectativa ilustrativa, **no una fracción medida de las consultas DNS entre AZ**. La captura del Pod, que muestra la VIP del Service `172.20.0.10`, no permite identificar la AZ del backend seleccionado. El informe original atribuye las dos direcciones privadas de STS a ENI de puntos de conexión de interfaz y registra un candidato reenviado de 2.2 ms / un recorrido de tráfico de 5.6 ms para el FQDN del clúster, frente a 0.4–0.5 ms con su punto final; son observaciones independientes.

### Qué hace `ndots:1` y cuál es su efecto secundario

- **Nombres externos en estas muestras**: de 10 a **2 consultas**, con medianas de aproximadamente 3.5–3.8 a **0.5–0.9 ms**. Esta mejora depende de los nombres y del comportamiento del resolver.
- **Los nombres cortos pueden añadir un intento fallido.** Aquí `kubernetes.default` tiene un punto, por lo que cumple `ndots:1`; glibc probó primero `kubernetes.default.`. CoreDNS lo reenvió y recibió NXDOMAIN después de los 1.6 ms notificados; después probó el sufijo del espacio de nombres y finalmente tuvo éxito con `svc.cluster.local` en `172.20.0.1`: seis consultas, cuatro NXDOMAIN y una mediana de 2.04 ms frente a 1.71 ms. Esto puede revelar a un servidor ascendente nombres que parecen internos. Pruebe los nombres de Service de cada aplicación antes de cambiar `ndots`; los nombres completos de Service reducen esta ambigüedad.
- **Un punto final hace que el resolver trate el nombre como absoluto**, lo que evita la expansión de búsqueda en este resolver. No garantiza dos consultas en la red ni una latencia fija cuando hay reintentos, ajustes distintos de familia de direcciones o caché.

### Cálculo de la amplificación (derivado)

Con **el mismo patrón de respuestas**, sin caché DNS de la aplicación y una búsqueda por solicitud, 1000 resoluciones/s × 10 consultas producen 10 000 consultas/s, frente a 2000 para la forma de dos consultas. De esas 10 000, 8000 (80 %) recibirían NXDOMAIN. Es un modelo del recuento de consultas, no una medición de la CPU de CoreDNS ni de la fracción entre AZ. Las diferencias de medianas observadas son 3.78 − 0.80 = 2.98 ms para STS y 3.63 − 0.46 = 3.17 ms para el FQDN del clúster; no son penalizaciones fijas por solicitud.

**Opciones que conviene probar con la aplicación real:**

- Use nombres DNS absolutos cuando el cliente los admita. No añada un punto a ciegas a las URL de extremos HTTPS o de AWS SDK: el manejo de Host, SNI, la verificación de certificados y la firma de solicitudes deben seguir funcionando.
- Evalúe `dnsConfig: {options: [{name: ndots, value: "1"}]}` junto con el comportamiento de los nombres cortos y el almacenamiento en caché DNS de la aplicación.
- Evalúe [NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/) cuando corresponda. Los aciertos de caché permanecen en el nodo; los fallos de caché aún pueden generar consultas ascendentes. [EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html) ya ejecuta CoreDNS local al nodo como servicio del sistema; un clúster solo con Auto Mode no necesita un Deployment de CoreDNS, mientras que los nodos sin Auto Mode de un clúster mixto sí lo necesitan.
- [autopath de CoreDNS](https://coredns.io/plugins/autopath/) puede completar la búsqueda en el servidor, pero su integración con Kubernetes requiere `pods verified`, visibilidad de la IP del Pod de origen y las watch/RBAC/memoria de Pods asociadas. La configuración registrada `pods insecure` no cumple esos requisitos. Esta optimización no se probó aquí.

## Cómo reproducir la prueba: procedimiento revisado

Use un laboratorio aprobado y aislado y un espacio de nombres sin usar, dedicado a esta prueba. Guarde una copia adaptada de la primera prueba como `bench-net.yaml` y ambos objetos DNS como `bench-dns.yaml`; mantenga coherentes los nombres de los espacios de nombres. Compruebe la capacidad del NodePool, las AZ, la planificación y los permisos de captura de paquetes antes de aplicar los manifiestos. No debilite los controles de admisión o seguridad de producción para ejecutar la prueba. Estos comandos acotados aún pueden saturar nodos y generar cargos.

Ejecute todos los comandos desde el **shell Bash del operador**, sin entrar en un shell interactivo en `cli`. La auditoría comprobó la sintaxis y el comportamiento de algunas herramientas locales; no implementó esta prueba ni ejecutó estas cargas de red en EKS.

**1. Implemente la prueba adaptada y verifique la ubicación.**

```bash
set -euo pipefail
BENCH_NS=bench-net
kubectl apply -f bench-net.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready \
  pod/cli pod/srv-same pod/srv-a pod/srv-b --timeout=300s
kubectl -n "$BENCH_NS" get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone,node.kubernetes.io/instance-type,karpenter.sh/nodepool

SAME_IP=$(kubectl -n "$BENCH_NS" get pod srv-same -o jsonpath='{.status.podIP}')
AZ_IP=$(kubectl -n "$BENCH_NS" get pod srv-a -o jsonpath='{.status.podIP}')
CROSS_IP=$(kubectl -n "$BENCH_NS" get pod srv-b -o jsonpath='{.status.podIP}')
: "${SAME_IP:?missing srv-same IP}" "${AZ_IP:?missing srv-a IP}" "${CROSS_IP:?missing srv-b IP}"
for bench_pod in srv-same srv-a srv-b; do
  kubectl -n "$BENCH_NS" logs "$bench_pod" --tail=30
  kubectl -n "$BENCH_NS" exec "$bench_pod" -- ss -lnt
done
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- \
    curl --fail --silent --show-error --max-time 5 "http://$bench_ip:8080/" >/dev/null
done
```

Antes de continuar, verifique que `cli` y `srv-same` compartan un nodo, que `srv-a` use otro nodo de la misma AZ y que `srv-b` use otra AZ. Compruebe que los servidores escuchen en 5201/8080/8079 y que no haya errores de inicio: que el Pod esté Ready no demuestra por sí solo que estos procesos estén escuchando, porque la prueba histórica no tiene sondas de disponibilidad. Registre los ID de nodo, las IP, los ID de imagen y las versiones reales de `iperf3 --version` / `fortio version`. Deténgase y actualice las direcciones si se vuelve a crear un Pod.

**2. RTT y una solicitud HTTP de referencia.**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- ping -c 200 -i 0.05 -q "$bench_ip"
done
kubectl -n "$BENCH_NS" exec cli -- curl --fail --silent --show-error --max-time 5 \
  -o /dev/null -w 'connect=%{time_connect} total=%{time_total}\n' "http://$CROSS_IP:8080/"
```

**3. Rendimiento, con duración acotada y archivos de salida locales al operador.**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 1 -J > "t1-$bench_ip-P1.json"
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 8 -J > "t1-$bench_ip-P8.json"
done
kubectl -n "$BENCH_NS" exec cli -- \
  iperf3 -c "$CROSS_IP" -p 5201 -t 180 -P 4 -i 10 -J > t1-cross-sustained180-P4.json
```

Compruebe si hay errores en el JSON, además del estado de salida. Lea `end.sum_sent.bits_per_second`, `end.sum_sent.retransmits`, `end.cpu_utilization_percent.host_total` / `remote_total` y `end.streams[].sender.mean_rtt` / `max_snd_cwnd`. En iperf3 3.19, el CPU del proceso usa 100 % para el tiempo de un CPU durante el tiempo de pared transcurrido; varios subprocesos pueden superar el 100 %. Los campos RTT de TCP están en microsegundos.

**4. Latencia de solicitudes. Repita para cada dirección de servidor verificada.**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 60s "http://$bench_ip:8080/" > "http-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 30s -keepalive=false "http://$bench_ip:8080/" > "new-connection-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 0 -c 16 -t 20s "http://$bench_ip:8080/" > "closed-loop-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -grpc -ping -qps 100 -c 4 -t 30s "$bench_ip:8079" > "grpc-$bench_ip.json"
done
```

En Fortio 1.69.5, `-r` es la resolución del histograma para el intervalo más pequeño, en segundos: el valor predeterminado `0.001` es 1 ms y `0.00001` es 10 µs; los intervalos más grandes pueden ensancharse. Los percentiles se interpolan dentro de los límites del intervalo, incluidos el mínimo y el máximo observados en los extremos. Por tanto, un único intervalo con valores **no implica que p50 = 0.5 ms**. El informe descartó los percentiles iniciales obtenidos con una resolución gruesa y volvió a ejecutar la prueba con una resolución de 10 µs; conserve ese historial sin calificar de falsos todos los percentiles interpolados. Varios valores de cola y medianas de conexiones nuevas de las tablas superan 1 ms. Guarde el histograma completo y los contadores de errores junto con los promedios.

**5. DNS: separe la captura de una búsqueda de las repeticiones cronometradas.**

```bash
kubectl apply -f bench-dns.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready pod/dns-default pod/dns-ndots1 --timeout=300s
for bench_pod in dns-default dns-ndots1; do
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- cat /etc/resolv.conf
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- ldd --version
done
```

En la terminal 1, inicie la captura antes de la búsqueda única. Este filtro incluye DNS normal sobre UDP y TCP en el puerto 53; no abarca DNS cifrado ni el tramo ascendente de CoreDNS. Detenga la captura con Ctrl-C después de esa búsqueda y antes de hacer repeticiones en caliente.

```bash
kubectl -n bench-net exec -it dns-default -c sniffer -- \
  tcpdump -l -i eth0 -nn '(udp or tcp) and port 53'
```

En la terminal 2, cree este auxiliar local y envíelo con **`kubectl exec -i`**. El primer modo hace exactamente una llamada al resolver. El modo en caliente hace un calentamiento sin medición, seguido de 20 llamadas en el mismo proceso; este procedimiento revisado explicita el límite de la captura.

```bash
cat > dns-probe.py <<'PY'
import json
import socket
import statistics
import sys
import time

name, mode = sys.argv[1:3]
if mode not in ("first", "warm"):
    raise SystemExit("mode must be first or warm")

def one():
    started = time.perf_counter()
    socket.getaddrinfo(name, 80, socket.AF_UNSPEC, socket.SOCK_STREAM)
    return (time.perf_counter() - started) * 1000

first = one()
if mode == "first":
    print(json.dumps({"name": name, "first_process_ms": first}))
else:
    samples = [one() for _ in range(20)]
    ordered = sorted(samples)
    print(json.dumps({
        "name": name, "warmup_ms": first, "samples_ms": samples,
        "min_ms": ordered[0], "median_ms": statistics.median(ordered),
        "p90_ms": ordered[17], "max_ms": ordered[-1],
    }))
PY
BENCH_NS=bench-net
DNS_POD=dns-default
DNS_NAME=sts.ap-northeast-2.amazonaws.com
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" first < dns-probe.py
```

Después de detener la captura:

```bash
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" warm < dns-probe.py
```

Repita con los nombres de la tabla y `DNS_POD=dns-ndots1`, cambiando también el objetivo de la captura. Cuente los pares de consulta/respuesta de la ventana de una sola búsqueda; no cuente 21 búsquedas como si fueran una. Use los mismos resúmenes criptográficos, versiones de resolver y configuración, pero espere diferencias en los tiempos y el estado de la caché. Esta página no proporciona los resúmenes criptográficos originales de las imágenes ni todos los artefactos de paquetes/JSON, así que no se garantiza una reproducción exacta.

**6. Limpie solo los recursos de esta prueba.** Si `bench-net` se creó exclusivamente para esta ejecución, elimínelo con `kubectl delete namespace bench-net` después de guardar los resultados. Verifique por separado los nodos restantes y el costo. La consolidación de Karpenter depende de su política, sus presupuestos y las demás cargas de trabajo; eliminar el espacio de nombres no garantiza que los nodos se eliminen de inmediato. `do-not-disrupt` no protege contra todos los métodos de interrupción forzada.

## Advertencias

- **Los nodos eran nuevos, pero no estaban del todo aislados.** Poco después de que Karpenter lanzara los tres nodos m5.xlarge para esta prueba, la consolidación trasladó algunos Pods pequeños de otros espacios de nombres a ellos (uno al nodo de `cli`, tres al nodo de `srv-b`; eran servicios internos pequeños y controladores no relacionados con el tráfico de la prueba de referencia). Estaban inactivos o tenían poco tráfico durante las ejecuciones, y la carga se limitó a ráfagas de 180 s como máximo. El nodo de `cli` mostraba 3901m / 3920m (99 %) de CPU *solicitada*, dato que no dice nada sobre la utilización real.
- **Una sola ejecución (n = 1 por celda, un día).** No hubo repeticiones independientes con las que estimar la varianza. El tamaño de la muestra también limita las clasificaciones, proporciones y explicaciones causales; ninguna constituye un SLA.
- **No se midieron el ClusterIP de la aplicación ni la distribución del tráfico.** El informe indica que la creación de Service en el espacio de nombres de la prueba falló con `failed calling webhook "mservice.elbv2.k8s.aws": … no endpoints available for service "aws-load-balancer-webhook-service"`. Un webhook con `failurePolicy: Fail` que falla rechaza las solicitudes que coinciden; sus reglas, selectores de espacio de nombres/objeto y condiciones de coincidencia determinan el alcance. Este incidente histórico no significa que el clúster actual no pueda crear ningún Service. La prueba no eludió el webhook. DNS siguió usando el Service `kube-dns` preexistente. Consulte la [Guía de resolución de problemas](../ops/16-troubleshooting-playbook.md).
- **No se recopilaron los contadores de límites de ENA.** `ethtool -S` debe apuntar a la interfaz ENA real del host con los permisos adecuados; el `eth0` de un Pod suele ser un veth, y usar `hostNetwork` por sí solo no demuestra que el dispositivo o los permisos sean los adecuados. Entre los contadores pertinentes están `bw_in_allowance_exceeded`, `bw_out_allowance_exceeded`, `pps_allowance_exceeded`, `conntrack_allowance_exceeded` y `linklocal_allowance_exceeded`. Las retransmisiones no sustituyen estas mediciones.
- **Simplemente no se observó agotamiento de créditos de ráfaga en 180 s.** En las instancias «Hasta», las transferencias sostenidas más largas pueden limitarse hacia la línea base (1.25 Gbps). No se probó nada más allá de 180 s.
- **No se controló el estado de la caché DNS.** Las búsquedas del primer proceso y las repetidas son distintas, pero `cache 30` no garantiza un acierto durante 30 s. La selección de réplica y el estado de los servidores ascendentes pueden afectar a ambos conjuntos de tiempos; la comparación notificada es observacional.
- **La presión de CPU en el mismo nodo es plausible.** El 99.8 % de CPU del proceso cliente respalda esa interpretación del resultado de 29.97 Gbps; no establece todos los cuellos de botella ni hace que 29.97 / 48.15 Gbps sean extrapolables a otras instancias.
- **No se compararon otros modos de CNI ni la aplicación de políticas.** La delegación de prefijos y los grupos de seguridad para Pods estaban desactivados; el espacio de nombres no tenía NetworkPolicies. Estos Pods independientes tampoco validan la aplicación de NetworkPolicy de VPC CNI para cargas de trabajo compatibles administradas por controladores.

## Lecturas relacionadas

- [Amazon VPC CNI](./01-vpc-cni.md): el plano de datos bajo estas mediciones (los Pods reciben directamente IP de VPC, delegación de prefijos, calentamiento de ENI/IP)
- [Operaciones de clúster zonal](../ops/15-zonal-operations-guide.md): ubicación alineada con las zonas y diseño de conmutación por error de AZ que reducen la factura de la medición 3
- [Guía de resolución de problemas](../ops/16-troubleshooting-playbook.md): diagnóstico de fallos de webhook; el incidente de aquí es histórico
- [Guía para elegir entre modo sidecar y ambient](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md): experimento independiente de hardware/carga de trabajo; su +1.29 ms es una diferencia para todo el escenario
- [Prueba de referencia medida de EBS gp2 frente a gp3](../storage/01-ebs-gp2-gp3-benchmark.md): la ruta de almacenamiento del mismo clúster, medida
- [Prueba de referencia medida de Kafka en EKS](../data-on-eks/kafka/09-kafka-benchmark.md): tráfico de replicación, límites de flujo y concesiones de disponibilidad
- [Hoja de ruta de la guía: serie de pruebas de referencia medidas](../roadmap.md)
- [Cuestionario: prueba de referencia de red de Pod](../quizzes/networking/06-pod-network-benchmark-quiz.md)


### Referencias principales utilizadas en la revisión

- [Implementación del histograma de Fortio 1.69.5](https://github.com/fortio/fortio/blob/v1.69.5/stats/stats.go) · [Opciones de CLI](https://github.com/fortio/fortio/blob/v1.69.5/cli/fortio_main.go)
- [Orden de búsqueda de glibc 2.41](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_query.c) · [Transporte A/AAAA](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_send.c)
- [Requisitos de Kubernetes / autopath de CoreDNS](https://coredns.io/plugins/kubernetes/)
- [Distribución de tráfico de Service de Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/) · [Manejo de IP virtuales](https://kubernetes.io/docs/reference/networking/virtual-ips/)
- [Métricas de red de ENA de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html)
- [Condiciones de interrupción y limpieza de Karpenter](https://karpenter.sh/docs/concepts/disruption/)
