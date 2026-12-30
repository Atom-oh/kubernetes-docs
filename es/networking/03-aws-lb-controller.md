# AWS Load Balancer Controller

> **Base de revisión**: AWS Load Balancer Controller / Helm chart v3.6.0
> **Última actualización**: 15 de diciembre de 2026

## Descripción general

AWS Load Balancer Controller es un controlador que administra Elastic Load Balancers (ELB) de AWS para clústeres de Kubernetes. Integra automáticamente los recursos Ingress y Service de Kubernetes con Application Load Balancer (ALB) y Network Load Balancer (NLB) de AWS.

### Características principales

- **Application Load Balancer (ALB)**: tráfico HTTP/HTTPS, enrutamiento basado en rutas y en hosts
- **Network Load Balancer (NLB)**: tráfico TCP/UDP, balanceo de carga L4 de alto rendimiento
- **TargetGroupBinding**: conecta los Target Groups existentes con los Services de Kubernetes
- **Integración con AWS WAF**: aplicación de Web Application Firewall
- **AWS Shield**: protección contra DDoS

![Diagrama que muestra recursos Ingress y Service en un clúster de EKS que activan AWS Load Balancer Controller, el cual crea un Application Load Balancer y un Network Load Balancer, cada uno con su propio Target Group, mientras que TargetGroupBinding enlaza directamente un Target Group existente; ambos Target Groups registran los mismos Pods de backend.](../.gitbook/assets/en-networking-03-aws-lb-controller-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-03-aws-lb-controller-0.html)

## Arquitectura

### Cómo funciona el controlador

![Secuencia en la que AWS Load Balancer Controller responde a un nuevo Ingress o Service creando el ALB o NLB, el grupo de destino y las reglas del listener mediante la API ELBv2, actualiza el estado del recurso y sigue registrando destinos a medida que cambian los Pods.](../.gitbook/assets/en-networking-03-aws-lb-controller-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-03-aws-lb-controller-1.html)

### Estructura de los componentes

Instala el chart publicado completo, incluidos RBAC, CRD, comprobaciones y certificados del webhook. El controlador observa los objetos de Kubernetes y llama a las API de AWS; el tráfico de las aplicaciones pasa por el balanceador de carga y sus destinos, no por el Pod del controlador. Con la elección de líder, una réplica realiza la reconciliación mientras que las demás proporcionan capacidad en espera y disponibilidad del webhook. El número de réplicas por sí solo no garantiza la distribución entre nodos o zonas de disponibilidad.

## Requisitos previos

### Propiedad y compatibilidad

Este capítulo configura el **controlador de código abierto autoadministrado**. EKS Auto Mode proporciona su propio balanceo de carga administrado: los Services NLB usan `eks.amazonaws.com/nlb`, la clase IngressClass para ALB usa `eks.amazonaws.com/alb` y su API TargetGroupBinding es distinta de `elbv2.k8s.aws/v1beta1`. Consulta la guía de migración de Auto Mode en lugar de cambiar una clase o copiar todas las anotaciones directamente. Las clases explícitas evitan ambigüedades cuando están presentes ambos modelos.

Usa una versión de Kubernetes de EKS que tenga soporte actualmente y verifica todos los controladores que compartan CRD de ámbito de clúster. **LBC v3.6.0** se publicó el **5 de octubre de 2026**; el chart verificado **3.6.0** incluye esa versión del controlador. v3.6.0 mantiene la misma base de CRD de Gateway API **v1.6.0** que v3.5.0, por lo que los usuarios de Gateway API necesitan los CRD v1.6.0 antes de actualizar. Las notas de la versión indican que se apliquen los CRD de LBC más recientes distribuidos por AWS (la salida de `helm show crds` del chart) antes de actualizar el controlador; los CRD de Gateway específicos de LBC usan `gateway.k8s.aws/v1`. Esto no significa que cualquier versión reciente de Gateway API o Kubernetes sea compatible. El antiguo requisito general de instalación de «Kubernetes 1.22+» no es una matriz actual de soporte de EKS.

El webhook del controlador necesita conectividad TCP al puerto 9443 desde el plano de control. Establece explícitamente los valores de región y VPC cuando IMDS está restringido o el controlador se ejecuta en Fargate/Hybrid Nodes; elige un mecanismo de credenciales compatible con ese tipo de cómputo. Los destinos IP necesitan direcciones de Pod enrutables desde la VPC y mecanismos de detección de endpoints/ENI compatibles. Amazon VPC CNI es la opción habitual en EKS, pero no es la única configuración de CNI posible. Los destinos de tipo instancia requieren un Service que admita NodePort y una configuración de red de nodos adecuada.



### 1. Crear una política de IAM

Usa la política de IAM incluida en **v3.6.0** y la partición de AWS correcta. Revisa sus amplios permisos de detección y de grupos de seguridad, las condiciones de recursos/etiquetas y las características habilitadas en este despliegue. Guarda la política revisada antes de crearla. No consideres que la política del proyecto original garantiza privilegios mínimos ni copies una política v2.8 antigua en una instalación actual. Las credenciales de AWS del controlador pueden usar **IRSA o EKS Pod Identity** en los nodos compatibles; son independientes del RBAC de la API de Kubernetes.

### 2. Configuración de IRSA

```bash
export AWS_REGION=us-east-1
export CLUSTER_NAME=my-cluster
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export VPC_ID="$(aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query 'cluster.resourcesVpcConfig.vpcId' --output text)"
kubectl config current-context

aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query cluster.identity.oidc.issuer --output text
# Only if this cluster's IAM OIDC provider does not already exist:
eksctl utils associate-iam-oidc-provider --cluster "$CLUSTER_NAME" \
  --region "$AWS_REGION" --approve

curl --fail --location --output iam-policy-upstream.json \
  https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/v3.6.0/docs/install/iam_policy.json
export REVIEWED_POLICY_FILE=iam-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name AWSLoadBalancerControllerIAMPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" --query Policy.Arn --output text)"
eksctl create iamserviceaccount --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace kube-system --name aws-load-balancer-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" --approve
```

Reutiliza las políticas y los roles revisados existentes en lugar de volver a crearlos. Un rol IRSA reutilizado necesita una declaración de confianza para el proveedor OIDC de este clúster y la cuenta de servicio prevista. Si la cuenta de servicio ya existe, revisa la propiedad y las anotaciones antes de cambiarla. Pod Identity tiene su propio agente/asociación y configuración de confianza del rol; no copies claves de acceso estáticas en los valores del chart.

## Instalación

