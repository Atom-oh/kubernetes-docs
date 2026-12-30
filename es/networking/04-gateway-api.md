# API Gateway de Kubernetes

> **Línea base de la API**: Gateway API v1.7 Standard (último parche: v1.7.1); selecciona el paquete exacto compatible con tu controlador.
> **Última actualización**: 19 de diciembre de 2026

## Descripción general

Gateway API es la API de entrada de nueva generación para Kubernetes, diseñada para superar las limitaciones de la API Ingress existente y ofrecer capacidades de enrutamiento de red más expresivas y extensibles. Desarrollada por SIG-Network, cuenta con el respaldo de diversas implementaciones, como Istio, Cilium, Envoy Gateway y otras.

### Limitaciones de la API Ingress

| Problema | Descripción |
|---------|-------------|
| **Expresividad limitada** | Compatibilidad deficiente con TCP/UDP/gRPC más allá del enrutamiento HTTP |
| **Responsabilidades combinadas** | RBAC/IngressClass pueden restringir el acceso, pero las responsabilidades de los listeners y las rutas están menos claramente separadas |
| **Abuso de anotaciones** | Las funciones específicas de cada implementación se gestionan mediante anotaciones, lo que reduce la portabilidad |
| **Extensibilidad limitada** | Es difícil añadir protocolos o funciones nuevos |
| **Entre namespaces** | El enrutamiento entre namespaces es complejo |

### Ventajas de Gateway API

![Cuatro objetivos de diseño de Gateway API: expresividad, separación de responsabilidades, portabilidad y extensibilidad.](../.gitbook/assets/en-networking-04-gateway-api-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-0.html)

La expresividad, la separación de responsabilidades, la portabilidad y la extensibilidad son objetivos de diseño independientes. La compatibilidad real con las funciones depende del controlador y del perfil de conformidad; RBAC de Kubernetes y las políticas de admisión hacen cumplir quién puede modificar cada recurso.

## Modelo de recursos

Gateway API utiliza un modelo de recursos por capas.

![Relaciones entre GatewayClass, Gateway y Route con Services de backend en una implementación típica; la infraestructura exacta de Gateway depende del controlador.](../.gitbook/assets/en-networking-04-gateway-api-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-04-gateway-api-1.html)

La figura muestra las relaciones entre los recursos y un modelo habitual de despliegue de gateway. Un Gateway no siempre es un balanceador de carga en la nube: Istio puede aprovisionar un Deployment/Service de proxy, mientras que VPC Lattice lo asigna a una red de servicios. El propietario del **namespace referenciado** concede acceso entre namespaces a backends/Secrets mediante ReferenceGrant.

### Separación de funciones

| Función | Recursos gestionados | Responsabilidad |
|------|------------------|----------------|
| **Proveedor de infraestructura** | GatewayClass | Definir la configuración básica de la infraestructura |
| **Operador del clúster** | Gateway | Infraestructura de Gateway y política de vinculación de Route |
| **Propietario del namespace referenciado** | ReferenceGrant | Autorizar referencias a backends/Secrets propios |
| **Desarrollador de aplicaciones** | HTTPRoute, GRPCRoute, etc. | Definir las reglas de enrutamiento de las aplicaciones |

## GatewayClass

GatewayClass define el controlador y la configuración que se usarán al crear Gateways.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: istio
spec:
  controllerName: istio.io/gateway-controller
  description: Istio Gateway Controller for production workloads
```

GatewayClass selecciona un controlador ya instalado; crear la clase no instala ese controlador. Las definiciones siguientes son alternativas. Usa una clase cuya condición `Accepted` sea verdadera y sustituye los nombres de clase de ejemplo por los nombres aceptados en tu clúster.

La compatibilidad con `parametersRef` y sus group/kind depende de la implementación. En Istio 1.32 (verificado de nuevo en su documentación de Gateway API de release-1.32), un ConfigMap por Gateway debe ir en `Gateway.spec.infrastructure.parametersRef`, dentro del namespace del Gateway. Los valores predeterminados para toda la clase usan un ConfigMap con la etiqueta `gateway.istio.io/defaults-for-class` en el namespace raíz de Istio. El ejemplo de ALB→Istio de más abajo muestra la forma por Gateway.

### GatewayClass por implementación

```yaml
# Istio
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: istio
spec:
  controllerName: istio.io/gateway-controller
---
# Cilium
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: cilium
spec:
  controllerName: io.cilium/gateway-controller
---
# AWS Gateway API Controller
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
# Envoy Gateway
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: envoy-gateway
spec:
  controllerName: gateway.envoyproxy.io/gatewayclass-controller
---
# Contour
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: contour
spec:
  controllerName: projectcontour.io/gateway-controller
---
# NGINX Gateway Fabric
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx
spec:
  controllerName: gateway.nginx.org/nginx-gateway-controller
```

## Gateway

Gateway describe la infraestructura que gestiona el tráfico y sus listeners. Su asignación a cargas de trabajo de proxy, balanceadores de carga gestionados o una red de servicios depende del controlador.

### Configuración básica de Gateway

Estos son escenarios de configuración independientes, no un único conjunto de Routes que se deban aplicar en conjunto. Las Routes superpuestas en el mismo host/listener pueden cambiar la precedencia. Instala primero el controlador seleccionado y sus CRD compatibles, crea `gateway-system` y proporciona los Services con nombre, los endpoints listos y los Secrets TLS. Los certificados deben cubrir los nombres DNS configurados. Configura la exposición del Service del plano de datos, DNS y los controles de red de la plataforma; una GatewayClass o una dirección IP solicitada no reserva por sí sola una dirección externa.

Los ejemplos de HTTP/gRPC/TCP/TLS usan Istio 1.32. El ejemplo de UDP usa una instancia independiente de Envoy Gateway 1.10, porque Istio rechaza el protocolo de listener `UDP` (verificado de nuevo en el código fuente 1.32.2). Envoy Gateway 1.10 se compila con Gateway API 1.6.1 e indica Kubernetes 1.34–1.37. Istio 1.32 se compila con Gateway API 1.7.0 y su documentación instala los CRD v1.7.0; además, la política de admisión `safe-upgrades` de v1.7.1 rechaza los paquetes de CRD más antiguos. Los CRD de Gateway API son de ámbito de clúster, por lo que un clúster que ejecute ambos controladores necesita un paquete que ambos documenten. Las versiones verificadas aquí no documentan un paquete común, así que ejecuta el ejemplo de UDP en un clúster independiente. Revisa los CRD compartidos antes de cambiar su versión/canal.

El Namespace del ejemplo básico tiene `gateway-access: "true"`. Esta es una **etiqueta de Namespace**, y el permiso para modificarla debe seguir en manos de los administradores que controlan el acceso a Gateway. `allowedRoutes` no autentica a los clientes de las aplicaciones.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: production
  labels:
    gateway-access: 'true'
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: production-gateway
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: tls-cert
        namespace: gateway-system
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
```

