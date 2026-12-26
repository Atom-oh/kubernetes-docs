# Instalación y configuración inicial de Istio

> **Última actualización**: 19 de diciembre de 2026 · Versión fijada para la instalación: Istio 1.32.2

Al 19 de diciembre de 2026, Istio 1.32.2 es la versión estable más reciente. Se publicó el 17 de diciembre de 2026 con las correcciones ISTIO-SECURITY-2026-011, e Istio 1.32.0 alcanzó disponibilidad general el 9 de noviembre de 2026. Los ejemplos de comandos que aparecen a continuación se actualizaron de la versión fijada 1.31.2 a la 1.32.2; se descargaron e inspeccionaron los archivos del chart 1.32.2, pero durante esta revisión no se renderizaron, por lo que debe renderizar e inspeccionar el chart seleccionado antes de aplicarlo.

Este documento explica cómo instalar y configurar inicialmente Istio en un clúster de Amazon EKS.

## Índice

1. [Requisitos previos](#prerequisites)
2. [Elección de un método de instalación](#choosing-an-installation-method)
3. [Instalación con istioctl](#installation-using-istioctl)
4. [Instalación con Helm](#installation-using-helm)
5. [Instalación declarativa con istioctl](#declarative-installation-with-istioctl)
6. [Perfiles de instalación](#installation-profiles)
7. [Verificación de la instalación](#installation-verification)
8. [Despliegue de una aplicación de ejemplo](#sample-application-deployment)
9. [Eliminación de Istio](#istio-removal)
10. [Solución de problemas](#troubleshooting)

## Requisitos previos

Antes de instalar Istio, deben cumplirse los siguientes requisitos:

### 1. Clúster de Amazon EKS

- **Versión de Kubernetes**: Elija una versión de clúster que esté dentro del rango admitido tanto por Istio 1.32 (1.33–1.37, según el anuncio de lanzamiento de Istio 1.32.0) como por Amazon EKS. Al 19 de diciembre de 2026, el soporte estándar de EKS abarca las versiones 1.35–1.37 y el soporte extendido, las versiones 1.32–1.34. Consulte tanto la [matriz de Istio](https://istio.io/latest/docs/releases/supported-releases/) como el [ciclo de vida de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html).
- **Tipo de nodo**: Mínimo de 2 nodos de trabajo (recomendado: 3 o más)
- **Tamaño del nodo**: Mínimo de 2 vCPU y 4 GB de RAM (recomendado: t3.medium o superior)

Estos ejemplos están dirigidos a nodos de trabajo Linux EC2. Fargate no puede ejecutar los DaemonSets ni las funciones de red privilegiadas que requieren estas rutas de instalación de Istio. EKS Auto Mode tiene un modelo distinto de redes y balanceo de carga administrados; valide sus requisitos previos por separado.

### 2. Instalación y configuración de kubectl

```bash
# Verify kubectl installation
kubectl version --client

# Verify EKS cluster connection
kubectl get nodes
```

### 3. Herramientas necesarias

- **AWS CLI**: 2.x o superior
- **eksctl**: (Opcional) Para administrar clústeres
- **Helm**: Una versión de Helm 3 o Helm 4 con soporte vigente (mínimo 3.6; consulte la guía oficial de instalación)

### 4. Recursos del clúster

Solicitudes ilustrativas para la planificación, no mínimos universales; ajuste el tamaño según la carga medida:
- **Plano de control**: 1 vCPU, 1,5 GB de RAM
- **Sidecar (por Pod)**: 0,1 vCPU, 128 MB de RAM

## Elección de un método de instalación

Elija una ruta de instalación admitida; no ejecute las instalaciones de istioctl y Helm en el mismo plano de control:

| Método | Ventajas | Desventajas | Caso de uso recomendado |
|------|------|------|---------------|
| **istioctl** | Sencillo y rápido; incluye funciones de validación | Requiere reconciliación explícita en la automatización | Desarrollo y producción |
| **Helm** | Compatible con GitOps; facilita la administración de versiones | La configuración puede ser compleja | Entornos de producción y canalizaciones CI/CD |

## Instalación con istioctl

istioctl es la herramienta oficial de línea de comandos de Istio y el método de instalación más sencillo.

### 1. Instalar istioctl

```bash
# Download the latest stable release (1.32.2)
curl -fsSL https://istio.io/downloadIstio | ISTIO_VERSION=1.32.2 sh -

# Add istioctl to PATH
cd istio-1.32.2
export PATH=$PWD/bin:$PATH

# Verify installation
istioctl version
```

### 2. Validación del clúster antes de la instalación

```bash
# Verify cluster meets Istio installation requirements
istioctl x precheck
```

### 3. Instalar Istio

```bash
# Install with default profile
istioctl install --set profile=default -y

# Check installation progress
kubectl get pods -n istio-system
```

### 4. Verificar la instalación

```bash
# Check Istio components
kubectl get all -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod
```

## Instalación con Helm

El archivo del chart istiod 1.32.2 no contiene un perfil de plataforma `eks` (`files/profile-platform-eks.yaml`; comprobado el 19 de diciembre de 2026). Los ejemplos de charts que siguen fijan la versión 1.32.2, pero durante esta revisión no se renderizó ese chart; inspeccione el chart seleccionado antes de instalarlo. Estos ejemplos omiten `global.platform=eks` en lugar de presuponer que existe un perfil y usan requisitos previos y ajustes del balanceador de carga específicos de EKS.

Helm es un administrador de paquetes de Kubernetes adecuado para flujos de trabajo de GitOps.

### 1. Añadir el repositorio de Helm

```bash
# Add Istio Helm repository
helm repo add istio https://blob.istio.io/istio-release/charts
helm repo update
```

### 2. Instalar istio-base

istio-base instala las CRD de Istio (definiciones de recursos personalizados).

```bash
# Create istio-system namespace
kubectl create namespace istio-system

# Install istio-base chart
helm install istio-base istio/base \
  -n istio-system \
  --set defaultRevision=default \
  --version 1.32.2
```

### 3. Instalar istiod

istiod es el plano de control de Istio.

```bash
# Install istiod chart
helm install istiod istio/istiod \
  -n istio-system \
  --version 1.32.2 \
  --wait
```

### 4. Instalar Istio Ingress Gateway (opcional)

```bash
# Verify the gateway namespace
kubectl get namespace istio-system

# Install Istio Ingress Gateway
helm install istio-ingressgateway istio/gateway \
  -n istio-system \
  --set labels.istio=ingressgateway \
  --set labels.app=istio-ingressgateway \
  --version 1.32.2 \
  --wait
```

### 5. Instalación personalizada con values.yaml

```yaml
# values.yaml
global:
  hub: docker.io/istio
  tag: 1.32.2

autoscaleEnabled: true
autoscaleMin: 2
autoscaleMax: 5
resources:
  requests:
    cpu: 500m
    memory: 2048Mi

meshConfig:
  accessLogFile: /dev/stdout
```

```bash
# Install using values.yaml file
helm upgrade --install istiod istio/istiod \
  -n istio-system \
  --version 1.32.2 \
  -f values.yaml \
  --wait
```

## Instalación declarativa con istioctl

El operador upstream dentro del clúster quedó obsoleto en la versión 1.23 y se eliminó en la 1.24. `istioctl operator init/remove` y la aplicación de un objeto IstioOperator al clúster ya no son métodos de instalación vigentes. [El formato de archivo IstioOperator sigue admitiéndose como entrada para istioctl](https://istio.io/latest/blog/2024/in-cluster-operator-deprecation-announcement/).

```yaml
# istio-operator.yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
metadata:
  name: istio-control-plane
  namespace: istio-system
spec:
  profile: default
  meshConfig:
    accessLogFile: /dev/stdout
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
```

```bash
istioctl install -f istio-operator.yaml
kubectl rollout status deployment/istiod -n istio-system
```

## Perfiles de instalación

Istio ofrece varios perfiles para distintos casos de uso.

### Perfiles disponibles

| Perfil | Descripción | Componentes | Uso recomendado |
|-------|------|----------|----------|
| **default** | Configuración predeterminada para despliegues de producción | istiod, ingress gateway | La mayoría de los entornos de producción |
| **demo** | Configuración de demostración; no incluye todas las funciones | istiod, ingress gateway, egress gateway, muestreo de trazas elevado | Desarrollo y demostraciones |
| **minimal** | Solo instala los componentes mínimos | Solo istiod | Entornos con recursos limitados |
| **remote** | Para un clúster remoto en un entorno multiclúster | - | Configuración multiclúster |
| **empty** | Sin configuración predeterminada | - | Configuración totalmente personalizada |
| **preview** | Incluye funciones experimentales | Varias funciones experimentales | Entornos de prueba |
| **ambient** | Malla L4 sin sidecars | istiod, CNI, ztunnel; los waypoints L7 se configuran por separado | Despliegues ambient |

La lista de componentes se aplica a istioctl. Con Helm, cada chart debe instalarse por separado; un perfil no instala otros charts.

### Consultar los perfiles

```bash
helm show values istio/istiod --version 1.32.2
istioctl manifest generate --set profile=default > default.yaml
istioctl manifest generate --set profile=demo > demo.yaml
diff -u default.yaml demo.yaml
```

### Instalación según el perfil

```bash
# Install with demo profile
istioctl install --set profile=demo -y

# Install with minimal profile
istioctl install --set profile=minimal -y
```

### Personalización de perfiles

```bash
# Modify specific settings based on profile
istioctl install --set profile=default \
  --set meshConfig.accessLogFile=/dev/stdout \
  --set components.pilot.k8s.resources.requests.memory=2Gi \
  -y
```

## Verificación de la instalación

### 1. Comprobar el plano de control

```bash
# Check all resources in istio-system namespace
kubectl get all -n istio-system

# Check istiod status
kubectl get deployment istiod -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod --tail=100
```

### 2. Comprobar la versión de Istio

```bash
# Control Plane version
istioctl version

# Or
kubectl get pods -n istio-system -o yaml | grep image:
```

### 3. Validar la configuración de Istio

```bash
# Check Istio installation status
kubectl rollout status deployment/istiod -n istio-system
istioctl proxy-status

# Analyze Istio configuration
istioctl analyze -A
```

### 4. Comprobar los webhooks

```bash
# Check MutatingWebhookConfiguration
kubectl get mutatingwebhookconfiguration

# Check ValidatingWebhookConfiguration
kubectl get validatingwebhookconfiguration
```

## Despliegue de una aplicación de ejemplo

Istio incluye una aplicación de ejemplo llamada Bookinfo.

Ejecute estos comandos desde el directorio extraído `istio-1.32.2` y seleccione el espacio de nombres predeterminado (`kubectl config set-context --current --namespace=default`). Si usa Helm, instale primero el gateway opcional indicado arriba. Para ejecutar los comandos del dashboard que aparecen más adelante, debe instalar por separado los complementos de telemetría.

### 1. Habilitar la inyección automática de sidecars para el espacio de nombres

```bash
# Add label to default namespace
kubectl label namespace default istio-injection=enabled --overwrite

# Verify label
kubectl get namespace -L istio-injection
```

Es necesario volver a crear los Pods existentes después de cambiar las etiquetas de inyección. Use un espacio de nombres que no tenga una etiqueta `istio.io/rev` ni una etiqueta ambient en conflicto.

### 2. Desplegar la aplicación Bookinfo

```bash
# Deploy Bookinfo application
kubectl apply -f samples/bookinfo/platform/kube/bookinfo.yaml

# Check pods (each pod should have 2 containers)
kubectl get pods

# Check services
kubectl get services
```

### 3. Verificar el acceso a la aplicación

```bash
# Test productpage service
kubectl exec "$(kubectl get pod -l app=ratings -o jsonpath='{.items[0].metadata.name}')" \
  -c ratings -- curl -sS productpage:9080/productpage | grep -o "<title>.*</title>"
```

### 4. Configurar el Ingress Gateway

```bash
# Create Bookinfo Gateway
cat <<'EOF' > bookinfo-gateway.yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: bookinfo-gateway
  namespace: default
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "*"
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: bookinfo
  namespace: default
spec:
  hosts:
  - "*"
  gateways:
  - bookinfo-gateway
  http:
  - route:
    - destination:
        host: productpage
        port:
          number: 9080
EOF
kubectl apply -f bookinfo-gateway.yaml

# Check Gateway
kubectl get gateway.networking.istio.io

# Check VirtualService
kubectl get virtualservice
```

### 5. Configurar el acceso externo

```bash
# Get Ingress Gateway External IP
export INGRESS_HOST=$(kubectl -n istio-system get service istio-ingressgateway \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')

export INGRESS_PORT=$(kubectl -n istio-system get service istio-ingressgateway \
  -o jsonpath='{.spec.ports[?(@.name=="http2")].port}')

export GATEWAY_URL=$INGRESS_HOST:$INGRESS_PORT

# Access application
echo "http://$GATEWAY_URL/productpage"

# Access in browser or verify with curl
curl -s "http://$GATEWAY_URL/productpage" | grep -o "<title>.*</title>"
```

## Eliminación de Istio

Estos comandos de limpieza son para un laboratorio desechable. La purga elimina recursos compartidos de la malla; antes de desinstalar una malla activa, elimine las cargas de trabajo con inyección o reinícielas sin inyección. La desinstalación con Helm conserva las CRD.

### Eliminación con istioctl

```bash
# Remove sample application
kubectl delete -f samples/bookinfo/platform/kube/bookinfo.yaml
kubectl delete -f bookinfo-gateway.yaml

# Remove Istio
istioctl uninstall --purge -y

# Remove istio-system namespace
kubectl delete namespace istio-system

# Remove Istio label
kubectl label namespace default istio-injection-
```

### Eliminación con Helm

```bash
# Remove Ingress Gateway
helm delete istio-ingressgateway -n istio-system

# Remove istiod
helm delete istiod -n istio-system

# Remove istio-base
helm delete istio-base -n istio-system

# Remove namespaces
kubectl delete namespace istio-system
```

## Solución de problemas

### Problemas comunes

#### 1. Error en la inyección automática de sidecars

**Síntoma**: No se inyecta el sidecar de Envoy en el Pod

**Solución**:
```bash
# Check namespace label
kubectl get namespace -L istio-injection

# Add label if missing
kubectl label namespace default istio-injection=enabled --overwrite

# Check Webhook
kubectl get mutatingwebhookconfiguration
```

#### 2. El Pod de istiod no se inicia

**Síntoma**: El Pod de istiod está en estado Pending o CrashLoopBackOff

**Solución**:
```bash
# Check pod status
kubectl get pods -n istio-system

# Check pod events
kubectl describe pod -n istio-system -l app=istiod

# Check logs
kubectl logs -n istio-system -l app=istiod

# Check resources
kubectl top nodes
kubectl describe nodes
```

#### 3. El Ingress Gateway no recibe una IP externa

**Síntoma**: El Service de tipo LoadBalancer está en estado Pending

**Solución**:
```bash
# Check service status
kubectl get svc -n istio-system istio-ingressgateway

# Check AWS Load Balancer Controller
kubectl get deployment -n kube-system aws-load-balancer-controller

# Check events
kubectl describe svc -n istio-system istio-ingressgateway
```

### Herramientas de depuración

#### istioctl analyze

```bash
# Analyze entire cluster
istioctl analyze -A

# Analyze specific namespace
istioctl analyze -n default
```

#### istioctl proxy-status

```bash
# Check all proxy status
istioctl proxy-status

# Check specific pod proxy status
istioctl proxy-status <POD_NAME>.<NAMESPACE>
```

#### istioctl dashboard

```bash
# Launch Kiali dashboard
istioctl dashboard kiali

# Launch Grafana dashboard
istioctl dashboard grafana

# Launch Prometheus dashboard
istioctl dashboard prometheus

# Envoy admin interface
istioctl dashboard envoy <POD_NAME>.<NAMESPACE>
```

### Recopilación de registros

```bash
# Control Plane logs
kubectl logs -n istio-system -l app=istiod

# Ingress Gateway logs
kubectl logs -n istio-system -l app=istio-ingressgateway

# Envoy logs for specific pod
kubectl logs <POD_NAME> -c istio-proxy

# Save all Istio-related logs to file
istioctl bug-report
```

## Pasos siguientes

¡La instalación de Istio ha finalizado! Consulte ahora los siguientes documentos para empezar a usar Istio:

1. **[Conceptos básicos](02-basic-concepts.md)**: Comprenda los conceptos básicos y la arquitectura de Istio
2. **[Administración del tráfico](traffic-management/README.md)**: Aprenda sobre Gateway, VirtualService y DestinationRule
3. **[Seguridad](security/README.md)**: Configure mTLS, la autenticación y la autorización

## Referencias

- [Guía oficial de instalación de Istio](https://istio.io/latest/docs/setup/install/)
- [Documentación de perfiles de Istio](https://istio.io/latest/docs/setup/additional-setup/config-profiles/)
- [Guía de Istio para la plataforma EKS](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
- [Guía de solución de problemas de Istio](https://istio.io/latest/docs/ops/diagnostic-tools/)

- [Restricciones de EKS Fargate](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [Anuncio del lanzamiento de Istio 1.32.0](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/) (consultado el 19-12-2026)
- [Lanzamiento de la revisión de Istio 1.32.2](https://istio.io/latest/news/releases/1.32.x/announcing-1.32.2/) (consultado el 19-12-2026)
- [Versiones admitidas de Istio](https://istio.io/latest/docs/releases/supported-releases/) (consultado el 19-12-2026)
- [Ciclo de vida de las versiones de Kubernetes de Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) (consultado el 19-12-2026)
