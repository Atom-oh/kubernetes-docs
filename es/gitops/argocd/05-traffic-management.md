# Gestión del tráfico con ArgoCD

> **Revisado con**: Argo CD 3.5.2, Argo Rollouts 1.10.2, Helm chart 2.43.12 (Rollouts y el chart se actualizaron desde 1.10.0 y 2.43.6; los ejemplos no se volvieron a ejecutar)
> **Última actualización**: 19 de diciembre de 2026

## Tabla de contenido
- [Descripción general de Argo Rollouts](#argo-rollouts-overview)
- [Instalación](#installation)
- [Implementaciones blue-green](#blue-green-deployments)
- [Implementaciones canary](#canary-deployments)
- [Análisis y verificación](#analysis-and-verification)
- [Integración con Ingress](#ingress-integration)
- [Estrategias de reversión](#rollback-strategies)
- [Experimentos](#experiments)
- [Notificaciones](#notifications)

## Descripción general de Argo Rollouts

Argo Rollouts es un controlador de Kubernetes que ofrece capacidades avanzadas de implementación, incluidas las implementaciones blue-green, las implementaciones canary y las funciones de entrega progresiva.

### ¿Por qué Argo Rollouts?

Los Deployments de Kubernetes admiten RollingUpdate y Recreate, así como pausar y reanudar. La tabla compara el comportamiento de los controladores nativos; se pueden implementar otros patrones con controladores adicionales o varios Deployments:

| Función | Deployment de K8s | Argo Rollouts |
|---------|------------------|---------------|
| Actualización progresiva | Sí | Sí |
| Blue-Green | No | Sí |
| Canary | No | Sí |
| División del tráfico | No | Sí |
| Reversión automatizada | No | Sí |
| Análisis/verificación | No | Sí |
| Pausar/reanudar | Sí | Sí |
| Experimentos | No | Sí |

### Arquitectura

![El controlador de Argo Rollouts ejecuta estrategias blue-green, canary y de experimento, desplaza el tráfico mediante el controlador de ingress y la malla de servicios, y consulta a un proveedor de análisis cuyo resultado permite avanzar, abortar o pausar el rollout.](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-0.html)

## Instalación

### Instalar el controlador de Argo Rollouts

```bash
set -euo pipefail
ROLLOUTS_VERSION=v1.10.2
kubectl create namespace argo-rollouts --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side -n argo-rollouts \
  -f "https://github.com/argoproj/argo-rollouts/releases/download/${ROLLOUTS_VERSION}/install.yaml"
kubectl rollout status deployment/argo-rollouts -n argo-rollouts --timeout=180s
```

### Instalar el plugin de kubectl

```bash
set -euo pipefail
ROLLOUTS_VERSION=v1.10.2
case "$(uname -s)" in
  Linux) plugin_os=linux ;;
  Darwin) plugin_os=darwin ;;
  *) echo "Use the Windows release asset for Windows" >&2; exit 1 ;;
esac
case "$(uname -m)" in
  x86_64) plugin_arch=amd64 ;;
  aarch64|arm64) plugin_arch=arm64 ;;
  *) echo "Unsupported architecture" >&2; exit 1 ;;
esac
plugin_asset="kubectl-argo-rollouts-${plugin_os}-${plugin_arch}"
plugin_dir="$(mktemp -d)"
trap 'rm -rf "$plugin_dir"' EXIT
plugin_base="https://github.com/argoproj/argo-rollouts/releases/download/${ROLLOUTS_VERSION}"
curl --fail --location --retry 3 "$plugin_base/$plugin_asset" -o "$plugin_dir/$plugin_asset"
curl --fail --location --retry 3 "$plugin_base/argo-rollouts-checksums.txt" -o "$plugin_dir/checksums.txt"
awk -v artifact="$plugin_asset" '$2 == artifact { print }' "$plugin_dir/checksums.txt" > "$plugin_dir/selected.sha256"
test -s "$plugin_dir/selected.sha256"
(
  cd "$plugin_dir"
  if [ "$plugin_os" = darwin ]; then
    shasum -a 256 -c selected.sha256
  else
    sha256sum -c selected.sha256
  fi
)
install -d "$HOME/.local/bin"
install -m 0755 "$plugin_dir/$plugin_asset" "$HOME/.local/bin/kubectl-argo-rollouts"
export PATH="$HOME/.local/bin:$PATH"
kubectl argo rollouts version
```

### Instalar mediante Helm

Elige la instalación mediante manifiesto descrita arriba o Helm para gestionar la propiedad del controlador. Guarda estos ajustes como `rollouts-values.yaml`. `AWS_REGION` corresponde al **controlador de Rollouts** que consulta CloudWatch y se puede omitir si no se utiliza ese proveedor.

```yaml
controller:
  replicas: 2
  metrics:
    enabled: true
    serviceMonitor:
      enabled: false  # Enable after installing/configuring Prometheus Operator
  pdb:
    enabled: true
    minAvailable: 1
  extraEnv:
    - name: AWS_REGION
      value: ap-northeast-2

dashboard:
  enabled: false
```

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm upgrade --install argo-rollouts argo/argo-rollouts \
  --version 2.43.12 --namespace argo-rollouts --create-namespace \
  --values rollouts-values.yaml --wait --timeout 5m
```

Habilita ServiceMonitor solo después de configurar su CRD y los selectores de Prometheus. Un Dashboard compartido requiere una capa independiente de autenticación y autorización. El comando `dashboard` de la CLI 1.10.0 (no se volvió a comprobar en 1.10.2) se enlaza a todas las interfaces y utiliza los privilegios de tu kubeconfig; la URL de localhost que imprime no restringe el acceso.

### Acceso al Dashboard (instalación con Helm)

En instalaciones con Helm, habilita el Dashboard de solo lectura de tipo ClusterIP y reenvía el puerto a una dirección de loopback:

```bash
helm upgrade --install argo-rollouts argo/argo-rollouts \
  --version 2.43.12 --namespace argo-rollouts --create-namespace \
  --values rollouts-values.yaml \
  --set dashboard.enabled=true --set dashboard.readonly=true \
  --set dashboard.service.type=ClusterIP --set dashboard.ingress.enabled=false \
  --wait --timeout 5m
kubectl port-forward --address 127.0.0.1 -n argo-rollouts \
  service/argo-rollouts-dashboard 3100:3100
```

Abre `http://127.0.0.1:3100/rollouts`. El acceso compartido requiere un proxy independiente con autenticación y autorización.

## Implementaciones blue-green

Sustituye las imágenes de ejemplo `myapp`/registry, la cuenta y la etiqueta de ECR, y los nombres de las métricas por la configuración de tu aplicación. Prepara los namespaces, el acceso a las imágenes, las respuestas de readiness, la recopilación de métricas y los AnalysisTemplates; ejecuta cada escenario por separado. Una implementación inicial no tiene un ReplicaSet estable anterior. Implementa v1 correctamente y luego cambia la imagen a v2 en Git para observar un rollout.

Argo CD aplica desde Git la especificación del Rollout; el controlador independiente de Rollouts gestiona los ReplicaSets y el tráfico. Abortar y devolver el tráfico a la versión estable no revierte el commit de Git ni una migración de base de datos.

Blue-green conserva los ReplicaSets anterior y nuevo de un Rollout y luego cambia el selector del Service activo. No duplica todo un entorno de clúster. La propagación del plano de datos y el drenaje de conexiones requieren tiempo.

### Rollout blue-green básico

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  replicas: 5
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myregistry/myapp:v1.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 10
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
  strategy:
    blueGreen:
      activeService: myapp-active
      previewService: myapp-preview
      autoPromotionEnabled: false
      previewReplicaCount: 2
      prePromotionAnalysis:
        templates:
        - templateName: smoke-tests
        args:
        - name: service-name
          value: myapp-preview
      postPromotionAnalysis:
        templates:
        - templateName: success-rate
        args:
        - name: service-name
          value: myapp-active
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-active
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-preview
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
```

`previewReplicaCount` limita la capacidad de la vista previa; antes de la promoción, el nuevo ReplicaSet escala hasta `spec.replicas`. `autoPromotionSeconds` se ignora si `autoPromotionEnabled` es false. El ejemplo obligatorio de análisis previo a la promoción también omite `autoPromotionSeconds`, para mantenerlo separado del ejemplo de promoción automática basada en tiempo. Este ejemplo omite `scaleDownDelaySeconds` para que un plazo fijo de reducción de escala no cancele el análisis posterior a la promoción. El registro/eliminación de destinos de ALB y el drenaje de conexiones aún pueden provocar interrupciones; verifica el plano de datos real.

### Flujo blue-green

![Antes del cambio blue-green, el balanceador de carga envía el tráfico a Blue v1.0.0 mientras Green v2.0.0 espera como vista previa; después del cambio, el selector del Service activo pasa a Green v2.0.0 y la escala de Blue v1.0.0, la versión anterior, se reduce según los ajustes de análisis y demora.](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-1.html)

### Blue-green con promoción automática

```yaml
strategy:
  blueGreen:
    activeService: myapp-active
    previewService: myapp-preview
    autoPromotionEnabled: true
    autoPromotionSeconds: 60  # Wait 60s before auto-promoting
    previewReplicaCount: 3
```

## Implementaciones canary

`setWeight` cambia los pesos relativos del router cuando se configura `trafficRouting`. Sin un router, aproxima la proporción mediante el número de réplicas del ReplicaSet; no garantiza un porcentaje exacto de solicitudes. Con un router, la capacidad de las réplicas estables es independiente del peso del tráfico.

Una implementación canary desplaza gradualmente el tráfico a la nueva versión.

De forma predeterminada, las implementaciones canary que enrutan el tráfico conservan el 100 % de la capacidad estable, así que planifica conjuntamente la capacidad estable y la canary. `maxSurge` controla el cálculo de réplicas deseadas para una canary básica sin `trafficRouting`; no es un límite total de Pods en el modo con enrutamiento de tráfico. `maxUnavailable` aún puede limitar la reducción de escala del ReplicaSet anterior.

### Rollout canary básico

Este ejemplo requiere el plugin de Gateway API 0.17.0, la HTTPRoute `myapp-route`, un Gateway listo y los Services estable/canary correspondientes que se muestran más adelante. Comprueba que HTTPRoute tenga los estados Accepted y ResolvedRefs y verifica que el plano de datos esté listo.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp-canary
  namespace: myapp
spec:
  replicas: 10
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myregistry/myapp:v1.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
  strategy:
    canary:
      canaryService: myapp-canary
      stableService: myapp-stable
      trafficRouting:
        plugins:
          argoproj-labs/gatewayAPI:
            httpRoute: myapp-route
            namespace: myapp
      steps:
      - setWeight: 5
      - pause:
          duration: 2m
      - setWeight: 10
      - analysis:
          templates:
          - templateName: success-rate
          args:
          - name: service-name
            value: myapp-canary
      - setWeight: 25
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 75
      - analysis:
          templates:
          - templateName: success-rate
          - templateName: latency-check
          args:
          - name: service-name
            value: myapp-canary
      - setWeight: 100
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-stable
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-canary
  namespace: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 8080
```

### Explicación de los pasos de canary

| Tipo de paso | Descripción |
|-----------|-------------|
| `setWeight` | Establecer el porcentaje del tráfico dirigido a canary |
| `pause` | Esperar un tiempo o la aprobación manual |
| `analysis` | Ejecutar un AnalysisTemplate |
| `setCanaryScale` | Establecer el número de réplicas canary |
| `setHeaderRoute` | Enrutar según un encabezado (para routers de tráfico) |

### Canary con controles manuales

```yaml
strategy:
  canary:
    steps:
      - setWeight: 10
      - pause: {}  # Indefinite pause - requires manual promotion

      - setWeight: 50
      - pause: {duration: 10m}

      - setWeight: 100
```

Promocionar manualmente:

```bash
# Promote to next step
kubectl argo rollouts promote myapp-canary -n myapp

# Promote fully (skip remaining steps)
# Deliberate override only: skips remaining steps and analysis gates
# kubectl argo rollouts promote myapp-canary -n myapp --full
```

### Flujo de tráfico canary

![Diagrama que muestra solicitudes de clientes divididas en el balanceador de carga: el peso relativo 90 se dirige al Service estable con 10 Pods y el peso 10 al Service canary con 1 Pod, en el paso de ejemplo del 10 % y conforme a la política de capacidad predeterminada para el enrutamiento de tráfico.](../../.gitbook/assets/en-gitops-argocd-05-traffic-management-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-05-traffic-management-2.html)

## Análisis y verificación

Los AnalysisTemplates definen cómo verificar el estado de la implementación.

Las métricas `http_requests_total`/`http_request_duration_seconds_bucket` y las etiquetas `service`/`version` requieren instrumentación de la aplicación y configuración de scraping. Sustituye `prometheus.monitoring.svc.cluster.local:9090` por el Service real. Los umbrales y las ventanas son ilustrativos; define también los requisitos mínimos de tráfico y de SLO.

`failureLimit` cuenta las **mediciones fallidas** toleradas: se supera un valor de 3 con la cuarta medición fallida. Los errores del proveedor se gestionan con `consecutiveErrorLimit`, y los resultados indeterminados, con `inconclusiveLimit`. Las condiciones siguientes impiden que los valores ausentes, los vectores vacíos, NaN e Infinity superen el control. `count` es el número de mediciones, no el número de solicitudes HTTP; las ventanas de consulta superpuestas no son muestras independientes.

### Análisis de Prometheus

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: success-rate
    interval: 1m
    count: 5
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] >= 0.95
    failureLimit: 3
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (sum(rate(
            http_requests_total{
              service="{{args.service-name}}",
              status=~"2.."
            }[5m]
          )) or vector(0)) /
          sum(rate(
            http_requests_total{
              service="{{args.service-name}}"
            }[5m]
          ))
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] < 0.95
    inconclusiveLimit: 0
```

### Análisis de latencia

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: latency-check
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: p99-latency
    interval: 2m
    count: 3
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] <
      500
    failureLimit: 2
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          histogram_quantile(0.99,
            sum(rate(
              http_request_duration_seconds_bucket{
                service="{{args.service-name}}"
              }[5m]
            )) by (le)
          ) * 1000
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      500
    inconclusiveLimit: 0
```

### Análisis web (endpoint HTTP)

El Service debe devolver una respuesta HTTP correcta con el JSON `{"status":"OK"}`. `jsonPath` extrae la cadena de estado, así que compara el propio `result`, no `result.status`. Ajusta la condición al contrato real de la respuesta.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: smoke-tests
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: smoke-test
    interval: 30s
    count: 3
    successCondition: result == "OK"
    failureLimit: 1
    provider:
      web:
        url: http://{{ args.service-name }}.myapp.svc.cluster.local/health
        jsonPath: '{$.status}'
        timeoutSeconds: 10
    failureCondition: result != nil && result != "OK"
```

### Análisis de Datadog

Las fórmulas de Datadog v2 utilizan consultas independientes y campos de fórmula. Aprovisiona el Secret de datadog con `address`/`api-key`/`app-key` en el namespace de este AnalysisTemplate. `asFloat(default(result, -1))` distingue los datos ausentes de una tasa de errores válida igual a cero y evita pasar `nil` a funciones con tipos definidos.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: datadog-success-rate
  namespace: myapp
spec:
  args:
  - name: service-name
  metrics:
  - name: error-rate
    interval: 5m
    count: 3
    successCondition: |
      let rate = asFloat(default(result, -1));
      !isNaN(rate) && !isInf(rate) && rate >= 0 && rate <= 1 && rate < 0.05
    failureLimit: 2
    provider:
      datadog:
        apiVersion: v2
        interval: 5m
        aggregator: sum
        secretRef:
          name: datadog
          namespaced: true
        queries:
          a: sum:http.requests{service:{{args.service-name}},status:5xx}.as_count()
          b: sum:http.requests{service:{{args.service-name}}}.as_count()
        formula: a / b
    failureCondition: |
      let rate = asFloat(default(result, -1));
      !isNaN(rate) && !isInf(rate) && rate >= 0 && rate <= 1 && rate >= 0.05
    inconclusiveLimit: 0
```

### Análisis basado en un Job

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: integration-tests
  namespace: myapp
spec:
  args:
  - name: service-url
  metrics:
  - name: integration-tests
    provider:
      job:
        spec:
          backoffLimit: 1
          template:
            spec:
              restartPolicy: Never
              containers:
              - name: test-runner
                image: myregistry/integration-tests:v1.0.0
                env:
                - name: TARGET_URL
                  value: '{{args.service-url}}'
                command:
                - /bin/sh
                - -ec
                - exec npm run test:integration
              automountServiceAccountToken: false
          activeDeadlineSeconds: 300
```

### ClusterAnalysisTemplate

Comparte plantillas de análisis entre namespaces:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ClusterAnalysisTemplate
metadata:
  name: global-success-rate
spec:
  args:
  - name: service-name
  - name: namespace
  metrics:
  - name: success-rate
    interval: 1m
    count: 5
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] >= 0.95
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (sum(rate(
            http_requests_total{
              namespace="{{args.namespace}}",
              service="{{args.service-name}}",
              status=~"2.."
            }[5m]
          )) or vector(0)) /
          sum(rate(
            http_requests_total{
              namespace="{{args.namespace}}",
              service="{{args.service-name}}"
            }[5m]
          ))
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] <= 1 && result[0] < 0.95
    inconclusiveLimit: 0
```

## Integración con Ingress

Argo Rollouts admite proveedores de tráfico nativos y extensiones mediante plugins. Los proveedores que no tienen integración nativa, como Kong, se admiten mediante el **plugin de Gateway API**.

| Proveedor | Integración | Notas |
|---|---|---|
| NGINX Ingress | Nativa (`trafficRouting.nginx`) | Modifica directamente la anotación `canary-weight` |
| AWS ALB | Nativa (`trafficRouting.alb`) | El puerto del backend de Ingress debe ser `use-annotation`; consulta los [resultados de verificación](#verification-results-on-eks) |
| Istio | Nativa (`trafficRouting.istio`) | Modifica directamente VirtualService/DestinationRule |
| SMI | Nativa (`trafficRouting.smi`) | En la práctica, el proyecto SMI ya no se mantiene; no se recomienda adoptarlo en implementaciones nuevas |
| Ambassador, Apache APISIX, Traefik | Nativa | No se trata en este documento; consulta la [documentación oficial](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/) |
| **Kong** y otras implementaciones compatibles con Gateway API (kgateway, etc.) | **Plugin de Gateway API** (`trafficRouting.plugins`) | No existe un campo nativo `trafficRouting.kong` |

### NGINX Ingress (instalaciones existentes)

La comunidad retiró ingress-nginx en marzo de 2026; esto sirve como referencia de migración para instalaciones existentes. Los ejemplos nuevos utilizan la ruta de Gateway API. Cada ejemplo de enrutamiento requiere los Services estable/canary correspondientes en su namespace.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        nginx:
          stableIngress: myapp-ingress
          additionalIngressAnnotations:
            canary-by-header: X-Canary
            canary-by-header-value: 'true'
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp-ingress
  namespace: myapp
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  ingressClassName: nginx
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: myapp-stable
            port:
              number: 80
```

### Ingress de AWS ALB

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        alb:
          ingress: myapp-ingress
          rootService: myapp-root
          servicePort: 80
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp-ingress
  namespace: myapp
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/actions.myapp-root: |
      {
        "type": "forward",
        "forwardConfig": {
          "targetGroups": [
            {
              "serviceName": "myapp-stable",
              "servicePort": 80,
              "weight": 100
            },
            {
              "serviceName": "myapp-canary",
              "servicePort": 80,
              "weight": 0
            }
          ]
        }
      }
spec:
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: myapp-root
            port:
              name: use-annotation
  ingressClassName: alb
```

> **Comprobación de la configuración de ALB**: El `rootService` del Rollout (o `stableService` si se omite), el nombre de la anotación de acción y el nombre del backend de Ingress deben coincidir. El puerto de backend `name: use-annotation` selecciona la acción ponderada. En cambio, un puerto numérico selecciona un backend de Service normal; según el Service, la reconciliación puede fallar o generar un enrutamiento distinto. Comprueba los eventos del controlador y el ForwardConfig real con `aws elbv2 describe-rules`.

### División del tráfico con Istio

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        istio:
          virtualService:
            name: myapp-vsvc
            routes:
            - primary
      steps:
      - setWeight: 10
      - pause:
          duration: 5m
      - setWeight: 50
      - pause:
          duration: 5m
      - setWeight: 100
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myregistry/myapp:v2.0.0
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 512Mi
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: myapp-vsvc
  namespace: myapp
spec:
  hosts:
  - myapp.example.com
  gateways:
  - myapp-gateway
  http:
  - name: primary
    route:
    - destination:
        host: myapp-stable
        port:
          number: 80
      weight: 100
    - destination:
        host: myapp-canary
        port:
          number: 80
      weight: 0
```

### Plugin de Gateway API (HTTPRoute)

Las rutas de Gateway API para Kong, kgateway y otras implementaciones compatibles utilizan el [plugin de Gateway API](https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi), mantenido por argoproj-labs. Traefik también dispone de una integración nativa con TraefikService; su ruta de Gateway API puede usar este plugin. Este capítulo utiliza el plugin 0.17.0, publicado el 1 de septiembre de 2026. El plugin actualiza los pesos del backend de HTTPRoute. Otros tipos de Route y el enrutamiento por encabezado dependen de los CRD instalados y de las capacidades de la implementación; verifica el estado de la ruta y la distribución real de solicitudes.

El binario siguiente está dirigido al **nodo Linux amd64 que ejecuta el Pod del controlador**. En arm64, usa `gatewayapi-plugin-linux-arm64` y SHA256 `5221279f7bf2c9b2c0ff6ed7ff12718ecce1d4892f1ff5e5224bb723cfd0fd92`. En Helm, gestiona las mismas entradas en `controller.trafficRouterPlugins`. En instalaciones con manifiestos, combina la configuración con los datos existentes de ConfigMap y reinicia el controlador. El Role mostrado limita las actualizaciones de pesos de HTTPRoute a un namespace; los otros tipos de Route y la creación de rutas por encabezado requieren una revisión adicional de permisos.

Instala el plugin registrándolo en el ConfigMap `argo-rollouts-config` para que el controlador descargue el binario al iniciarse:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-rollouts-config
  namespace: argo-rollouts
data:
  trafficRouterPlugins: |
    - name: argoproj-labs/gatewayAPI
      location: https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi/releases/download/v0.17.0/gatewayapi-plugin-linux-amd64
      sha256: 1904ca787d33107c140521899d61fff030ee75d99908bd175fca5a4647759061
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argo-rollouts-gateway-api-plugin
  namespace: myapp
rules:
- apiGroups:
  - ''
  resources:
  - services
  verbs:
  - get
- apiGroups:
  - gateway.networking.k8s.io
  resources:
  - httproutes
  verbs:
  - get
  - list
  - update
  - patch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argo-rollouts-gateway-api-plugin
  namespace: myapp
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argo-rollouts-gateway-api-plugin
subjects:
- kind: ServiceAccount
  name: argo-rollouts
  namespace: argo-rollouts
```

El Rollout hace referencia a HTTPRoute mediante `trafficRouting.plugins`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
  namespace: myapp
spec:
  replicas: 5
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: app
        image: myapp:v2.0.0
        ports:
        - containerPort: 8080
  strategy:
    canary:
      stableService: myapp-stable
      canaryService: myapp-canary
      trafficRouting:
        plugins:
          argoproj-labs/gatewayAPI:
            httpRoute: myapp-route
            namespace: myapp
      steps:
      - setWeight: 20
      - pause:
          duration: 1m
      - setWeight: 50
      - pause:
          duration: 1m
      - setWeight: 100
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: myapp-route
  namespace: myapp
spec:
  parentRefs:
  - name: myapp-gateway
  rules:
  - backendRefs:
    - name: myapp-stable
      kind: Service
      port: 80
      weight: 100
    - name: myapp-canary
      kind: Service
      port: 80
      weight: 0
```

En cada paso `setWeight`, el plugin actualiza directamente estos dos valores de `backendRefs[].weight`.

### Kong (mediante el plugin de Gateway API)

El Kong Ingress Controller (KIC) no tiene integración nativa con Argo Rollouts; utiliza el plugin de Gateway API descrito arriba. La configuración siguiente corresponde a KIC independiente que gestiona un plano de datos de Kong Gateway existente sin Kong Operator. Esa configuración utiliza la anotación de no administrado; los Gateways administrados por Kong Operator tienen un ciclo de vida distinto:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: kong
  annotations:
    konghq.com/gatewayclass-unmanaged: "true"   # required: without it the Gateway stays stuck on "Waiting for controller"
spec:
  controllerName: konghq.com/kic-gateway-controller   # note: different from KIC's IngressClass controller string
```

A partir de aquí, aplica la misma configuración del [plugin de Gateway API](#gateway-api-plugin-httproute) indicada arriba; el YAML de Rollout y HTTPRoute es idéntico.

### Resultados de verificación en EKS

El documento anterior informaba de estos resultados con EKS 1.36, Rollouts 1.9.0, AWS Load Balancer Controller 3.2.1, Istio 1.30, KIC 3.5 y el plugin 0.16.0. No se adjuntaron registros sin procesar, recuentos de solicitudes, duración de las mediciones ni manifiestos ejecutados, por lo que esta revisión estática no pudo reproducir el informe. Son observaciones históricas, no resultados nuevos de 1.10.0/0.17.0 ni garantías de transiciones instantáneas y sin tiempo de inactividad.

| Proveedor | Qué se comprobó | Resultado |
|---|---|---|
| NGINX | Transición de la anotación `canary-weight` de 20→50→100 % | ✅ Confirmado: la proporción del tráfico observado con curl coincidió con el valor de la anotación |
| Istio | Transición del peso de VirtualService de 20→50→100 % y reversión inmediata a 0 % al ejecutar `abort` | ✅ Confirmado: la proporción observada con curl coincidió con el peso y, justo después de abortar, el tráfico volvió a la versión estable anterior |
| AWS ALB | Transición del peso de reenvío de la regla del listener, contrastada con el estado real de AWS mediante `aws elbv2 describe-rules` | ✅ Confirmado (pero requiere la [salvedad de `use-annotation`](#aws-alb-ingress) indicada arriba) |
| Kong (plugin de Gateway API) | Transición de `HTTPRoute.backendRefs[].weight` y tráfico real a través del plano de datos de Kong | ✅ Confirmado, aunque es fácil equivocarse con la anotación `gatewayclass-unmanaged` y el `controllerName` exacto (consulta lo anterior) |

Cuando Argo CD gestiona recursos de enrutamiento, revisa las exclusiones de diferencias específicas para los campos administrados por Rollouts: la anotación de acción de ALB correspondiente, los pesos de las rutas de Istio, los pesos de backend de HTTPRoute y el selector `rollouts-pod-template-hash` de Service. Evita ignorar especificaciones o administradores completos. Mantener los valores durante la sincronización también requiere `RespectIgnoreDifferences=true` y está sujeto a su limitación para recursos existentes.

## Estrategias de reversión

### Reversión automática si falla el análisis

```yaml
strategy:
  canary:
    steps:
      - setWeight: 10
      - analysis:
          templates:
            - templateName: success-rate
          args:
            - name: service-name
              value: myapp-canary
    # Analysis failure automatically triggers rollback
```

### Reversión manual

```bash
# Abort current rollout and rollback
kubectl argo rollouts abort myapp -n myapp

# Undo to previous version
kubectl argo rollouts undo myapp -n myapp

# Undo to specific revision
kubectl argo rollouts undo myapp -n myapp --to-revision=2
```

Abort devuelve el tráfico a la versión estable, pero deja sin cambios la plantilla deseada del Pod. `undo` cambia la plantilla activa del Pod; una carga de trabajo administrada por Argo CD también requiere un cambio de Git revisado para que la autorreparación no restablezca la revisión defectuosa. Ninguna de las dos operaciones revierte los efectos en la base de datos. Un análisis no concluyente se pausa para permitir una investigación; no equivale a Failed/Error.

### Configuración de reversión

Este es un fragmento de especificación para un Rollout existente con `trafficRouting`. `dynamicStableScale` reduce la capacidad estable y puede requerir que se vuelva a escalar tras un abort; intercambia capacidad de recuperación por consumo de recursos. Los bloques de análisis en línea se aplican solo a este paso, mientras que el análisis en segundo plano se configura en `strategy.canary.analysis`.

```yaml
spec:
  strategy:
    canary:
      abortScaleDownDelaySeconds: 30
      dynamicStableScale: true
      steps:
      - setWeight: 10
      - analysis:
          templates:
          - templateName: success-rate
          args:
          - name: service-name
            value: myapp-canary
```

## Experimentos

En 1.10.0, si todos los análisis con `requiredForCompletion: true` tienen éxito, el Experiment puede finalizar antes de `duration`. No consideres que `duration` sea un período mínimo de validación. Verifica explícitamente los selectores de Service/router para aislar el tráfico del experimento. Consulta el [análisis detallado](10-rollouts-experiment.md) para ver las transiciones de estado y los retrasos de limpieza.

Ejecuta pruebas A/B con varias versiones simultáneamente.

> Para conocer el comportamiento detallado (cadena de creación de recursos, reglas de nomenclatura, aislamiento del tráfico y veredictos de AnalysisRun), consulta el [análisis detallado de Rollouts Experiments](10-rollouts-experiment.md).

**Requisitos previos:** Un Experiment no genera tráfico de usuarios. Proporciona tráfico de prueba y scraping, y expón `rollouts-pod-template-hash` del Pod como la etiqueta de métrica `rollouts_pod_template_hash`. La comparación siguiente usa un aumento ilustrativo de un punto porcentual en la tasa de errores; no reemplaza las pruebas de significancia ni la validación de una muestra mínima. Los datos ausentes se mantienen como Inconclusive. `progressDeadlineSeconds` limita la disponibilidad del ReplicaSet; no establece una demora antes del análisis.

Crea el AnalysisTemplate de referencia en el mismo namespace:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: compare-analysis
  namespace: myapp
spec:
  args:
  - name: baseline-hash
  - name: canary-hash
  metrics:
  - name: canary-error-rate-increase
    interval: 30s
    count: 5
    failureLimit: 0
    inconclusiveLimit: 0
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] <=
      0.01
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >
      0.01
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}"}[5m]))
          -
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.baseline-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.baseline-hash }}"}[5m]))
  - name: canary-absolute-error-rate
    interval: 30s
    count: 5
    failureLimit: 0
    inconclusiveLimit: 0
    successCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0 && result[0] < 0.05
    failureCondition: result != nil && len(result) == 1 && !isNaN(result[0]) && !isInf(result[0]) && result[0] >=
      0.05
    provider:
      prometheus:
        address: http://prometheus.monitoring.svc.cluster.local:9090
        query: |
          (
            sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}",status=~"5.."}[5m]))
            or vector(0)
          ) / sum(rate(http_requests_total{rollouts_pod_template_hash="{{ args.canary-hash }}"}[5m]))
```

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Experiment
metadata:
  name: myapp-experiment
  namespace: myapp
spec:
  duration: 1h
  progressDeadlineSeconds: 300
  templates:
  - name: baseline
    replicas: 2
    selector:
      matchLabels:
        app: myapp-experiment
        variant: baseline
    template:
      metadata:
        labels:
          app: myapp-experiment
          variant: baseline
      spec:
        containers:
        - name: myapp
          image: myregistry/myapp:v1.0.0
          ports:
          - containerPort: 8080
  - name: canary
    replicas: 2
    selector:
      matchLabels:
        app: myapp-experiment
        variant: canary
    template:
      metadata:
        labels:
          app: myapp-experiment
          variant: canary
      spec:
        containers:
        - name: myapp
          image: myregistry/myapp:v2.0.0
          ports:
          - containerPort: 8080
  analyses:
  - name: compare-metrics
    templateName: compare-analysis
    args:
    - name: baseline-hash
      value: '{{templates.baseline.podTemplateHash}}'
    - name: canary-hash
      value: '{{templates.canary.podTemplateHash}}'
    requiredForCompletion: true
```

## Notificaciones

Integra los eventos de Rollout con los sistemas de notificación.

### Configurar notificaciones en un Rollout existente

Lo siguiente es un fragmento de metadatos que se debe combinar con un Rollout existente, no un manifiesto de recurso completo.

```yaml
metadata:
  annotations:
    notifications.argoproj.io/subscribe.on-rollout-completed.slack: deployments
    notifications.argoproj.io/subscribe.on-rollout-aborted.slack: deployments
    notifications.argoproj.io/subscribe.on-analysis-run-failed.slack: alerts
```

### Activadores y plantillas de notificación

Configura `argo-rollouts-notification-secret` en el namespace del controlador con `slack-token` mediante tu proceso de gestión de secretos. Los eventos de Rollout integrados seleccionan estos nombres de activadores; Degraded por sí solo no demuestra que se haya abortado un rollout. Configura todos los activadores y plantillas referenciados, incluido el fallo del análisis.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-rollouts-notification-configmap
  namespace: argo-rollouts
data:
  service.slack: |
    token: $slack-token
  trigger.on-rollout-completed: |
    - send: [rollout-completed]
  trigger.on-rollout-aborted: |
    - send: [rollout-aborted]
  template.rollout-completed: |
    message: |
      Rollout {{.rollout.metadata.name}} completed successfully!
      Revision: {{.rollout.status.currentPodHash}}
      Image: {{(index .rollout.spec.template.spec.containers 0).image}}
  template.rollout-aborted: |
    message: |
      Rollout {{.rollout.metadata.name}} was aborted!
      Reason: {{.rollout.status.message}}
  trigger.on-analysis-run-failed: |
    - send: [analysis-run-failed]
  template.analysis-run-failed: |
    message: |
      Analysis failed for Rollout {{.rollout.metadata.name}}. Inspect its AnalysisRun.
```

## Referencias

- [Argo Rollouts 1.10.2](https://github.com/argoproj/argo-rollouts/releases/tag/v1.10.2)
- [Semántica del análisis](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/docs/features/analysis.md)
- [Umbrales del controlador de análisis](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/analysis/analysis.go)
- [Implementación del proveedor de CloudWatch](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/metricproviders/cloudwatch/cloudwatch.go)
- [Plugin de Gateway API 0.17.0](https://github.com/argoproj-labs/rollouts-plugin-trafficrouter-gatewayapi/releases/tag/v0.17.0)

## Cuestionario

Para comprobar lo que has aprendido, prueba el [cuestionario de gestión del tráfico con ArgoCD](../../quizzes/gitops/argocd/05-traffic-management-quiz.md).