### Configuración avanzada de Gateway

Lo siguiente es un Gateway independiente llamado `multi-protocol-gateway`. Las Routes gRPC, TLS y TCP de abajo se vinculan a los nombres de listener correspondientes. Los ejemplos de bases de datos y otros ejemplos de TCP tienen listeners distintos, de modo que ambos pueden usarse sin competir por un mismo listener L4.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: multi-protocol-gateway
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  - name: https-wildcard
    protocol: HTTPS
    port: 443
    hostname: '*.example.com'
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: wildcard-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: HTTPRoute
  - name: grpc
    protocol: HTTPS
    port: 443
    hostname: grpc.example.com
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: grpc-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: GRPCRoute
  - name: tcp-passthrough
    protocol: TLS
    port: 8443
    tls:
      mode: Passthrough
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TLSRoute
  - name: tcp
    protocol: TCP
    port: 9000
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TCPRoute
  - name: database
    protocol: TCP
    port: 5432
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: TCPRoute
```

### Modos TLS

La terminación finaliza la conexión TLS descendente en el gateway. La conexión con el backend se configura por separado y puede usar HTTP o TLS, por ejemplo, mediante una BackendTLSPolicy compatible. El modo Passthrough usa un listener `TLS` con `mode: Passthrough`, y el backend termina TLS. No se puede cambiar un listener `HTTPS` a passthrough con solo modificar `mode`.

| Modo | Descripción | Caso de uso |
|------|-------------|----------|
| **Terminate** | Terminación TLS en Gateway | HTTPS estándar |
| **Passthrough** | Pasar TLS al backend | Cifrado de extremo a extremo |

```yaml
# TLS Terminate example
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: server-cert
---
# TLS Passthrough example
listeners:
  - name: tls-passthrough
    protocol: TLS
    port: 443
    tls:
      mode: Passthrough
```

## HTTPRoute

HTTPRoute define reglas de enrutamiento para el tráfico HTTP/HTTPS.

### HTTPRoute básica

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: basic-route
  namespace: production
spec:
  # Gateway to attach to
  parentRefs:
    - name: production-gateway
      namespace: gateway-system
      sectionName: https  # Target specific listener

  # Host matching
  hostnames:
    - "api.example.com"
    - "www.example.com"

  # Routing rules
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api/v1
      backendRefs:
        - name: api-v1-service
          port: 80

    - matches:
        - path:
            type: PathPrefix
            value: /api/v2
      backendRefs:
        - name: api-v2-service
          port: 80

    # Default path
    - backendRefs:
        - name: default-service
          port: 80
```

### Reglas avanzadas de coincidencia

Los campos de un mismo elemento `matches` se combinan con AND; varios elementos se combinan con OR. PathPrefix coincide con elementos de la ruta, no con un prefijo de cadena arbitrario. La compatibilidad con RegularExpression y su sintaxis dependen de la implementación. El encabezado de tenant de demostración que aparece abajo es un selector de enrutamiento que cualquier cliente podría proporcionar, no un mecanismo de autenticación para la aplicación administrativa.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: advanced-matching
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: Exact
        value: /health
    backendRefs:
    - name: health-service
      port: 80
  - matches:
    - path:
        type: RegularExpression
        value: /users/[0-9]+
    backendRefs:
    - name: user-service
      port: 80
  - matches:
    - headers:
      - name: X-Version
        value: v2
    backendRefs:
    - name: api-v2-service
      port: 80
  - matches:
    - queryParams:
      - name: debug
        value: 'true'
    backendRefs:
    - name: debug-service
      port: 80
  - matches:
    - method: POST
      path:
        type: PathPrefix
        value: /api/data
    backendRefs:
    - name: write-service
      port: 80
  - matches:
    - method: GET
      path:
        type: PathPrefix
        value: /api/data
    backendRefs:
    - name: read-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /admin
      headers:
      - name: X-Demo-Tenant
        type: Exact
        value: operations
    backendRefs:
    - name: admin-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /api
    - path:
        type: PathPrefix
        value: /v1
    backendRefs:
    - name: api-service
      port: 80
```

### Filtros

Los modificadores de encabezados establecen valores literales. `X-Example-Source: gateway-demo` es una marca estática, no un ID de solicitud único generado; para los ID, usa las funciones de trazado del proxy/la aplicación. El ejemplo de duplicación usa su propia ruta `/mirror` para que la regla `/api` anterior no lo oculte. Copia las solicitudes GET a un backend sombra e ignora la respuesta de ese backend. Aísla los efectos secundarios y revisa los datos/credenciales que se copian al servicio sombra. El encabezado de caché público solo es adecuado para contenido que realmente sea seguro almacenar en una caché pública.

Los filtros permiten modificar solicitudes/respuestas.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: filtered-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    filters:
    - type: RequestHeaderModifier
      requestHeaderModifier:
        add:
        - name: X-Example-Source
          value: gateway-demo
        set:
        - name: X-Api-Version
          value: v1
        remove:
        - X-Internal-Header
    backendRefs:
    - name: api-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /public
    filters:
    - type: ResponseHeaderModifier
      responseHeaderModifier:
        add:
        - name: Cache-Control
          value: public, max-age=3600
        set:
        - name: X-Content-Type-Options
          value: nosniff
    backendRefs:
    - name: public-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /old-api
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplacePrefixMatch
          replacePrefixMatch: /new-api
        hostname: new-api.example.com
    backendRefs:
    - name: new-api-service
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /legacy
    filters:
    - type: RequestRedirect
      requestRedirect:
        scheme: https
        hostname: new.example.com
        port: 443
        statusCode: 301
        path:
          type: ReplacePrefixMatch
          replacePrefixMatch: /modern
  - matches:
    - method: GET
      path:
        type: PathPrefix
        value: /mirror
    filters:
    - type: RequestMirror
      requestMirror:
        backendRef:
          name: shadow-service
          port: 80
    backendRefs:
    - name: main-service
      port: 80
```

