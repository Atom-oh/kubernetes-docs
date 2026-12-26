# Prácticas recomendadas de Istio

Este documento abarca las prácticas recomendadas y las recomendaciones para operar Istio correctamente en entornos de producción.

## Índice

1. [Optimización del rendimiento](#performance-optimization)
2. [Fortalecimiento de la seguridad](#security-hardening)
3. [Guía de operaciones](#operations-guide)
4. [Supervisión y observabilidad](#monitoring-and-observability)
5. [Lista de verificación para producción](#production-checklist)

Revisado para Istio 1.31 el 11 de septiembre de 2026. El ejemplo de actualización canaria se cambió de 1.31.6 a 1.32.2 el 19 de diciembre de 2026 y no se volvió a ejecutar. Los fragmentos de `IstioOperator` son entradas para `istioctl install -f`, no recursos de Kubernetes que deban aplicarse con kubectl. Intégrelos en la configuración de instalación existente; para Helm, use valores equivalentes del chart. La mayoría de los ejemplos describen sidecars; para el modo ambient, use políticas de waypoint/Gateway API. Los ajustes de recursos y las duraciones de los despliegues son puntos de partida que deben validarse bajo carga.

## Optimización del rendimiento

### 1. Optimización de recursos del plano de control

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  components:
    pilot:
      k8s:
        resources:
          requests:
            cpu: 500m
            memory: 2Gi
          limits:
            cpu: 1000m
            memory: 4Gi
        hpaSpec:
          minReplicas: 2
          maxReplicas: 5
          metrics:
          - type: Resource
            resource:
              name: cpu
              target:
                type: Utilization
                averageUtilization: 80
```

**Recomendaciones**:
- Istiod debería tener al menos 2 réplicas
- CPU: ajuste en función del tamaño del clúster
- Memoria: mida la cantidad de servicios/proxies, el tamaño de la configuración y la frecuencia de actualización; no existe una fórmula fija por servicio

### 2. Optimización de recursos del plano de datos

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: myapp
  labels:
    sidecar.istio.io/inject: "true"
  annotations:
    # Sidecar resource optimization
    sidecar.istio.io/proxyCPU: "100m"
    sidecar.istio.io/proxyMemory: "128Mi"
    sidecar.istio.io/proxyCPULimit: "200m"
    sidecar.istio.io/proxyMemoryLimit: "256Mi"
spec:
  containers:
  - name: myapp
    image: myapp:latest
```

**Recomendaciones**:
- Cargas de trabajo normales: CPU 100m, memoria 128Mi
- Cargas de trabajo con mucho tráfico: CPU 500m, memoria 512Mi
- Concurrencia del sidecar: normalmente, déjela sin definir para que Istio derive los hilos de trabajo de las solicitudes y los límites de CPU

### 3. Optimización del grupo de conexiones

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: optimized-pool
spec:
  host: myapp
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
        connectTimeout: 30ms
      http:
        http1MaxPendingRequests: 50
        http2MaxRequests: 100
        maxRequestsPerConnection: 0
        idleTimeout: 300s
```

**Recomendaciones**:
- `maxConnections`: tenga en cuenta las conexiones simultáneas de la carga de trabajo
- `maxRequestsPerConnection`: 0 significa ilimitado; los valores pequeños aumentan la rotación de conexiones y los protocolos de enlace TLS
- `idleTimeout`: auméntelo si se necesitan conexiones de larga duración

### 4. Balanceo de carga por localidad

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: locality-lb
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            "us-east-1/us-east-1a/*": 80  # Same AZ priority
            "us-east-1/us-east-1b/*": 20
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 5s
      baseEjectionTime: 30s
```

**Ventajas**:
- Posible reducción del tráfico entre zonas de disponibilidad; el ahorro depende de la distribución del tráfico y de la facturación
- Menor latencia de red
- Valide la conmutación por error mediante la detección de valores atípicos y la disponibilidad de capacidad saludable en otras zonas

### 5. Limitación del ámbito del sidecar

```yaml
apiVersion: networking.istio.io/v1
kind: Sidecar
metadata:
  name: default
  namespace: default
spec:
  egress:
  - hosts:
    - "default/*"
    - "istio-system/*"
```

**Ventajas**:
- Menor tamaño de la configuración de Envoy
- Menor uso de memoria
- Propagación de la configuración más rápida

## Fortalecimiento de la seguridad

### 1. Aplicar mTLS estricta

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: istio-system
spec:
  mtls:
    mode: STRICT  # STRICT recommended for production
```

**Lista de verificación**:
- Aplique mTLS STRICT a todos los servicios
- Use PERMISSIVE solo durante los periodos de migración
- PeerAuthentication controla mTLS entrante de las cargas de trabajo. Configure HTTPS/TLS externo en ServiceEntry y, cuando sea necesario, en DestinationRule; no deshabilite mTLS de la malla de forma global.

### 2. Política de autorización

```yaml
# Deny by default
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: deny-all
  namespace: default
spec: {}  # Deny all requests
---
# Allow specific
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-frontend
  namespace: default
spec:
  selector:
    matchLabels:
      app: backend
  action: ALLOW
  rules:
  - from:
    - source:
        principals: ["cluster.local/ns/default/sa/frontend"]
```

**Prácticas recomendadas**:
- Use una política que deniegue por defecto
- Aplique el principio de privilegio mínimo
- Autenticación basada en Service Account
- Aislamiento de espacios de nombres

### 3. Control del tráfico de salida

```yaml
# Detect unregistered destinations; not an egress firewall
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    outboundTrafficPolicy:
      mode: REGISTRY_ONLY  # Known Kubernetes services and ServiceEntries
```

Aplique este ServiceEntry por separado con kubectl. Imponga el aislamiento del tráfico de salida mediante controles de red; REGISTRY_ONLY no es un límite de seguridad.

```yaml
# Allowed external services
apiVersion: networking.istio.io/v1
kind: ServiceEntry
metadata:
  name: external-api
spec:
  hosts:
  - api.external.com
  ports:
  - number: 443
    name: https
    protocol: HTTPS
  location: MESH_EXTERNAL
  resolution: DNS
```

### 4. Autenticación JWT

```yaml
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: jwt-auth
spec:
  selector:
    matchLabels:
      app: api-service
  jwtRules:
  - issuer: "https://auth.example.com"
    jwksUri: "https://auth.example.com/.well-known/jwks.json"
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: require-jwt
spec:
  selector:
    matchLabels:
      app: api-service
  action: ALLOW
  rules:
  - when:
    - key: request.auth.claims[iss]
      values: ["https://auth.example.com"]
```

## Guía de operaciones

### 1. Estrategia de despliegue

#### Adopción gradual de Istio

![Flujo de la ruta de adopción por fases de Istio: comienza con la inyección de sidecars solo para observabilidad, continúa con mTLS en modo PERMISSIVE y luego STRICT, sigue con funciones avanzadas de gestión del tráfico y termina con la adopción completa.](../../.gitbook/assets/en-service-mesh-istio-best-practices-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-best-practices-0.html)

**Fase 1: Observabilidad (1-2 semanas)**
```bash
# Enable sidecar injection only
kubectl label namespace default istio-injection=enabled --overwrite
kubectl rollout restart deployment -n default

# Verify metrics, logs, traces
# Evaluate performance impact
```

**Fase 2: mTLS PERMISSIVE (1-2 semanas)**
```yaml
# Enable PERMISSIVE mode
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
spec:
  mtls:
    mode: PERMISSIVE
```

**Fase 3: mTLS STRICT (1 semana)**
```yaml
# Switch to STRICT mode
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
spec:
  mtls:
    mode: STRICT
```

**Fase 4: Funciones avanzadas (en curso)**
- Gestión del tráfico (canary, disyuntor)
- Política de autorización
- Limitación de la tasa

### 2. Estrategia de actualización

#### Actualización canaria

Use el binario de istioctl de destino 1.32.2 de la guía de instalación; definir un nombre de revisión no selecciona una versión de imagen. Este ejemplo actualiza desde 1.31.6, la última versión de parche de 1.31, porque 1.30 llegó al final de su vida útil el 17 de diciembre de 2026, conserva la configuración de instalación existente y requiere validar cada etapa. El perfil predeterminado puede actualizar los gateways in situ; planifique explícitamente su despliegue. Una instalación administrada con Helm debe seguir el flujo de actualización de Helm.

```bash
# 1. Install new version Control Plane
istioctl install --set revision=1-32-2 -f existing-install.yaml

# 2. Move test namespace
kubectl label namespace test istio-injection- istio.io/rev=1-32-2 --overwrite
kubectl rollout restart deployment -n test

# 3. Move production after verification
kubectl label namespace prod istio-injection- istio.io/rev=1-32-2 --overwrite
kubectl rollout restart deployment -n prod

# 4. Remove previous version
istioctl proxy-status
# Only after every proxy/gateway has migrated; substitute the actual old revision
istioctl uninstall --revision=1-31-6
```

### 3. Alta disponibilidad

```yaml
# Control Plane HA
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  components:
    pilot:
      k8s:
        hpaSpec:
          minReplicas: 3
          maxReplicas: 5
        affinity:
          podAntiAffinity:
            preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: istiod
                topologyKey: topology.kubernetes.io/zone
```

**Recomendaciones**:
- Istiod: mínimo de 3 réplicas
- Distribuya las réplicas uniformemente entre las zonas de disponibilidad
- Configure un PodDisruptionBudget

### 4. Copia de seguridad y recuperación

```bash
# Preserve the versioned installation input in source control
cp existing-install.yaml istio-install-backup.yaml
# Snapshot mesh configuration; this does not include Secrets or Gateway API resources
kubectl get virtualservices.networking.istio.io,destinationrules.networking.istio.io,gateways.networking.istio.io,serviceentries.networking.istio.io,sidecars.networking.istio.io,workloadentries.networking.istio.io,workloadgroups.networking.istio.io,peerauthentications.security.istio.io,requestauthentications.security.istio.io,authorizationpolicies.security.istio.io,telemetries.telemetry.istio.io -A -o yaml > istio-config-backup.yaml

# Restore the matching Istio version and CRDs first, then declarative resources
istioctl install -f istio-install-backup.yaml
kubectl apply -f istio-config-backup.yaml
```

Para instalaciones con Helm, conserve las versiones del chart y use `helm get values <release> -n <namespace> -o yaml` en su lugar. Haga copias de seguridad seguras de los Secrets de CA/TLS e incluya los recursos de Gateway API, EnvoyFilter o WasmPlugin que se utilicen. Vuelva a crear los espacios de nombres necesarios y revise las instantáneas generadas antes de restaurarlas.

## Supervisión y observabilidad

### 1. Señales doradas

```promql
# 1. Latency (P50, P95, P99)
histogram_quantile(0.95,
  sum(rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m])) by (le)
)

# 2. Traffic (Request count)
sum(rate(istio_requests_total{reporter="destination"}[5m]))

# 3. Errors (Error rate)
sum(rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
/
sum(rate(istio_requests_total{reporter="destination"}[5m]))

# 4. Saturation (Resource utilization)
sum(rate(container_cpu_usage_seconds_total{container="istio-proxy"}[5m]))
```

### 2. Supervisión del plano de control

```promql
# Pilot configuration push time
histogram_quantile(0.95, sum(rate(pilot_proxy_convergence_time_bucket[5m])) by (le))

# xDS connection count
pilot_xds

# Memory usage
process_resident_memory_bytes{job="istiod"}
```

### 3. Supervisión del plano de datos

Confirme que estas estadísticas de Envoy estén habilitadas en el selector de estadísticas del proxy. Las etiquetas de los trabajos de extracción dependen de la configuración; los ejemplos suponen `job="istiod"`. Una alerta `up` detecta la disponibilidad de la extracción, no todos los fallos de disponibilidad.

```promql
# Envoy connection count
envoy_cluster_upstream_cx_active

# Circuit Breaker open
envoy_cluster_circuit_breakers_default_rq_open

# Outlier Detection
envoy_cluster_outlier_detection_ejections_active
```

### 4. Reglas de alertas

```yaml
groups:
- name: istio
  rules:
  # High error rate
  - alert: HighErrorRate
    expr: |
      (sum(rate(istio_requests_total{reporter="destination",response_code=~"5.."}[5m]))
      /
      sum(rate(istio_requests_total{reporter="destination"}[5m]))) > 0.05
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "High error rate detected"

  # High latency
  - alert: HighLatency
    expr: |
      histogram_quantile(0.95,
        sum(rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m])) by (le)
      ) > 1000
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "High latency detected (P95 > 1s)"

  # Pilot not ready
  - alert: IstiodScrapeUnavailable
    expr: up{job="istiod"} == 0 or absent(up{job="istiod"})
    for: 5m
    labels:
      severity: critical
    annotations:
      summary: "Istiod scrape target is unavailable"
```

## Lista de verificación para producción

### Antes de la instalación

- [ ] Verifique la superposición de compatibilidad entre Istio/Kubernetes/EKS (ejemplo de 1.32: Istio 1.33–1.37 y soporte estándar de EKS 1.35–1.37, al 19 de diciembre de 2026)
- [ ] Seleccione la versión de Istio (se recomienda una versión estable)
- [ ] Calcule los requisitos de recursos
- [ ] Revise las políticas de red
- [ ] Establezca un plan de copia de seguridad y recuperación

### Instalación

- [ ] Use el perfil de producción
- [ ] Configure la alta disponibilidad del plano de control (réplicas >= 3)
- [ ] Establezca límites de recursos
- [ ] Configure un PodDisruptionBudget
- [ ] Prepare la pila de supervisión

### Seguridad

- [ ] Habilite el modo mTLS STRICT
- [ ] Aplique una política de autorización
- [ ] Controle el tráfico de salida
- [ ] Configure la autenticación JWT (si es necesario)
- [ ] Integre Network Policy

### Gestión del tráfico

- [ ] Configure VirtualService
- [ ] Configure DestinationRule
- [ ] Configure un disyuntor
- [ ] Configure reintentos/tiempos de espera
- [ ] Configure la limitación de la tasa

### Observabilidad

- [ ] Integre Prometheus
- [ ] Configure paneles de Grafana
- [ ] Configure el rastreo de Jaeger/Zipkin
- [ ] Instale Kiali
- [ ] Configure reglas de alertas

### Operaciones

- [ ] Establezca un plan de actualización
- [ ] Automatice las copias de seguridad
- [ ] Documentación
- [ ] Redacte una guía de guardia
- [ ] Prepare un manual de procedimientos

### Rendimiento

- [ ] Optimice los recursos del sidecar
- [ ] Ajuste el grupo de conexiones
- [ ] Configure el balanceo de carga por localidad
- [ ] Limite el ámbito del sidecar
- [ ] Realice pruebas de rendimiento

### Pruebas

- [ ] Pruebas funcionales
- [ ] Pruebas de rendimiento
- [ ] Pruebas de recuperación ante desastres
- [ ] Ingeniería del caos
- [ ] Pruebas de escenarios de actualización

## Antipatrones comunes

### Qué evitar

1. **Adoptar todo a la vez**
   ```
   Don't enable all Istio features on Day 1
   Do add features gradually (Observability -> Security -> Traffic Management)
   ```

2. **No establecer límites de recursos**
   ```yaml
   Don't leave Sidecar without resource limits
   Do set appropriate requests/limits
   ```

3. **Uso prolongado del modo PERMISSIVE**
   ```
   Don't keep using PERMISSIVE
   Do transition to STRICT quickly
   ```

4. **Abuso de las coincidencias comodín**
   ```yaml
   Don't: hosts: ["*"]  # All services
   Do: hosts: ["myapp.default.svc.cluster.local"]  # Explicit
   ```

5. **Desplegar sin supervisión**
   ```
   Don't deploy to production without checking metrics
   Do require Golden Signals monitoring
   ```

## Optimización de costos

- Compare las solicitudes de recursos medidas de los sidecars con ztunnel más la capacidad de waypoint que sea necesaria. La cantidad de Pod por sí sola no permite establecer un porcentaje fijo de ahorro.
- Mida los bytes transferidos entre zonas de disponibilidad y use los precios regionales actuales de AWS para la ruta real; las ponderaciones por localidad no se traducen directamente en una reducción universal de la facturación.
- Limite la configuración innecesaria del proxy y mida los cambios en el uso de memoria y el tiempo de propagación bajo una carga representativa.

## Referencias

### Documentación oficial
- [Prácticas recomendadas de Istio](https://istio.io/latest/docs/ops/best-practices/)
- [Rendimiento y escalabilidad](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/)
- [Prácticas recomendadas de seguridad](https://istio.io/latest/docs/ops/best-practices/security/)

### Comunidad
- [Comunidad de Istio](https://istio.io/latest/get-involved/)
- [Slack de Istio](https://slack.istio.io/)
- [Problemas de GitHub](https://github.com/istio/istio/issues)

### Recursos adicionales
- [Prácticas recomendadas para el despliegue de Istio](https://istio.io/latest/docs/ops/best-practices/deployment/)
- [Prácticas recomendadas para la gestión del tráfico de Istio](https://istio.io/latest/docs/ops/best-practices/traffic-management/)

- [Actualizaciones canarias](https://istio.io/latest/docs/setup/upgrade/canary/)
- [Opciones de IstioOperator](https://istio.io/latest/docs/reference/config/istio.operator.v1alpha1/)
- [Opciones globales de la malla](https://istio.io/latest/docs/reference/config/istio.mesh.v1alpha1/)
- [Definiciones de métricas xDS de Istio (1.32.2)](https://raw.githubusercontent.com/istio/istio/1.32.2/pilot/pkg/xds/monitoring.go) (consultado el 19-12-2026)
- [Conmutación por error por localidad](https://istio.io/latest/docs/tasks/traffic-management/locality-load-balancing/failover/)
- [Estadísticas de Envoy](https://istio.io/latest/docs/ops/configuration/telemetry/envoy-stats/)
- [Sidecar](https://istio.io/latest/docs/reference/config/networking/sidecar/)
- [Versiones compatibles](https://istio.io/latest/docs/releases/supported-releases/)