### Instalación con Helm

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm pull eks/aws-load-balancer-controller --version 3.6.0

# Review cluster-wide CRD changes and other controllers before applying.
curl --fail --location --output gateway-api-v1.6.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.6.0/standard-install.yaml
kubectl apply --server-side -f gateway-api-v1.6.0.yaml
helm show crds ./aws-load-balancer-controller-3.6.0.tgz > lbc-crds.yaml
kubectl apply --server-side -f lbc-crds.yaml

# Save the values below as controller-values.yaml and replace its cluster/region/VPC.
helm install aws-load-balancer-controller ./aws-load-balancer-controller-3.6.0.tgz \
  -n kube-system -f controller-values.yaml --wait --timeout 5m
```

```yaml
# values.yaml example
clusterName: my-cluster
serviceAccount:
  create: false
  name: aws-load-balancer-controller

region: us-east-1
vpcId: vpc-0123456789abcdef0

# Resource settings
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 200m
    memory: 256Mi

# Replica count
replicaCount: 2

# Pod Disruption Budget
podDisruptionBudget:
  minAvailable: 1

# Anti-Affinity for HA
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - aws-load-balancer-controller
          topologyKey: kubernetes.io/hostname

# Webhook certificates
enableCertManager: false

# Log level
logLevel: info

# IngressClass settings
ingressClass: alb
createIngressClassResource: true

# Additional settings
enableShield: false
enableWaf: false
enableWafv2: true
# Use explicit Service classes; do not claim unclassified LoadBalancer Services.
enableServiceMutatorWebhook: false
enableEndpointSlices: true
keepTLSSecret: true
clusterSecretsPermissions:
  allowAllSecrets: false
```

Los valores de recursos son ejemplos, no un dimensionamiento de producción basado en mediciones. Las versiones ya instaladas necesitan una actualización `helm upgrade` revisada con los valores guardados; Helm no actualiza los CRD automáticamente. Con `enableServiceMutatorWebhook: false`, los Services NLB de este capítulo seleccionan explícitamente `service.k8s.aws/nlb`. De lo contrario, el webhook predeterminado modifica los Services LoadBalancer que se crean, pero no un Service existente cuyo tipo se cambie después. `keepTLSSecret: true` reutiliza el Secret del webhook administrado por Helm cuando está disponible; coordina el paquete de CA y el certificado del Pod durante GitOps/la rotación, o usa un cert-manager compatible instalado por separado. No elimines CRD compartidos para forzar una actualización.

### Verificar la instalación

```bash
# Check Deployment status
kubectl get deployment -n kube-system aws-load-balancer-controller

# Check Pod status
kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check logs
kubectl logs -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check IngressClass
kubectl get ingressclass
```

## Application Load Balancer (ALB)

Trata cada manifiesto de abajo como un ejemplo independiente. Sustituye los ID de cuenta y recursos, dominios, subredes, grupos de seguridad y ARN de certificados por valores verificados en la región correcta. Crea primero los namespaces, Services y cargas de trabajo de backend referenciados, y asegúrate de que estén listos; el puerto 80 del Service y el puerto de destino 8080 cumplen funciones distintas. Declarar un containerPort no hace que una aplicación escuche ni implemente `/health`. El endpoint de comprobación de estado, el puerto de destino real, el protocolo HTTP/TLS, los grupos de seguridad y las NetworkPolicies deben ser coherentes. La imagen de la descripción general ilustra **destinos IP**; los destinos de tipo instancia registran nodos y usan NodePorts. Este controlador también reconcilia TargetGroupBinding, y el diagrama de secuencia es ilustrativo, no representa una transacción atómica.

### Configuración básica de Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  namespace: default
  annotations:
    # ALB scheme (internet-facing or internal)
    alb.ingress.kubernetes.io/scheme: internet-facing

    # Target Type (ip or instance)
    alb.ingress.kubernetes.io/target-type: ip

    # Listener ports
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP": 80}, {"HTTPS": 443}]'

    # SSL redirect
    alb.ingress.kubernetes.io/ssl-redirect: "443"

    # ACM certificate
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:ACCOUNT:certificate/CERT_ID

    # Subnet specification
    alb.ingress.kubernetes.io/subnets: subnet-xxx,subnet-yyy,subnet-zzz

    # Security groups
    alb.ingress.kubernetes.io/security-groups: sg-xxxxxxxxx
    alb.ingress.kubernetes.io/manage-backend-security-group-rules: "true"

    # Health check settings
    alb.ingress.kubernetes.io/healthcheck-path: /health
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "15"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "5"
    alb.ingress.kubernetes.io/healthy-threshold-count: "2"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "2"

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### Configuración avanzada de Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: advanced-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Group multiple Ingresses into single ALB
    alb.ingress.kubernetes.io/group.name: my-app-group
    alb.ingress.kubernetes.io/group.order: "10"

    # Target group attributes
    alb.ingress.kubernetes.io/target-group-attributes: >-
      stickiness.enabled=true,
      stickiness.lb_cookie.duration_seconds=60,
      slow_start.duration_seconds=30,
      deregistration_delay.timeout_seconds=30

    # IP address type
    alb.ingress.kubernetes.io/ip-address-type: dualstack

    # Load balancer attributes
    alb.ingress.kubernetes.io/load-balancer-attributes: >-
      idle_timeout.timeout_seconds=60,
      routing.http2.enabled=true,
      routing.http.drop_invalid_header_fields.enabled=true,
      access_logs.s3.enabled=true,
      access_logs.s3.bucket=my-alb-logs,
      access_logs.s3.prefix=my-app

    # Tags
    alb.ingress.kubernetes.io/tags: Environment=production,Team=platform

    # WAF v2 integration
    alb.ingress.kubernetes.io/wafv2-acl-arn: arn:aws:wafv2:us-east-1:ACCOUNT:regional/webacl/my-acl/xxx

    # Shield Advanced
    alb.ingress.kubernetes.io/shield-advanced-protection: "true"

spec:
  ingressClassName: alb
  tls:
    - hosts:
        - api.example.com
        - www.example.com
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: api-v1
                port:
                  number: 80
          - path: /v2
            pathType: Prefix
            backend:
              service:
                name: api-v2
                port:
                  number: 80
    - host: www.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-frontend
                port:
                  number: 80
```

### Actualización de diciembre de 2026: políticas TLS poscuánticas y encabezado de intercambio de claves

Se pueden configurar dos cambios de ALB mediante anotaciones que el controlador ya admite; ninguno requiere una nueva versión del controlador.