### División del tráfico (pesos)

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: canary-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - app.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /
    backendRefs:
    - name: app-stable
      port: 80
      weight: 90
    - name: app-canary
      port: 80
      weight: 10
```

### Tiempos de espera e intentos de reintento

Desde Gateway API v1.7.0, el esquema Standard incluye tanto `timeouts` como `HTTPRoute.rules.retry`; el esquema Standard de v1.6 solo incluía `timeouts`. Retry tiene compatibilidad Extended: `attempts` tiene un valor predeterminado de `1` y un mínimo de `0`, y un `0` explícito desactiva los reintentos para esa regla. `codes` acepta valores de 400-599, y las implementaciones deben admitir 500, 502, 503 y 504. `backoff` es un intervalo base específico de la implementación. Cuando se establece `timeouts.request`, la solicitud inicial y todos los reintentos deben caber dentro de ese límite. Antes de depender de este campo, comprueba que el informe de conformidad de tu controlador indique `HTTPRouteRetryCodes` o `HTTPRouteRetryConnectionError` como función compatible y que las pruebas relacionadas no aparezcan en `skippedTests`. El ejemplo de abajo solo establece presupuestos para las solicitudes GET: `backendRequest` no debe superar el presupuesto total `request`, siempre que este no sea cero.

La omisión de un campo de reintento no demuestra que un cliente, gateway, proxy de malla o SDK nunca vaya a reintentar. Configura y verifica cada capa aplicable, especialmente para las escrituras no idempotentes. La especificación v1.7 dice que las implementaciones solo deberían reintentar ante errores de conexión cuando hacerlo sea seguro. Usa los controles documentados de la implementación y el comportamiento de idempotencia de la aplicación.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: resilient-route
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
      method: GET
    timeouts:
      request: 30s
      backendRequest: 25s
    backendRefs:
    - name: api-service
      port: 80
```

## GRPCRoute

Los backends deben servir el transporte gRPC/HTTP2 esperado y tener la configuración TLS adecuada. Un número de puerto por sí solo no configura ese comportamiento.

Define reglas de enrutamiento para el tráfico gRPC.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GRPCRoute
metadata:
  name: grpc-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: grpc
  hostnames:
  - grpc.example.com
  rules:
  - matches:
    - method:
        service: myapp.UserService
    backendRefs:
    - name: user-grpc-service
      port: 50051
  - matches:
    - method:
        service: myapp.OrderService
        method: CreateOrder
    backendRefs:
    - name: order-grpc-service
      port: 50052
  - matches:
    - headers:
      - name: x-environment
        value: staging
    backendRefs:
    - name: staging-grpc-service
      port: 50051
  - backendRefs:
    - name: default-grpc-service
      port: 50051
```

## TCPRoute

Define el enrutamiento del tráfico TCP.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: TCPRoute
metadata:
  name: database-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: database
  rules:
  - backendRefs:
    - name: database-service
      port: 5432
---
apiVersion: gateway.networking.k8s.io/v1
kind: TCPRoute
metadata:
  name: tcp-loadbalance
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: tcp
  rules:
  - backendRefs:
    - name: tcp-backend-1
      port: 9000
      weight: 50
    - name: tcp-backend-2
      port: 9000
      weight: 50
```

## TLSRoute

Define el enrutamiento del tráfico TLS passthrough.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: TLSRoute
metadata:
  name: tls-passthrough-route
  namespace: production
spec:
  parentRefs:
  - name: multi-protocol-gateway
    namespace: gateway-system
    sectionName: tcp-passthrough
  hostnames:
  - secure.example.com
  rules:
  - backendRefs:
    - name: secure-backend
      port: 8443
```

## UDPRoute

Este escenario requiere que haya instalado un controlador Envoy Gateway con una clase `envoy-gateway` aceptada, su paquete compatible de Gateway API y el backend UDP `dns-service`. Expone el puerto UDP 5300 y enruta al puerto 53 del backend. El proxy UDP de Envoy no es transparente: el backend ve la IP/puerto de origen del gateway. Asegúrate de que el balanceador de carga/Service de la plataforma admita esta exposición UDP.

Define el enrutamiento del tráfico UDP.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: udp-gateway
  namespace: gateway-system
spec:
  gatewayClassName: envoy-gateway
  listeners:
  - name: udp
    protocol: UDP
    port: 5300
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
      kinds:
      - kind: UDPRoute
---
apiVersion: gateway.networking.k8s.io/v1
kind: UDPRoute
metadata:
  name: dns-route
  namespace: production
spec:
  parentRefs:
  - name: udp-gateway
    namespace: gateway-system
    sectionName: udp
  rules:
  - backendRefs:
    - name: dns-service
      port: 53
```

## ReferenceGrant

ReferenceGrant se crea en el namespace **que contiene el Service o Secret referenciado**, a cargo del propietario de ese namespace. `from` selecciona el group/kind/namespace de origen; `to.name` puede restringir el nombre de destino. Las concesiones son aditivas y autorizan referencias, no a quienes llaman a la aplicación.

La vinculación entre namespaces de Route→Gateway se realiza mediante `parentRefs` y el mecanismo de acuerdo del listener de Gateway `allowedRoutes`, no mediante ReferenceGrant. Las referencias a backends y certificados usan ReferenceGrant, como se muestra a continuación. Deben existir el Service `shared-api` y el Secret `shared-tls` indicados; una concesión no los crea.

