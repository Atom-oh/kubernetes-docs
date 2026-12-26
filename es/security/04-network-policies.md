# Políticas de red

> **Base de revisión**: OpenAPI de Kubernetes 1.35, Cilium 1.20.6, Calico 3.32.2 y documentación actual de AWS. Las comprobaciones sin conexión no establecen la compatibilidad con un clúster.
> **Última actualización**: 19 de diciembre de 2026

Las NetworkPolicy de Kubernetes son reglas de firewall que controlan el tráfico entre Pods. Este documento abarca NetworkPolicy básicas y las extensiones de Cilium/Calico. Las secciones son ejemplos independientes; combinar todas las políticas cambiaría los permisos efectivos. No se realizó ningún despliegue en un clúster o en la nube ni ninguna prueba de conectividad en vivo.

## Tabla de contenido

1. [Descripción general de las políticas de red](#network-policy-overview)
2. [Especificación de NetworkPolicy de Kubernetes](#kubernetes-networkpolicy-spec)
3. [Políticas de denegación predeterminada](#default-deny-policies)
4. [Orden y evaluación de las políticas](#policy-order-and-evaluation)
5. [Extensiones de políticas de red de Cilium](#cilium-network-policy-extensions)
6. [Extensiones de políticas de red de Calico](#calico-network-policy-extensions)
7. [Patrones de diseño](#design-patterns)
8. [Pruebas de políticas de red](#testing-network-policies)
9. [Consideraciones para EKS](#eks-considerations)
10. [Herramientas de visualización](#visualization-tools)

---

## Descripción general de las políticas de red {#network-policy-overview}

### ¿Qué es una política de red?

NetworkPolicy de Kubernetes selecciona Pods de su propio espacio de nombres y controla el tráfico de entrada y salida admitido. Un Pod que no tenga una política que lo seleccione para una dirección no queda aislado por NetworkPolicy en esa dirección; el enrutamiento, los grupos de seguridad, las NACL y otros motores de políticas aún pueden impedir la conectividad.

**Ambos extremos deben permitir** una conexión entre Pods: las reglas efectivas de salida del origen y las reglas efectivas de entrada del destino deben permitirla. El tráfico de retorno de una conexión permitida se permite de forma implícita. Un complemento de red compatible implementa las políticas de forma asíncrona; la mera existencia de un objeto de API no demuestra que se aplique. El tráfico de nodos/hostNetwork y los protocolos que no sean TCP/UDP/SCTP requieren una revisión específica de la implementación. Los diagramas siguientes muestran la intención de la política, no garantizan la conectividad.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    No Network Policy (Default State)                     │
│                                                                         │
│    ┌─────────┐        ┌─────────┐        ┌─────────┐                   │
│    │  Pod A  │◀──────▶│  Pod B  │◀──────▶│  Pod C  │                   │
│    └─────────┘        └─────────┘        └─────────┘                   │
│         ▲                  ▲                  ▲                         │
│         │                  │                  │                         │
│         └──────────────────┴──────────────────┘                         │
│              Free communication between all Pods                         │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                    With Network Policy Applied                           │
│                                                                         │
│    ┌─────────┐        ┌─────────┐        ┌─────────┐                   │
│    │  Pod A  │───────▶│  Pod B  │        │  Pod C  │                   │
│    └─────────┘        └─────────┘        └─────────┘                   │
│                            ▲                                            │
│                            │ Allowed                                    │
│                       ┌────┴────┐                                       │
│                       │Controlled│                                      │
│                       │by Policy │                                      │
│                       └─────────┘                                       │
└─────────────────────────────────────────────────────────────────────────┘
```

### Características de las políticas de red

| Propiedad | Descripción |
|----------|-------------|
| **Alcance de espacio de nombres** | NetworkPolicy se aplica a los recursos de un espacio de nombres |
| **Aditiva** | Las reglas de permiso de las NetworkPolicy de Kubernetes que seleccionan el recurso se combinan en una unión para cada dirección; las denegaciones de Cilium, los niveles de Calico y las políticas administrativas de AWS tienen semánticas distintas |
| **Aplicación selectiva** | Los Pods de destino se especifican mediante podSelector |
| **Control direccional** | Control independiente de Ingress (entrada) y Egress (salida) |
| **Dependiente de CNI** | El complemento de CNI debe admitir NetworkPolicy |

### Compatibilidad de CNI con NetworkPolicy

| CNI | NetworkPolicy básica | Extensiones | Política L7 |
|-----|---------------------|------------|-----------|
| **Cilium** | ✓ | CiliumNetworkPolicy, CiliumClusterwideNetworkPolicy | ✓ |
| **Calico** | ✓ | GlobalNetworkPolicy, NetworkSet, Tier | Integración opcional con Istio/Dikastes; verifique el producto y las versiones desplegados |
| **Weave Net (proyecto archivado)** | Compatibilidad histórica | Referencia heredada; evalúe una implementación mantenida para los nuevos despliegues | ✗ |
| **Flannel por sí solo** | No aplica políticas por sí mismo | Se necesita un motor de políticas independiente que sea compatible | ✗ |
| **Amazon VPC CNI** | ✓ cuando está habilitado en nodos Linux de EC2 compatibles | NetworkPolicy estándar; ClusterNetworkPolicy con VPC CNI 1.21+ | Egress de DNS en nodos de EKS Auto Mode; consulte las consideraciones para EKS |

---

## Especificación de NetworkPolicy de Kubernetes {#kubernetes-networkpolicy-spec}

### Estructura básica

Especifique `policyTypes` explícitamente. Si se omite, Kubernetes usa Ingress de forma predeterminada y añade Egress cuando hay al menos una regla de salida. Las matrices de reglas vacías, por sí solas, no implican ambas direcciones.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-policy
  namespace: default
spec:
  # Select Pods to apply policy
  podSelector:
    matchLabels:
      app: web

  # Policy types (auto-inferred if omitted)
  policyTypes:
    - Ingress
    - Egress

  # Ingress rules (inbound traffic)
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
        - namespaceSelector:
            matchLabels:
              project: myproject
        - ipBlock:
            cidr: 172.17.0.0/16
            except:
              - 172.17.1.0/24
      ports:
        - protocol: TCP
          port: 80
        - protocol: TCP
          port: 443

  # Egress rules (outbound traffic)
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: database
      ports:
        - protocol: TCP
          port: 5432
```

### podSelector

Selecciona los Pods a los que se aplica la política en su propio espacio de nombres. Los siguientes son fragmentos alternativos de especificación, no recursos de API independientes.

```yaml
# Apply to Pods with specific labels
spec:
  podSelector:
    matchLabels:
      app: api
      version: v1

---
# Apply to all Pods (empty selector)
spec:
  podSelector: {}

---
# Using matchExpressions
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - api
          - web
      - key: environment
        operator: NotIn
        values:
          - development
```

### namespaceSelector

Selecciona espacios de nombres por etiquetas, incluido el espacio de nombres actual si coincide. `name` no es una etiqueta que se asigne automáticamente al espacio de nombres. Use la etiqueta inmutable integrada `kubernetes.io/metadata.name` para especificar el nombre exacto de un espacio de nombres; restrinja quién puede modificar las etiquetas personalizadas de tenencia.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-from-monitoring
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        # Allow all Pods from monitoring namespace
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
        # Allow specific Pods from production namespace
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: production
          podSelector:
            matchLabels:
              role: frontend
```

**Nota:** Distinción entre AND y OR cuando se usan juntos `namespaceSelector` y `podSelector`:

```yaml
# OR condition (two separate peer entries)
ingress:
  - from:
      - namespaceSelector:    # Rule 1
          matchLabels:
            kubernetes.io/metadata.name: team-a
      - podSelector:          # Rule 2
          matchLabels:
            role: frontend

---
# AND condition (single rule)
ingress:
  - from:
      - namespaceSelector:    # Both conditions must be met
          matchLabels:
            kubernetes.io/metadata.name: team-a
        podSelector:
          matchLabels:
            role: frontend
```

### ipBlock

Un `ipBlock` permite el bloque CIDR menos los rangos `except` de esa regla. Una excepción no es una denegación global, y otra política puede permitir ese tráfico. La traducción de direcciones de Service/balanceador de carga puede cambiar el origen o el destino que ve el CNI; verifique la ruta real. Los CIDR de documentación siguientes son ilustrativos, no puntos de conexión de producción a los que se pueda acceder.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-external-traffic
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: public-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        # Example private source range; not a guarantee of the load balancer source IP
        - ipBlock:
            cidr: 10.0.0.0/8
        # Allow specific external IP
        - ipBlock:
            cidr: 203.0.113.0/24
  egress:
    - to:
        # Allow external API server access
        - ipBlock:
            cidr: 0.0.0.0/0
            except:
              - 10.0.0.0/8      # Exclude internal networks
              - 172.16.0.0/12
              - 192.168.0.0/16
      ports:
        - protocol: TCP
          port: 443
```

### ports

Especifique los puertos y protocolos permitidos. `endPort` requiere un puerto inicial numérico y compatibilidad del CNI con rangos; un puerto con nombre no puede ser el inicio de un rango. La aceptación por parte de la API no demuestra que todos los complementos apliquen la regla.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: port-specific-policy
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - ports:
        # Specific ports
        - protocol: TCP
          port: 80
        - protocol: TCP
          port: 443
        # Port range (Kubernetes 1.25+)
        - protocol: TCP
          port: 8000
          endPort: 8080
        # Named port
        - protocol: TCP
          port: http
```

---

## Políticas de denegación predeterminada {#default-deny-policies}

Una línea base vacía no aporta permisos; otras políticas que seleccionen el recurso aún pueden permitir el tráfico. El comportamiento de las conexiones existentes después de un cambio de política depende de la implementación y debe probarse por separado.

### Denegar Ingress de forma predeterminada

Línea base de aislamiento de Ingress sin permisos propios. Otras políticas que seleccionen el recurso aún pueden permitir Ingress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: production
spec:
  podSelector: {}  # Apply to all Pods
  policyTypes:
    - Ingress
  # No ingress rules = block all inbound traffic
```

### Denegar Egress de forma predeterminada

Línea base de aislamiento de Egress sin permisos propios. Otras políticas que seleccionen el recurso aún pueden permitir Egress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Egress
  # No egress rules = block all outbound traffic
```

### Denegación total (Ingress + Egress)

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

### Denegación predeterminada con DNS permitido

Este perfil presupone CoreDNS basado en Pods en `kube-system` con `k8s-app=kube-dns`. Permite tanto TCP como UDP 53. Si DNS tiene aislamiento de Ingress, su política también debe permitir a los clientes. NodeLocal DNSCache y CoreDNS local al nodo de Auto Mode requieren el perfil real de la ruta/IP del resolvedor; no aplique allí este selector de Pods sin modificarlo.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress-allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

### Política predeterminada de arquitectura de confianza cero

Se incluyen ambas direcciones de frontend→API. Esto no permite el tráfico entrante al frontend ni el tráfico API→base de datos; añada solo los flujos revisados. Use el supuesto anterior de DNS basado en Pods.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: zero-trust-default
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
```

## Orden y evaluación de las políticas {#policy-order-and-evaluation}

### Reglas de evaluación de políticas

Para cada extremo y dirección, evalúe solo las **NetworkPolicy de Kubernetes** que lo seleccionan, como se indica a continuación. Después, compruebe la dirección del otro extremo y todos los demás controles de red. Una política que solo define Ingress no aísla Egress.

```
┌─────────────────────────────────────────────────────────────────┐
│                  NetworkPolicy Evaluation Flow                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. Are there policies that apply to the Pod?                   │
│     │                                                           │
│     ├─ No → Allow all traffic (default behavior)                │
│     │                                                           │
│     └─ Yes → Start policy evaluation                            │
│              │                                                  │
│              ▼                                                  │
│  2. Is there a policy for this direction (Ingress/Egress)?      │
│     │                                                           │
│     ├─ No → Allow traffic in that direction                     │
│     │                                                           │
│     └─ Yes → Start rule matching                                │
│              │                                                  │
│              ▼                                                  │
│  3. Does traffic match one or more rules?                       │
│     │                                                           │
│     ├─ Matched → Allow traffic                                  │
│     │                                                           │
│     └─ Not matched → Block traffic                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Combinación de varias políticas

Cuando varias NetworkPolicy se aplican al mismo Pod, se combinan todas las reglas de las políticas (unión):

```yaml
---
# Policy 1: Allow traffic from frontend
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
---
# Policy 2: Allow traffic from monitoring
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitoring
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 8080
        - protocol: TCP
          port: 9090
```

**Resultado:** Ingress de la API permite Pods de frontend por el puerto 8080 y Pods del espacio de nombres monitoring por los puertos 8080/9090. Las reglas de Egress de esos Pods, los servicios que realmente están escuchando y los demás controles de red también deben permitir la conexión.

### Orden de evaluación de las políticas

La API de NetworkPolicy de Kubernetes no tiene prioridad ni una regla de denegación explícita. Su unión de permisos no describe el orden de políticas ni las acciones por nivel de Calico, las denegaciones explícitas de Cilium ni la evaluación de políticas administrativas de AWS:

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   Policy A    Policy B    Policy C                              │
│   (allow X)   (allow Y)   (allow Z)                             │
│       │           │           │                                 │
│       └───────────┼───────────┘                                 │
│                   │                                             │
│                   ▼                                             │
│           ┌───────────────┐                                     │
│           │     Union     │                                     │
│           │ (X OR Y OR Z) │                                     │
│           └───────────────┘                                     │
│                   │                                             │
│                   ▼                                             │
│           Final allowed traffic:                                │
│           X, Y, Z all allowed                                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Extensiones de políticas de red de Cilium {#cilium-network-policy-extensions}

Estos ejemplos usan el esquema de políticas publicado para Cilium 1.20.6 y no indican que se actualicen todos los clústeres. Las reglas HTTP necesitan una ruta de proxy L7 compatible. El encadenamiento de AWS VPC CNI tiene limitaciones documentadas para funciones avanzadas, incluidas las políticas L7; no dé por sentado que estos ejemplos HTTP funcionan en ese modo. Una identidad de seguridad numérica de Cilium es una asignación a un conjunto de etiquetas, no un identificador permanente de la aplicación.

### CiliumNetworkPolicy

Cilium amplía las NetworkPolicy básicas con funciones más potentes.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: cilium-l7-policy
  namespace: production
spec:
  # Endpoint selection
  endpointSelector:
    matchLabels:
      app: api

  # L3/L4 rules (similar to basic NetworkPolicy)
  ingress:
    - fromEndpoints:
        - matchLabels:
            app: frontend
      toPorts:
        - ports:
            - port: "8080"
              protocol: TCP
          # L7 rules (Cilium extension)
          rules:
            http:
              - method: GET
                path: "/api/v1/.*"
              - method: POST
                path: "/api/v1/users"
                headers:
                  - 'Content-Type: application/json'
```

### Política HTTP L7

Las reglas HTTP de Cilium filtran las solicitudes que ve su proxy L7; no autentican claves de API ni establecen roles de administrador. Quien realiza la llamada puede proporcionar un encabezado `X-User-Role`. Este ejemplo filtra los métodos, las rutas y un `Content-Type` exacto. Aplique la autenticación y autorización en la aplicación o en una puerta de enlace autenticada. La inspección HTTP no descifra automáticamente TLS de extremo a extremo. Revise otras políticas que puedan permitir el mismo tráfico en L4.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: http-api-policy
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: api-server
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: web-frontend
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
      rules:
        http:
        - method: GET
          path: /api/v1/products
        - method: GET
          path: /api/v1/products/[0-9]+
        - method: POST
          path: /api/v1/orders
          headerMatches:
          - name: Content-Type
            value: application/json
```

[API HTTP (Cilium 1.20.6)](https://github.com/cilium/cilium/blob/v1.20.6/pkg/policy/api/http.go)

### Política Kafka L7

El esquema CNP publicado para Cilium 1.20.6 admite reglas L7 de HTTP y DNS, pero no incluye `rules.kafka`. La receta anterior con `role`, `topic` y `clientID` no es una API actual desplegable. Restrinja la conectividad con los brokers mediante políticas de red y, después, aplique los permisos de productores/consumidores para `orders` y `events` mediante autenticación y ACL de Kafka. Un ID de cliente no es una entidad principal autenticada.

Este ejemplo L4 presupone un listener TLS de broker ya configurado en TCP 9093, clientes en el mismo espacio de nombres y autorización independiente de Egress/DNS para los clientes. No configura TLS, ACL de broker ni permisos para temas.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: kafka-client-network-access
  namespace: data
spec:
  endpointSelector:
    matchLabels:
      app: kafka
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: producer
    - matchLabels:
        app: consumer
    toPorts:
    - ports:
      - port: '9093'
        protocol: TCP
```

[Esquema CNP (Cilium 1.20.6)](https://github.com/cilium/cilium/blob/v1.20.6/pkg/k8s/apis/cilium.io/client/crds/v2/ciliumnetworkpolicies.yaml)

### Política DNS L7

Este ejemplo usa CoreDNS basado en Pods. `ANY` en el puerto 53 abarca UDP y TCP. El permiso para consultas DNS y el permiso para conectarse a una IP devuelta son independientes: resolver el nombre de la base de datos que aparece abajo no permite conexiones a esa base de datos. Sustituya el dominio de ejemplo, tenga en cuenta los sufijos de búsqueda de DNS, la caché y el TTL, y verifique el perfil real del resolvedor. Las reglas FQDN aprenden IP a partir de DNS; no autentican a un cliente de SaaS ni sustituyen la autorización TLS/de la aplicación.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: dns-policy
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: web
  egress:
  - toEndpoints:
    - matchLabels:
        k8s:io.kubernetes.pod.namespace: kube-system
        k8s:k8s-app: kube-dns
    toPorts:
    - ports:
      - port: '53'
        protocol: ANY
      rules:
        dns:
        - matchName: api.example.com
        - matchName: database.production.svc.cluster.local
  - toFQDNs:
    - matchName: api.example.com
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

### CiliumClusterwideNetworkPolicy

El recurso tiene alcance de clúster, mientras que su selector limita explícitamente el alcance a `production/app=api`. Permite Pods de gateway por TCP 8080. Solo controla Ingress; el aislamiento de Egress/DNS y el Egress propio del gateway requieren las políticas correspondientes. El ejemplo anterior que permitía a todos los extremos conectarse al clúster/a world no era una política de denegación predeterminada.

```yaml
apiVersion: cilium.io/v2
kind: CiliumClusterwideNetworkPolicy
metadata:
  name: production-api-from-edge
spec:
  endpointSelector:
    matchLabels:
      k8s:io.kubernetes.pod.namespace: production
      app: api
  ingress:
  - fromEndpoints:
    - matchLabels:
        k8s:io.kubernetes.pod.namespace: gateway-system
        app: edge-proxy
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
```

### Política de Cilium basada en entidades

`host` incluye el nodo local y sus contenedores con host-network; `cluster` incluye más que los Pods de las aplicaciones. `world` abarca extremos fuera del clúster y no es una lista de permisos detallada para Internet/SaaS. Use reglas CIDR/FQDN explícitas para restringir el acceso externo. Este ejemplo solo permite que un cliente de Kubernetes API con etiqueta acceda por TCP 443; configure por separado su punto de conexión de API, la confianza TLS, las credenciales y RBAC. La identidad de origen puede cambiar a través de las rutas de red del plano de control administrado, así que inspeccione la identidad real del flujo en lugar de ampliar Ingress a todo el clúster.

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: kubernetes-api-client
  namespace: production
spec:
  endpointSelector:
    matchLabels:
      app: kubernetes-api-client
  egress:
  - toEntities:
    - kube-apiserver
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

## Extensiones de políticas de red de Calico {#calico-network-policy-extensions}

Los ejemplos de políticas/Tier siguen los recursos de Calico Open Source 3.32.2. `projectcalico.org/v3` requiere el servidor de API de Calico compatible o el flujo de trabajo correspondiente de `calicoctl`; no es la API de almacenamiento sin procesar de Kubernetes `crd.projectcalico.org/v1`. Verifique el almacén de datos/API instalado antes de aplicar los ejemplos. Las acciones ordenadas y la delegación entre niveles de Calico son distintas de la API aditiva de NetworkPolicy de Kubernetes.

La documentación actual de Open Source también describe la [integración de capa de aplicación con Istio/Dikastes](https://docs.tigera.io/calico/latest/network-policy/istio/app-layer-policy). La API HTTPMatch requiere esa configuración independiente y admite reglas Allow de Ingress. Los ejemplos de Calico que aparecen a continuación cubren políticas L3/L4; esta revisión no desplegó ni probó la integración L7.

### Calico NetworkPolicy

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: calico-policy
  namespace: production
spec:
  # Policy order (lower = evaluated first)
  order: 100

  selector: app == 'api'

  types:
    - Ingress
    - Egress

  ingress:
    - action: Allow
      protocol: TCP
      source:
        selector: app == 'frontend'
      destination:
        ports:
          - 8080

  egress:
    - action: Allow
      protocol: TCP
      destination:
        selector: app == 'database'
        ports:
          - 5432
```

### GlobalNetworkPolicy

Estos dos recursos globales solo seleccionan cargas de trabajo del espacio de nombres `production`. Un `selector: all()` sin restricciones también puede afectar a los extremos de host; no aplique una denegación a todo el clúster sin especificar claramente el alcance y una vía de recuperación. Dentro de un nivel, primero se evalúa el `order` más bajo. El ejemplo permite DNS basado en Pods y, de lo contrario, proporciona una línea base de denegación; añada los flujos de aplicaciones revisados y tenga en cuenta las acciones de niveles superiores.

```yaml
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: production-default-deny
spec:
  namespaceSelector: projectcalico.org/name == 'production'
  selector: all()
  order: 1000
  types:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: production-allow-dns
spec:
  namespaceSelector: projectcalico.org/name == 'production'
  selector: all()
  order: 100
  types:
  - Egress
  egress:
  - action: Allow
    protocol: UDP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
  - action: Allow
    protocol: TCP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
```

### NetworkSet

Los selectores de NetworkSet coinciden con `metadata.labels`, no con el nombre del recurso. El primer conjunto tiene alcance de espacio de nombres; el conjunto bloqueado es global y lo usa el ejemplo del nivel de seguridad que aparece a continuación. Todos los CIDR son rangos de documentación y deben sustituirse por destinos revisados. El ejemplo de Egress permite TCP 443 al conjunto con etiqueta y alcance de espacio de nombres; DNS se especifica en una regla aparte.

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkSet
metadata:
  name: external-apis
  namespace: production
  labels:
    network-role: external-api
spec:
  nets:
  - 203.0.113.0/24
  - 198.51.100.10/32
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkSet
metadata:
  name: blocked-ips
  labels:
    network-role: blocked
spec:
  nets:
  - 192.0.2.0/24
---
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: allow-external-apis
  namespace: production
spec:
  selector: app == 'web'
  types:
  - Egress
  egress:
  - action: Allow
    protocol: TCP
    destination:
      selector: network-role == 'external-api'
      ports:
      - 443
```

### Políticas basadas en Tier

Los niveles están disponibles en la versión de Calico Open Source indicada, no solo en Enterprise. Un nivel que selecciona tráfico aplica `Deny` de forma predeterminada cuando ninguna regla actúa. Por tanto, el nivel `deny-known-threats` usa explícitamente `defaultAction: Pass` para que el tráfico no relacionado pueda llegar a las políticas siguientes. `Pass` es delegación, no permiso. `global()` va en `namespaceSelector`; el selector de etiquetas independiente identifica el GlobalNetworkSet. Añada las políticas del nivel de aplicación y verifique el comportamiento de cualquier perfil final/nivel predeterminado antes del despliegue; crear un Tier vacío no constituye una política completa de aislamiento de aplicaciones.

```yaml
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: security
spec:
  order: 100
  defaultAction: Pass
---
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: platform
spec:
  order: 200
  defaultAction: Pass
---
apiVersion: projectcalico.org/v3
kind: Tier
metadata:
  name: application
spec:
  order: 300
  defaultAction: Deny
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: security.block-known-threats
spec:
  tier: security
  order: 100
  selector: all()
  namespaceSelector: projectcalico.org/name == 'production'
  types:
  - Ingress
  ingress:
  - action: Deny
    source:
      selector: network-role == 'blocked'
      namespaceSelector: global()
---
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: platform.allow-dns
spec:
  tier: platform
  order: 100
  selector: all()
  namespaceSelector: projectcalico.org/name == 'production'
  types:
  - Egress
  egress:
  - action: Allow
    protocol: UDP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
  - action: Allow
    protocol: TCP
    destination:
      selector: k8s-app == 'kube-dns'
      namespaceSelector: projectcalico.org/name == 'kube-system'
      ports:
      - 53
```

## Patrones de diseño {#design-patterns}

Estos son **perfiles de políticas alternativos**, no un conjunto para aplicar en conjunto. Reutilizar `production` no hace que ejemplos independientes sean compatibles: sus reglas de permiso se acumularían. Prepare primero los espacios de nombres, las etiquetas de las cargas de trabajo, los puertos de escucha y el perfil DNS real. Los ejemplos se verificaron localmente en cuanto a esquema e intención, pero no se probaron en un clúster.

### Microsegmentación

Este perfil permite frontend→API por TCP 8080 y API→base de datos por TCP 5432 en ambos extremos, además de DNS. Deliberadamente, no hay Egress a Internet ni Ingress externo al frontend. Si se requiere, añada un CIDR/puerto de destino aprobado o un perfil de puerta de enlace de Egress autenticada; excluir RFC1918 de 0.0.0.0/0 no equivale a una lista de permisos de SaaS.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: database
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-from-api
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 5432
```

### Aislamiento de espacios de nombres

El perfil del equipo incluye Ingress **y Egress** dentro del mismo equipo, además de DNS. Los servicios compartidos también necesitan Ingress de destino que permita team-a y un listener TLS 443 real. Restrinja la administración de etiquetas de espacios de nombres; una etiqueta de equipo no constituye por sí sola un límite de confianza independiente.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
  labels:
    team: team-a
    environment: production
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-same-team
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - &id001
      namespaceSelector:
        matchLabels:
          team: team-a
  egress:
  - to:
    - *id001
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-shared-services
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          shared-services: 'true'
      podSelector:
        matchLabels:
          exposed: 'true'
    ports:
    - protocol: TCP
      port: 443
```

### Protección de bases de datos

El espacio de nombres `database` debe existir. Los clientes de producción y los Pods de monitorización necesitan sus propios permisos de Egress. Las reglas de pares TCP 5432 solo permiten el transporte de replicación de PostgreSQL supuesto; configure por separado la autenticación/TLS de la base de datos. TCP 9187 presupone que se instaló un exportador por separado.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-protection
  namespace: database
spec:
  podSelector:
    matchLabels:
      app: postgresql
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          environment: production
      podSelector:
        matchLabels:
          database-access: 'true'
    ports:
    - protocol: TCP
      port: 5432
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9187
  - from:
    - podSelector:
        matchLabels:
          app: postgresql
    ports:
    - protocol: TCP
      port: 5432
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgresql
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

### Política de arquitectura de tres niveles

Suponga que ya existe una carga de trabajo `gateway-system/app=edge-proxy` que termina TLS del cliente y puede llegar a los Pods web por TCP 80. La política de Egress del gateway queda fuera de este espacio de nombres. El Ingress y Egress de los pares de datos usan TCP 5432/6379; los puertos adicionales de replicación/bus de clúster/copia de seguridad dependen de la base de datos elegida y no están implícitos. En un despliegue real, separe los selectores de PostgreSQL y Redis.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: three-tier-default-deny
  namespace: production
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: web
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: gateway-system
      podSelector:
        matchLabels:
          app: edge-proxy
    ports:
    - protocol: TCP
      port: 80
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: app
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: app
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          tier: web
    ports:
    - protocol: TCP
      port: 8080
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-tier-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      tier: data
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          tier: app
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
  - from:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
  egress:
  - to:
    - podSelector:
        matchLabels:
          tier: data
    ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 6379
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: three-tier-dns
  namespace: production
spec:
  podSelector:
    matchExpressions:
    - key: tier
      operator: In
      values:
      - web
      - app
      - data
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

---

## Pruebas de políticas de red {#testing-network-policies}

### Pruebas con netshoot

Use Pods de diagnóstico aprobados y aprovisionados previamente, con imágenes fijadas y permisos revisados. Elija etiquetas de origen y una ubicación de espacio de nombres/nodo que realmente permitan probar la política; un Pod genérico sin etiquetas no representa a la aplicación. Aprovisionar netshoot crea una carga de trabajo y puede entrar en conflicto con la admisión de Pod Security. No cree ni elimine un nombre fijo y compartido `test-pod` como parte de un script de observación. Ejecute sondeos solo contra puntos de prueba propios.

### Pruebas con kubectl exec

Establezca explícitamente el contexto, el espacio de nombres, el Pod existente y el contenedor. Que DNS funcione no significa que TCP funcione; un rechazo de conexión, un listener defectuoso, un error de TLS y una caída por política son resultados distintos. Estos comandos solo prueban la conectividad y no imprimen los cuerpos de respuesta. No se ejecutaron contra un clúster durante esta revisión.

```bash
# Both Pods already exist in the approved test environment.
kubectl --context="$CONTEXT" -n "$NAMESPACE" get pods --show-labels
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- nslookup api-service.production.svc.cluster.local
kubectl --context="$CONTEXT" -n "$NAMESPACE" exec "$ALLOW_POD" \
  -c "$PROBE_CONTAINER" -- curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 5 http://api-service.production.svc.cluster.local:8080/health
```

### Prueba de conectividad de Cilium

`cilium connectivity test` crea recursos de prueba y tráfico; no es un comando de estado de solo lectura. Úselo en un clúster/espacio de nombres aislado y aprobado, con una CLI e imágenes compatibles, destinos externos definidos y un plan de limpieza. Consulte `cilium connectivity test --help` para conocer los filtros de la CLI instalada, en lugar de dar por hecho que siguen existiendo nombres de pruebas históricos. Una batería de pruebas satisfactoria no demuestra la eficacia de todas las políticas de aplicaciones o funciones de encadenamiento de CNI.

### Script de pruebas automatizadas

Este script solo ejecuta sondeos curl acotados en dos Pods existentes; no crea ni elimina recursos del clúster. Defina `CONTEXT`, `NAMESPACE`, `ALLOW_POD`, `DENIED_POD`, `PROBE_CONTAINER` y un `TARGET_URL` no secreto que termine en `/health`. Ambos contenedores necesitan `sh` y `curl`. El primer Pod es un control positivo conocido que tiene permiso para llegar al mismo destino. Las respuestas HTTP de error también demuestran que se puede llegar por la red, ya que esta prueba no valida el estado de salud de la aplicación.

El código de salida 1 significa que el sujeto bloqueado se conectó inesperadamente; el código 2 significa que el resultado es desconocido o hubo un error; el código 3 significa que se agotó el tiempo de espera y hace falta corroborarlo. Un tiempo de espera **nunca** se convierte automáticamente en PASS: correlacione el origen/destino/puerto/hora exactos con un veredicto de caída de política del CNI, mientras comprueba el estado de los extremos, las rutas y los controles de SG/NACL. Las pruebas locales con mocks no afirman que se haya comprobado la aplicación en vivo.

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?Set an approved kubectl context}"
: "${NAMESPACE:?Set the test namespace}"
: "${ALLOW_POD:?Set an existing positive-control Pod}"
: "${DENIED_POD:?Set a different existing policy-subject Pod}"
: "${PROBE_CONTAINER:?Set a container with sh and curl in both Pods}"
: "${TARGET_URL:?Set the same non-secret health URL for both probes}"
if [[ "$ALLOW_POD" == "$DENIED_POD" ||
      ! "$TARGET_URL" =~ ^https?://[A-Za-z0-9.-]+(:[0-9]+)?/health$ ]]; then
  echo "Invalid probe inputs: use different Pods and a plain /health URL." >&2
  exit 2
fi
work=$(mktemp -d "${TMPDIR:-/tmp}/network-policy-probe.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
probe() {
  local pod=$1 result
  if ! result=$(kubectl --context="$CONTEXT" --request-timeout=15s \
      -n "$NAMESPACE" exec "$pod" -c "$PROBE_CONTAINER" -- \
      sh -c 'rc=0
        curl --silent --output /dev/null --connect-timeout 3 --max-time 5 "$1" || rc=$?
        printf "PROBE_EXIT=%s\n" "$rc"' sh "$TARGET_URL" \
      2>"$work/transport-error"); then
    echo "UNKNOWN: kubectl exec/authorization/transport failed." >&2
    return 2
  fi
  if [[ ! "$result" =~ ^PROBE_EXIT=([0-9]+)$ ]]; then
    echo "UNKNOWN: missing or malformed remote probe result." >&2
    return 2
  fi
  printf '%s\n' "${BASH_REMATCH[1]}"
}
allowed=$(probe "$ALLOW_POD") || exit 2
if [[ "$allowed" != 0 ]]; then
  echo "UNKNOWN: positive control could not reach the target." >&2
  exit 2
fi
denied=$(probe "$DENIED_POD") || exit 2
case "$denied" in
  0) echo "FAIL: the intended blocked Pod reached the target."; exit 1 ;;
  28) echo "INCONCLUSIVE: timeout; correlate an actual policy-drop verdict."; exit 3 ;;
  *) echo "UNKNOWN: DNS/TLS/refused/tool error is not proof of a policy drop."; exit 2 ;;
esac
```

## Consideraciones para EKS {#eks-considerations}

### Amazon VPC CNI y NetworkPolicy

Amazon VPC CNI admite políticas de red una vez habilitadas. La guía actual de AWS requiere VPC CNI 1.21+ para las políticas estándar y administrativas, una plataforma de EKS compatible y un kernel Linux 5.10+. La aplicación se limita a nodos Linux de EC2 compatibles, no a Fargate ni a Windows. Use una versión de EKS que siga siendo compatible y verifique la versión compatible del complemento; no deduzca la compatibilidad con EKS a partir de las versiones ascendentes de Kubernetes.

Para un complemento de VPC CNI **administrado por EKS**, conserve su configuración actual al establecer la cadena `"enableNetworkPolicy": "true"` documentada. Lo siguiente modifica el clúster seleccionado después de revisarlo; no actualiza la versión del complemento. Si la versión instalada no es compatible, deténgase y siga primero el procedimiento de actualización documentado.

```bash
# Requires AWS CLI, kubectl and jq; use an approved test cluster.
set -euo pipefail
: "${CLUSTER_NAME:?Set the approved test-cluster name}"
umask 077
aws eks describe-addon --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni   --output json > vpc-cni-before.json
jq -e '(.addon.configurationValues // "{}") | if . == "" then {} else fromjson end
  | .enableNetworkPolicy = "true"' vpc-cni-before.json > vpc-cni-network-policy.json
# Review the saved current version/configuration and the complete merged JSON first.
aws eks update-addon --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni   --configuration-values file://vpc-cni-network-policy.json --resolve-conflicts PRESERVE
```

Compruebe el estado de la actualización y el comportamiento de las políticas antes del despliegue. `--resolve-conflicts PRESERVE` no combina por usted un documento JSON de reemplazo; el ejemplo conserva explícitamente los valores existentes. Guarde la instantánea para poder recuperarse. Una instalación administrada con Helm usa su Helm Chart y valores revisados; no adopte su gestión mediante este comando para complementos administrados. Establecer la variable de entorno inventada `ENABLE_NETWORK_POLICY` no es el procedimiento para habilitar la función.

El modo de inicio estándar puede permitir inicialmente que un Pod nuevo se comunique hasta que se programe su política. `NETWORK_POLICY_ENFORCING_MODE=strict` inicia los Pods aptos con el tráfico denegado y requiere una matriz completa de permisos, incluido DNS; cambiarlo puede interrumpir las cargas de trabajo. Los Pods administrados por controladores son el objetivo de prueba más fiable. La aplicación se realiza en la interfaz principal del Pod, así que inspeccione por separado las interfaces adicionales, el Egress de IPv6 a IPv4, las redes de host y NAT. No instale dos motores para administrar las mismas políticas estándar ni elimine `aws-node` como atajo de migración.

### Políticas de seguridad de red mejorada de EKS (diciembre de 2025)

> **Anunciado**: 15 de diciembre de 2025 · [Fuente](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

La función existe, pero sus recursos usan **`networking.k8s.aws/v1alpha1`**. `ClusterNetworkPolicy` tiene alcance de clúster y requiere `tier`; para Egress basado en DNS se usa `ApplicationNetworkPolicy` en el ejemplo de espacio de nombres que aparece a continuación. La compatibilidad con políticas estándar/administrativas de VPC CNI en EC2 Linux no significa que sean compatibles con todos los modos de cómputo. Las reglas DNS solo se aplican en **instancias de EC2 lanzadas con Auto Mode**, incluso en un clúster mixto.

**Requisito previo de Auto Mode:** habilite su Network Policy Controller antes de aplicar las políticas siguientes. Actualizar un complemento `vpc-cni` administrado por EKS es una vía independiente y no habilita la aplicación de políticas en un clúster que use exclusivamente Auto Mode. La configuración requerida es ConfigMap `kube-system/amazon-vpc-cni`, `data.enable-network-policy-controller: "true"`. El flujo de trabajo siguiente conserva otros datos del ConfigMap mediante un parche de combinación, solo lo crea si no existe y se detiene si falla la lectura o la escritura. Revise el contexto del clúster y la configuración existente antes de ejecutarlo.

```bash
set -euo pipefail
config="$(kubectl get configmap amazon-vpc-cni -n kube-system --ignore-not-found -o name)"
if [ -n "$config" ]; then
  kubectl patch configmap amazon-vpc-cni -n kube-system --type merge \
    -p '{"data":{"enable-network-policy-controller":"true"}}'
else
  kubectl create configmap amazon-vpc-cni -n kube-system \
    --from-literal=enable-network-policy-controller=true
fi
kubectl get configmap amazon-vpc-cni -n kube-system -o json \
  | jq -e '.data["enable-network-policy-controller"] == "true"'
```

Una vez habilitado, inspeccione los objetos `PolicyEndpoints` correspondientes y pruebe tanto el tráfico permitido como el denegado en los nodos de Auto Mode seleccionados. Una marca almacenada o un objeto de política aceptado no demuestra que se aplique. Consulte la [configuración de políticas de red de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html). No se probó la aplicación de políticas en ningún clúster durante esta auditoría de documentación.

Este ejemplo del nivel Admin deniega el tráfico entrante de Pods seleccionados por espacio de nombres a `isolated-demo`, incluidos los Pods de ese mismo espacio de nombres. No es un firewall completo para tráfico externo o host-network ni una política de permisos DNS. Una denegación Admin no puede ser anulada por una NetworkPolicy del espacio de nombres. Revise la CRD realmente instalada antes de añadir otras acciones: el esquema actual del controlador ascendente de AWS denomina `Accept` a la acción de permiso, mientras que el texto de la guía del usuario usa “Allow”.

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata:
  name: isolate-demo-namespace
spec:
  tier: Admin
  priority: 10
  subject:
    namespaces:
      matchLabels:
        kubernetes.io/metadata.name: isolated-demo
  ingress:
  - name: deny-pod-ingress
    action: Deny
    from:
    - namespaces:
        matchLabels: {}
```

El ejemplo FQDN selecciona `app=backend` en `production`. **Sustituya `10.100.0.10/32` por la IP real de CoreDNS de Auto Mode de su clúster**: es la dirección de red del CIDR de Service más 10 (`::a/128` para IPv6). CoreDNS de un clúster que use exclusivamente Auto Mode se ejecuta en el nodo; no es intercambiable con un selector convencional de Pod de CoreDNS. Permita DNS tanto por TCP como por UDP. Use un nombre de recurso único que no entre en conflicto con una NetworkPolicy de ese espacio de nombres.

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ApplicationNetworkPolicy
metadata:
  name: approved-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Egress
  egress:
  - to:
    - ipBlock:
        cidr: 10.100.0.10/32
    ports:
    - protocol: TCP
      port: 53
    - protocol: UDP
      port: 53
  - to:
    - domainNames:
      - api.stripe.com
    ports:
    - protocol: TCP
      port: 443
```

El proxy DNS observa las respuestas permitidas y sus TTL; después, la ruta de datos permite las IP/puertos de destino aprendidos. Esto no autentica una cuenta de SaaS ni demuestra la identidad HTTP del interlocutor; es necesario probar las IP compartidas y el comportamiento de DNS. Siguen siendo relevantes la verificación del certificado TLS, la autorización de la aplicación, las rutas y las reglas de Route 53 DNS Firewall. Las demás políticas aplicables y las rutas directas al backend deben revisarse en conjunto.

[NetworkPolicy de AWS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) · [Configuración](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html) · [Políticas de Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html)

### Grupos de seguridad para Pods

Este ejemplo de enlace presupone el EKS VPC Resource Controller, sus permisos de **cluster-role**, nodos Linux de EC2 compatibles con trunking y una configuración de VPC CNI revisada. La guía actual de AWS excluye Windows y EKS Auto Mode. Fargate usa un modelo independiente de grupos de seguridad para Pods y no obtiene compatibilidad con NetworkPolicy de VPC CNI por el mero hecho de tener un grupo de seguridad. Aplique el enlace a nuevos Pods de carga de trabajo que coincidan mediante su controlador; los Pods existentes no se adaptan automáticamente.

Para usar Calico con grupos de seguridad para Pods, AWS documenta VPC CNI 1.11.0+ con `POD_SECURITY_GROUP_ENFORCING_MODE=standard`; cumpla también los requisitos actuales de CNI, en lugar de tratar ese mínimo como una versión recomendada. En modo estándar, SNAT externo puede usar el grupo de seguridad del nodo en lugar del del Pod. Verifique la ruta exacta. El Pod PostgreSQL sencillo anterior carecía de credenciales/almacenamiento y no constituía un despliegue funcional de base de datos.

```yaml
# Binding example only: use an existing reviewed security group.
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata:
  name: database-sg-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  securityGroups:
    groupIds:
      - sg-0123456789abcdef0
```

El fragmento de Terraform permite el Ingress a la base de datos desde un único grupo de seguridad de aplicación revisado y no inicia conexiones de Egress nuevas. El seguimiento de grupos de seguridad permite el tráfico de respuesta con estado; añada por separado solo el Egress requerido para DNS, replicación, copias de seguridad o tráfico externo. Las variables son parámetros de entrada existentes del operador; no se ejecutó ningún plan/aplicación de Terraform.

```hcl
# Fragment for an existing reviewed Terraform configuration.
# Supply the actual VPC and application SG; this is not a standalone module.
resource "aws_security_group" "database_pods" {
  name_prefix = "database-pods-"
  vpc_id      = var.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.application_security_group_id]
  }
  egress = []
}
```

### Combinación de controles a nivel de VPC con NetworkPolicy

NetworkPolicy, los SG realmente aplicados y las NACL deben permitir todos la ruta correspondiente. Esta NetworkPolicy, que solo define Ingress, no restringe Egress de la base de datos; añada el perfil de Egress seleccionado y el Egress del Pod de origen. Varios SG combinan sus permisos. Las NACL son **sin estado**, así que una regla de subred que permite la entrada por 5432 necesita una ruta de retorno correspondiente a los puertos efímeros del cliente, además de reglas apropiadas en la subred del cliente. Los fragmentos siguientes no sustituyen un conjunto completo de reglas de ACL revisado.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-policy
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              database-access: "true"
      ports:
        - protocol: TCP
          port: 5432
```

```hcl
# Fragments for a DB subnet NACL and an explicitly reviewed client CIDR.
# Choose the client's actual ephemeral port range; also review its subnet NACL.
resource "aws_network_acl_rule" "database_inbound" {
  network_acl_id = var.database_network_acl_id
  rule_number    = 100
  egress         = false
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.application_subnet_cidr
  from_port      = 5432
  to_port        = 5432
}
resource "aws_network_acl_rule" "database_return" {
  network_acl_id = var.database_network_acl_id
  rule_number    = 100
  egress         = true
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.application_subnet_cidr
  from_port      = var.client_ephemeral_port_start
  to_port        = var.client_ephemeral_port_end
}
```

### Uso de Cilium en EKS

Elija **encadenamiento de AWS VPC CNI** o una migración completa de CNI/IPAM diseñada por separado. En el modo de encadenamiento, AWS VPC CNI conserva la responsabilidad de ENI/IPAM y Cilium conecta su plano de datos. Conserve `aws-node`; eliminarlo no es un atajo de instalación. Revise quién administra el complemento/Helm existente y evite motores de aplicación de políticas superpuestos. Es necesario recrear de forma controlada los Pods existentes para que se aplique la política de encadenamiento; planifique la interrupción y la reversión.

La guía oficial de encadenamiento 1.20.6 proporciona estos valores, pero también documenta limitaciones de L7/IPsec. Incluye resultados ilustrativos antiguos; estos no validan el entorno actual de EKS. Prepare el repositorio/paquete del chart, verifique su procedencia y renderícelo primero:

```bash
# Render locally after verifying the official chart/package provenance.
# Rendering alone does not change a cluster or validate a migration.
helm template cilium cilium/cilium --version 1.20.6 \
  --namespace kube-system \
  --set cni.chainingMode=aws-cni \
  --set cni.exclusive=false \
  --set enableIPv4Masquerade=false \
  --set routingMode=native > cilium-reviewed.yaml
```

[Encadenamiento de AWS VPC CNI (Cilium 1.20.6)](https://docs.cilium.io/en/stable/installation/cni-chaining-aws-cni/)

## Herramientas de visualización {#visualization-tools}

### Editor de políticas de red de Cilium

Un editor de políticas ayuda a redactarlas; **Hubble UI visualiza los flujos de servicios observados**. Son herramientas distintas. Habilitar Hubble/UI modifica la configuración del clúster y corresponde al responsable de la instalación. Si ya tiene un servicio Hubble instalado y autenticado, inspeccione el servicio existente y use un reenvío de puertos local. No exponga la UI públicamente como atajo para depurar.

```bash
kubectl --context="$CONTEXT" -n kube-system port-forward --address=127.0.0.1 svc/hubble-ui 12000:80
```

### Comprobación de veredictos de políticas de Cilium

Use una conexión Hubble autenticada. `DROPPED` incluye motivos distintos de las políticas; inspeccione el motivo de la caída, la identidad del extremo, la hora y la dirección. Una observación `FORWARDED` en un punto no garantiza la entrega de extremo a extremo.


```bash
# Inspect observed policy decisions
hubble observe --verdict DROPPED
hubble observe --verdict FORWARDED

# Check traffic for specific Pod
hubble observe --pod production/api-server

# Output in JSON format
hubble observe --output json | jq '.flow.verdict'
```

### UI de Calico Enterprise

La UI de administración de Enterprise requiere el producto con licencia y su configuración real de servicio/TLS/autenticación; Calico Open Source no la instala automáticamente. Inspeccione el nombre/puerto del servicio instalado y la política de acceso antes de reenviar puertos. No dé por sentado que `cnx-manager` existe en todas las instalaciones.

### Herramientas de visualización de políticas de red

Use `kubectl get networkpolicy -n <namespace>` y `kubectl describe networkpolicy <name> -n <namespace>` para inspeccionar los selectores/reglas de las políticas de Kubernetes, y las herramientas de flujo autenticadas del motor instalado para inspeccionar su aplicación. La disponibilidad y las opciones de visores/complementos de terceros deben verificarse en la versión actual del proyecto correspondiente. Un gráfico generado solo a partir de YAML no puede demostrar la aplicación en el plano de datos.

### Pruebas de seguridad con Kube-hunter

kube-hunter es un escáner de exposición/seguridad de clústeres, no un verificador de permisos/denegaciones de NetworkPolicy. Sus análisis pueden generar tráfico intrusivo; use un objetivo/alcance aprobado explícitamente y una versión/imagen revisadas. No despliegue un escáner sin versión fijada en un espacio de nombres activo a partir de un tutorial general de políticas. Esta revisión no ejecutó ningún escáner.

## Prácticas recomendadas

### 1. Aplicar una política de denegación predeterminada

```yaml
# Applies only to this production namespace
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: production
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

### 2. Principio de privilegio mínimo

Permita explícitamente solo el tráfico necesario:

```yaml
# Explicit and specific rules
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-minimal-access
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - port: 8080
          protocol: TCP
```

### 3. Documentar las políticas

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress
  namespace: production
  annotations:
    description: "Allow traffic from frontend to API on port 8080"
    owner: "platform-team"
    review-ticket: "REPLACE_WITH_APPROVED_CHANGE"
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

### 4. Auditorías periódicas de políticas

Este inventario de solo lectura enumera por separado las líneas base vacías de permisos que abarcan todo un espacio de nombres, para Ingress y Egress. Contempla tanto `[]` como la ausencia de matrices de reglas, mientras que una regla `{}` permite el tráfico y no constituye una línea base de denegación. Los errores de API/autorización provocan un fallo en lugar de mostrarse como si no hubiera políticas. Que aparezca una línea base **no demuestra que exista aislamiento**: las demás reglas de permiso, las políticas de extensión, los Pods no cubiertos y el estado del CNI siguen requiriendo revisión.

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${CONTEXT:?Set an approved kubectl context}"
work=$(mktemp -d "${TMPDIR:-/tmp}/network-policy-inventory.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
if ! kubectl --context="$CONTEXT" --request-timeout=15s get namespaces -o json >"$work/namespaces.json"; then
  echo "UNKNOWN: namespace inventory failed." >&2
  exit 2
fi
if ! kubectl --context="$CONTEXT" --request-timeout=15s get networkpolicies -A -o json >"$work/policies.json"; then
  echo "UNKNOWN: policy inventory failed." >&2
  exit 2
fi
jq -n --slurpfile ns "$work/namespaces.json" --slurpfile np "$work/policies.json" '
  def directions:
    (.spec.policyTypes // []) as $types |
    if ($types | length) > 0 then $types
    else ["Ingress"] + (if ((.spec.egress // []) | length) > 0 then ["Egress"] else [] end)
    end;
  def selects_all:
    ((.spec.podSelector.matchLabels // {}) | length) == 0 and
    ((.spec.podSelector.matchExpressions // []) | length) == 0;
  def empty_baseline($direction; $rules):
    select(selects_all and ((directions | index($direction)) != null) and
           ((.spec[$rules] // []) | length) == 0) | .metadata.name;
  {
    note: "Inventory only: other allow rules, extension policies and CNI enforcement are not evaluated.",
    namespaces: [
      $ns[0].items[] | .metadata.name as $name |
      [$np[0].items[] | select(.metadata.namespace == $name)] as $policies |
      {
        namespace: $name,
        policyCount: ($policies | length),
        ingressBaselines: [$policies[] | empty_baseline("Ingress"; "ingress")],
        egressBaselines: [$policies[] | empty_baseline("Egress"; "egress")]
      }
    ]
  }
'
```

## Relación entre NetworkPolicy y la inspección perimetral

NetworkPolicy aplica controles a las conexiones de Pods mediante un CNI compatible; no crea todas las rutas de WAF o firewall central. No dé por sentado que el tráfico en el mismo nodo, dentro de la VPC, de PrivateLink, de peering o IPv6 atraviesa automáticamente la inspección central de TGW.

Conecte las aplicaciones públicas a [protección de WAF/origen](./14-waf-edge-api-security.md) y el tráfico saliente/entre VPC a [Palo Alto/Fortinet](./15-ngfw-paloalto-fortinet.md) y [GWLB/GENEVE](./16-gwlb-geneve-inspection.md). Verifique SNAT de Pod/nodo y las tuplas de solicitud/respuesta; pruebe los resultados de las políticas por separado del paso por los dispositivos. Consulte [Defensa en profundidad y respuesta a incidentes](./13-defense-in-depth-incident-response.md) para investigar webhooks y permisos de Secret.

## Resumen

Las NetworkPolicy de Kubernetes son un mecanismo de seguridad esencial para controlar la comunicación entre Pods dentro de los clústeres:

1. **NetworkPolicy básica**: alcance de espacio de nombres; admite podSelector/namespaceSelector/ipBlock
2. **Extensiones de Cilium**: políticas L7, políticas DNS basadas en FQDN, políticas para todo el clúster
3. **Extensiones de Calico**: GlobalNetworkPolicy, NetworkSet, políticas basadas en Tier
4. **Consideraciones para EKS**: activación de NetworkPolicy de VPC CNI, grupos de seguridad para Pods, ClusterNetworkPolicy y control de Egress basado en DNS (FQDN)

### Recomendaciones

- Aplique una política de denegación predeterminada a todos los espacios de nombres de producción
- Permita solo el tráfico necesario, siguiendo el principio de privilegio mínimo
- Realice auditorías y pruebas periódicas de las políticas
- Considere Cilium cuando se necesiten políticas L7

---

## Referencias

- [Documentación oficial de políticas de red de Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Documentación de políticas de red de Cilium](https://docs.cilium.io/en/stable/security/policy/index.html)
- [Documentación de políticas de red de Calico](https://docs.tigera.io/calico/latest/reference/resources/networkpolicy)
- [Prácticas recomendadas de seguridad de EKS: seguridad de red](https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html)
- [Políticas de seguridad de red mejorada de Amazon EKS (15-12-2025)](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-eks-enhanced-network-security-policies/)

- [Grupos de seguridad de Pods de EKS](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [Tier de Calico](https://docs.tigera.io/calico/latest/reference/resources/tier)
- [NetworkSet de Calico](https://docs.tigera.io/calico/latest/reference/resources/networkset)
