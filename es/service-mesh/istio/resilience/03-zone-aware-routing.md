# Enrutamiento consciente de la zona

> **Última actualización**: 11 de septiembre de 2026 · Istio1.31. Este capítulo usa `localityLbSetting` para ponderar la localidad y realizar la conmutación por error según prioridades. La API independiente `zoneAwareLbSetting` tiene requisitos previos y semánticas diferentes; no mezcles sus campos. Los ejemplos presuponen una malla con sidecar y alternativas independientes de políticas para el mismo host. No se han implementado ni se han sometido a pruebas de carga.

El enrutamiento consciente de la zona es una función que optimiza el tráfico al reconocer las zonas de disponibilidad de Kubernetes. Reduce la latencia y los costos de transferencia de datos entre zonas de disponibilidad al priorizar las comunicaciones dentro de una misma zona.

Probado de primera mano en AWS: [cuánto reduce el enrutamiento dentro de una misma zona el costo del tráfico entre zonas en EKS y cómo fallan las solicitudes cuando la carga se concentra en una zona](https://blog.atomai.click/eks-locality-network-cost/) (en coreano). El volumen de tráfico entre zonas se midió con registros de flujo de VPC.

## Tabla de contenido

1. [Descripción general](#overview)
2. [Cómo funciona](#how-it-works)
3. [Configuración básica](#basic-configuration)
4. [Configuración avanzada](#advanced-configuration)
5. [Configuración en AWS EKS](#configuration-on-aws-eks)
6. [Ejemplos prácticos](#practical-examples)
7. [Supervisión](#monitoring)
8. [Solución de problemas](#troubleshooting)

## Descripción general

El enrutamiento consciente de la zona ofrece los siguientes beneficios:


### Beneficios

1. **Menor latencia**: reduce al mínimo la latencia de red mediante la comunicación dentro de una misma zona de disponibilidad.
2. **Ahorro de costos**: reduce los costos de transferencia de datos entre zonas de disponibilidad.
   - Calcula los bytes facturables reales, la dirección, la región y la ruta del servicio de AWS; no existe un precio universal por GB para todas las solicitudes de EKS.
3. **Apoyo a la disponibilidad**: requiere endpoints accesibles en buen estado y capacidad disponible en otras zonas.
4. **Optimización del rendimiento**: optimiza el ancho de banda de la red.

## Cómo funciona

### Algoritmo de balanceo de carga por localidad

Una política `distribute` 80/10/10 envía el tráfico normal a las tres zonas en buen estado; los segmentos del 10 % no son una conmutación por error en espera. La conmutación por error de localidad basada en prioridades es un modo independiente. La ponderación según el estado y la capacidad puede desviar tráfico antes de que fallen todos los hosts locales. Las letras de las zonas de disponibilidad no indican proximidad física ni latencia.



### Jerarquía de localidad

Istio utiliza la siguiente jerarquía de localidad:

```
Region/Zone/SubZone

Example:
us-east-1/us-east-1a/*
us-east-1/us-east-1b/*
us-west-2/us-west-2a/*
```

**Prioridades de localidad predeterminadas** (cuando la conmutación por error basada en prioridades está activa):

1. Misma región, zona y subzona.
2. Misma región y zona, subzona distinta.
3. Misma región, zona distinta.
4. Otras regiones, ordenadas según la política de conmutación por error regional configurada, si la hay.

### Cómo funciona sin etiquetas de zona en los Pod

**Importante**: los Pod no necesitan etiquetas de zona. Istio lee las **etiquetas de topología del Node** para determinar automáticamente la localidad de los Pod.

#### Cómo funciona

![El descubrimiento de servicios de Istiod lee la etiqueta topology.kubernetes.io/zone de cada Node para determinar la localidad de los Pod sin necesitar etiquetas de zona en los propios Pod; luego genera EDS y envía esa información de localidad al proxy Envoy.](../../../.gitbook/assets/en-service-mesh-istio-resilience-03-zone-aware-routing-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-resilience-03-zone-aware-routing-2.html)

#### Proceso paso a paso

**Paso 1: Istiod recopila información de los Pod**

```bash
# Istiod queries Pod information via Kubernetes API
kubectl get pod <pod-name> -o json | jq '.spec.nodeName'
# Output: "ip-10-0-1-10.ec2.internal"
```

**Paso 2: Consultar las etiquetas de topología del Node que ejecuta el Pod**

```bash
# Query Node info using Pod's nodeName
kubectl get node ip-10-0-1-10.ec2.internal -o json | \
  jq '.metadata.labels."topology.kubernetes.io/zone"'
# Output: "us-east-1a"
```

**Paso 3: Generar EDS (Endpoint Discovery Service)**

Lo siguiente es una asignación ClusterLoadAssignment esquemática, no una salida de CLI capturada. EDS real también incluye pesos y prioridades generados, así como el estado de salud:

```json
{
  "cluster_name": "outbound|8080||myapp.default.svc.cluster.local",
  "endpoints": [
    {
      "locality": {
        "region": "us-east-1",
        "zone": "us-east-1a"
      },
      "lb_endpoints": [
        {
          "endpoint": {
            "address": {
              "socket_address": {
                "address": "10.0.1.10",
                "port_value": 8080
              }
            }
          }
        }
      ]
    },
    {
      "locality": {
        "region": "us-east-1",
        "zone": "us-east-1b"
      },
      "lb_endpoints": [
        {
          "endpoint": {
            "address": {
              "socket_address": {
                "address": "10.0.2.20",
                "port_value": 8080
              }
            }
          }
        }
      ]
    }
  ]
}
```

**Paso 4: Envoy realiza el enrutamiento basado en la localidad**

Envoy compara su propia localidad con la información EDS recibida para enrutar el tráfico:

```bash
# Check Envoy's Locality (based on node it's running on)
istioctl proxy-config bootstrap <pod-name> -n default -o json | \
  jq '.bootstrap.node.locality'

# Output:
# {
#   "region": "us-east-1",
#   "zone": "us-east-1a"
# }
```

#### Método de verificación

```bash
# 1. Check which Node the Pod is running on
kubectl get pod <pod-name> -o wide
# NAME        READY   STATUS    NODE
# myapp-abc   2/2     Running   ip-10-0-1-10.ec2.internal

# 2. Check the Node's Zone label
kubectl get node ip-10-0-1-10.ec2.internal \
  -o jsonpath='{.metadata.labels.topology\.kubernetes\.io/zone}'
# Output: us-east-1a

# 3. Check Endpoint Locality recognized by Envoy
istioctl proxy-config all <pod-name> -n default -o json | \
  jq '.configs[] | select(.["@type"] | endswith("EndpointsConfigDump")) |
      ((.dynamic_endpoint_configs // .dynamicEndpointConfigs // [])[] |
       (.endpoint_config // .endpointConfig)) |
      select((.cluster_name // .clusterName) == "outbound|8080||myapp.default.svc.cluster.local") |
      .endpoints[] | {locality, priority}'
```

#### Por qué no hacen falta etiquetas en los Pod

Un Pod programado permanece en su Node mientras conserve ese UID de Pod; un controlador puede reemplazarlo por un Pod nuevo en otro Node. Istiod asocia los endpoints con la topología del Node mediante el descubrimiento de Kubernetes. Esta ruta normal de enrutamiento por localidad no requiere etiquetas adicionales de zona en los Pod. Las observaciones y cachés de la API, así como la configuración del proxy, convergen de forma asíncrona; inspecciona la configuración efectiva en lugar de dar por sentado que una actualización es inmediata. El enriquecimiento de telemetría personalizado es un asunto aparte.

```yaml
# Relevant existing Node metadata; do not overwrite actual cloud topology
metadata:
  labels:
    topology.kubernetes.io/zone: us-east-1a
    topology.kubernetes.io/region: us-east-1
```

#### Configuración automática de AWS EKS

AWS EKS añade automáticamente etiquetas de topología al crear los Node:

```bash
# Check EKS nodes
kubectl get nodes -L topology.kubernetes.io/zone,topology.kubernetes.io/region

# Example output:
# NAME                           ZONE         REGION
# ip-10-0-1-10.ec2.internal      us-east-1a   us-east-1
# ip-10-0-2-20.ec2.internal      us-east-1b   us-east-1
# ip-10-0-3-30.ec2.internal      us-east-1c   us-east-1
```

En los Node respaldados por EC2, la integración de la nube y el proceso de arranque utilizan la información de ubicación de la instancia de AWS. `spec.providerID` identifica la instancia del proveedor; no es en sí mismo un ID de instancia de EC2. El acceso a IMDS desde una carga de trabajo puede estar restringido, e IMDSv2 requiere un token; cuando corresponda, utiliza el diagnóstico de EC2 de solo lectura que aparece a continuación. Los Node de Fargate requieren sus propios diagnósticos de plataforma.

## Configuración básica

### 1. Establecer etiquetas de topología en los Node de Kubernetes

AWS EKS añade automáticamente las siguientes etiquetas:

```yaml
topology.kubernetes.io/region: us-east-1
topology.kubernetes.io/zone: us-east-1a
```

**Verificación**:
```bash
kubectl get nodes -L topology.kubernetes.io/zone -L topology.kubernetes.io/region

# Example output:
# NAME                          ZONE         REGION
# ip-10-0-1-10.ec2.internal     us-east-1a   us-east-1
# ip-10-0-2-20.ec2.internal     us-east-1b   us-east-1
# ip-10-0-3-30.ec2.internal     us-east-1c   us-east-1
```

### 2. Habilitar el enrutamiento consciente de la zona en DestinationRule

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

El ejemplo básico utiliza prioridad por localidad junto con la detección de valores atípicos. Su límite de expulsión del 100 % permite excluir todos los endpoints en mal estado, lo que puede provocar «no healthy upstream» si no queda capacidad disponible. Es una configuración ilustrativa de conmutación por error, no un límite seguro universal.

### 3. Configurar las proporciones de distribución

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 10
            us-east-1/us-east-1c/*: 10
        - from: us-east-1/us-east-1b/*
          to:
            us-east-1/us-east-1b/*: 80
            us-east-1/us-east-1a/*: 10
            us-east-1/us-east-1c/*: 10
        - from: us-east-1/us-east-1c/*
          to:
            us-east-1/us-east-1c/*: 80
            us-east-1/us-east-1a/*: 10
            us-east-1/us-east-1b/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## Configuración avanzada

### Configuración de conmutación por error

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-failover
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        failoverPriority:
        - topology.kubernetes.io/region
        - topology.kubernetes.io/zone
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

En `localityLbSetting`, `failoverPriority` puede comparar metadatos de región y zona como en el ejemplo anterior. En cambio, el campo `failover` acepta **nombres de región**, no rutas `region/zone`; no expresa un orden de zonas A→B→C. Aquí se debe utilizar una de estas opciones: `distribute`, `failover` o `failoverPriority`. Estas reglas difieren de las de la API independiente `zoneAwareLbSetting`.

### Uso con la detección de valores atípicos

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-resilient
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 20
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 30s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
      minHealthPercent: 0
```

`minHealthPercent` es un umbral de modo de emergencia/fail-open del conjunto, no la capacidad mínima en buen estado por zona. El valor cero deshabilita ese umbral. La distribución ponderada 80/20 sigue utilizando ambas zonas en buen estado; no es una conmutación por error en espera.

### Configuración multirregional

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-multi-region
  namespace: default
spec:
  host: myapp.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/*
          to:
            us-east-1/*: 90
            us-west-2/*: 10
        - from: us-west-2/*
          to:
            us-west-2/*: 90
            us-east-1/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

El ejemplo 90/10 solo define la distribución. Requiere una configuración real de varias redes o clústeres que exponga ese servicio en ambas regiones; `myapp.global` no es un servicio que se cree automáticamente. Para utilizar en su lugar la conmutación por error por prioridad, usa esta política independiente y verifica los endpoints y la conectividad reales:

```yaml
# Alternative to distribute: region-name priority failover
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-regional-failover
  namespace: default
spec:
  host: myapp.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        failover:
        - from: us-east-1
          to: us-west-2
        - from: us-west-2
          to: us-east-1
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## Configuración en AWS EKS

### 1. Crear grupos de Node en varias zonas de disponibilidad

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-east-1
  version: '1.36'
nodeGroups:
- name: ng-zone-a
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1a
  amiFamily: AmazonLinux2023
- name: ng-zone-b
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1b
  amiFamily: AmazonLinux2023
- name: ng-zone-c
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1c
  amiFamily: AmazonLinux2023
```

El archivo de eksctl es un ejemplo facturable de diseño de clúster y grupos de Node, no un comando ejecutado por esta auditoría. Fija Kubernetes 1.36 para el rango de compatibilidad documentado de Istio/EKS y utiliza AL2023. Selecciona subredes y zonas de disponibilidad reales, capacidad de instancias y parámetros de acceso; los clústeres existentes necesitan un plan adecuado para modificar los grupos de Node.

### 2. Distribuir los Pod entre las zonas

Sustituye la referencia de imagen que intencionalmente no resuelve por una imagen de aplicación probada que sirva HTTP en el puerto 8080 y configura su comportamiento de disponibilidad. El Service siguiente proporciona el destino `myapp` utilizado por las políticas. `maxSkew: 1` se aplica a los dominios aptos, no garantiza incondicionalmente la distribución entre tres zonas; la afinidad de Node, los taints, la capacidad de recursos y `minDomains` afectan a la programación.


```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp
  namespace: default
spec:
  replicas: 9
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: myapp
      containers:
      - name: myapp
        image: example.invalid/myapp:replace-with-tested-tag
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: 64Mi
            cpu: 100m
          limits:
            memory: 128Mi
            cpu: 200m
---
apiVersion: v1
kind: Service
metadata:
  name: myapp
  namespace: default
spec:
  selector:
    app: myapp
  ports:
  - name: http
    port: 8080
    targetPort: 8080
```

### 3. Habilitar el enrutamiento consciente de la zona en Istio

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 10
            us-east-1/us-east-1c/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## Ejemplos prácticos

### Ejemplo 1: Cadena de microservicios

Los tres primeros documentos son **parches para plantillas de Pod** de Deployments existentes de frontend y backend, y de una carga de trabajo de base de datos; no son recursos completos de Kubernetes. Incorpóralos a cargas de trabajo que tengan contenedores, selectores, Service y almacenamiento reales. La afinidad de la base de datos ilustra un volumen/instancia ya vinculado a una zona; ubicar todas las réplicas de la base de datos en una sola zona de disponibilidad no es una recomendación de alta disponibilidad. El DestinationRule final presupone que existe un Service `backend` real.


```yaml
spec:
  template:
    metadata:
      labels:
        app: frontend
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: frontend
---
spec:
  template:
    metadata:
      labels:
        app: backend
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: backend
---
spec:
  template:
    metadata:
      labels:
        app: database
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                - us-east-1a
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: backend
  namespace: default
spec:
  host: backend
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 90
            us-east-1/us-east-1b/*: 5
            us-east-1/us-east-1c/*: 5
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

### Ejemplo 2: Optimización de costos

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: cost-optimized
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 95
            us-east-1/us-east-1b/*: 3
            us-east-1/us-east-1c/*: 2
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

La política 95/3/2 solo cubre a los clientes de zoneA; define otras localidades de origen si es necesario. La concentración puede sobrecargar los endpoints locales. Compara los bytes facturables medidos y los precios específicos del servicio con la [guía de costos de red de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/cost-opt-networking.html); el número o los pesos de las solicitudes por sí solos no permiten calcular el costo.

### Ejemplo 3: Alta disponibilidad

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: high-availability
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 34
            us-east-1/us-east-1b/*: 33
            us-east-1/us-east-1c/*: 33
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## Supervisión

### Métricas de Prometheus

`source_zone` y `destination_zone` **no son etiquetas estándar de las métricas de Istio**. Las siguientes consultas opcionales requieren una canalización de enriquecimiento implementada y validada por separado, que asigne zonas reales a ambos endpoints y conserve las etiquetas de servicio normales. Este capítulo no implementa esa canalización. Etiquetar los Node, habilitar el enrutamiento por localidad o añadir un panel de Grafana no crea estas métricas. Conserva el contexto del clúster y la cuenta cuando sea necesario; los nombres de zonas de disponibilidad de AWS pueden variar entre cuentas, mientras que los ID de zona de disponibilidad identifican la misma zona física.

Los ejemplos cubren explícitamente el tráfico entre us-east-1a/b/c dentro de un mismo clúster y cuenta. Las zonas desconocidas, otras regiones y otros destinos se excluyen tanto del numerador como del denominador. PromQL no puede comparar dos valores de etiqueta dentro de un selector como `{source_zone=destination_zone}`; usa los pares explícitos que se muestran a continuación. Las tasas son por segundo y el resultado para la misma zona está entre el 0 y el 100 por ciento.

```promql
sum by (source_zone, destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))

100 * sum(rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1a",destination_zone="us-east-1a"}[5m]) or rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1b",destination_zone="us-east-1b"}[5m]) or rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1c",destination_zone="us-east-1c"}[5m])) / sum(rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))

sum by (destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]",response_code=~"5.."}[5m])) / sum by (destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))
```

Trata por separado la ausencia de tráfico, la falta de enriquecimiento y los fallos de extracción de métricas. Los informes de origen cuentan solicitudes, no bytes facturables; los informes de destino omiten los fallos que nunca llegaron al servicio. Las conexiones activas del clúster no indican la zona de destino y no demuestran que el enrutamiento por localidad sea eficaz.

### Panel de Grafana

Este panel requiere el enriquecimiento descrito y el UID de origen de datos `prometheus`. Aprovisiona el objeto completo mediante el [capítulo sobre paneles](../observability/04-dashboards.md). Sin enriquecimiento, estos paneles no permiten medir correctamente el tráfico de AZ.

```json
{
  "uid": "istio-enriched-zone-traffic",
  "title": "Istio Enriched Zone Traffic",
  "panels": [
    {
      "id": 1,
      "title": "Enriched Request Rate by Zone",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      },
      "targets": [
        {
          "expr": "sum by (source_zone, destination_zone) (rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=~\"us-east-1[abc]\",destination_zone=~\"us-east-1[abc]\"}[5m]))",
          "legendFormat": "{{source_zone}} → {{destination_zone}}",
          "refId": "A"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 24,
        "h": 8
      },
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        }
      }
    },
    {
      "id": 2,
      "title": "Same-Zone Percentage (Known a/b/c Traffic)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      },
      "targets": [
        {
          "expr": "100 * sum(rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1a\",destination_zone=\"us-east-1a\"}[5m]) or rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1b\",destination_zone=\"us-east-1b\"}[5m]) or rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1c\",destination_zone=\"us-east-1c\"}[5m])) / sum(rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=~\"us-east-1[abc]\",destination_zone=~\"us-east-1[abc]\"}[5m]))",
          "legendFormat": "Same-zone %",
          "refId": "A"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 8,
        "w": 24,
        "h": 8
      },
      "fieldConfig": {
        "defaults": {
          "unit": "percent"
        }
      }
    }
  ],
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "30s"
}
```

### Verificación en tiempo real

`proxy-config endpoints` es útil para comprobar el estado de los hosts, pero su presentación difiere de la asignación de localidad de EDS. `proxy-config all -o json` incluye EDS; inspecciona el ClusterLoadAssignment correspondiente. La consulta acepta nombres de campos JSON snake_case sin procesar y nombres normalizados camelCase. Esto es una prueba de la configuración, no una observación de la distribución del tráfico.

```bash
istioctl proxy-config endpoints <pod-name> -n <namespace>

istioctl proxy-config all <pod-name> -n <namespace> -o json | \
  jq '.configs[] | select(.["@type"] | endswith("EndpointsConfigDump")) |
      ((.dynamic_endpoint_configs // .dynamicEndpointConfigs // [])[] |
       (.endpoint_config // .endpointConfig)) |
      select((.cluster_name // .clusterName) == "outbound|8080||myapp.default.svc.cluster.local") |
      .endpoints[] | {locality, priority}'
```

## Solución de problemas

### El enrutamiento consciente de la zona no funciona

Comprueba la topología real de la nube antes de reparar las etiquetas. Aplicar arbitrariamente la misma etiqueta de zona a todos los Node cambia las decisiones del planificador, el almacenamiento y el enrutamiento, y puede falsear los metadatos. El ejemplo de enrutamiento requiere que la política prevista llegue al proxy del cliente y que se puedan descubrir los endpoints de destino.

```bash
kubectl get nodes -L topology.kubernetes.io/region,topology.kubernetes.io/zone
kubectl get destinationrule -n <namespace>
kubectl describe destinationrule <name> -n <namespace>
istioctl analyze -n <namespace>
istioctl proxy-config clusters <pod-name> -n <namespace> --fqdn myapp.default.svc.cluster.local -o json
kubectl get pods -n <namespace> -l app=myapp -o wide
```

Lee EDS con el comando anterior. En los clústeres EDS de Kubernetes, `.loadAssignment` en la configuración del clúster no es la fuente de los endpoints. Las etiquetas de zona de los Pod no se copian automáticamente de los Node; relaciónalos mediante `.spec.nodeName`.

### Una proporción elevada del tráfico se dirige a otras zonas

Inspecciona la ubicación de los Pod en los Node y su disponibilidad mediante campos estructurados. Un Pod en estado Running puede no estar listo, y un resumen del número de Node no equivale a un resumen del número de zonas de disponibilidad. Estas dos capturas pueden corresponder a momentos distintos durante los despliegues.

```bash
kubectl get nodes -o json > /tmp/zone-nodes.json
kubectl get pods -n default -l app=myapp -o json > /tmp/zone-pods.json
jq -r --slurpfile nodes /tmp/zone-nodes.json '
  ($nodes[0].items | map({key: .metadata.name,
    value: .metadata.labels["topology.kubernetes.io/zone"]}) | from_entries) as $zones |
  .items[] | [.metadata.name, (.spec.nodeName // "unscheduled"),
    ($zones[(.spec.nodeName // "")] // "unknown"),
    ([.status.conditions[]? | select(.type == "Ready") | .status][0] // "Unknown")] | @tsv
' /tmp/zone-pods.json

istioctl x envoy-stats <pod-name> -n <namespace> --output prom | grep outlier_detection
```

Inspecciona también el estado de los endpoints y las expulsiones, la coincidencia `from` de la localidad de origen, la reutilización de conexiones, el volumen de tráfico y la capacidad disponible en cada zona. La distribución ponderada envía intencionalmente parte del tráfico a otras zonas en buen estado; las diferencias en el número de réplicas no modifican por sí solas los pesos de zona configurados.

### Faltan etiquetas de topología en EKS

AWS Node Termination Handler responde a eventos de interrupción o terminación; instalarlo no corrige las etiquetas de topología. Inspecciona el proceso de arranque de los Node de EKS, la integración de la nube y la ubicación real de las instancias. El siguiente diagnóstico es **de solo lectura y exclusivo para Node de EC2**; extrae el ID de instancia de providerID e indica la región del clúster. No modifica las etiquetas de los Node. Usa los diagnósticos de plataforma adecuados para Fargate o para proveedores que no sean EC2.

```bash
CLUSTER_REGION=us-east-1
NODE_NAME=<node-name>
PROVIDER_ID=$(kubectl get node "$NODE_NAME" -o jsonpath='{.spec.providerID}')
INSTANCE_ID=${PROVIDER_ID##*/}
if [[ ! "$INSTANCE_ID" =~ ^i-([0-9a-f]{8}|[0-9a-f]{17})$ ]]; then
  echo "Expected an EC2 instance ID in providerID; inspect the node platform." >&2
  exit 1
fi
aws ec2 describe-instances --region "$CLUSTER_REGION" \
  --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AZ:Placement.AvailabilityZone,State:State.Name}' \
  --output table
```

Confirma la cuenta, la región y la identidad real del Node antes de aplicar una reparación revisada de arranque o de etiquetas. No pases la URI completa `aws:///zone/i-...` a `--instance-ids` ni supongas que funciona el acceso no autenticado a IMDSv1.

## Prácticas recomendadas

### 1. Distribución uniforme de los Pod entre las zonas

Coloca este fragmento bajo el `spec` de una plantilla de Pod y asegúrate de que su selector coincida con las etiquetas de los Pod. Las restricciones cuentan los dominios aptos; considera si una programación estricta debería dejar los Pod en estado Pending cuando una zona no esté disponible.


```yaml
# Use topologySpreadConstraints
topologySpreadConstraints:
- maxSkew: 1
  topologyKey: topology.kubernetes.io/zone
  whenUnsatisfiable: DoNotSchedule
  labelSelector:
    matchLabels:
      app: myapp
```

### 2. Optimización de costos

```yaml
# Prioritize same zone (80% or more)
distribute:
- from: us-east-1/us-east-1a/*
  to:
    "us-east-1/us-east-1a/*": 80
    "us-east-1/us-east-1b/*": 10
    "us-east-1/us-east-1c/*": 10
```

### 3. Garantizar la alta disponibilidad

Usa prioridades de localidad y detección de valores atípicos con capacidad disponible probada. Este fragmento pertenece a `trafficPolicy.loadBalancer.localityLbSetting`; `failover` ordena regiones, no zonas, y es una alternativa a `distribute`.

```yaml
failover:
- from: us-east-1
  to: us-west-2
```

### 4. Almacenamiento y disponibilidad de cargas de trabajo con estado

Un volumen de EBS y la instancia de EC2 a la que está conectado deben estar en la misma zona de disponibilidad. Esto limita un volumen o una réplica individual, no todas las réplicas de un StatefulSet. Diseña la replicación y la conmutación por error de la base de datos en varios dominios de fallo, con almacenamiento y programación compatibles; el enrutamiento consciente de la topología no puede elegir una réplica primaria escribible segura. La afinidad siguiente solo es para una carga de trabajo vinculada intencionalmente a un volumen existente de zoneA. No es una recomendación general de ubicar todas las réplicas con estado en una sola zona de disponibilidad.


```yaml
# Pod-spec fragment for one existing zonal volume/replica
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values:
          - us-east-1a
```

Las sugerencias de topología o la distribución del tráfico de Kubernetes Service y el balanceo de carga de Envoy de Istio son mecanismos distintos. No des por sentado que habilitar una anotación de Service configura la política de localidad del sidecar del cliente.

## Referencias

- [Balanceo de carga por localidad de Istio](https://istio.io/latest/docs/tasks/traffic-management/locality-load-balancing/)
- [Enrutamiento consciente de la topología de Kubernetes](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- [Resiliencia de AWS EKS](https://docs.aws.amazon.com/eks/latest/userguide/disaster-recovery-resiliency.html)
- [Optimización de costos de red de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/cost-opt-networking.html)
- [Zonas de disponibilidad de los volúmenes de EBS](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes.html)
- [ID de zonas de disponibilidad de AWS](https://docs.aws.amazon.com/global-infrastructure/latest/regions/az-ids.html)