ReferenceGrant permite referencias entre namespaces.

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-routes-to-backend
  namespace: backend-services
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: production
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: staging
  to:
  - group: ''
    kind: Service
    name: shared-api
---
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-gateway-to-secrets
  namespace: cert-management
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: Gateway
    namespace: gateway-system
  to:
  - group: ''
    kind: Secret
    name: shared-tls
```

## Comparación de implementaciones

### Implementaciones principales

| Implementación | Controlador | Funciones |
|----------------|------------|----------|
| **Istio** | istio.io/gateway-controller | Integración con Service Mesh, gestión avanzada del tráfico |
| **Cilium** | io.cilium/gateway-controller | Redes de Cilium con procesamiento L7 de Envoy |
| **Envoy Gateway** | gateway.envoyproxy.io/gatewayclass-controller | Basado en Envoy y compatible con los estándares |
| **AWS Gateway API Controller** | application-networking.k8s.aws/gateway-api-controller | Integración con VPC Lattice |
| **Contour** | projectcontour.io/gateway-controller | Basado en Envoy, configuración sencilla |
| **NGINX Gateway Fabric** | gateway.nginx.org/nginx-gateway-controller | Basado en NGINX |
| **Traefik** | traefik.io/gateway-controller | Configuración dinámica |

### Notas sobre las versiones de las implementaciones

El canal de publicación de la API, el nivel de compatibilidad Core/Extended/específico de la implementación de una función y el perfil de conformidad de un controlador son conceptos distintos. Que un CRD acepte un campo no demuestra que el controlador lo implemente. Comprueba los resultados de conformidad publicados y las condiciones de los recursos, incluidas `Accepted`, `ResolvedRefs` y `Programmed` cuando corresponda.

| Implementación verificada | Alcance verificado y límites importantes |
|---|---|
| Istio **1.32.2** | Compilado con Gateway API **1.7.0**; Istio 1.32 es compatible con Kubernetes **1.33–1.37**. Routes HTTP/gRPC y v1 TCP/TLS; el código fuente de Istio indica que no admite UDPRoute, y también omite las funciones de v1.7 para filtros de listener, accesibilidad de direcciones y ClusterTrustBundle. El informe de conformidad v1.7 (1.32.1, canal Experimental) incluye `HTTPRouteRetryCodes` y `ListenerSet`. Istio 1.32.0 añadió compatibilidad experimental con `XBackend`. Plano de datos Envoy configurable; no garantiza que se admitan todas las extensiones de Gateway API |
| Cilium **1.20.6** | Gateway API **1.6.3**, incluidas TCPRoute/UDPRoute; combina las redes de Cilium con Envoy para el procesamiento L7 |
| Envoy Gateway **1.10.1** | Gateway API **1.6.1**; la matriz de Kubernetes publicada para v1.10 es **1.34–1.37**. Admite enrutamiento UDP y TLS passthrough con el comportamiento de transporte documentado |
| AWS Load Balancer Controller **3.8.0** | Compilado con los CRD de Gateway API **1.6.0** (sin cambios desde v3.6.0); ALB gestiona HTTP/gRPC y NLB gestiona Routes L4. Solo puede usarse la Route L4 vinculada más antigua por listener de NLB, y el controlador aplica la misma regla a TLSRoutes; usa una Route por listener |
| AWS Gateway API Controller **2.4.0** | Integración con VPC Lattice; admite el paquete de CRD de Gateway API **1.5**. Admite HTTPRoute, GRPCRoute y TLSRoute; desde v2.3.0, `backendRefs` entre namespaces requiere ReferenceGrant. El acceso a recursos TCP es un modelo independiente de configuración de recursos de Lattice, no una compatibilidad genérica con TCPRoute/UDPRoute |
| Contour **1.33.8** | Compilado con Gateway API **1.3.0** y probado para su publicación en Kubernetes **1.35–1.37**. Documenta Routes HTTP/gRPC/TCP/TLS; usa su configuración de canal/aprovisionamiento correspondiente en lugar de aplicar a ciegas un paquete más reciente |
| NGINX Gateway Fabric **2.9.2** | Gateway API **1.7.0** (desde 2.9.0), versión mínima publicada de Kubernetes **1.32**; compatibilidad con v1 TCPRoute/UDPRoute (añadida en 2.7.0). Su informe de conformidad v1.7 (2.9.0, canal Experimental) incluye el perfil UDP. Es un producto distinto del ingress-nginx comunitario retirado |

Estas notas sustituyen a una tabla de funciones versionless con respuestas de sí/no. Consulta la documentación de cada implementación para conocer los filtros individuales, las políticas TLS, las extensiones, las versiones compatibles y los requisitos operativos. En Contour 1.33.8, la dependencia de la API se obtiene del `go.mod` de esa versión y el intervalo de Kubernetes, de sus notas de publicación. Un informe de conformidad cubre la versión y el canal de implementación que indica; no certifica automáticamente parches posteriores.

## Compatibilidad de AWS Load Balancer Controller con Gateway API

Gateway API alcanzó GA en **LBC v3.0.0, el 23 de enero de 2026**. Las API Ingress y Service existentes siguen siendo compatibles, por lo que la migración a Gateway puede planificarse de forma independiente de la actualización del controlador. La versión actual v3.8.0 sigue compilándose con los CRD de Gateway API v1.6.0, y su guía de Gateway instala el paquete Standard v1.6.0. También requiere los CRD de Gateway de LBC compatibles que se describen en la [guía de instalación de LBC](./03-aws-lb-controller.md). EKS Auto Mode tiene una implementación gestionada independiente; las funciones de LBC autogestionado no describen automáticamente Auto Mode.

El controlador retirado es el proyecto comunitario de Kubernetes **ingress-nginx**, cuyo mantenimiento terminó en marzo de 2026; su repositorio de GitHub ahora está archivado (solo lectura). Esto no significa que se haya retirado la API Ingress de Kubernetes ni otros productos NGINX de F5.

La solución temporal `keepTLSSecret=false` de las notas de publicación de v3.0 se aplicaba a quienes **seguían usando versiones anteriores** afectadas por el error de propiedad de cert-manager. Quienes actualizaron a v3.0 recibieron la corrección sin tener que realizar esa acción adicional. Sigue las opciones actuales de gestión de certificados del chart en lugar de aplicar la mitigación histórica a todas las actualizaciones.

### Actualización de diciembre de 2026: LBC v3.7 y v3.8

- **CRD e IAM**: v3.7.0 y v3.8.0 actualizan los CRD de LBC, así que aplica las definiciones de CRD proporcionadas por AWS al actualizar. v3.7.0 añade el permiso `ec2:ValidateSecurityGroupQuotasForInterface`, y v3.8.0 añade `secretsmanager:CreateSecret`, limitado a los secretos `elasticloadbalancing-nlb*`, para el cifrado del ID de conexión QUIC de NLB.
- **Problema conocido de v3.7.0**: v3.7.0 no puede crear ni actualizar listeners mTLS de ALB cuando `EnhancedDefaultBehavior` está habilitado, que es el valor predeterminado para los controladores de Gateway. Usa v3.7.1 o una versión posterior.
- **Funciones de NLB en v3.7.0**: TLS mutuo de NLB con filtros de identidad de certificados de cliente, y una anotación nueva para el enrutamiento dual-stack de NLB mediante reglas de listener de IP de origen. Las notas de publicación no las describen como funciones de Gateway API.
- **Cambio en el grupo de seguridad gestionado de v3.8.0**: antes de v3.8.0, un `LoadBalancerConfiguration` que establecía `securityGroupPrefixes` sin `sourceRanges` también abría `0.0.0.0/0` y `::/0` en cada puerto de listener; desde v3.8.0 esas reglas se revocan durante la reconciliación. Según la documentación de `LoadBalancerConfiguration` de v3.8.0, el grupo de seguridad gestionado permite todo el tráfico entrante (`0.0.0.0/0` y `::/0` para balanceadores de carga dual-stack), salvo que se establezca `sourceRanges` o que `securityGroupPrefixes` no esté vacío. Una lista `sourceRanges` vacía cuenta como establecida y no permite ningún CIDR. En versiones anteriores, establece `sourceRanges: []` junto a `securityGroupPrefixes` para obtener la misma restricción. En cada Gateway, establece `sourceRanges` en CIDR privados o usa un `securityGroupPrefixes` no vacío, por ejemplo, la lista de prefijos gestionada para el tráfico dirigido al origen de CloudFront `com.amazonaws.global.cloudfront.origin-facing`; nunca uses `0.0.0.0/0`. Esa lista de prefijos cuenta de manera distinta a una sola regla para los límites de grupos de seguridad de VPC, así que comprueba primero el límite.
- **Cifrado de CID de QUIC en v3.8.0**: `quicCidEncryption` y `quicCidEncryptionKeyDelivery` en `TargetGroupConfiguration`. El cifrado se fija al crear el grupo de destino, por lo que cambiarlo sustituye el grupo de destino.

### Herramientas de migración de LBC v3.4.0

La versión del **3 de junio de 2026** introdujo la CLI real `lbc-migrate` y Migration Console. Están dirigidas a recursos **Ingress de LBC** en funcionamiento; no son un conversor genérico para todas las implementaciones de Ingress.

- `lbc-migrate` lee archivos o, con `--from-cluster`, enumera/obtiene recursos del clúster. Traduce las anotaciones compatibles y genera recursos de Gateway API. La salida predeterminada incluye la anotación de ejecución en seco de Gateway de LBC.
- Migration Console compara los planes de recursos generados por los controladores. Requiere las anotaciones de plan, la configuración de funciones y el acceso de lectura adecuados. Trata los planes como datos de configuración que podrían requerir restricciones de acceso y enmascaramiento.
- Al aplicar manifiestos de Gateway en vivo que se hayan revisado, se crean **ALB nuevos junto a los ALB existentes**. Valídalos y desvía el tráfico de frontend por separado. Los pesos de backend dentro de una misma HTTPRoute no realizan esta migración del tráfico de frontend.

Para un binario compilado a partir de la versión de LBC seleccionada, la traducción basada en archivos puede empezar así:

```bash
lbc-migrate -f ingress.yaml --output-dir ./gateway-output/
```

El conversor no genera los Deployments/Services existentes ni vuelve a validar todas las anotaciones de Ingress. Revisa las anotaciones no compatibles, las anulaciones de Service/IngressClassParams, la pertenencia a IngressGroup entre namespaces, la precedencia de reglas y la configuración TLS. Los grupos de destino externos ya asociados al ALB anterior no se pueden asociar simplemente al nuevo ALB al mismo tiempo; planifica una estrategia compatible de duplicación/cambio.

Las herramientas ofrecen un flujo de trabajo de migración, no una garantía de cero tiempo de inactividad. Consulta la [guía de migración versionada](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/migrate_from_ingress.md) y la [referencia de la CLI](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/ingress2gateway/lbc_migrate_reference.md).

## Migración de Ingress a Gateway API

### Guía de migración paso a paso

#### Paso 1: Analizar el Ingress existente

Lo siguiente es una **entrada histórica de ingress-nginx comunitario**, incluida para explicar una traducción manual de la configuración a Istio Gateway API. No es una recomendación para instalar ingress-nginx ni una entrada para el conversor específico de LBC descrito arriba. Conserva el comportamiento real de las solicitudes, no solo los nombres de las opciones.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  annotations:
    kubernetes.io/ingress.class: nginx
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/ssl-redirect: 'true'
  namespace: default
spec:
  tls:
  - hosts:
    - api.example.com
    secretName: api-tls
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /api/v1
        pathType: Prefix
        backend:
          service:
            name: api-v1
            port:
              number: 80
      - path: /api/v2
        pathType: Prefix
        backend:
          service:
            name: api-v2
            port:
              number: 80
```