- **Políticas de seguridad interoperables con CNSA 2.0** ([20 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/alb-cnsa-2-0-tls-policies/)): según [Políticas de seguridad para Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html), las políticas del listener son `ELBSecurityPolicy-TLS13-1-3-CNSA2-INTEROP1-FIPS-PQ-2026-07` (solo TLS 1.3) y `ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP2-FIPS-PQ-2026-07` (TLS 1.3 y 1.2). Ofrecen ML-KEM-1024 con TLS 1.3 y mantienen como alternativa los algoritmos RFC 9151 (CNSA 1.0); un cliente TLS 1.2 o uno que no tenga ML-KEM-1024 usa `secp384r1`. **No** usan grupos híbridos como `X25519MLKEM768`. Con cualquiera de estas políticas, el ALB usa `ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP3-FIPS-PQ-2026-07` para sus conexiones de backend con los destinos. AWS recomienda cambiar primero a una política de interoperabilidad RFC 9151 si el listener no usa una política RFC 9151 y revisar los campos `tls_protocol`, `tls_cipher` y `tls_keyexchange` de los registros de conexión antes de cambiar. Establece la política con `alb.ingress.kubernetes.io/ssl-policy`. Está disponible sin costo en todas las regiones comerciales y GovCloud (EE. UU.).
- **Encabezado de solicitud `x-amzn-tls-kx`** ([19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/alb-adds-tls-key-exchange-header/)): cuando el atributo del balanceador de carga `routing.http.x_amzn_tls_kx.enabled` es `true`, el ALB añade a las solicitudes de los listeners HTTPS el grupo de intercambio de claves TLS negociado con el cliente (por ejemplo, `x25519`, `secp256r1` o `X25519MLKEM768` con TLS 1.3). Es independiente de `routing.http.x_amzn_tls_version_and_cipher_suite.enabled`. La anotación `alb.ingress.kubernetes.io/load-balancer-attributes` del controlador aplica atributos del balanceador de carga ELB, así que añade la clave a la lista existente separada por comas; la documentación del controlador no incluye esta clave concreta en sus ejemplos, por lo que debes confirmar el atributo en el ALB creado con `aws elbv2 describe-load-balancer-attributes`.

```yaml
# Annotation fragment for an internal HTTPS Ingress; not a complete object.
alb.ingress.kubernetes.io/scheme: internal
alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:REGION:ACCOUNT:certificate/CERT_ID
alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-CNSA2-INTEROP2-FIPS-PQ-2026-07
alb.ingress.kubernetes.io/load-balancer-attributes: routing.http.x_amzn_tls_kx.enabled=true
```

