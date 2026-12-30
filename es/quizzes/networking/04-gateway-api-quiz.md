# Cuestionario sobre Gateway API

Basado en la línea base de la API v1.7 y en los requisitos previos específicos de implementación de la guía. Cada ejemplo de código es un escenario independiente.

## 1. ¿Cuál NO es un objetivo de diseño de Gateway API?

- A. Una titularidad más explícita de los recursos de infraestructura, operadores y aplicaciones
- B. Tipos de API para varios protocolos de tráfico
- C. Campos estándar con niveles de compatibilidad de funciones definidos
- D. Combinar todas las funciones de red en un solo objeto

<details>
<summary>Mostrar respuesta</summary>

D. Los recursos GatewayClass, Gateway y Route separan las responsabilidades. Los controladores aún deben implementar la versión, el perfil y las funciones pertinentes de la API, y RBAC/admission aplica la titularidad. Los campos estándar mejoran la portabilidad sin eliminar las extensiones específicas de cada implementación.

</details>

## 2. ¿Quién suele administrar GatewayClass en el modelo orientado a roles?

- A. Cada desarrollador de aplicaciones por separado
- B. Solo el propietario de un Service de backend
- C. El proveedor de infraestructura o el equipo de plataforma/red
- D. Un cliente de aplicación sin autenticar

<details>
<summary>Mostrar respuesta</summary>

C. GatewayClass selecciona el controlador instalado y los parámetros específicos de implementación que admita. Los operadores de plataforma administran los Gateways y la política de asociación; los desarrolladores administran las Routes. El propietario del espacio de nombres al que se hace referencia administra su ReferenceGrant. Estos son roles operativos, no permisos automáticos de Kubernetes.

</details>

## 3. ¿Cuál es la diferencia entre la terminación TLS y el modo passthrough?

- A. Terminate pasa los bytes cifrados sin modificarlos
- B. Terminate finaliza TLS del lado descendente en el Gateway; Passthrough permite que el backend lo finalice
- C. Ambos requieren un listener HTTPS con modos intercambiables
- D. La terminación siempre obliga a usar texto sin cifrar en el backend

<details>
<summary>Mostrar respuesta</summary>

B. La terminación HTTPS y el passthrough TLS usan configuraciones de listener distintas. El cifrado del backend después de la terminación es una decisión aparte, para la que se puede usar una BackendTLSPolicy compatible o la configuración de la implementación.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: quiz-tls
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: tls-cert
  - name: tls-passthrough
    protocol: TLS
    port: 8443
    tls:
      mode: Passthrough
```

El Secret TLS al que se hace referencia y las Routes/backends apropiados deben existir. No se puede habilitar el modo passthrough en un listener HTTPS simplemente cambiando el modo.

</details>

## 4. ¿Cómo expresa HTTPRoute una distribución ponderada entre backends?

- A. Un campo trafficSplit
- B. weight en varios backendRefs
- C. Una anotación canary obligatoria
- D. Un CRD TrafficSplit de otra API

<details>
<summary>Mostrar respuesta</summary>

B. Con la configuración de Gateway/Namespace de la guía y los Services de backend existentes:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: quiz-split
  namespace: production
spec:
  parentRefs:
  - name: production-gateway
    namespace: gateway-system
    sectionName: https
  hostnames:
  - api.example.com
  rules:
  - backendRefs:
    - name: app-stable
      port: 80
      weight: 90
    - name: app-canary
      port: 80
      weight: 10
```

Los pesos expresan una distribución relativa y no tienen que sumar 100. Una muestra pequeña no tiene por qué coincidir exactamente. Seleccionan backends detrás de este Gateway; no trasladan clientes de un frontend Ingress antiguo a un frontend Gateway nuevo.

</details>

## 5. ¿Dónde se crea un ReferenceGrant para un backend entre espacios de nombres?

- A. Siempre en el espacio de nombres de Route
- B. En el espacio de nombres del backend al que se hace referencia, por parte de su propietario
- C. Solo en kube-system
- D. En la estación de trabajo del cliente

<details>
<summary>Mostrar respuesta</summary>

B. Quien recibe la referencia es quien la autoriza. Por ejemplo:

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-shared-api
  namespace: backend-services
spec:
  from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: production
  to:
  - group: ''
    kind: Service
    name: shared-api
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shared-api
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
        type: PathPrefix
        value: /shared
    backendRefs:
    - name: shared-api
      namespace: backend-services
      port: 80
```

El Service shared-api debe existir en backend-services. to.name limita la autorización a ese Service. La asociación Route→Gateway usa, en cambio, parentRefs y allowedRoutes; esa asociación no requiere un ReferenceGrant. Un grant no autentica a los usuarios de la aplicación.

</details>

## 6. ¿Qué recurso queda fuera del paquete Standard de Gateway API v1.7?

- A. GatewayClass
- B. GRPCRoute
- C. TCPRoute
- D. Istio VirtualService

<details>
<summary>Mostrar respuesta</summary>

D. VirtualService es una API de Istio. El paquete Standard de v1.7 incluye HTTPRoute, GRPCRoute, TCPRoute, TLSRoute y UDPRoute, entre otros recursos. La respuesta antigua que indica que TCPRoute es Experimental ya no es correcta. El canal y la versión de la API son distintos: ReferenceGrant v1beta1 sigue ofreciéndose en Standard junto con v1, mientras que los campos experimentales pueden existir en recursos v1 del paquete Experimental.

</details>

## 7. ¿Qué filtro reescribe la solicitud ascendente sin devolver una redirección al cliente?

- A. RequestHeaderModifier
- B. ResponseHeaderModifier
- C. URLRewrite
- D. RequestMirror

<details>
<summary>Mostrar respuesta</summary>

C. URLRewrite cambia la ruta/el Host ascendente; backendRefs sigue seleccionando el destino. RequestRedirect devuelve una respuesta 3xx al cliente.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: quiz-rewrite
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
```