#### Paso 2: Crear Gateway y GatewayClass

El Gateway nuevo se llama `migration-gateway`. El Secret `api-tls` existente permanece en `default`; un ReferenceGrant en ese namespace permite explícitamente que el namespace de Gateway lo referencie. Proporciona un certificado válido para `api.example.com`. La etiqueta de nombre integrada en el Namespace `default` proporciona el selector para adjuntar la Route.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: production
spec:
  controllerName: istio.io/gateway-controller
---
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: migration-tls
  namespace: default
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: Gateway
    namespace: gateway-system
  to:
  - group: ''
    kind: Secret
    name: api-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: migration-gateway
  namespace: gateway-system
spec:
  gatewayClassName: production
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            kubernetes.io/metadata.name: default
    hostname: api.example.com
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: api-tls
        namespace: default
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            kubernetes.io/metadata.name: default
    hostname: api.example.com
```

#### Paso 3: Crear HTTPRoute

La Route de redirección se vincula solo al listener HTTP. La Route HTTPS reenvía las solicitudes de la aplicación. El ejemplo anterior con `rewrite-target: /` reemplaza toda la ruta de solicitud coincidente por `/`, así que el ejemplo traducido usa **ReplaceFullPath**. ReplacePrefixMatch conservaría un sufijo (`/api/v1/users` → `/users`) y cambiaría el comportamiento. Antes del cambio, prueba las rutas raíz, las subrutas, las cadenas de consulta y las redirecciones con la aplicación anterior.

La redirección de abajo presupone el código predeterminado **308** de ingress-nginx, que conserva el método/cuerpo de la solicitud; comprueba cualquier anulación de `http-redirect-code`. La anotación de reescritura también habilita ubicaciones de regex sin distinguir mayúsculas y minúsculas para ese host, mientras que PathPrefix de Gateway API distingue mayúsculas y minúsculas y coincide con elementos de ruta. Por ello, `/API/V1` o `/api/v10` pueden comportarse de forma distinta. El ejemplo muestra una política PathPrefix más estricta, no una equivalencia completa de coincidencia. Si los clientes dependen del comportamiento anterior, diseña y prueba una coincidencia regex compatible u otra regla de compatibilidad explícita antes de cambiar.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route
  namespace: default
spec:
  parentRefs:
  - name: migration-gateway
    namespace: gateway-system
    sectionName: http
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /
    filters:
    - type: RequestRedirect
      requestRedirect:
        scheme: https
        statusCode: 308
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route-https
  namespace: default
spec:
  parentRefs:
  - name: migration-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api/v1
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplaceFullPath
          replaceFullPath: /
    backendRefs:
    - name: api-v1
      port: 80
  - matches:
    - path:
        type: PathPrefix
        value: /api/v2
    filters:
    - type: URLRewrite
      urlRewrite:
        path:
          type: ReplaceFullPath
          replaceFullPath: /
    backendRefs:
    - name: api-v2
      port: 80
```

