# Paneles de Istio

> **Referencia de revisión**: Istio 1.31; la compatibilidad de Kiali se especifica más abajo.  
> **Última actualización**: 19 de diciembre de 2026

Use Grafana, Kiali y Prometheus para inspeccionar la telemetría configurada. Los ejemplos son patrones de configuración de laboratorio comprobados con referencias oficiales y mediante validación sin conexión; no se implementaron ni se probaron con carga de producción. La disponibilidad de los backends, la autenticación, los permisos de los espacios de nombres, el almacenamiento y la compatibilidad de versiones son requisitos previos explícitos.

## Tabla de contenido

1. [Descripción general de los paneles](#dashboard-overview)
2. [Kiali](#kiali)
3. [Paneles de Grafana](#grafana-dashboards)
4. [Prometheus](#prometheus)
5. [Creación de paneles personalizados](#creating-custom-dashboards)
6. [Integración de paneles](#dashboard-integration)
7. [Prácticas recomendadas](#best-practices)

## Descripción general de los paneles

### Arquitectura de la pila de observabilidad

Kiali lee los recursos de Istio desde la API de Kubernetes y consulta Prometheus; istiod configura los proxies en lugar de enviar la configuración a Kiali. Grafana consulta los backends configurados de métricas, registros y trazas. Prometheus recopila las métricas de los proxies, los colectores entregan los registros de acceso y los spans, y las aplicaciones de trazas deben propagar el contexto.

### Propósito de cada herramienta

| Herramienta | Uso principal | Fuente de datos |
|------|-------------|-------------|
| **Kiali** | Topología de servicios, análisis del tráfico, validación de la configuración | Prometheus, configuración de Istio |
| **Grafana** | Visualización de métricas, alertas, análisis de registros | Prometheus, Loki, Tempo |
| **Prometheus** | Recopilación y consulta de métricas | Envoy, istiod |
| **Jaeger** | Análisis de trazas distribuidas | Spans de Envoy |

## Kiali

<p align="center">
  <img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="900">
</p>

Kiali es una **consola de observabilidad** para la malla de servicios de Istio. Visualiza la topología de los servicios en tiempo real, analiza el flujo del tráfico y valida las configuraciones de Istio.

### Valor principal de Kiali

1. **Visualización del grafo de servicios**: representa de forma intuitiva las relaciones y el flujo del tráfico entre microservicios
2. **Supervisión en tiempo real**: permite ver en tiempo real la tasa de solicitudes, la tasa de errores y el tiempo de respuesta
3. **Validación de la configuración**: detecta errores en los CRD de Istio, como VirtualService y DestinationRule
4. **Verificación del estado de mTLS**: permite confirmar visualmente la aplicación de mTLS entre servicios
5. **Integración con trazas distribuidas**: permite ver las trazas directamente desde el grafo de servicios mediante la integración con Jaeger

### Ejemplo de instalación y compatibilidad

Kiali 2.36.1 se publicó el 14 de diciembre de 2026. La [página de requisitos previos de Kiali](https://kiali.io/docs/installation/installation-guide/prerequisites/) (consultada el 19-12-2026) indica que Istio 1.31 es compatible con Kiali 2.31 y versiones posteriores, e Istio 1.32, con Kiali 2.34 y versiones posteriores. Por lo tanto, la referencia de Istio 1.31 utilizada en este capítulo está comprendida en el intervalo indicado. Ni la coincidencia de los números de versión ni el uso de la versión «latest» demuestran compatibilidad. No revierta la versión de una malla existente solo para seguir este ejemplo.

#### 1. Instale el operador de Kiali

```bash
helm repo add kiali https://kiali.org/helm-charts
helm repo update kiali
helm install kiali-operator kiali/kiali-operator \
  --namespace kiali-operator --create-namespace --version 2.36.1
kubectl get pods -n kiali-operator
```

#### 2. Cree un CR de Kiali con ámbito limitado y solo lectura

Ya debe existir un Prometheus accesible que contenga las métricas de Istio; adapte la URL si su Service tiene otro nombre. En el ejemplo del Prometheus Operator que aparece más adelante, `prometheus` se define en `istio-system`. El operador concede a Kiali acceso a su propio espacio de nombres, además de los espacios de nombres que coincidan con los selectores de descubrimiento. Con `cluster_wide_access: false`, crea acceso con ámbito de espacio de nombres en lugar de conceder al servidor acceso a todo el clúster. El RBAC de los usuarios finales puede limitar aún más los espacios de nombres visibles.

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchExpressions:
        - key: kubernetes.io/metadata.name
          operator: In
          values:
          - default
          - app
          - production
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
  external_services:
    prometheus:
      url: http://prometheus.istio-system.svc.cluster.local:9090
    grafana:
      enabled: false
    tracing:
      enabled: false
```

Guárdelo como `kiali-cr.yaml` y, a continuación, aplíquelo. Cree los espacios de nombres de las aplicaciones previstos antes de la reconciliación. Kiali no hereda automáticamente los selectores de descubrimiento de Istio. El campo antiguo `accessible_namespaces` se eliminó en Kiali 2.0. Las integraciones con los backends de Grafana y trazas permanecen deshabilitadas hasta que se configuren sus endpoints, credenciales y compatibilidad.

```bash
kubectl apply -f kiali-cr.yaml
kubectl get kiali,pods -n istio-system
kubectl port-forward -n istio-system svc/kiali 20001:20001
```

Para el acceso externo, configure por separado una entrada o gateway mantenido, certificados TLS, autenticación y URL accesibles desde el navegador. El ejemplo no instala un controlador de entrada, un emisor de cert-manager ni un endpoint público. Las funciones de estado de los proxies pueden depender de la API de depuración de istiod; si se deshabilita intencionalmente, establezca `external_services.istio.istio_api_enabled: false` y acepte las limitaciones de esas funciones en lugar de suponer que todas las vistas estarán disponibles.

### Acceso a Kiali

Abra `http://localhost:20001` después de configurar el reenvío de puertos. La autenticación mediante token usa un token de ServiceAccount de Kubernetes y respeta los permisos de espacio de nombres de la cuenta. Use una identidad de solo lectura dedicada con el RBAC previsto; no use la ServiceAccount del servidor u operador de Kiali como inicio de sesión administrativo por comodidad. Para una cuenta que ya se haya creado y vinculado correctamente:

```bash
kubectl create token kiali-viewer -n default --duration=1h
```

El servidor de API determina la duración real del token. La estrategia de token admite un único clúster. Las implementaciones multiclúster/OIDC requieren la configuración de autenticación documentada, un URI de redireccionamiento registrado y autorización de espacios de nombres; un ID de cliente y una URL del emisor no constituyen por sí solos una configuración de producción completa. Consulte los [requisitos previos de Kiali](https://kiali.io/docs/installation/installation-guide/prerequisites/) y la [administración de espacios de nombres](https://kiali.io/docs/configuration/namespace-management/).

### Funciones principales de Kiali

#### 1. Grafo de servicios (Graph)

**Descripción general**:
- Visualización de la topología de servicios por espacio de nombres
- Visualización del flujo del tráfico y de la tasa de solicitudes (RPS)
- Visualización de la tasa de errores y del tiempo de respuesta
- Verificación de la distribución del tráfico por versión

La animación del tráfico ilustra el tráfico agregado durante el intervalo de tiempo seleccionado y el intervalo de actualización. No es una captura de paquetes ni muestra un punto por solicitud. Use las métricas de los enlaces para realizar análisis cuantitativos.

**Tipos de vista del grafo**:

| Tipo de vista | Descripción | Caso de uso |
|-----------|-------------|--------------|
| **Grafo de aplicaciones** | Nivel de aplicación | Comprender las dependencias entre servicios |
| **Grafo de aplicaciones versionadas** | Aplicaciones por versión | Supervisar una implementación canary |
| **Grafo de workloads** | Nivel de workload | Análisis a nivel de Deployment/StatefulSet |
| **Grafo de servicios** | Nivel de Service | Vista centrada en los Service de Kubernetes |

**Opciones de filtro del grafo**:

```yaml
# Edge label display
- Request percentage: Traffic distribution rate (%)
- Request rate: Request rate (RPS)
- Response time: Selected latency statistic
- Throughput: Throughput (bytes/sec)

# Display options
- Traffic Animation: Real-time traffic flow
- Service Nodes: Show service nodes
- Traffic Distribution: Version-based traffic distribution
- Security: mTLS lock icon
- Circuit Breakers: Circuit breaker status
- Virtual Services: VirtualService icon
```

**Función de búsqueda y ocultación**:
```
# Find slow edges
Find: response time > 1s
Expression: rt > 1000

# Find unhealthy nodes
Find: unhealthy nodes
Expression: ! healthy

# Hide specific services
Hide: kube-system namespace
```

#### 2. Vista de aplicaciones

Información detallada de cada aplicación:

- **Descripción general**: resumen del estado general
- **Tráfico**: métricas del tráfico entrante y saliente
  - Volumen de solicitudes (RPS)
  - Duración de las solicitudes (P50, P95, P99)
  - Tamaño de la solicitud / tamaño de la respuesta
- **Métricas de entrada**: análisis del tráfico entrante
  - Workloads de origen
  - Protocolos de solicitud (HTTP/gRPC/TCP)
  - Códigos de respuesta
- **Métricas de salida**: análisis del tráfico saliente
  - Services de destino
  - Tiempos de respuesta
  - Tasas de error

#### 3. Vista de workloads

Información detallada de cada workload (Deployment, StatefulSet, etc.):

- **Pods**: lista y estado de los Pod
- **Services**: lista de los Service conectados
- **Registros**: registros de los Pod en tiempo real (Envoy + aplicación)
- **Métricas**: métricas de los workloads
  - Volumen de solicitudes
  - Duración (P50/P95/P99)
  - Tasa de errores
- **Trazas**: trazas distribuidas mediante la integración con Jaeger
- **Envoy**: verificación de la configuración de Envoy
  - Clústeres
  - Listeners
  - Rutas
  - Configuración de arranque

#### 4. Vista de Services

Información detallada de cada Service de Kubernetes:

- **Descripción general**: metadatos del Service
- **Tráfico**: métricas del tráfico
- **Métricas de entrada**: análisis de solicitudes por cliente
- **Trazas**: trazas de llamadas al Service

#### 5. Validación de la configuración de Istio (Istio Config)

Kiali valida los recursos de Istio admitidos mediante el estado disponible del clúster. El ejemplo de solo lectura permite inspeccionar la configuración; para editarla se necesitan permisos autorizados por separado. Una marca de verificación verde significa que se superaron las comprobaciones implementadas, pero no demuestra que el sistema funcione correctamente en tiempo de ejecución.

**Objetivos de validación**:
- VirtualService
- DestinationRule
- Gateway
- ServiceEntry
- Sidecar
- PeerAuthentication
- RequestAuthentication
- AuthorizationPolicy
- Telemetry

**Niveles de validación**:

| Icono | Nivel | Descripción |
|------|-------|-------------|
| ✅ | Válido | Se superaron las comprobaciones disponibles |
| ⚠️ | Advertencia | Posible problema (incumplimiento de una práctica recomendada) |
| ❌ | Error | Error de configuración detectado; la admisión de la API aún podría completarse correctamente |

**Ejemplo de validación: KIA1107, no se encuentra el subset**

En el espacio de nombres `default`, el host corto `reviews` se resuelve como `reviews.default.svc.cluster.local`; usar únicamente esas dos formas no constituye una discrepancia de host. KIA0101 significa que no se encontró un espacio de nombres al que se hace referencia en una AuthorizationPolicy. En cambio, el siguiente ejemplo deliberadamente incorrecto enruta a `v2` aunque solo se define `v1`:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
```

Defina el subset al que se hace referencia e implemente endpoints de servicio coincidentes, o enrute al subset existente previsto. Suponiendo que existen ambas versiones de Bookinfo, esta DestinationRule proporciona ambas etiquetas:

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

Kubernetes puede aceptar un manifiesto con errores semánticos de enrutamiento, por lo que las advertencias y los errores de configuración no son lo mismo que los fallos de admisión de la API.

#### 6. Seguridad

**Verificación del estado de mTLS**

Use los indicadores de seguridad del grafo junto con el intervalo de tráfico seleccionado y la PeerAuthentication efectiva. El tráfico mTLS observado no demuestra que se prohíba el texto sin cifrar: PERMISSIVE puede transportar tráfico totalmente cifrado durante el intervalo de observación. La falta de tráfico o telemetría no demuestra que un servicio sea seguro, y una etiqueta de política por sí sola no demuestra que la autorización sea efectiva. Confírmelo con la configuración y con pruebas de tráfico permitido y denegado.

**Panel de seguridad**:
- Estado de mTLS por espacio de nombres
- Estado de aplicación de la política PeerAuthentication
- Efectos de AuthorizationPolicy

#### 7. Integración con trazas distribuidas

Kiali se integra con Jaeger para ver trazas directamente desde el grafo de servicios.

**Cómo usarla**:
1. Haga clic en un nodo de servicio del grafo
2. Haga clic en el enlace «Ver trazas»
3. Vaya automáticamente a la interfaz de Jaeger para ver las trazas de ese servicio

**Detalles de las trazas**:
- Duración del span (tiempo de procesamiento de cada servicio)
- Atributos y eventos de los spans instrumentados (los encabezados no se capturan automáticamente)
- Detalles de los errores
- Mapa de dependencias entre servicios

### Funciones avanzadas de Kiali

#### Visualización del desplazamiento del tráfico

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews-canary
  namespace: default
spec:
  hosts:
  - reviews.default.svc.cluster.local
  http:
  - route:
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v1
      weight: 90
    - destination:
        host: reviews.default.svc.cluster.local
        subset: v2
      weight: 10
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews
  namespace: default
spec:
  host: reviews.default.svc.cluster.local
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

Los pesos configurados son 90/10; Kiali muestra las tasas de solicitudes observadas durante el intervalo seleccionado. La variación de muestreo, los errores y las condiciones de enrutamiento pueden hacer que las proporciones observadas difieran. Este ejemplo supone que ambos subsets tienen endpoints coincidentes.

**Supervisión de implementaciones canary**:
- Tasa de solicitudes observada por versión frente a los pesos configurados de 90/10
- Comparación de la tasa de errores por versión
- Tiempo de respuesta por versión (P50, P95, P99)
- Verificación de la distribución mediante la animación del tráfico en tiempo real

#### Aislamiento de espacios de nombres y control de acceso

Esta es una configuración alternativa de selectores para la misma instancia de Kiali, no una implementación adicional superpuesta. Con el acceso a todo el clúster deshabilitado, limita el acceso del servidor a `team-a` y a su propio espacio de nombres del plano de control; el RBAC de usuario sigue aplicándose. La configuración de OpenID es una tarea de autenticación aparte, y Keycloak moderno usa `/realms/...` de forma predeterminada, salvo que se configure un prefijo personalizado `/auth`.

```yaml
apiVersion: kiali.io/v1alpha1
kind: Kiali
metadata:
  name: kiali
  namespace: istio-system
spec:
  deployment:
    cluster_wide_access: false
    discovery_selectors:
      default:
      - matchLabels:
          kubernetes.io/metadata.name: team-a
    view_only_mode: true
    replicas: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 1Gi
  auth:
    strategy: token
```

## Paneles de Grafana

### Paneles oficiales de Istio

El catálogo siguiente se comprobó con las **revisiones descargadas de Istio 1.31.0**, no solo con los títulos de los paneles. Seleccione la revisión correspondiente a la versión instalada de Istio y asigne su fuente de datos de Prometheus al importar. La revisión más reciente de un panel no es automáticamente compatible con una malla anterior.

| Panel | ID | Revisión verificada | Ámbito |
|---|---:|---:|---|
| Istio Mesh | 7639 | 330 | Tráfico global, éxito/4xx/5xx, resumen de workloads y versiones de componentes |
| Istio Service | 7636 | 329 | Volumen y duración del cliente/servidor, tamaño, tráfico TCP y workloads de origen/destino |
| Istio Workload | 7630 | 330 | Métricas HTTP y TCP de entrada/salida de los workloads |
| Istio Performance | 11829 | 329 | vCPU, memoria, disco, tasas de datos y goroutines de los proxies/istiod |
| Istio Control Plane | 7645 | 329 | Recursos, envíos/errores/tiempos de xDS, validación y webhooks de inyección |
| Istio Wasm Extension | 13277 | 287 | Estado de VM, tiempo de ejecución, caché y carga remota de Wasm |
| Istio Ztunnel | 21306 | 97 | Conexiones L4 de Ambient, bytes, DNS, xDS y recursos de proceso |

La variable `service` del panel Service es un host de servicio y su revisión 1.31 tiene filtros `srcns`/`dstns`, no una variable genérica `namespace`. El panel Workload tiene las variables `namespace` y `workload`. Inspeccione las variables de la revisión descargada antes de configurar enlaces profundos. Los ID 7636, 11829 y 13277 corresponden respectivamente a **Service, Performance y Wasm**, no a Workload, Mesh genérico y Gateway.

Impórtelos mediante la interfaz de paneles de Grafana y seleccione la fuente de datos. Para un entorno de prueba nuevo, `samples/addons/grafana.yaml` de Istio incluye sus paneles en un paquete; ese ejemplo no está reforzado para producción. En una implementación existente, use el mecanismo de aprovisionamiento documentado en lugar de instalar otra instancia de Grafana.

### Panel comunitario de Loki 14876

La entrada verificada del catálogo es **Grafana Loki Dashboard for Istio Service Mesh**, revisión 3. Usa un analizador `pattern` para un formato de texto específico de Envoy, con `status_code` y `req_id`, y variables para la fuente de datos/etiqueta/job/instancia. Sus paneles incluyen recuentos de solicitudes y estados, bytes, solicitudes recientes, duración y resúmenes de visitantes/rutas/agentes de usuario. No demuestra la seguridad mTLS ni incluye todos los paneles que se afirmaban anteriormente aquí.

```bash
curl -fL -o istio-loki-dashboard.json \
  https://grafana.com/api/dashboards/14876/revisions/3/download
```

Revise el archivo y, a continuación, impórtelo mediante la interfaz y asígnele su fuente de datos de Loki. Crear un ConfigMap con etiquetas no resuelve las entradas de la fuente de datos ni instala un cargador de paneles. Esta revisión comunitaria no es directamente compatible con el proveedor JSON ni con las etiquetas de Alloy de esta guía. Use el [panel y las consultas comprobados del capítulo de registro](03-logging.md) para ese formato, o adapte explícitamente el analizador, los campos y las etiquetas. Las estadísticas derivadas de registros describen los registros conservados y pueden estar sesgadas por el filtrado o el muestreo.

### Reglas de alerta de métricas

Lo siguiente es un **PrometheusRule del Prometheus Operator**, no un aprovisionamiento de alertas administrado por Grafana. Las reglas administradas por Grafana usan campos de consulta de datos/condición/UID; configúrelas en Grafana y exporte el formato admitido si elige esa opción. El Operator que aparece a continuación selecciona reglas en `istio-system`. Los umbrales son ejemplos que deben ajustarse a los SLO y al volumen de tráfico; HTTP 5xx no es la definición completa de un fallo de gRPC o de la aplicación.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: istio-alerts
  namespace: istio-system
spec:
  groups:
  - name: istio-service-alerts
    rules:
    - alert: HighErrorRate
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
        / sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{reporter="destination"}[5m]))
        > 0.05
      for: 2m
      labels:
        severity: warning
      annotations:
        summary: High HTTP error fraction for {{ $labels.destination_service_name }}
        description: Error fraction is {{ $value | humanizePercentage }}
    - alert: HighLatency
      expr: histogram_quantile(0.95, sum by (destination_service_name, destination_service_namespace,
        le) (rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m]))) > 1000
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: P95 HTTP duration exceeds1000ms
    - alert: UpstreamOverflow
      expr: sum by (destination_service_name, destination_service_namespace) (rate(istio_requests_total{response_flags=~".*UO.*",reporter="source"}[5m]))
        > 0
      for: 1m
      labels:
        severity: warning
      annotations:
        summary: Source proxy reports upstream overflow
    - alert: PlaintextMeshTraffic
      expr: sum by (source_workload, source_workload_namespace, destination_workload, destination_workload_namespace)
        (rate(istio_requests_total{connection_security_policy="none",reporter="destination"}[5m])) > 0
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: Observed plaintext traffic; inspect intended PeerAuthentication
```

La expresión de errores sigue siendo una fracción, por lo que `humanizePercentage` la muestra correctamente. Se usa el informe del origen para el desbordamiento ascendente, que quizá nunca llegue al destino. La falta de métricas de texto sin cifrar no demuestra la aplicación de STRICT.

## Prometheus

### Configuración de laboratorio del Prometheus Operator

Se presupone que ya se instaló un Prometheus Operator/CRD compatible y que hay una StorageClass `gp3` funcional en los nodos EKS EC2 (o la clase apropiada en otra plataforma). Esto no instala el operador, aprovisiona EBS ni configura un diseño de almacenamiento/alta disponibilidad para producción. Los valores de memoria/CPU/almacenamiento son ilustrativos. Use esta implementación o una implementación de Prometheus existente, no pilas de recopilación duplicadas.

De forma predeterminada, los selectores de ServiceMonitor, PodMonitor y PrometheusRule que aparecen a continuación coinciden con todos los recursos correspondientes del espacio de nombres de este CR. Por lo tanto, incluyen los monitores del [capítulo de métricas](01-metrics.md), que no tenían las etiquetas incompatibles del ejemplo antiguo. La selección de recursos de monitorización y los espacios de nombres de los workloads que descubre cada monitor son ajustes separados. El RBAC siguiente sirve para el descubrimiento de destinos de Kubernetes; otros tipos de recopilación pueden requerir permisos diferentes.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-istio-discovery
rules:
- apiGroups:
  - ''
  resources:
  - services
  - endpoints
  - pods
  verbs:
  - get
  - list
  - watch
- apiGroups:
  - discovery.k8s.io
  resources:
  - endpointslices
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-istio-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: prometheus-istio-discovery
subjects:
- kind: ServiceAccount
  name: prometheus-istio
  namespace: istio-system
---
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: istio
  namespace: istio-system
spec:
  replicas: 1
  retention: 15d
  retentionSize: 50GB
  serviceAccountName: prometheus-istio
  podMetadata:
    labels:
      monitoring-stack: istio
  serviceMonitorSelector: {}
  podMonitorSelector: {}
  ruleSelector: {}
  resources:
    requests:
      cpu: 1000m
      memory: 4Gi
    limits:
      cpu: 2000m
      memory: 8Gi
  storage:
    volumeClaimTemplate:
      spec:
        accessModes:
        - ReadWriteOnce
        resources:
          requests:
            storage: 100Gi
        storageClassName: gp3
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  namespace: istio-system
spec:
  selector:
    monitoring-stack: istio
  ports:
  - name: http
    port: 9090
    targetPort: 9090
  type: ClusterIP
```

Para el almacenamiento a largo plazo, combine un bloque de escritura remota solo después de implementar y proteger el destino. La URL siguiente presupone un Service de VictoriaMetrics en `observability`; adáptela al backend real. Dos réplicas de Prometheus recopilan los mismos destinos, por lo que el almacenamiento remoto requiere un diseño deliberado de alta disponibilidad/eliminación de duplicados y etiquetas de réplica. Cambiar únicamente `replicas` a 2 no hace que las métricas remotas sumadas sean correctas. Verifique la persistencia, el comportamiento ante fallos y la capacidad en el entorno de destino.

```yaml
spec:
  remoteWrite:
  - url: http://victoria-metrics.observability.svc.cluster.local:8428/api/v1/write
    queueConfig:
      capacity: 10000
      maxShards: 5
      minShards: 1
      maxSamplesPerSend: 5000
```

### Ejemplos de consultas de Prometheus

#### Señales de oro

La latencia se expresa en milisegundos. Los ejemplos de saturación muestran las conexiones activas y una métrica de estado del disyuntor; no hay una métrica `cx_max` estándar para usar como denominador de utilización automática.

```promql
# 1. Latency
histogram_quantile(0.95,
  sum(rate(istio_request_duration_milliseconds_bucket{
    reporter="destination"
  }[5m])) by (destination_service_name, destination_service_namespace, le)
)

# 2. Traffic
sum(rate(istio_requests_total{reporter="destination"}[1m])) by (destination_service_name, destination_service_namespace)

# 3. Errors (error rate)
sum(rate(istio_requests_total{response_code=~"5..", reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
/
sum(rate(istio_requests_total{reporter="destination"}[5m])) by (destination_service_name, destination_service_namespace)
* 100

# 4. Saturation
envoy_cluster_upstream_cx_active
envoy_cluster_circuit_breakers_default_cx_open
```

## Creación de paneles personalizados

### Plantilla JSON de panel de Grafana

Este es un objeto de panel clásico para importarlo o aprovisionarlo desde un archivo. Proporcione el UID de una fuente de datos `prometheus` existente. Todos los paneles filtran por espacio de nombres y servicio; la tabla por origen también conserva el espacio de nombres de origen.

```json
{
  "title": "Custom Istio Service Dashboard",
  "tags": [
    "istio",
    "custom"
  ],
  "timezone": "browser",
  "version": 1,
  "panels": [
    {
      "id": 1,
      "title": "Request Rate",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (response_code)",
          "legendFormat": "{{ response_code }}",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "color": {
            "mode": "palette-classic"
          },
          "custom": {
            "drawStyle": "line",
            "lineInterpolation": "linear",
            "fillOpacity": 10
          },
          "unit": "reqps"
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 2,
      "title": "P95 Latency",
      "type": "gauge",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 12,
        "y": 0
      },
      "targets": [
        {
          "expr": "histogram_quantile(0.95, sum(rate(istio_request_duration_milliseconds_bucket{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (le))",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "ms",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 500,
                "color": "yellow"
              },
              {
                "value": 1000,
                "color": "red"
              }
            ]
          },
          "max": 2000
        }
      },
      "options": {
        "showThresholdLabels": true,
        "showThresholdMarkers": true
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 3,
      "title": "Error Rate",
      "type": "stat",
      "gridPos": {
        "h": 8,
        "w": 6,
        "x": 18,
        "y": 0
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_code=~\"5..\"}[5m])) / sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) * 100",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "percent",
          "thresholds": {
            "mode": "absolute",
            "steps": [
              {
                "value": 0,
                "color": "green"
              },
              {
                "value": 1,
                "color": "yellow"
              },
              {
                "value": 5,
                "color": "red"
              }
            ]
          }
        }
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 4,
      "title": "Request by Source",
      "type": "table",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"destination\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\"}[5m])) by (source_workload, source_workload_namespace, response_code)",
          "format": "table",
          "instant": true,
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "transformations": [
        {
          "id": "organize",
          "options": {
            "excludeByName": {
              "Time": true
            },
            "indexByName": {
              "source_workload": 0,
              "response_code": 1,
              "Value": 2
            },
            "renameByName": {
              "source_workload": "Source",
              "response_code": "Code",
              "Value": "RPS"
            }
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    },
    {
      "id": 5,
      "title": "Upstream Overflow and Retry Exhaustion",
      "type": "timeseries",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 12,
        "y": 8
      },
      "targets": [
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*UO.*\"}[5m]))",
          "legendFormat": "Upstream overflow",
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        },
        {
          "expr": "sum(rate(istio_requests_total{reporter=\"source\",destination_service_namespace=\"$namespace\",destination_service_name=\"$service\", response_flags=~\".*URX.*\"}[5m]))",
          "legendFormat": "Retry/connect attempts exhausted",
          "refId": "B",
          "datasource": {
            "type": "prometheus",
            "uid": "prometheus"
          }
        }
      ],
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      }
    }
  ],
  "templating": {
    "list": [
      {
        "name": "namespace",
        "type": "query",
        "query": "label_values(istio_requests_total, destination_service_namespace)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {
          "selected": true,
          "text": "default",
          "value": "default"
        },
        "multi": false
      },
      {
        "name": "service",
        "type": "query",
        "query": "label_values(istio_requests_total{destination_service_namespace=\"$namespace\"}, destination_service_name)",
        "datasource": {
          "type": "prometheus",
          "uid": "prometheus"
        },
        "current": {},
        "multi": false
      }
    ]
  },
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "30s",
  "uid": "custom-istio-service"
}
```

### Aprovisionamiento de paneles desde archivos

Guarde el objeto JSON completo anterior como `custom-istio-service.json`. No incluya puntos suspensivos ni una envoltura de la API HTTP `{ "dashboard": ... }` en un archivo de panel aprovisionado.

```bash
kubectl create configmap grafana-dashboard-custom-istio \
  --from-file=custom-istio-service.json -n observability \
  --dry-run=client -o yaml | kubectl apply -f -
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-istio-provider
  namespace: observability
data:
  istio.yaml: |
    apiVersion: 1
    providers:
    - name: istio
      orgId: 1
      folder: Istio
      type: file
      disableDeletion: false
      editable: false
      options:
        path: /var/lib/grafana/istio-dashboards
```

Combine estos montajes con el Deployment o los valores de Helm existentes de Grafana, conservando su imagen, credenciales, almacenamiento, sondas y otros contenedores. El nombre del contenedor debe coincidir con el Deployment real. El proveedor montado con `subPath` requiere un reinicio controlado del Pod cuando cambia ese archivo del proveedor. Si usa un sidecar de paneles ya configurado, siga los ajustes de su chart; una etiqueta `grafana_dashboard` por sí sola no instala ni configura un cargador.

```yaml
spec:
  template:
    spec:
      containers:
      - name: grafana
        volumeMounts:
        - name: istio-dashboards
          mountPath: /var/lib/grafana/istio-dashboards
          readOnly: true
        - name: istio-provider
          mountPath: /etc/grafana/provisioning/dashboards/istio.yaml
          subPath: istio.yaml
          readOnly: true
      volumes:
      - name: istio-dashboards
        configMap:
          name: grafana-dashboard-custom-istio
      - name: istio-provider
        configMap:
          name: grafana-istio-provider
```

## Integración de paneles

### Enlaces de Kiali → Grafana y trazas

Estos son fragmentos opcionales de Kiali CR que se pueden combinar con el ejemplo anterior. `internal_url` debe ser accesible desde el servidor de Kiali; `external_url` debe ser accesible desde el navegador del usuario. Kiali debe autenticarse en la API de Grafana y encontrar los nombres exactos de los paneles. Configure las credenciales mediante las referencias a Secret admitidas por Kiali y confíe en la CA privada cuando corresponda; este fragmento no crea credenciales ni un endpoint público.

```yaml
spec:
  external_services:
    grafana:
      enabled: true
      internal_url: http://grafana.observability.svc.cluster.local:3000
      external_url: https://grafana.example.com
      datasource_uid: prometheus
      dashboards:
      - name: Istio Service Dashboard
        variables:
          datasource: var-datasource
          service: var-service
      - name: Istio Workload Dashboard
        variables:
          datasource: var-datasource
          namespace: var-namespace
          workload: var-workload
```

Para el endpoint de consulta HTTP de Jaeger del capítulo de trazas, la configuración actual debe estar bajo `external_services.tracing`, con `use_grpc: false` para el puerto 16686. Valide la compatibilidad del backend/API y la autenticación antes de habilitarla; la inyección de OAuth2 solo se admite con transporte HTTP. La integración con Jaeger y Tempo es opcional y requiere configuraciones separadas. Los paneles personalizados de Kiali tienen su propio esquema; no se puede insertar JSON de Grafana como una lista `external_services.custom_dashboards`.

```yaml
spec:
  external_services:
    tracing:
      enabled: true
      provider: jaeger
      internal_url: http://jaeger-query.observability.svc.cluster.local:16686
      external_url: https://jaeger.example.com
      use_grpc: false
```

### Enlace de Grafana → Jaeger

Combine la asignación de exemplars con una fuente de datos de Prometheus existente. El nombre debe coincidir con una etiqueta de exemplar real (comúnmente `trace_id`) y `jaeger` debe ser un UID de fuente de datos existente; esto no genera exemplars.

```yaml
# Prometheus datasource configuration
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-datasources
data:
  prometheus.yaml: |
    apiVersion: 1
    datasources:
    - name: Prometheus
      type: prometheus
      jsonData:
        exemplarTraceIdDestinations:
        - datasourceUid: jaeger
          name: trace_id
```

### Integración de Loki → Tempo

Combine los siguientes campos con la fuente de datos de Loki existente. Requieren que exista el campo de registro real `trace_id`, que las trazas estén habilitadas y que la misma traza se conserve en Tempo; `request_id` no es un ID de traza.

```yaml
# Loki datasource configuration
apiVersion: 1
datasources:
- name: Loki
  type: loki
  jsonData:
    derivedFields:
    - datasourceUid: tempo
      matcherRegex: '"trace_id"\s*:\s*"([0-9a-fA-F]{32})"'
      name: TraceID
      url: '$${__value.raw}'
      urlDisplayLabel: 'View Trace'
```

## Prácticas recomendadas

### 1. Organización de los paneles

```
Grafana Folder Structure:
├── Istio/
│   ├── Overview/
│   │   ├── Istio Mesh Dashboard
│   │   └── Istio Control Plane Dashboard
│   ├── Services/
│   │   ├── Istio Service Dashboard
│   │   └── Custom Service Dashboards
│   ├── Workloads/
│   │   └── Istio Workload Dashboard
│   ├── Gateways/
│   │   └── Istio Gateway Dashboard
│   └── Logs/
│       ├── Loki Istio Dashboard (#14876)
│       └── Access Log Analysis
```

### 2. Uso de variables

Use variables coherentes en todos los paneles:

```json
{
  "templating": {
    "list": [
      {"name": "datasource", "type": "datasource"},
      {"name": "namespace", "type": "query"},
      {"name": "service", "type": "query"},
      {"name": "workload", "type": "query"},
      {"name": "interval", "type": "interval", "auto": true}
    ]
  }
}
```

### 3. Administración de alertas

- **Alertas por niveles**: Crítica (PagerDuty) → Advertencia (Slack) → Información (correo electrónico)
- **Agrupación de alertas**: agrupar por servicio y espacio de nombres
- **Reglas de silenciamiento**: silenciar las alertas durante el mantenimiento

### 4. Optimización del rendimiento

```ini
# Grafana configuration
[dashboards]
min_refresh_interval = 10s

[panels]
disable_sanitize_html = false

[dataproxy]
timeout = 30
```

**Optimización de consultas**:
- Use reglas de grabación para precalcular las consultas que se usan con frecuencia
- Use `$__rate_interval` para los intervalos de tasa de Prometheus; `$__interval` controla el paso/agrupación de la consulta
- Use `rate()` para la tasa por segundo e `increase()` para los totales del intervalo; ambas funciones tienen en cuenta los reinicios del contador

### 5. Control de acceso

Estos ajustes deshabilitan el acceso anónimo y el registro, y asignan el rol Viewer predeterminado de la organización; no constituyen una política RBAC completa por recurso. Antes de exponer la implementación existente, configure la credencial de administrador mediante un Secret de Kubernetes y el mecanismo de secretos documentado por Grafana. Este ConfigMap por sí solo no establece una contraseña.

```yaml
# Grafana authentication and default organization role
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-config
data:
  grafana.ini: |
    [auth]
    disable_login_form = false

    [auth.anonymous]
    enabled = false

    [auth.basic]
    enabled = true

    [users]
    allow_sign_up = false
    auto_assign_org = true
    auto_assign_org_role = Viewer

    [security]
    admin_user = admin
```

### 6. Copia de seguridad y recuperación

Haga copias de seguridad de los archivos aprovisionados de paneles y fuentes de datos, y exporte los paneles administrados desde la interfaz usando la interfaz de usuario o la API admitida por Grafana. La recuperación completa también requiere la base de datos, la configuración y los complementos de Grafana, con un procedimiento de copia de seguridad coherente con la aplicación. No existe ningún comando `grafana-cli admin export-dashboard`.

Las instantáneas de Prometheus usan su API HTTP de administración, no `promtool tsdb snapshot`. La API debe habilitarse intencionalmente en un endpoint de mantenimiento protegido. Después de reenviar a localhost el Pod de Prometheus seleccionado, un ejemplo de mantenimiento es:

```bash
curl -fsS -X POST http://localhost:9090/api/v1/admin/tsdb/snapshot
```

La respuesta indica el directorio de la instantánea dentro del directorio de datos del servidor. Copie la instantánea completada al destino de copia de seguridad; una instantánea en el mismo disco no es una copia de seguridad independiente. Valide por separado la restauración, la retención y la recuperación de la escritura remota. No se ejecutó ninguna operación de copia de seguridad ni de implementación durante la auditoría de este documento.

## Referencias

### Documentación oficial
- [Documentación de Kiali](https://kiali.io/docs/)
- [Requisitos previos de Kiali y compatibilidad con Istio](https://kiali.io/docs/installation/installation-guide/prerequisites/) (consultado el 19-12-2026)
- [Observabilidad de Istio](https://istio.io/latest/docs/tasks/observability/)
- [Paneles de Grafana](https://grafana.com/grafana/dashboards/)
- [Prometheus Operator](https://prometheus-operator.dev/)

### Paneles de la comunidad
- [Grafana Loki Dashboard for Istio (#14876)](https://grafana.com/grafana/dashboards/14876)
- [Istio Workload Dashboard (#7630)](https://grafana.com/grafana/dashboards/7630)
- [Istio Performance Dashboard (#11829)](https://grafana.com/grafana/dashboards/11829)
- [Istio Wasm Extension Dashboard (#13277)](https://grafana.com/grafana/dashboards/13277)

### Material de referencia
- [Arquitectura de Kiali](https://kiali.io/docs/architecture/architecture/)
- [Prácticas recomendadas de Grafana](https://grafana.com/docs/grafana/latest/best-practices/)
- [Ejemplos de consultas de Prometheus](https://prometheus.io/docs/prometheus/latest/querying/examples/)