En este caso, /old-api/users se convierte en /new-api/users. ReplaceFullPath, en cambio, reemplaza la ruta completa. Estos comportamientos son distintos al migrar reescrituras heredadas.

</details>

## 8. ¿Qué componente NO reconcilia recursos de Gateway API?

- A. El controlador Gateway de Istio
- B. El controlador Gateway de Cilium
- C. kube-proxy
- D. Envoy Gateway

<details>
<summary>Mostrar respuesta</summary>

C. kube-proxy se encarga del reenvío de Service y puede formar parte de la ruta de red hacia un backend, pero no reconcilia los recursos GatewayClass/Gateway/Route. Instalar únicamente los CRD de Gateway API no instala ninguno de los controladores mencionados.

</details>

## 9. ¿Qué construcción de Gateway API expresa una reescritura de ruta HTTP procedente de una configuración Ingress heredada?

- A. El nombre del objeto Gateway
- B. El filtro URLRewrite de HTTPRoute
- C. Un ReferenceGrant de cualquier espacio de nombres
- D. Solo las etiquetas del espacio de nombres

<details>
<summary>Mostrar respuesta</summary>

B. Comprueba la semántica de la reescritura antigua antes de elegir ReplaceFullPath o ReplacePrefixMatch. La reescritura constante rewrite-target: / de la guía requiere reemplazar la ruta completa, no conservar un sufijo. Otras anotaciones de Ingress pueden corresponder a configuraciones de Gateway o a CRD de políticas del controlador, y algunas no tienen un equivalente compatible. Las redirecciones de HTTP a HTTPS deben estar asociadas al listener HTTP.

</details>

## 10. ¿Cómo puede un Gateway restringir qué espacios de nombres pueden asociar Routes?

- A. from: All limita la asociación a un espacio de nombres
- B. from: Same permite su propio espacio de nombres
- C. from: Selector selecciona etiquetas de Namespace
- D. Tanto B como C son válidas, con alcances distintos

<details>
<summary>Mostrar respuesta</summary>

D. Elige un solo valor para from. Para un selector:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: quiz-namespace-selector
  namespace: gateway-system
spec:
  gatewayClassName: istio
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: tls-cert
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: 'true'
```

La etiqueta pertenece al Namespace, no a Route ni a Pod. Controla quién puede cambiar las etiquetas de Namespace. allowedRoutes limita la asociación; no concede acceso a backends entre espacios de nombres ni autoriza solicitudes de la aplicación.

</details>

## 11. ¿Qué coincidencia de GRPCRoute selecciona un método específico de un servicio?

- A. path.service y path.method
- B. method.service y method.method
- C. grpc.service y grpc.method
- D. rpc.service y rpc.method

<details>
<summary>Mostrar respuesta</summary>

B. Para el listener gRPC de la guía:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GRPCRoute
metadata:
  name: quiz-grpc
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
        method: GetUser
    backendRefs:
    - name: user-service
      port: 50051
```

Con la coincidencia predeterminada Exact, el nombre del método distingue entre mayúsculas y minúsculas. El backend debe servir el transporte gRPC esperado y contar con la configuración TLS apropiada; el número de puerto por sí solo no lo demuestra. Una coincidencia que solo especifica el servicio cubre los métodos de ese servicio.

</details>

## 12. ¿Qué comparación con Ingress es incorrecta?

- A. Gateway API separa de forma más explícita la titularidad de los listeners y las Routes
- B. Gateway API define tipos de enrutamiento específicos para TCP/UDP/gRPC
- C. Los campos de enrutamiento estándar tienen requisitos de compatibilidad de implementación
- D. Gateway API tiene menos tipos de recursos que Ingress

<details>
<summary>Mostrar respuesta</summary>

D. Gateway API introduce varios tipos de recursos. Ingress también tiene IngressClass y puede usar RBAC/admission; no es correcto afirmar que carece de controles de autorización o titularidad. Gateway API hace más explícitos varios acuerdos de responsabilidades y de comunicación entre espacios de nombres. Comprueba la compatibilidad del controlador/la versión en lugar de suponer que todos los campos de la API se comportan igual en todas partes.

</details>

## 13. Con los CRD Standard de Gateway API v1.7, ¿qué significa `retry.attempts: 0` en una regla HTTPRoute?

- A. El servidor de API lo rechaza porque el valor mínimo es 1
- B. Se deshabilitan los reintentos para esa regla
- C. El Gateway sigue reintentando hasta que expire `timeouts.request` y luego devuelve un error
- D. El campo solo se acepta después de instalar el paquete Experimental

<details>
<summary>Mostrar respuesta</summary>

B. Desde v1.7.0, `retry` de HTTPRoute está en el canal Standard con compatibilidad Extended. `attempts` tiene un valor predeterminado de 1, su mínimo se redujo de 1 a 0 y un valor explícito de 0 debe deshabilitar los reintentos. El campo Experimental de v1.6 anterior tenía un mínimo de 1. Que el CRD acepte el campo no demuestra que el controlador lo implemente: comprueba que su informe de conformidad indique `HTTPRouteRetryCodes` o `HTTPRouteRetryConnectionError` como compatibles.

</details>

[Volver a la guía](../../networking/04-gateway-api.md)