#### Paso 4: Desviar el tráfico de frontend

Valida la dirección del nuevo Gateway, el certificado, las redirecciones HTTP, la coincidencia de rutas, el comportamiento de los backends y la observabilidad antes de cambiar a los clientes. Desvía el tráfico mediante el mecanismo adecuado para los frontends, como el enrutamiento DNS/balanceador de carga revisado, y luego supervisa los fallos y la latencia. Ten en cuenta las cachés DNS, las conexiones persistentes y las sesiones. Conserva una forma probada de devolver el tráfico al frontend anterior.

Los pesos de backend de HTTPRoute controlan el tráfico **dentro del Gateway elegido**; la sección dedicada a la división del tráfico explica ese funcionamiento. Para la migración del frontend, conserva el Ingress/controlador anterior hasta que los clientes hayan cambiado y se hayan completado las comprobaciones necesarias de drenaje/reversión.

### Lista de verificación de la migración

- [ ] Analizar las anotaciones de Ingress existentes
- [ ] Seleccionar la implementación y crear GatewayClass
- [ ] Crear el recurso Gateway y configurar los listeners
- [ ] Convertir las reglas de enrutamiento a HTTPRoute
- [ ] Configurar allowedRoutes para la vinculación y ReferenceGrant para referencias a backends/Secrets
- [ ] Migrar los certificados TLS
- [ ] Verificar y desviar el tráfico de frontend con una ruta de reversión probada
- [ ] Configurar la supervisión y el registro
- [ ] Eliminar los recursos Ingress antiguos solo después del cambio y de las comprobaciones de drenaje/reversión

## Patrones de EKS

### AWS Gateway API Controller (VPC Lattice)

Usa el controlador instalado, la red de servicios `my-network` con su política `AWS_IAM` revisada, los permisos del llamador y el backend `service-stable:8080` de la [guía de VPC Lattice](./02-vpc-lattice.md). El nombre de Gateway selecciona la red; no la crea. Esta Route independiente tiene su propio servicio y dominio de Lattice. IAMAuthPolicy protege ese servicio; conserva la política de ámbito de red durante la reconciliación. Obtén el dominio asignado a la Route y usa el cliente HTTPS firmado de la guía. La referencia al certificado `unused` sigue el comportamiento documentado de certificados gestionados por AWS de este controlador; no es una carga genérica de Secrets de Kubernetes. El backend aquí está en el namespace de la Route. Desde la versión v2.3.0 del controlador, un `backendRef` entre namespaces en HTTPRoute, GRPCRoute o TLSRoute requiere ReferenceGrant; sin ella, la Route informa `ResolvedRefs=False` (`RefNotPermitted`) y ese backend no recibe tráfico.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: my-network
  namespace: lattice-demo