Expón públicamente un ALB de este tipo únicamente mediante CloudFront con un origen de VPC ([CDN y entrega perimetral](./expert/08-cdn-edge-delivery.md#edge-origin-path)). En ese diseño, la sesión TLS del usuario termina en CloudFront, por lo que este encabezado y la política del listener describen el tramo de CloudFront a ALB, no la conexión del usuario final; para el tramo del usuario, usa el encabezado `CloudFront-Viewer-TLS-Details` de CloudFront.

Para conocer las diferencias entre las políticas predeterminadas (consola, CLI y CDK) y cómo verificar la negociación de `X25519MLKEM768`, consulta [Verificación de TLS poscuántico en ALB y las API de AWS](../security/29-post-quantum-tls-alb.md).

### Enrutamiento basado en rutas

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: path-based-routing
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Condition-based routing
    alb.ingress.kubernetes.io/conditions.api-v2: >-
      [{"field":"http-header","httpHeaderConfig":{"httpHeaderName":"X-Api-Version","values":["v2"]}}]

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          # Exact path matching
          - path: /health
            pathType: Exact
            backend:
              service:
                name: health-service
                port:
                  number: 80

          # API version routing
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-v2
                port:
                  number: 80
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-v1
                port:
                  number: 80

          # Static files
          - path: /static
            pathType: Prefix
            backend:
              service:
                name: static-service
                port:
                  number: 80

          # Default path
          - path: /
            pathType: Prefix
            backend:
              service:
                name: default-service
                port:
                  number: 80
```

### Configuración de autenticación

Estos ejemplos requieren un certificado HTTPS y una aplicación de proveedor de identidad existentes. Configura la devolución de llamada `https://app.example.com/oauth2/idpresponse`, el flujo de código de autorización, los ámbitos permitidos y el secreto de cliente requerido. El ALB debe poder acceder a través de IPv4 a los endpoints de token e información del usuario del proveedor; un ALB interno podría necesitar una ruta de salida/NAT adecuada. La autenticación solo se realiza en listeners HTTPS. `allow` para solicitudes no autenticadas no protege el backend. Restringe el acceso directo al backend y verifica las declaraciones de usuario firmadas por el ALB según lo requiera la aplicación.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: auth-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS": 443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012

    # Cognito authentication
    alb.ingress.kubernetes.io/auth-type: cognito
    alb.ingress.kubernetes.io/auth-idp-cognito: >-
      {"userPoolARN":"arn:aws:cognito-idp:us-east-1:ACCOUNT:userpool/us-east-1_xxxxx",
       "userPoolClientID":"xxxxxxxxx",
       "userPoolDomain":"my-domain"}
    alb.ingress.kubernetes.io/auth-on-unauthenticated-request: authenticate
    alb.ingress.kubernetes.io/auth-scope: "openid profile email"
    alb.ingress.kubernetes.io/auth-session-cookie: "AWSELBAuthSessionCookie"
    alb.ingress.kubernetes.io/auth-session-timeout: "3600"

spec:
  ingressClassName: alb
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: protected-app
                port:
                  number: 80
```

```yaml
# OIDC Authentication Example
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: oidc-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS": 443}]'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012

    # OIDC authentication
    alb.ingress.kubernetes.io/auth-type: oidc
    alb.ingress.kubernetes.io/auth-idp-oidc: >-
      {"issuer":"https://accounts.google.com",
       "authorizationEndpoint":"https://accounts.google.com/o/oauth2/v2/auth",
       "tokenEndpoint":"https://oauth2.googleapis.com/token",
       "userInfoEndpoint":"https://openidconnect.googleapis.com/v1/userinfo",
       "secretName":"oidc-secret"}
    alb.ingress.kubernetes.io/auth-on-unauthenticated-request: authenticate

spec:
  ingressClassName: alb
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: protected-app
                port:
                  number: 80
---
# OIDC Secret
apiVersion: v1
kind: Secret
metadata:
  name: oidc-secret
type: Opaque
stringData:
  clientID: your-client-id
  clientSecret: your-client-secret
```

El Secret OIDC debe estar en el namespace del Ingress. El valor predeterminado del chart es `clusterSecretsPermissions.allowAllSecrets: false`; concede a este controlador solo el acceso necesario a los Secret. v3.6.0 observa un Secret mediante un selector de campos `metadata.name`, por lo que el Role puede restringirse con `resourceNames`. Crea el Secret real mediante el flujo de trabajo aprobado para la gestión de secretos; no guardes en el repositorio un secreto de cliente real.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lbc-oidc-secret
  namespace: default
rules:
- apiGroups:
  - ''
  resources:
  - secrets
  resourceNames:
  - oidc-secret
  verbs:
  - get
  - list
  - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lbc-oidc-secret
  namespace: default
subjects:
- kind: ServiceAccount
  name: aws-load-balancer-controller
  namespace: kube-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lbc-oidc-secret
```

## Network Load Balancer (NLB)

### Configuración básica de un Service NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-service
  annotations:
    # Specify NLB type
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"

    # Scheme
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # Subnet specification
    service.beta.kubernetes.io/aws-load-balancer-subnets: subnet-xxx,subnet-yyy

    # Health check
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "HTTP"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-port: "8080"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-interval: "10"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-healthy-threshold: "2"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-unhealthy-threshold: "2"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: tcp
      port: 80
      targetPort: 8080
      protocol: TCP
```

### Grupos de destino ponderados

El Service de abajo asigna un peso de 90 a su propio grupo de destino implícito y un peso de 10 al backend existente `service-canary:8080`. Ambos Services deben tener los endpoints listos previstos y una configuración de destinos compatible; esta anotación no crea la carga de trabajo canary. El sufijo de la anotación es el protocolo y puerto del listener, **`actions.TCP-80`**.

Los pesos son valores relativos de **0 a 999** y se aplican a las conexiones nuevas. Los cambios de peso habituales conservan las conexiones existentes; **si se establece en 0 el peso de un grupo de destino, sus conexiones existentes se cierran al cabo de un breve período**, además de impedir conexiones nuevas. No describas esto como un drenaje garantizado sin interrupciones. Los listeners TLS requieren protocolos de grupo de destino compatibles y no admiten la persistencia de grupo de destino.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-weighted
  namespace: default
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: ip
    service.beta.kubernetes.io/aws-load-balancer-scheme: internal
    service.beta.kubernetes.io/actions.TCP-80: '{"type":"forward","forwardConfig":{"baseServiceWeight":90,"targetGroups":[{"serviceName":"service-canary","servicePort":8080,"weight":10}]}}'
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
    version: stable
  ports:
  - name: tcp
    port: 80
    targetPort: 8080
    protocol: TCP
```

### Terminación TLS en NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-tls-service
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # TLS configuration
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:us-east-1:ACCOUNT:certificate/CERT_ID"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    service.beta.kubernetes.io/aws-load-balancer-ssl-negotiation-policy: "ELBSecurityPolicy-TLS13-1-2-2021-06"

    # Backend is HTTP
    service.beta.kubernetes.io/aws-load-balancer-backend-protocol: "tcp"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: https
      port: 443
      targetPort: 8080
      protocol: TCP
```

### Actualización de diciembre de 2026: TLS mutuo en NLB

Según el [anuncio del 19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/network-load-balancer-mtls/), los listeners TLS de NLB pueden verificar los certificados X.509 de los clientes con un almacén de confianza (un paquete de CA de tu autoridad de certificación o de AWS Private CA, opcionalmente con listas de revocación de certificados), en todas las regiones comerciales y GovCloud (EE. UU.) donde NLB está disponible. El controlador lo admite desde la versión **v3.7.0** mediante `service.beta.kubernetes.io/aws-load-balancer-mutual-authentication`; usa **v3.7.1 o posterior**, porque v3.7.0 tiene un problema conocido con los listeners mTLS de ALB cuando `EnhancedDefaultBehavior` está habilitado. La versión base de este capítulo es v3.6.0, que no incluye la anotación.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nlb-mtls-service
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:REGION:ACCOUNT:certificate/CERT_ID"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    # The trust store must already exist; the controller references it by name or ARN.
    service.beta.kubernetes.io/aws-load-balancer-mutual-authentication: >-
      [{"port": 443, "mode": "verify", "trustStore": "my-trust-store",
        "clientCertificateIdentityFilters": [{"field": "san-uri", "matchType": "prefix", "action": "accept", "value": "spiffe://example.org/"}]}]
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: my-app
  ports:
    - name: https
      port: 443
      targetPort: 8080
      protocol: TCP
```

Según la [guía de anotaciones del controlador](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/#mutual-authentication) y la [guía de TLS mutuo de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/mutual-authentication.html):

- **Modos:** `verify` u `off`. NLB no tiene modo `passthrough` (ALB sí). `ignoreClientCertificateExpiry`, `advertiseTrustStoreCaNames` y `clientCertificateIdentityFilters` (`subject-cn`, `subject-ou`, `san-dns`, `san-uri`; `exact` o `prefix`; acción `accept`) solo se aplican a `verify`.
- **Orden de admisión:** la cadena debe conducir a una CA del almacén de confianza; después, el certificado debe coincidir con al menos un filtro de identidad; a continuación, se aplican las comprobaciones de revocación configuradas.
- **Límites:** profundidad de cadena del cliente: 4; tamaño de cadena: 16 KB; DN de sujeto del certificado hoja: 1.024 bytes; claves RSA de 2K a 8K o ECDSA P-256/P-384/P-521. De forma predeterminada, NLB aplica ambas extensiones al certificado de cliente hoja: si incluye una extensión Extended Key Usage (EKU), debe contener `clientAuth`; si incluye una extensión Key Usage (KU), debe indicar `digitalSignature` o `keyAgreement`. Si el certificado no incluye una extensión, se omite esa comprobación (RFC 5280). **No se admite la reanudación de sesiones TLS** en modo `verify`, así que prevé un protocolo de enlace completo por conexión y dimensiona la CPU de los destinos y la latencia del cliente para ello.
- **Desactivación:** establece `"mode": "off"` para el puerto. Quitar la anotación desactiva el TLS mutuo solo cuando la puerta de funcionalidad `EnhancedDefaultBehavior` está habilitada; de lo contrario, el listener conserva su configuración. Para borrar los filtros, usa `"clientCertificateIdentityFilters": []`.
- **Evidencia:** los registros de acceso de NLB anotan el sujeto, la validez, el número de serie y el estado de verificación del certificado del cliente.

### NLB interno

```yaml
apiVersion: v1
kind: Service
metadata:
  name: internal-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"

    # Internal scheme
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"

    # Cross-zone load balancing
    service.beta.kubernetes.io/aws-load-balancer-attributes: "load_balancing.cross_zone.enabled=true"

    # Private subnets
    service.beta.kubernetes.io/aws-load-balancer-subnets: subnet-private-a,subnet-private-b

    # Security groups (optional)
    service.beta.kubernetes.io/aws-load-balancer-security-groups: sg-xxxxxxxxx
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: internal-service
  ports:
    - port: 80
      targetPort: 8080
```

### Compatibilidad con UDP en NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: udp-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-enable-tcp-udp-listener: "true"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: dns-server
  ports:
    - name: dns-udp
      port: 53
      targetPort: 53
      protocol: UDP
    - name: dns-tcp
      port: 53
      targetPort: 53
      protocol: TCP
```

### Proxy Protocol v2

Proxy Protocol v2 transmite la dirección original del cliente como metadatos binarios de la conexión; **no** conserva la dirección de origen del paquete IP. El ejemplo desactiva la conservación de la IP del cliente a nivel de paquete para dejar clara la diferencia. El backend debe analizar Proxy Protocol antes de los datos de la aplicación, incluidas las conexiones de comprobación de estado pertinentes. Un servidor HTTP/TLS normal no puede consumir ese prefijo sin configuración.

`preserve_client_ip.enabled` controla la conservación de la dirección de origen del paquete de NLB cuando el tipo de destino, el protocolo y la ruta de red lo admiten. Con destinos de tipo instancia/NodePort, `externalTrafficPolicy: Local` puede evitar un salto SNAT posterior de kube-proxy; no sustituye universalmente la conservación de NLB. La traducción entre familias IP y las rutas de tránsito o de bucle local no compatibles requieren una evaluación por separado.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: proxy-protocol-nlb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # Enable Proxy Protocol v2

    # Target Group attributes
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: >-
      proxy_protocol_v2.enabled=true,
      preserve_client_ip.enabled=false

spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
  selector:
    app: proxy-aware-app
  ports:
    - port: 80
      targetPort: 8080
```

## IngressClass e IngressClassParams

Esta clase opcional se llama `alb-platform` para evitar sobrescribir la clase `alb` propiedad del chart. Etiqueta los namespaces previstos con `alb-enabled=true` y establece `spec.ingressClassName: alb-platform` en sus Ingress. No la conviertas en la clase predeterminada del clúster a menos que esa sea la política prevista. La configuración de IngressClassParams tiene prioridad sobre las anotaciones correspondientes.

### Definición de IngressClass

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: alb-platform
spec:
  controller: ingress.k8s.aws/alb
  parameters:
    apiGroup: elbv2.k8s.aws
    kind: IngressClassParams
    name: alb-params
```

### Configuración de IngressClassParams

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: IngressClassParams
metadata:
  name: alb-params
spec:
  # Default scheme
  scheme: internet-facing

  # IP address type
  ipAddressType: dualstack

  # Namespace selector (allow only specific namespaces)
  namespaceSelector:
    matchLabels:
      alb-enabled: "true"

  # Default tags
  tags:
    - key: Environment
      value: production
    - key: ManagedBy
      value: aws-load-balancer-controller

  # Load balancer attributes
  loadBalancerAttributes:
    - key: idle_timeout.timeout_seconds
      value: "60"
    - key: routing.http2.enabled
      value: "true"

  # Subnet selection
  # subnets:
  #   ids:
  #     - subnet-xxx
  #     - subnet-yyy
  #   tags:
  #     kubernetes.io/role/elb: ["1"]

  # Group settings
  group:
    name: my-default-group
```

## TargetGroupBinding

El CRD TargetGroupBinding permite conectar directamente los Target Groups existentes de AWS con los Services de Kubernetes.

### TargetGroupBinding básico

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: my-tgb
  namespace: default
spec:
  # Existing Target Group ARN
  targetGroupARN: arn:aws:elasticloadbalancing:us-east-1:ACCOUNT:targetgroup/my-tg/xxxxxxxxxxxx

  # Service to connect
  serviceRef:
    name: my-service
    port: 80

  # Target Type (ip or instance)
  targetType: ip

  # Networking settings
  networking:
    ingress:
      - from:
          - securityGroup:
              groupID: sg-xxxxxxxxx
        ports:
          - port: 80
            protocol: TCP
```

Un TGB administra los registros, no el ciclo de vida del balanceador de carga o del listener existentes. Mantén coherentes el puerto del Service, el protocolo y la familia IP del grupo de destino, el puerto de destino del backend y las reglas del grupo de seguridad. `nodeSelector` solo filtra los destinos de **tipo instancia**; no selecciona Pods en modo IP. Restringe la creación y actualización de TGB a operadores de confianza, porque los permisos de IAM del controlador pueden permitir referencias a otros grupos de destino de la cuenta.

Cuando varios clústeres o TGB compartan un grupo de destino, configura `spec.multiClusterTargetGroup: true` **desde el momento de la creación en cada TGB participante**. El valor predeterminado `false` presupone la propiedad total y puede anular el registro de destinos de otros clústeres. No cambies esta marca a la ligera después de crear el recurso; el cambio documentado puede dejar destinos huérfanos. Usar grupos de destino distintos por clúster es otro modelo de propiedad.

### TargetGroupBinding avanzado

```yaml
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: advanced-tgb
  namespace: production
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:us-east-1:ACCOUNT:targetgroup/prod-tg/xxxxxxxxxxxx

  serviceRef:
    name: production-service
    port: 8080

  targetType: ip

  # IP address type
  ipAddressType: ipv4

  # VPC ID (auto-detected, can be explicit)
  # vpcID: vpc-xxxxxxxxx

  # Networking settings
  networking:
    ingress:
      # Allow traffic from multiple security groups
      - from:
          - securityGroup:
              groupID: sg-alb-sg
          - securityGroup:
              groupID: sg-internal-sg
        ports:
          - port: 8080
            protocol: TCP
          - port: 8443
            protocol: TCP

  # Node selector applies to instance targets, not IP-mode pod selection
  # nodeSelector:
  #   matchLabels:
  #     node-type: compute
```

### TargetGroupBinding para varios puertos

```yaml
# Separate TargetGroupBindings for multiple ports
---
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: http-tgb
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:...:targetgroup/http-tg/xxx
  serviceRef:
    name: multi-port-service
    port: 80
  targetType: ip
---
apiVersion: elbv2.k8s.aws/v1beta1
kind: TargetGroupBinding
metadata:
  name: https-tgb
spec:
  targetGroupARN: arn:aws:elasticloadbalancing:...:targetgroup/https-tg/yyy
  serviceRef:
    name: multi-port-service
    port: 443
  targetType: ip
```

## Integración con WAF y Shield

Usa una Web ACL regional existente en la región del ALB y configura las reglas previstas. Los valores de instalación habilitan WAF v2, pero deshabilitan la integración con Shield; para usar el ejemplo de Shield Advanced, primero organiza la suscripción y los permisos necesarios, y habilita la integración de Shield del controlador. La anotación por sí sola no activa una suscripción de pago ni anula la desactivación de una funcionalidad del controlador. Estas integraciones de ALB no implican que WAF inspeccione tráfico TCP/UDP arbitrario de NLB. El ejemplo de registro de acceso en S3 también requiere un bucket de destino existente y la política documentada para el bucket de entrega de registros de ALB.

### Integración con AWS WAF v2

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: waf-protected-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Connect WAF v2 WebACL
    alb.ingress.kubernetes.io/wafv2-acl-arn: arn:aws:wafv2:us-east-1:ACCOUNT:regional/webacl/my-webacl/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### AWS Shield Advanced

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shield-protected-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Enable Shield Advanced protection
    alb.ingress.kubernetes.io/shield-advanced-protection: "true"

spec:
  ingressClassName: alb
  rules:
    - host: critical-app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: critical-service
                port:
                  number: 80
```

## Actualizaciones de versiones destacadas

- **v2.16.0 (20 de noviembre de 2025):** Target Optimizer de ALB y grupos de destino ponderados de NLB. Target Optimizer requiere su agente de control de destinos y configuración; no se habilita simplemente al instalar LBC.
- **v2.17.0 (19 de diciembre de 2025):** compatibilidad con Global Accelerator mediante el único CRD `aga.k8s.aws/v1beta1` `GlobalAccelerator`, con listeners, grupos de endpoints y endpoints anidados; Gateway API alcanza el estado de candidato a versión GA. Global Accelerator necesita permisos de IAM adicionales y configuración de funciones.
- **v3.5.0 (3 de agosto de 2026):** conformidad con Gateway API v1.6.0 y compatibilidad estable con TCPRoute/UDPRoute v1. Los recursos de configuración de Gateway de LBC usan `gateway.k8s.aws/v1`; la versión v1beta1, que aún se sirve, está obsoleta.
- **v3.6.0 (5 de octubre de 2026):** la base de CRD de Gateway API permanece en v1.6.0, y la versión recomienda aplicar los CRD de LBC más recientes distribuidos por AWS antes de actualizar. Añade el registro de IP basado en Pod-AZ con opción de participación para TargetGroupBinding entre cuentas y la anotación de Ingress `frontend-nlb-status-only`.
- **v3.7.0 (24 de noviembre de 2026):** TLS mutuo en NLB con filtros de identidad de certificados de cliente, enrutamiento de doble pila para NLB con reglas de listener basadas en IP de origen y grupos de destino GENEVE en TargetGroupBinding. Añade el permiso de IAM `ec2:ValidateSecurityGroupQuotasForInterface` y actualiza los CRD. Problema conocido: los listeners mTLS de ALB no se crean ni actualizan cuando `EnhancedDefaultBehavior` está habilitado; **v3.7.1 (1 de diciembre de 2026)** lo corrige.
- **v3.8.0 (14 de diciembre de 2026):** cifrado del ID de conexión QUIC de NLB (más abajo). Añade el permiso de IAM `secretsmanager:CreateSecret`, limitado a `arn:aws:secretsmanager:*:*:secret:elasticloadbalancing-nlb*`, y actualiza los CRD. Corrección de seguridad importante para Gateway API: antes, un `LoadBalancerConfiguration` que establecía `securityGroupPrefixes` sin `sourceRanges` generaba un grupo de seguridad administrado que también permitía `0.0.0.0/0` y `::/0` en cada puerto del listener; desde v3.8.0, ese valor predeterminado solo se aplica cuando no se establece ninguno de los dos campos, y las reglas públicas se revocan durante la reconciliación. En versiones anteriores, establece `sourceRanges: []` junto a `securityGroupPrefixes` para lograr la misma restricción.

Los comandos de instalación y la política de IAM de este capítulo siguen fijados en v3.6.0. Las características marcadas como v3.7 o v3.8 requieren actualizar el controlador con la política de IAM y los CRD de esa versión.

**Cifrado del ID de conexión QUIC de NLB (v3.8.0).** Según el [anuncio del 11 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/nlb-supports-quic-cid-encryption/) y la [guía de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/quic-cid-encryption.html), los destinos cifran el ID del servidor en cada ID de conexión QUIC (QUIC-LB, AES-128-ECB en los bytes 1 a 16) con una clave que ELB guarda en un secreto de Secrets Manager que crea en tu cuenta por cada grupo de destino; solo NLB puede entonces asignar una conexión a su destino. Requisitos: un grupo de destino QUIC o TCP_QUIC con tipo de dirección IPv4; el cifrado se elige **al crear el grupo de destino** y no se puede cambiar; las claves se rotan cada 7 días de forma predeterminada y puede haber hasta seis activas; no registres un destino en dos grupos de destino que tengan el cifrado habilitado; se aplican cargos de Secrets Manager por el secreto y por las llamadas `GetSecretValue` de los destinos. El controlador lo expone mediante `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption: "true"` (requiere un puerto en `aws-load-balancer-quic-enabled-ports`; habilitar, deshabilitar **o quitar la anotación reemplaza el grupo de destino**) y `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption-key-delivery` (JSON, valor predeterminado `{"mode":"LBCManaged"}`, en el que el controlador crea un `SecretProviderClass` para el driver CSI de Secrets Store con el proveedor de AWS; `CustomerManaged` deja la entrega de claves a tu cargo mediante `TargetGroupBinding.status.quicCidEncryption.secretArn`). Las anotaciones de Pod y la identidad IAM del Pod se describen en la [guía del controlador sobre el cifrado de QUIC CID](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/use_cases/quic_cid_encryption/).

La versión actual v3.6 admite la configuración de QUIC/TCP_QUIC y la validación JWT de ALB. Son características distintas con restricciones específicas del protocolo. La validación JWT solo funciona con HTTPS y su JSON usa **`jwksEndpoint`**, no `jwksUri`. Añade lo siguiente a las anotaciones de un Ingress HTTPS con un certificado válido, un endpoint JWKS de confianza accesible y el emisor y las declaraciones revisados:

```yaml
alb.ingress.kubernetes.io/jwt-validation: >-
  {"issuer":"https://accounts.example.com","jwksEndpoint":"https://accounts.example.com/.well-known/jwks.json"}
```

Este es un fragmento de anotación, no un objeto de Kubernetes completo. Valida la audiencia requerida y otras declaraciones necesarias para la aplicación, en lugar de suponer que la validación de la firma por sí sola es una autorización suficiente. Consulta la [guía de Gateway API](./04-gateway-api.md) para la configuración independiente de Gateway.

## Referencia de anotaciones

### Anotaciones de Ingress para ALB

| Anotación | Descripción | Valor predeterminado |
|------------|-------------|---------|
| `alb.ingress.kubernetes.io/scheme` | internet-facing o internal | internal |
| `alb.ingress.kubernetes.io/target-type` | ip o instance | instance |
| `alb.ingress.kubernetes.io/subnets` | ID o nombres de subredes | Detección automática |
| `alb.ingress.kubernetes.io/security-groups` | ID de grupos de seguridad | Creación automática |
| `alb.ingress.kubernetes.io/listen-ports` | JSON de puertos del listener | HTTP 80 o HTTPS 443 cuando se especifica certificate-arn |
| `alb.ingress.kubernetes.io/certificate-arn` | ARN del certificado de ACM | - |
| `alb.ingress.kubernetes.io/ssl-redirect` | Puerto de redirección SSL | - |
| `alb.ingress.kubernetes.io/ssl-policy` | Política SSL | ELBSecurityPolicy-2016-08 |
| `alb.ingress.kubernetes.io/healthcheck-path` | Ruta de comprobación de estado | / |
| `alb.ingress.kubernetes.io/healthcheck-port` | Puerto de comprobación de estado | traffic-port |
| `alb.ingress.kubernetes.io/healthcheck-protocol` | Protocolo de comprobación de estado | HTTP |
| `alb.ingress.kubernetes.io/healthcheck-interval-seconds` | Intervalo de comprobación de estado | 15 |
| `alb.ingress.kubernetes.io/healthcheck-timeout-seconds` | Tiempo de espera de comprobación de estado | 5 |
| `alb.ingress.kubernetes.io/healthy-threshold-count` | Umbral de estado saludable | 2 |
| `alb.ingress.kubernetes.io/unhealthy-threshold-count` | Umbral de estado no saludable | 2 |
| `alb.ingress.kubernetes.io/group.name` | Nombre del grupo de Ingress | - |
| `alb.ingress.kubernetes.io/group.order` | Prioridad dentro del grupo | 0 |
| `alb.ingress.kubernetes.io/ip-address-type` | ipv4 o dualstack | ipv4 |
| `alb.ingress.kubernetes.io/load-balancer-attributes` | Atributos del balanceador de carga | - |
| `alb.ingress.kubernetes.io/target-group-attributes` | Atributos del grupo de destino | - |
| `alb.ingress.kubernetes.io/tags` | Etiquetas de recursos | - |
| `alb.ingress.kubernetes.io/wafv2-acl-arn` | ARN de WebACL de WAF v2 | - |
| `alb.ingress.kubernetes.io/shield-advanced-protection` | Protección de Shield | false |
| `alb.ingress.kubernetes.io/auth-type` | Tipo de autenticación (none, cognito, oidc) | none |

### Anotaciones de Service para NLB

| Anotación | Descripción | Valor predeterminado |
|------------|-------------|---------|
| `service.beta.kubernetes.io/aws-load-balancer-type` | external (NLB) o nlb | - |
| `service.beta.kubernetes.io/aws-load-balancer-nlb-target-type` | ip o instance | instance |
| `service.beta.kubernetes.io/aws-load-balancer-scheme` | internet-facing o internal | internal |
| `service.beta.kubernetes.io/aws-load-balancer-subnets` | ID de subredes | Detección automática |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-cert` | ARN del certificado de ACM | - |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-ports` | Puertos con SSL habilitado | - |
| `service.beta.kubernetes.io/aws-load-balancer-ssl-negotiation-policy` | Política SSL | - |
| `service.beta.kubernetes.io/aws-load-balancer-backend-protocol` | Protocolo del backend | - |
| `service.beta.kubernetes.io/aws-load-balancer-proxy-protocol` | Proxy Protocol | - |
| `service.beta.kubernetes.io/aws-load-balancer-cross-zone-load-balancing-enabled` | Obsoleto; usa aws-load-balancer-attributes | false |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol` | Protocolo de comprobación de estado | TCP |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-path` | Ruta de comprobación de estado | - |
| `service.beta.kubernetes.io/aws-load-balancer-healthcheck-port` | Puerto de comprobación de estado | - |
| `service.beta.kubernetes.io/aws-load-balancer-attributes` | Atributos del balanceador de carga | - |
| `service.beta.kubernetes.io/aws-load-balancer-target-group-attributes` | Atributos del grupo de destino | - |
| `service.beta.kubernetes.io/aws-load-balancer-security-groups` | Grupos de seguridad | Creación automática |
| `service.beta.kubernetes.io/aws-load-balancer-mutual-authentication` | TLS mutuo de NLB por puerto TLS (lista JSON, v3.7.0+) | - |
| `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption` | Cifrado del ID de conexión QUIC en el grupo de destino QUIC (v3.8.0+) | - |
| `service.beta.kubernetes.io/aws-load-balancer-quic-cid-encryption-key-delivery` | Quién entrega la clave CID a los Pods (JSON, v3.8.0+) | `{"mode":"LBCManaged"}` |

## Prácticas recomendadas de EKS

### 1. Etiquetado de subredes

Las etiquetas de función son una forma clara de seleccionar las subredes públicas/privadas previstas. En LBC v2.12.1+ autoadministrado, si no hay subredes que coincidan con las etiquetas de función, el comportamiento predeterminado `SubnetDiscoveryByReachability` puede clasificarlas a partir de las tablas de rutas. Los ID de subred explícitos o los filtros de etiquetas de IngressClassParams son otras opciones. EKS Auto Mode sigue exigiendo las etiquetas de subred documentadas. Comprueba los filtros de etiquetas del clúster, las IP disponibles y que haya una subred apta por cada AZ seleccionada; un ALB normal requiere al menos dos AZ. Etiquetar una subred no cambia su tabla de rutas ni la convierte en pública.

```bash
# Public subnets (for internet-facing ALB/NLB)
aws ec2 create-tags \
  --resources subnet-xxx \
  --tags Key=kubernetes.io/role/elb,Value=1

# Private subnets (for internal ALB/NLB)
aws ec2 create-tags \
  --resources subnet-yyy \
  --tags Key=kubernetes.io/role/internal-elb,Value=1

# Cluster-specific tag (optional)
aws ec2 create-tags \
  --resources subnet-xxx subnet-yyy \
  --tags Key=kubernetes.io/cluster/my-cluster,Value=shared
```

### 2. Administración de grupos de seguridad

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: secure-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Explicit security group specification
    alb.ingress.kubernetes.io/security-groups: sg-alb-external

    # Configure approved inbound sources on this explicit security group.
    # inbound-cidrs is ignored when security-groups is specified.

    # Additional security groups (for backend communication)
    alb.ingress.kubernetes.io/manage-backend-security-group-rules: "true"

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

### 3. Optimización de costos

IngressGroup comparte un ALB y su espacio de reglas. Úsalo únicamente dentro de un límite de confianza: un usuario capaz de crear un Ingress que se una al grupo puede afectar el enrutamiento y la prioridad. Aplica RBAC/admisión y revisa la configuración de anotaciones fusionadas o exclusivas. La pertenencia a un grupo no es una función de aislamiento entre namespaces ni una garantía incondicional de ahorro.

```yaml
# Share ALB using Ingress groups
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app1-ingress
  annotations:
    alb.ingress.kubernetes.io/group.name: shared-alb
    alb.ingress.kubernetes.io/group.order: "1"
spec:
  ingressClassName: alb
  rules:
    - host: app1.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app1
                port:
                  number: 80
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app2-ingress
  annotations:
    alb.ingress.kubernetes.io/group.name: shared-alb
    alb.ingress.kubernetes.io/group.order: "2"
spec:
  ingressClassName: alb
  rules:
    - host: app2.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: app2
                port:
                  number: 80
```

### 4. Configuración de alta disponibilidad

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ha-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip

    # Specify subnets in 3+ AZs
    alb.ingress.kubernetes.io/subnets: subnet-az-a,subnet-az-b,subnet-az-c

    # ALB cross-zone is enabled at the load-balancer level.
    # Review target-group overrides separately.

    # Health check optimization
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "10"
    alb.ingress.kubernetes.io/healthy-threshold-count: "2"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "2"

    # Draining timeout
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30

spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 80
```

## Solución de problemas

Establece las variables con nombre de abajo a partir del inventario real de namespaces y recursos. Revisa el motivo del evento/error del controlador antes de cambiar la infraestructura. La comprobación de estado opcional con exec supone que la imagen de la aplicación contiene curl; de lo contrario, usa un contenedor de diagnóstico aprobado. Protege los registros y las credenciales al recopilar pruebas. Un 502 puede deberse a un reinicio de conexión, una respuesta malformada o TLS; inspecciona los detalles del error en los registros de acceso de ALB en lugar de suponer que todos los destinos no saludables producen el mismo estado HTTP.

### Problemas comunes

#### 1. No se crea el ALB

```bash
# Check controller logs
kubectl logs -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller

# Check Ingress events
kubectl describe ingress "$INGRESS_NAME" -n "$NAMESPACE"

# Common causes:
# - Insufficient IAM permissions
# - Missing subnet tags
# - IngressClass not specified
```

#### 2. Destinos no saludables

```bash
# Check Target Group status
aws elbv2 describe-target-health \
  --target-group-arn "$TARGET_GROUP_ARN"

# Check Pod logs
kubectl logs "$POD_NAME" -n "$NAMESPACE" --tail=100

# Test health check endpoint
kubectl exec "$POD_NAME" -n "$NAMESPACE" -- curl --fail --max-time 5 http://localhost:8080/health

# Check security groups
aws ec2 describe-security-groups --group-ids "$SECURITY_GROUP_ID"
```

#### 3. 502 Bad Gateway

```bash
# Root cause analysis:
# 1. Pod not ready
kubectl get pods -l app=my-app

# 2. Target Group draining
aws elbv2 describe-target-health --target-group-arn "$TARGET_GROUP_ARN"

# 3. Health check failure
# - Verify health check path
# - Adjust health check timeout

# 4. Security group rules
# - Verify ALB -> Pod communication allowed
```

#### 4. Problemas con el certificado SSL

```bash
# Check ACM certificate status
aws acm describe-certificate --certificate-arn "$ACM_CERTIFICATE_ARN"

# Verify certificate is ISSUED status
# Check domain validation completed

# Verify region (must be same region as ALB)
```

### Comandos de depuración

```bash
# Controller detailed logs
kubectl logs -n kube-system deployment/aws-load-balancer-controller -f

# Ingress status check
kubectl get ingress -o wide
kubectl describe ingress "$INGRESS_NAME" -n "$NAMESPACE"

# Service status check
kubectl get svc -o wide
kubectl describe svc "$SERVICE_NAME" -n "$NAMESPACE"

# TargetGroupBinding status check
kubectl get targetgroupbindings -A
kubectl describe targetgroupbinding "$TGB_NAME" -n "$NAMESPACE"

# AWS resource check
aws elbv2 describe-load-balancers --query 'LoadBalancers[?contains(LoadBalancerName, `k8s`)]'
aws elbv2 describe-target-groups --query 'TargetGroups[?contains(TargetGroupName, `k8s`)]'
```

---

## Referencias

- [Documentación de AWS Load Balancer Controller](https://kubernetes-sigs.github.io/aws-load-balancer-controller/)
- [Repositorio de GitHub](https://github.com/kubernetes-sigs/aws-load-balancer-controller)
- [Guía del usuario de EKS](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)
- [Documentación de ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/)
- [Documentación de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/)

- [Versión LBC v3.6.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.6.0)
- [Anotaciones de Ingress de LBC v3.6.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/ingress/annotations.md)
- [Anotaciones de Service de LBC v3.6.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/service/annotations.md)
- [Propiedad de TargetGroupBinding](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/targetgroupbinding/targetgroupbinding.md)
- [Detección de subredes](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/deploy/subnet_discovery.md)
- [Pesos de listeners y conexiones de NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-listeners.html)
- [Requisitos previos de autenticación de ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/listener-authenticate-users.html)
- [NLB de EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-configure-nlb.html)
