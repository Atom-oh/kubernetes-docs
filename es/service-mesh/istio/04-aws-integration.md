# Integración con AWS

Este documento explica cómo integrar Istio con los servicios de AWS en un entorno de Amazon EKS.

## Tabla de contenido

Revisado el 11 de septiembre de 2026 para nodos de EKS respaldados por Linux EC2 y AWS Load Balancer Controller. Los comandos de LBC se actualizaron a v3.8.0 el 19 de diciembre de 2026 y no se volvieron a ejecutar. El passthrough de NLB, la terminación de ALB y la terminación de NLB que se describen a continuación son diseños alternativos; no aplique conjuntamente los recursos de Service/Gateway que se superponen. Adapte las etiquetas de los Pods del gateway y los puertos de destino a la instalación indicada en [Instalación](01-installation.md). Aplique los cambios de Service mediante la configuración propietaria de Helm/istioctl. EKS Auto Mode utiliza su propia integración de balanceadores de carga y sus anotaciones compatibles; Fargate no puede alojar Istio CNI/ztunnel.

1. [Integración de AWS Load Balancer](04-aws-integration.md#aws-load-balancer-integration)
2. [Comparación entre Istio y otras soluciones](04-aws-integration.md#istio-vs-other-solutions-comparison)
3. [Optimización específica para EKS](04-aws-integration.md#eks-specific-optimization)
4. [Prácticas recomendadas](04-aws-integration.md#best-practices)

## Integración de AWS Load Balancer

El Istio Ingress Gateway se puede integrar con un AWS Load Balancer para gestionar el tráfico externo.

### Integración con Network Load Balancer (NLB)

NLB es un balanceador de carga de capa 4 (TCP/UDP), adecuado cuando se requiere un alto rendimiento y una latencia baja.

#### Arquitectura de NLB

![Las solicitudes HTTPS del cliente llegan a un AWS Network Load Balancer, que reenvía TCP 443 a dos Pods Envoy de Istio Ingress Gateway en el clúster de EKS; cada gateway dirige HTTP/HTTPS a los Pods de Service A y Service B.](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-0.html)

#### Configuración de NLB

**1. Instalar AWS Load Balancer Controller**

```bash
# Create IAM policy
curl -fsSL -o iam_policy.json https://raw.githubusercontent.com/kubernetes-sigs/aws-load-balancer-controller/v3.8.0/docs/install/iam_policy.json

aws iam create-policy \
    --policy-name AWSLoadBalancerControllerIAMPolicy \
    --policy-document file://iam_policy.json

# Associate the cluster OIDC provider once before creating IRSA
eksctl utils associate-iam-oidc-provider --cluster my-cluster --approve

# IRSA setup
eksctl create iamserviceaccount \
  --cluster=my-cluster \
  --namespace=kube-system \
  --name=aws-load-balancer-controller \
  --attach-policy-arn="arn:aws:iam::<AWS_ACCOUNT_ID>:policy/AWSLoadBalancerControllerIAMPolicy" \
  --override-existing-serviceaccounts \
  --approve

# Install controller with Helm
helm repo add eks https://aws.github.io/eks-charts
helm repo update

helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --version 3.8.0 \
  --set clusterName=my-cluster \
  --set region=us-west-2 \
  --set vpcId="<VPC_ID>" \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller
```

**2. Configuración del Istio Ingress Gateway con NLB**

```yaml
# istio-ingress-nlb.yaml
apiVersion: v1
kind: Service
metadata:
  name: istio-ingressgateway
  namespace: istio-system
  annotations:
    # NLB configuration
    service.beta.kubernetes.io/aws-load-balancer-type: "external"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internet-facing"

    # TCP passthrough: TLS terminates at Istio; no ACM TLS listener here

    # Health check configuration
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "http"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-port: "15021"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/healthz/ready"

    # Additional configuration
    service.beta.kubernetes.io/aws-load-balancer-attributes: "load_balancing.cross_zone.enabled=true"
spec:
  type: LoadBalancer
  selector:
    app: istio-ingressgateway
    istio: ingressgateway
  ports:
  - name: http2
    port: 80
    protocol: TCP
    targetPort: 8080
  - name: https
    port: 443
    protocol: TCP
    targetPort: 8443
```

**3. Configuración del recurso Gateway**

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: https
      protocol: HTTPS
    tls:
      mode: SIMPLE
      credentialName: my-tls-secret
    hosts:
    - "myapp.example.com"
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "myapp.example.com"
    tls:
      httpsRedirect: true
```

#### Ventajas de NLB

* **Alto rendimiento**: gestiona millones de solicitudes por segundo
* **Baja latencia**: opera en la capa 4 para responder con rapidez
* **IP estática**: permite asignar una Elastic IP
* **Compatibilidad con protocolos**: TCP, UDP, TLS
* **Planificación de capacidad**: mida el uso de conexiones/bytes y compárelo con los precios regionales

#### Casos de uso de NLB

* WebSocket, gRPC y otras conexiones de larga duración
* Gestión de millones de solicitudes por segundo
* Cuando se requiere una IP estática
* Cuando la terminación de TLS debe realizarse en Istio

### Integración con Application Load Balancer (ALB)

ALB es un balanceador de carga de capa 7 (HTTP/HTTPS), adecuado cuando se necesitan funciones avanzadas de enrutamiento.

#### Arquitectura de ALB

El HTTPS del cliente llega al ALB, que termina TLS mediante ACM y reenvía HTTP/1.1 al gateway de Istio en este ejemplo; después, Envoy enruta el tráfico a la aplicación.

#### Configuración de ALB

**1. Crear un ALB con un recurso Ingress**

```yaml
# istio-ingress-alb.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: istio-ingress
  namespace: istio-system
  annotations:
    # ALB configuration
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP": 80}, {"HTTPS": 443}]'
    alb.ingress.kubernetes.io/ssl-redirect: '443'

    # ACM certificate
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:region:account:certificate/cert-id

    # Health check
    alb.ingress.kubernetes.io/healthcheck-protocol: HTTP
    alb.ingress.kubernetes.io/healthcheck-port: '15021'
    alb.ingress.kubernetes.io/healthcheck-path: /healthz/ready
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: '15'
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: '5'
    alb.ingress.kubernetes.io/success-codes: '200'
    alb.ingress.kubernetes.io/healthy-threshold-count: '2'
    alb.ingress.kubernetes.io/unhealthy-threshold-count: '2'

    # Additional configuration
    alb.ingress.kubernetes.io/load-balancer-attributes: idle_timeout.timeout_seconds=60
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=30
spec:
  ingressClassName: alb
  rules:
  - host: "myapp.example.com"
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
```

Para este diseño con ALB, configure el Service del gateway como ClusterIP para que no aprovisione también un NLB. De forma predeterminada, el ALB termina TLS y reenvía HTTP/1.1; utilice este gateway HTTP sin una redirección a HTTPS. Añada un VirtualService vinculado a `my-alb-gateway` para las rutas de la aplicación.

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-alb-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "myapp.example.com"
```

**2. Enrutamiento basado en rutas**

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: istio-ingress-path-based
  namespace: istio-system
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
spec:
  ingressClassName: alb
  rules:
  - host: "api.example.com"
    http:
      paths:
      - path: /v1
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
  - host: "admin.example.com"
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: istio-ingressgateway
            port:
              number: 80
```

#### Ventajas de ALB

* **Enrutamiento avanzado**: enrutamiento basado en rutas, encabezados y cadenas de consulta
* **Integración con WAF**: mayor seguridad con AWS WAF
* **Integración de autenticación**: integración con Cognito y OIDC
* **Integración con ACM**: gestión automática de certificados
* **Optimizado para contenedores**: optimizado para ECS y EKS

#### Casos de uso de ALB

* Tráfico exclusivamente HTTP/HTTPS
* Cuando se necesita enrutamiento basado en rutas
* Cuando se requiere seguridad WAF
* Cuando se gestionan varios dominios con un solo balanceador de carga

### Comparación entre NLB y ALB

| Propiedad            | NLB                                    | ALB                                      |
| ------------------- | -------------------------------------- | ---------------------------------------- |
| **Capa OSI**       | Capa 4 (TCP/UDP)                      | Capa 7 (HTTP/HTTPS)                     |
| **Capacidad** | Depende del tráfico y de la configuración de capacidad | Depende del tráfico y de la configuración de capacidad |
| **Latencia**         | Muy baja                               | Baja                                      |
| **IP estática**       | Compatible (Elastic IP)                 | No compatible                            |
| **Terminación de TLS** | Passthrough de TCP o listener TLS en NLB | Se puede gestionar en ALB                    |
| **Enrutamiento**         | Basado en IP/puerto                          | Basado en ruta, host y encabezado                 |
| **Integración con WAF** | No disponible                          | Disponible                                |
| **Costo** | Uso de NLCU y tarifas regionales | Uso de LCU y tarifas regionales |
| **WebSocket**       | Compatibilidad nativa                         | Compatible                                |
| **gRPC**            | Compatibilidad nativa                         | Requiere HTTP/2                          |
| **Uso recomendado** | Alto rendimiento, WebSocket, gRPC      | Enrutamiento HTTP, WAF, autenticación        |

## Comparación entre Istio y otras soluciones

### Istio frente a VPC Lattice

VPC Lattice es el servicio de redes de aplicaciones gestionado de AWS.

#### Comparación de arquitecturas

![Comparación lado a lado: el plano de control de Istio envía la configuración a los sidecars de Envoy, que forman una malla directamente mediante mTLS, mientras que la red de servicios gestionada de AWS VPC Lattice enruta HTTP sin cifrar entre Pods de aplicaciones que no tienen sidecars.](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-2.html)

#### Comparación de funciones

| Propiedad               | Istio                                | VPC Lattice                 |
| ---------------------- | ------------------------------------ | --------------------------- |
| **Gestión**         | Autogestionado                         | Gestionado por AWS (totalmente gestionado) |
| **Sidecar**            | Sidecars en el modo sidecar; ninguno en el modo ambient        | No se requiere                |
| **Sobrecarga de recursos**  | Depende de la topología de sidecar/ambient                 | Baja (sin sidecar)            |
| **Complejidad**         | Alta                                 | Baja                         |
| **Curva de aprendizaje**     | Pronunciada                                | Suave                      |
| **Gestión del tráfico** | Muy avanzada (control detallado) | Básica (funciones suficientes) |
| **mTLS** | Identidades/certificados de cargas de trabajo gestionados | Gestionado por la aplicación mediante passthrough de TLS |
| **Observabilidad**      | Métricas y trazas detalladas                 | Métricas básicas               |
| **Inyección de fallos**    | Compatible                            | No compatible               |
| **Disyuntor**    | Control detallado                 | No hay una API de políticas de Istio equivalente; las cuotas de servicio son diferentes         |
| **Limitación de velocidad**      | Local + global                       | No hay una API de políticas de Istio equivalente; las cuotas de servicio son diferentes         |
| **Varios clústeres**      | Amplia compatibilidad                       | Conectividad entre VPC      |
| **Entre cuentas**      | Complejo                              | Sencillo (compatibilidad nativa)     |
| **Costo**               | Costo de cómputo (EC2)                   | Costo por uso del servicio          |
| **Dependencia del proveedor**     | Ninguna (código abierto)                   | Dependencia de AWS                 |
| **Solo Kubernetes**    | No (compatibilidad con VM)                                  | No (EC2, Lambda, etc.)      |

El passthrough de TLS de VPC Lattice conserva el TLS/mTLS de la aplicación, pero no puede aplicar autenticación basada en identidades de IAM ni utilizar destinos Lambda en ese listener. Los listeners HTTPS y el passthrough de TLS tienen distintas capacidades de seguridad.

#### Cuándo elegir Istio

**Istio es adecuado cuando:**

1. **Se necesita un control detallado del tráfico**
   * Despliegue canario, pruebas A/B, duplicación de tráfico
   * Reglas de enrutamiento complejas (basadas en encabezados, cookies, etc.)
   * Inyección de fallos para ingeniería del caos
2. **Hay requisitos de seguridad estrictos**
   * Cifrado mTLS automático entre servicios
   * Políticas de autorización detalladas
   * Validación de JWT, RBAC
3. **Se necesita observabilidad avanzada**
   * Métricas detalladas (latencia P50/P95/P99)
   * Rastreo distribuido (Jaeger, Zipkin)
   * Visualización de la topología de servicios (Kiali)
4. **Malla de varios clústeres**
   * Comunicación entre varios clústeres de EKS
   * Conmutación por error entre clústeres
   * Balanceo de carga global
5. **Independencia del proveedor**
   * Posibilidad de migrar a otras nubes o a una infraestructura local
   * Uso de estándares de Kubernetes

**Ejemplo: gestión avanzada del tráfico de Istio**

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  # Header-based routing
  - match:
    - headers:
        user-agent:
          regex: ".*Mobile.*"
    route:
    - destination:
        host: reviews
        subset: mobile-v2
  # Canary deployment (10%)
  - match:
    - headers:
        x-canary:
          exact: "true"
    route:
    - destination:
        host: reviews
        subset: v3
      weight: 10
    - destination:
        host: reviews
        subset: v2
      weight: 90
  # Traffic Mirroring
  - route:
    - destination:
        host: reviews
        subset: v2
    mirror:
      host: reviews
      subset: v3
    mirrorPercentage:
      value: 100
```

#### Cuándo elegir VPC Lattice

**VPC Lattice es adecuado cuando:**

1. **La conectividad entre servicios es sencilla**
   * Solo se necesitan funciones básicas de balanceo de carga y enrutamiento
   * Es importante implementarlo rápidamente
2. **Se busca reducir la carga operativa**
   * Se prefieren servicios gestionados por AWS
   * No se quiere asumir la carga de gestionar sidecars
3. **Se necesita comunicación entre VPC o cuentas**
   * Conexión de servicios en varias cuentas de AWS
   * Comunicación sin emparejamiento de VPC
4. **Hay entornos mixtos**
   * Entornos mixtos de EKS, EC2 y Lambda
   * Uso de varios tipos de cómputo, no solo Kubernetes
5. **Se busca optimizar costos**
   * Reducción de los costos de recursos de los sidecars
   * Servicios a pequeña escala

#### Uso conjunto de Istio y VPC Lattice

Las dos soluciones no son excluyentes y se pueden utilizar conjuntamente:

![Diagrama que muestra a Istio configurando sidecars y mTLS dentro de un clúster de EKS en la Cuenta de AWS 1, mientras que una red de servicios de VPC Lattice enruta el tráfico de ese clúster entre cuentas hacia un servicio sin sidecar y una función Lambda en la Cuenta de AWS 2.](../../.gitbook/assets/en-service-mesh-istio-04-aws-integration-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-04-aws-integration-3.html)

**Casos de uso:**

* **Dentro del clúster**: Istio para una gestión detallada del tráfico y la seguridad
* **Entre clústeres/cuentas**: VPC Lattice para una conectividad sencilla
* **Entornos mixtos**: use VPC Lattice para conectar clústeres de Istio con Lambda/EC2

### Istio frente a Cilium (basado en eBPF)

Cilium es una solución de redes y seguridad para Kubernetes que utiliza eBPF.

#### Comparación de arquitecturas

| Propiedad             | Istio                             | Cilium                         |
| -------------------- | --------------------------------- | ------------------------------ |
| **Pila tecnológica** | Proxy Envoy (sidecar)             | eBPF (nivel de kernel)            |
| **Propósito principal**  | Malla de servicios                      | CNI + malla de servicios             |
| **Redes**       | Opera sobre CNI de Kubernetes | Proporciona CNI por sí mismo            |
| **Rendimiento**      | Bueno                              | Excelente (nivel de kernel)       |
| **Uso de recursos**   | Alto (sidecar)                    | Bajo (nivel de kernel)             |
| **Funciones de L7**      | Muy potentes                     | Básicas                          |
| **Observabilidad**    | Completa                              | Hubble (básica)                 |
| **Curva de aprendizaje**   | Pronunciada                             | Pronunciada                          |
| **Madurez**         | Alta                              | Media (funciones de malla de servicios) |

#### Comparación de funciones

| Función                | Istio                           | Cilium                              |
| ---------------------- | ------------------------------- | ----------------------------------- |
| **Política de red**     | Kubernetes + Istio              | Kubernetes + Cilium (más potente) |
| **Balanceo de carga L7**  | Muy detallado               | Básico                               |
| **mTLS** | mTLS automático para cargas de trabajo | La autenticación mutua y el cifrado con WireGuard/IPsec son independientes |
| **Gestión del tráfico** | Muy avanzada                   | Básica                               |
| **Observabilidad**      | Prometheus, Jaeger, Kiali       | Hubble                              |
| **Rendimiento**        | Bueno                            | Excelente                           |
| **Varios clústeres**      | Amplia compatibilidad                          | Cluster Mesh                        |

#### Cuándo elegir cada opción

**Elija Istio:**

* La gestión del tráfico L7 es un requisito central
* Se necesitan funciones potentes de malla de servicios
* Se necesitan herramientas completas de observabilidad y depuración

**Elija Cilium:**

* Se está considerando reemplazar CNI
* La seguridad de red es la principal preocupación
* La optimización del rendimiento es importante
* Se quiere aprovechar la tecnología eBPF

**Uso conjunto:**

* Se puede usar Cilium como CNI e Istio como malla de servicios
* Sin embargo, tenga en cuenta la superposición de funciones y el aumento de la complejidad

## Optimización específica para EKS

Para las cargas de trabajo ambient que utilizan el trunking de VPC CNI Pod ENI y SecurityGroupPolicy, consulte los [requisitos previos de EKS ambient](https://istio.io/latest/docs/ambient/install/platform-prerequisites/#amazon-elastic-kubernetes-service-eks): la aplicación estricta de los grupos de seguridad de Pods puede interrumpir las sondas de estado de enlace local. Las opciones documentadas incluyen el modo de aplicación estándar o las sondas exec; evalúe las implicaciones de las políticas antes de cambiar el modo de CNI.

### Integración de IAM Roles for Service Accounts (IRSA)

EKS Pod Identity es otra opción compatible para las credenciales de la API de AWS en nodos respaldados por EC2. Requiere Pod Identity Agent y AWS SDK compatibles; no utiliza la anotación de rol de IRSA. Ninguno de los dos mecanismos sustituye la identidad de carga de trabajo SPIFFE de Istio.

Configure IRSA para permitir que las cargas de trabajo de Istio accedan de forma segura a los servicios de AWS.

#### Configuración de IRSA

```bash
# 1. Create OIDC provider
eksctl utils associate-iam-oidc-provider \
    --cluster my-cluster \
    --approve

# 2. Create IAM policy
cat <<EOF > app-policy.json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::my-bucket",
                "arn:aws:s3:::my-bucket/*"
            ]
        }
    ]
}
EOF

aws iam create-policy \
    --policy-name MyAppS3Policy \
    --policy-document file://app-policy.json

# 3. Link IAM Role to Service Account
eksctl create iamserviceaccount \
    --cluster my-cluster \
    --namespace default \
    --name my-app-sa \
    --role-name my-app-role \
    --attach-policy-arn "arn:aws:iam::<ACCOUNT_ID>:policy/MyAppS3Policy" \
    --approve
```

#### Uso de Istio con IRSA

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-app-sa
  namespace: default
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::<ACCOUNT_ID>:role/my-app-role
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
  namespace: default
spec:
  selector:
    matchLabels:
      app: my-app
  template:
    metadata:
      labels:
        app: my-app
    spec:
      serviceAccountName: my-app-sa  # Using IRSA
      containers:
      - name: app
        image: my-app:latest
        env:
        - name: AWS_REGION
          value: us-west-2
```

### Integración con AWS Certificate Manager (ACM)

Cómo usar certificados de ACM con Istio Gateway.

#### Terminación de TLS en NLB

```yaml
apiVersion: v1
kind: Service
metadata:
  name: istio-ingressgateway
  namespace: istio-system
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-type: "external"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-ssl-cert: "arn:aws:acm:region:account:certificate/cert-id"
    service.beta.kubernetes.io/aws-load-balancer-ssl-ports: "443"
    service.beta.kubernetes.io/aws-load-balancer-backend-protocol: "tcp"
spec:
  type: LoadBalancer
  selector:
    istio: ingressgateway
  ports:
  - name: https
    port: 443
    targetPort: 8080
```

Esta es una variante independiente: TLS de ACM termina en el NLB y el destino recibe HTTP sin cifrar. Sustituya el Gateway TLS por este listener HTTP en el puerto 443 del Service; no utilice TLS SIMPLE ni una redirección a HTTPS para este backend.

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: nlb-terminated-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: http-after-nlb
      protocol: HTTP
    hosts:
    - "myapp.example.com"
```

#### Terminación de TLS en Istio (ACM Private CA)

```bash
# Generate a private key and CSR locally; clients must trust this private CA
openssl req -new -newkey rsa:2048 -nodes \
  -keyout private-key.pem -out csr.pem \
  -subj '/CN=myapp.example.com' -addext 'subjectAltName=DNS:myapp.example.com'

CA_ARN='arn:aws:acm-pca:region:account:certificate-authority/ca-id'
CERT_ARN=$(aws acm-pca issue-certificate \
  --certificate-authority-arn "$CA_ARN" \
  --csr fileb://csr.pem \
  --signing-algorithm SHA256WITHRSA \
  --validity Value=365,Type=DAYS \
  --query CertificateArn --output text)
aws acm-pca wait certificate-issued \
  --certificate-authority-arn "$CA_ARN" --certificate-arn "$CERT_ARN"
aws acm-pca get-certificate \
  --certificate-authority-arn "$CA_ARN" --certificate-arn "$CERT_ARN" \
  --output json > issued-certificate.json
jq -r '.Certificate + "\n" + .CertificateChain' issued-certificate.json > certificate-chain.pem
kubectl create secret tls my-tls-secret \
  --cert=certificate-chain.pem --key=private-key.pem -n istio-system
```

```yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: my-gateway
  namespace: istio-system
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 443
      name: https
      protocol: HTTPS
    tls:
      mode: SIMPLE
      credentialName: my-tls-secret  # ACM certificate
    hosts:
    - "myapp.example.com"
```

La emisión del certificado por sí sola no instala ni renueva el Secret. Automatice la renovación y las actualizaciones del Secret; no se puede usar directamente un ARN de ACM como `credentialName` de Istio.

### Integración con CloudWatch Container Insights

Implemente una supervisión unificada enviando métricas de Istio a CloudWatch.

#### Configuración de CloudWatch Agent

```bash
# For EC2-backed EKS; OIDC association is required for this IRSA path
kubectl create namespace amazon-cloudwatch --dry-run=client -o yaml | kubectl apply -f -
eksctl create iamserviceaccount \
  --cluster my-cluster --namespace amazon-cloudwatch --name cwagent-prometheus \
  --attach-policy-arn arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy --approve
curl -fsSL -o prometheus-eks.yaml \
  https://raw.githubusercontent.com/aws-samples/amazon-cloudwatch-container-insights/latest/k8s-deployment-manifest-templates/deployment-mode/service/cwagent-prometheus/prometheus-eks.yaml
# Review/pin this manifest; merge the Istio scrape jobs and EMF declarations below before applying
kubectl apply -f prometheus-eks.yaml
kubectl rollout status deployment/cwagent-prometheus -n amazon-cloudwatch
```

Un namespace y un ServiceAccount por sí solos no despliegan el agente. El manifiesto oficial proporciona el Deployment, RBAC y ConfigMaps montados. Conserve la anotación de IRSA si una herramienta de despliegue reemplaza los ServiceAccounts. Si ya existe una instalación, actualice la configuración propietaria en lugar de desplegar un segundo recopilador.

#### Recopilación de métricas de Prometheus

```yaml
# prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-config
  namespace: amazon-cloudwatch
data:
  prometheus.yaml: |
    global:
      scrape_interval: 1m
      scrape_timeout: 10s

    scrape_configs:
    # Istio Control Plane metrics
    - job_name: 'istiod'
      kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
          - istio-system
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app, __meta_kubernetes_pod_container_port_name]
        action: keep
        regex: istiod;http-monitoring

    # Envoy sidecar metrics
    - job_name: 'envoy-stats'
      metrics_path: /stats/prometheus
      kubernetes_sd_configs:
      - role: pod
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: '.*-envoy-prom'
```

Combine una declaración con `prometheus-cwagentconfig` en `logs.metrics_collected.prometheus.emf_processor.metric_declaration`; un ConfigMap de recopilación por sí solo no publica métricas personalizadas de CloudWatch. Conserve `prometheus_config_path` y otros ajustes del manifiesto y, después, vuelva a desplegar o reinicie el agente. Por ejemplo:

```json
{
  "source_labels": ["job"],
  "label_matcher": "^envoy-stats$",
  "dimensions": [["ClusterName", "job"]],
  "metric_selectors": ["^istio_requests_total$", "^istio_tcp_received_bytes_total$"]
}
```

#### Consulta de CloudWatch Logs Insights

Ejecute estas consultas por separado. Requieren que un recopilador de registros haya ingerido los registros del proxy; la recopilación de Prometheus no recopila registros de acceso. La consulta de latencia presupone JSON estructurado con un campo numérico `request_duration_ms` (configúrelo a partir de Envoy `%DURATION%` o analice primero su formato).

```text
# Istio error log analysis
fields @timestamp, @message
| filter @logStream like /istio-proxy/
| filter @message like /error/
| sort @timestamp desc
| limit 100

```

```text
# Request latency analysis
fields @timestamp, request_duration_ms
| filter @logStream like /istio-proxy/
| stats avg(request_duration_ms), max(request_duration_ms), pct(request_duration_ms, 95) by bin(5m)
```

### Ajustes de optimización de EKS

#### 1. Optimización de recursos de los Pods

```yaml
# Envoy sidecar resource optimization
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  meshConfig:
    defaultConfig:
      concurrency: 2  # Envoy worker threads, not a connection-pool limit
      proxyMetadata:
        # EKS optimization
        ISTIO_META_DNS_CAPTURE: "true"
  values:
    global:
      proxy:
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 2000m
            memory: 1024Mi
```

#### 2. Consideraciones sobre Cluster Autoscaler

HPA escala las réplicas y necesita Metrics Server y solicitudes de recursos; Cluster Autoscaler/Karpenter escala los nodos. Configure el HPA existente gestionado por Helm Chart en lugar de crear otro que compita con él.

```yaml
# Istio Gateway Autoscaling
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: istio-ingressgateway
  namespace: istio-system
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: istio-ingressgateway
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

#### 3. Presupuesto de interrupción de Pods

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: istio-ingressgateway
  namespace: istio-system
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: istio-ingressgateway
```

## Prácticas recomendadas

### 1. Guía para elegir un balanceador de carga

**Use NLB:**

* gRPC, WebSocket y otras conexiones de larga duración
* Gestión de millones de solicitudes por segundo
* Se requiere una IP estática
* Terminación de TLS en Istio

**Use ALB:**

* Solo HTTP/HTTPS
* Enrutamiento basado en rutas
* Se requiere seguridad WAF
* Integración de autenticación con Cognito

### 2. Ubicación de la terminación de TLS

**Terminar en el balanceador de carga:**

* Renovación automática de certificados de ACM
* Gestión sencilla
* Menor carga para Istio

**Terminar en Istio:**

* Se requiere cifrado de extremo a extremo
* Control detallado de las políticas TLS
* Uso de mTLS

### 3. Optimización de costos

* **Instancias Spot**: utilícelas para las cargas de trabajo de Istio Gateway
* **Instancias Graviton**: ahorre costos con instancias basadas en ARM
* **Límites de recursos**: establezca límites de recursos adecuados para los sidecars
* **Modo ambient**: considere esta opción para eliminar la sobrecarga de los sidecars

### 4. Seguridad

* **IRSA**: acceda a los servicios de AWS con roles de IAM
* **Grupos de seguridad**: aplique el principio de privilegio mínimo
* **mTLS**: habilite el cifrado entre servicios
* **Política de red**: habilite su aplicación con Amazon VPC CNI, Cilium o Calico; verifique la compatibilidad de la plataforma

### 5. Supervisión

* **CloudWatch**: registros y métricas unificados
* **X-Ray**: rastreo distribuido
* **Prometheus + Grafana**: métricas detalladas
* **Kiali**: visualización de la malla de servicios

## Próximos pasos

Si completó la integración con AWS, consulte los siguientes documentos:

1. [**Gestión del tráfico**](traffic-management/README.md): funciones avanzadas de gestión del tráfico
2. [**Seguridad**](security/README.md): mTLS y autenticación/autorización
3. [**Observabilidad**](observability/README.md): recopilación de métricas, registros y trazas

## Referencias

* [AWS Load Balancer Controller](https://kubernetes-sigs.github.io/aws-load-balancer-controller/)
* [Prácticas recomendadas de EKS - Redes](https://docs.aws.amazon.com/eks/latest/best-practices/networking.html)
* [Documentación de VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/)
* [Documentación de Cilium](https://docs.cilium.io/)
* [AWS Container Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights.html)

* [Anotaciones](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/)
* [Anotaciones de Ingress](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/)
* [v3.8.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.8.0)
* [Metadatos de Helm Chart de AWS Load Balancer Controller](https://raw.githubusercontent.com/aws/eks-charts/master/stable/aws-load-balancer-controller/Chart.yaml)
* [Instalar AWS Load Balancer Controller con Helm - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html)
* [Listeners TLS para servicios de VPC Lattice - Amazon VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/latest/ug/tls-listeners.html)
* [issue-certificate](https://docs.aws.amazon.com/cli/latest/reference/acm-pca/issue-certificate.html)
* [get-certificate](https://docs.aws.amazon.com/cli/latest/reference/acm-pca/get-certificate.html)
* [Configuración de Prometheus para ContainerInsights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights-Prometheus-Setup.html)
* [Recopilar fuentes adicionales de Prometheus e importar esas métricas - Amazon CloudWatch](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/ContainerInsights-Prometheus-Setup-configure.html)
* [Descubra cómo EKS Pod Identity concede a los Pods acceso a los servicios de AWS - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
* [Limitar el tráfico de los Pods con políticas de red de Kubernetes - Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
* [Proxy DNS](https://istio.io/latest/docs/ops/configuration/traffic-management/dns-proxy/)