spec:
  gatewayClassName: amazon-vpc-lattice
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: unused
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: lattice-route
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
---
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: lattice-route-auth
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: lattice-route
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:role/MyAppRole"},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/api","/api/*"]}}}]}'
```

### Uso con ALB Controller

Esta topología coloca un ALB delante de un gateway de Istio cuando la aplicación necesita el comportamiento de gateway de Istio. El ConfigMap configura el Service generado como ClusterIP mediante los parámetros de infraestructura documentados por Istio. El Ingress de ALB está en el **mismo namespace** que ese Service y hace referencia al nombre que se genera, `internal-gateway-istio`.

La HTTPRoute de la aplicación está en el namespace `production` etiquetado y apunta a un `api-service:80` existente en ese namespace. Sustituye el ARN de ACM y configura los requisitos previos de LBC/red. En este ejemplo, TLS termina en el ALB; la conexión con Istio usa HTTP. Permite el tráfico real del gateway y los puertos de comprobación de estado mediante los controles de seguridad. `/healthz/ready` en 15021 comprueba que el gateway esté listo, no el estado de todas las aplicaciones. Verifica por separado las condiciones de Route y las respuestas de la aplicación.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: internal-gateway-options
  namespace: istio-system
data:
  service: |
    spec:
      type: ClusterIP
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: internal-gateway
  namespace: istio-system
spec:
  gatewayClassName: istio
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
  infrastructure:
    parametersRef:
      group: ''
      kind: ConfigMap
      name: internal-gateway-options
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: alb-internal-route
  namespace: production
spec:
  parentRefs:
  - name: internal-gateway
    namespace: istio-system
    sectionName: http
  hostnames:
  - api.example.com
  rules:
  - backendRefs:
    - name: api-service
      port: 80
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: alb-to-gateway
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
    alb.ingress.kubernetes.io/ssl-redirect: '443'
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012
    alb.ingress.kubernetes.io/healthcheck-port: '15021'
    alb.ingress.kubernetes.io/healthcheck-path: /healthz/ready
  namespace: istio-system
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
            name: internal-gateway-istio
            port:
              number: 80
```

## Canales de API y madurez

### El canal y la versión de la API son conceptos distintos

| Paquete Gateway API v1.7.1 | Recursos/campos incluidos |
|---|---|
| Standard | GatewayClass, Gateway, HTTPRoute (incluido `retry` desde v1.7.0), GRPCRoute, TLSRoute, TCPRoute, UDPRoute, ReferenceGrant, BackendTLSPolicy y ListenerSet |
| Experimental | El contenido de Standard más campos experimentales como la persistencia de sesiones de HTTPRoute y los campos `filters` y `routability` del listener de Gateway, además de XBackend, XBackendTrafficPolicy, XMesh y XTelemetryPolicy |

Los ejemplos actuales de Standard usan `v1` para los tipos Route. Los paquetes Standard v1.6.0 y v1.7.1 no **sirven** las versiones alfa antiguas de TLSRoute/TCPRoute/UDPRoute. El paquete Experimental todavía sirve algunas versiones obsoletas, por lo que un manifiesto que funciona allí no demuestra que funcione con Standard.

ReferenceGrant es un buen contraejemplo a «Standard siempre significa solo v1»: el paquete v1.7.1, al igual que v1.6.0, sirve tanto `v1` como `v1beta1`, y `v1beta1` es su versión de almacenamiento. Los ejemplos de ReferenceGrant aquí conservan la versión beta servida.

Los recursos experimentales X nuevos usan `gateway.networking.x-k8s.io`. Los campos experimentales de recursos establecidos aún pueden pertenecer a `gateway.networking.k8s.io`; el canal Experimental entero no se trasladó a otro grupo. Sus garantías de compatibilidad difieren de las de Standard, y las políticas de admisión protegen los límites entre canales/campos. Revisa el procedimiento de actualización publicado en lugar de eliminar CRD compartidos o políticas de admisión para forzar un cambio.

### Contexto de la versión v1.6

Gateway API v1.6.0 se publicó el **29 de junio de 2026 UTC / 30 de junio de 2026 KST**. TCPRoute y UDPRoute pasaron a Standard `v1`. GRPCRoute y TLSRoute también están en el paquete Standard actual. Elige el paquete/canal compatible con la implementación seleccionada, en lugar de equiparar la versión más reciente del catálogo con la compatibilidad.

### Actualización de diciembre de 2026: Gateway API v1.7

Gateway API v1.7.0 se publicó el **29 de octubre de 2026 UTC**, y v1.7.1, el **18 de diciembre de 2026 UTC**. v1.7.1 corrige un error tipográfico en una prueba de conformidad de BackendTLSPolicy y retroporta correcciones de seguridad de ExternalAuth a la rama de publicación; las notas de publicación no describen más a fondo esas correcciones.

- **Pasó a Standard en v1.7.0**: configuración de reintentos de HTTPRoute (`codes`, `attempts` y `backoff`, específico de cada implementación) con las funciones `HTTPRouteRetryCodes` y `HTTPRouteRetryConnectionError`; validación de unicidad de `name` de regla para HTTPRoute y GRPCRoute; SAN y opciones TLS de BackendTLSPolicy; y la función `TLSRouteMixedMode`.
- **Nuevos campos y API experimentales**: `routability` de Gateway por dirección, `filters` de listener antes del enrutamiento en listeners de Gateway y ListenerSet, referencias a ClusterTrustBundle mediante `caCertificateRefs` en BackendTLSPolicy y validación TLS de frontend, y `XTelemetryPolicy` para trazado distribuido. La persistencia de sesiones ahora se configura en `XBackend`, y los puntos de conexión de políticas en la Route y de asociación de BackendTrafficPolicy están obsoletos.
- **Cambios incompatibles experimentales**: `sessionName` de SessionPersistence se trasladó a `cookie.name` o `header.name`, y la ruta de cookie ahora tiene `/` como valor predeterminado. `spec.port.port` de `XBackend` cambió de nombre a `spec.port.number`. El canal Standard no se ve afectado.
- **Funciones de conformidad**: se eliminaron `HTTPRouteRetry` y `HTTPRouteRetryBackendTimeout`, y se añadió `HTTPRouteRetryCodes`.
- **Protección contra la degradación**: la ValidatingAdmissionPolicy `safe-upgrades.gateway.networking.k8s.io` del paquete v1.7.1 deniega CRD cuya versión de paquete sea anterior a v1.7.0. No actualices los CRD compartidos antes que los controladores del clúster. Por ejemplo, LBC v3.8.0 sigue documentando el paquete v1.6.0.
- **Adopción por las implementaciones al 19-12-2026**: Istio 1.32 y NGINX Gateway Fabric 2.9 se compilan con v1.7.0. Envoy Gateway 1.10 (v1.6.1), Cilium 1.20.6 (v1.6.3), LBC v3.8.0 (v1.6.0), AWS Gateway API Controller 2.4.0 (paquete v1.5) y Contour 1.33.8 (v1.3.0) aún no han actualizado.

## Comparación con la API Ingress

| Aspecto | Ingress | Gateway API |
|---|---|---|
| Modelo de recursos | Ingress e IngressClass; las responsabilidades del listener y del enrutamiento están en gran medida combinadas | GatewayClass, Gateway y tipos Route independientes |
| Autorización | RBAC/admisión de Kubernetes pueden restringir la propiedad | RBAC/admisión más acuerdos explícitos de vinculación y referencia |
| Enrutamiento HTTP | Enrutamiento HTTP estándar | Campos estándar de HTTPRoute, con niveles de compatibilidad para cada función |
| TCP/UDP/gRPC | Extensiones específicas del controlador más allá de la API Ingress | Tipos de API dedicados; la compatibilidad real depende del controlador/la versión |
| TLS passthrough / división del tráfico / reescrituras | Configuración específica del controlador | Campos de Route/filtros pertinentes y requisitos de compatibilidad de la implementación |
| Referencias entre namespaces | Comportamiento específico de la implementación | ReferenceGrant para backends/Secrets; allowedRoutes para vincular Gateway |
| Portabilidad | Reducida por las diferencias semánticas de las anotaciones | Mejorada mediante campos estándar y conformidad, aunque las extensiones siguen variando |

## Prácticas recomendadas

### 1. Sigue la separación de funciones

```yaml
# Infrastructure team: Manage GatewayClass
# Platform team: Manage Gateway
# App team: Manage HTTPRoute
```

### 2. ReferenceGrant con privilegios mínimos

```yaml
# Explicitly allow only required namespaces
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: minimal-access
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend  # Specific namespace only
  to:
    - group: ""
      kind: Service
      name: specific-service  # Specific service only
```

### 3. Separación de Gateway

```yaml
# Separate Gateway by environment
# production-gateway, staging-gateway

# Separate Gateway by protocol
# http-gateway, grpc-gateway
```

### 4. Configuración de supervisión

```yaml
# Prometheus metrics collection (varies by implementation)
# - Request count, latency, error rate
# - Backend status
# - TLS certificate expiry
```

---

## Referencias

- [Documentación oficial de Gateway API](https://gateway-api.sigs.k8s.io/)
- [GitHub de Gateway API](https://github.com/kubernetes-sigs/gateway-api)
- [Compatibilidad de Istio con Gateway API](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)
- [Gateway API de Cilium](https://github.com/cilium/cilium/blob/v1.20.6/Documentation/network/servicemesh/gateway-api/gateway-api.rst) (consultado el 19-12-2026)
- [AWS Gateway API Controller](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs) (consultado el 19-12-2026)
- [Envoy Gateway](https://gateway.envoyproxy.io/)

- [Versionado de Gateway API 1.7](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/docs/concepts/versioning.md) (consultado el 19-12-2026)
- [ReferenceGrant y excepciones de vinculación](https://github.com/kubernetes-sigs/gateway-api/blob/v1.7.1/site/content/en/reference/api-types/referencegrant.md) (consultado el 19-12-2026)
- [Notas de publicación de Gateway API v1.7.0](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.0) (consultado el 19-12-2026)
- [Notas de publicación de Gateway API v1.7.1](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.7.1) (consultado el 19-12-2026)
- [Informes de conformidad de Gateway API v1.7](https://github.com/kubernetes-sigs/gateway-api/tree/main/conformance/reports/v1.7) (consultado el 19-12-2026)
- [Anuncio de Istio 1.32](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/) (consultado el 19-12-2026)
- [Notas de cambios de Istio 1.32.0](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/change-notes/) (consultado el 19-12-2026)
- [Funciones de Gateway API omitidas en Istio 1.32.2](https://github.com/istio/istio/blob/1.32.2/pilot/pkg/config/kube/gateway/supported_features.go) (consultado el 19-12-2026)
- [Compatibilidad de Envoy Gateway](https://github.com/envoyproxy/gateway/blob/v1.10.1/site/content/en/news/releases/matrix.md) (consultado el 19-12-2026)
- [Publicación de NGINX Gateway Fabric 2.9](https://github.com/nginx/nginx-gateway-fabric/blob/v2.9.2/CHANGELOG.md) (consultado el 19-12-2026)
- [Publicación de Contour 1.33.8](https://github.com/projectcontour/contour/releases/tag/v1.33.8) (consultado el 19-12-2026)
- [Publicación de AWS Load Balancer Controller v3.8.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.8.0) (consultado el 19-12-2026)
- [Publicación de AWS Load Balancer Controller v3.7.0](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.0) (consultado el 19-12-2026)
- [Publicación de AWS Load Balancer Controller v3.7.1](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.7.1) (consultado el 19-12-2026)
- [LoadBalancerConfiguration de Gateway de LBC (v3.8.0)](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.8.0/docs/guide/gateway/loadbalancerconfig.md) (consultado el 19-12-2026)
- [Publicación de AWS Gateway API Controller v2.3.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0) (consultado el 19-12-2026)
- [Lista de prefijos gestionada de CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/LocationsOfEdgeServers.html) (consultado el 19-12-2026)
- [Repositorio archivado de kubernetes/ingress-nginx](https://github.com/kubernetes/ingress-nginx) (consultado el 19-12-2026)
- [Retiro de ingress-nginx comunitario](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)

- [Comportamiento heredado de redirección y reescritura de ingress-nginx](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/annotations.md)
- [Configuración heredada del código de redirección de ingress-nginx](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md)
