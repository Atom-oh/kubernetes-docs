# Istio

> **Última actualización**: 19 de diciembre de 2026

Una guía práctica para utilizar Istio Service Mesh en Amazon EKS.

### Actualización de diciembre de 2026: versiones de parche 1.32.1, 1.31.5 y 1.30.9

El 2 de diciembre de 2026 se publicaron versiones de parche para las tres ramas compatibles: [1.32.1](https://istio.io/news/releases/1.32.x/announcing-1.32.1/), [1.31.5](https://istio.io/news/releases/1.31.x/announcing-1.31.5/) y [1.30.9](https://istio.io/news/releases/1.30.x/announcing-1.30.9/): el primer conjunto de parches desde que 1.32.0 alcanzó la disponibilidad general el 9 de noviembre. Antes de actualizar, consulta el anuncio de versión de cada rama para revisar la lista de correcciones; los comandos y ejemplos de instalación nueva de esta guía siguen dirigidos a 1.31.

### Actualización de noviembre de 2026: publicada Istio 1.32.0

**Istio 1.32.0** alcanzó la disponibilidad general el 9 de noviembre de 2026 ([notas de la versión](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/), [versión de GitHub](https://github.com/istio/istio/releases/tag/1.32.0)), tras la publicación de 1.32.0-beta.0 el 22 de octubre y de rc.0 a rc.2 entre el 28 de octubre y el 6 de noviembre. Esa misma semana (el 6 de noviembre) se publicaron las versiones de parche [1.31.4](https://istio.io/news/releases/1.31.x/announcing-1.31.4/) y 1.30.8 para las ramas compatibles. Cuando una nueva versión menor alcanza la disponibilidad general, la política de soporte de Istio acerca las ramas anteriores al fin de vida útil; por eso, antes de instalar o actualizar, consulta la [matriz de soporte](https://istio.io/latest/docs/releases/supported-releases/) para conocer el rango de compatibilidad de Kubernetes de 1.32 y el estado de cada rama. Los comandos y ejemplos de instalación nueva de esta guía siguen dirigidos a 1.31.

### Actualización de seguridad de octubre de 2026: 1.31.3, 1.30.7 y 1.29.10

El 22 de octubre de 2026 se publicaron versiones de parche de seguridad para [ISTIO-SECURITY-2026-008](https://istio.io/latest/news/security/istio-security-2026-008/) (CVE-2026-111943): **1.31.3**, **1.30.7** y **1.29.10**; esta última es una publicación excepcional, ya que 1.29 llegó al fin de su vida útil el 15 de octubre de 2026. El 20 de octubre de 2026 se reveló que las claves privadas de ocho certificados de CA intermedias de eMudhra estaban comprometidas. Envoy, Go y ztunnel no aplican Certificate Transparency, por lo que quien tuviera esas claves podría emitir certificados para cualquier dominio de confianza a través de los paquetes de CA públicos incluidos en las imágenes de Istio. Los parches eliminan las CA intermedias comprometidas de los paquetes de CA de las imágenes, compilan istiod, `istioctl` y `pilot-agent` con Go 1.26.10 en las versiones 1.30/1.31 (que rechaza las cadenas que contienen las claves comprometidas) y actualizan `rustls-webpki` de ztunnel. Las configuraciones que confían en el paquete de CA del sistema podrían verse afectadas; por ejemplo, un `DestinationRule` con `tls.mode: SIMPLE` y sin `caCertificates`, o las solicitudes de obtención de `jwksUri` de `RequestAuthentication`. Los certificados mTLS de la propia mesh de Istio no se ven afectados. Istio 1.32.0-beta.0 se publicó ese mismo día.

### Revisión de octubre de 2026: versiones compatibles

Istio 1.31.0 está disponible de forma general; su [anuncio de versión](https://istio.io/latest/news/releases/1.31.x/announcing-1.31/) se publicó el 31 de agosto de 2026. En la revisión de octubre, el parche vigente era **1.31.3**, publicado el 22 de octubre (consulta la actualización de seguridad de octubre de 2026 anterior); al 19 de diciembre de 2026, el parche más reciente de 1.31 es **1.31.6**, publicado el 17 de diciembre. El parche 1.31.2, publicado el 15 de octubre, incluye las correcciones de seguridad de [ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/) ([anuncio de la versión](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.2/)). Antes, el 21 de septiembre, se publicó el parche 1.31.1; su [anuncio de versión](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/) documenta una corrección que impide que una referencia de CA sin resolver de `BackendTLSPolicy` provoque una conexión de respaldo en texto sin cifrar con los backends.

Los comandos de instalación nueva de la [guía de instalación](01-installation.md) usan la versión 1.32.2 (publicada el 17 de diciembre de 2026 con las correcciones de [ISTIO-SECURITY-2026-011](https://istio.io/news/security/istio-security-2026-011/)); los demás capítulos siguen describiendo la versión de referencia 1.31 revisada. Istio 1.32.0 es oficialmente compatible con Kubernetes 1.33–1.37. Actualmente, el soporte estándar de EKS cubre 1.35–1.37 y el soporte extendido cubre 1.32–1.34, por lo que el solapamiento con el soporte estándar es 1.35–1.37, y las versiones extendidas 1.33 y 1.34 también están dentro del rango de Istio 1.32. Antes de instalar, vuelve a consultar la [matriz de soporte de Istio](https://istio.io/latest/docs/releases/supported-releases/) y el [ciclo de vida de las versiones de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html).

Al 19 de diciembre de 2026, la [matriz de soporte](https://istio.io/latest/docs/releases/supported-releases/) solo incluye 1.31 y 1.32 como versiones compatibles: 1.29 llegó al fin de su vida útil el 15 de octubre de 2026 y 1.30 lo hizo el 17 de diciembre de 2026 (el parche más reciente de 1.30 es 1.30.10, publicado ese mismo día). Planifica las actualizaciones para dejar esas ramas. Las instalaciones existentes que aún las usen necesitan, como mínimo, 1.30.4 o 1.29.7 para [ISTIO-SECURITY-2026-006](https://istio.io/latest/news/security/istio-security-2026-006/), que cubre vulnerabilidades de Envoy, un fallo de BackendTLSPolicy que permite conexiones, y una denegación de servicio del plano de control mediante EnvoyFilter. [ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/), publicado el 15 de octubre, afecta a 1.31.0–1.31.1, 1.30.0–1.30.5 y 1.29.0–1.29.8; las primeras versiones que la matriz incluyó entonces sin CVE conocidas fueron 1.31.2, 1.30.6 y 1.29.9. Al 19 de diciembre de 2026, incluye 1.32.2+, 1.31.6+ y 1.30.10+. Istio 1.28 ya no tiene soporte. Los Helm Charts de Istio 1.31 usan `https://blob.istio.io/istio-release/charts`; el repositorio anterior alojado en Google ya no recibe nuevas versiones.

### Actualización de septiembre de 2026: versiones de parche 1.31.1, 1.30.5 y 1.29.8

El 21 de septiembre de 2026 se publicaron versiones de parche para las tres ramas compatibles: [1.31.1](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/), 1.30.5 y 1.29.8. 1.31.1 incluye la corrección de seguridad [GHSA-qm8v-g4f9-qhjx](https://github.com/istio/istio/security/advisories/GHSA-qm8v-g4f9-qhjx) (CVSS 6.8, moderada): `BackendTLSPolicy` permite conexiones en texto sin cifrar en los proxies sidecar cuando su referencia de CA no se puede resolver. Otras correcciones incluyen el cambio entre reinicios del agente del backend de iptables detectado automáticamente (legacy frente a nft) por el agente CNI del modo ambient, el aumento del uso de CPU de istiod a medida que crece el número de `AuthorizationPolicies` y una fuga de memoria en el modo ambient multiclúster al rotar las credenciales de un clúster remoto. Las instalaciones nuevas y las instalaciones existentes de 1.31 deben actualizarse a 1.31.1.

## Tabla de contenido

1. [¿Realmente necesitas un Service Mesh?](#do-you-really-need-a-service-mesh)
2. [Instalación y configuración inicial](01-installation.md)
3. [Conceptos básicos](02-basic-concepts.md)
4. [Arquitectura](03-architecture.md)
5. [Integración con AWS](04-aws-integration.md)
6. [Glosario](glossary.md)
7. [Gestión del tráfico](traffic-management/README.md)
8. [Seguridad](security/README.md)
9. [Observabilidad](observability/README.md)
10. [Resiliencia](resilience/README.md)
11. [Temas avanzados](advanced/README.md)
12. [Solución de problemas](troubleshooting/common-errors.md)
13. [Prácticas recomendadas](best-practices.md)
14. [Comparación con alternativas](comparison/README.md)

## ¿Qué es Istio?

Istio es una plataforma de service mesh de código abierto que permite conectar, proteger, controlar y observar microservicios. Gestiona la comunicación entre servicios en arquitecturas de microservicios complejas y proporciona control del tráfico, seguridad y observabilidad.

### Concepto de Service Mesh

<div align="center"><img src="https://istio.io/latest/img/service-mesh.svg" alt="Istio Service Mesh" width="800"></div>

Un service mesh es una capa de infraestructura que gestiona la comunicación entre microservicios. Istio admite sidecars de Envoy y el modo ambient (ztunnel a nivel de nodo más waypoints L7 opcionales). Los proxies gestionan el tráfico incorporado a la mesh; el tráfico excluido y los protocolos no compatibles quedan fuera de esa cobertura. Esto proporciona las siguientes capacidades sin modificar el código de la aplicación:

* **Enrutamiento del tráfico**: enrutamiento inteligente, balanceo de carga, despliegues Canary
* **Seguridad**: mTLS automático, autenticación, autorización
* **Observabilidad**: métricas, registros, trazas distribuidas
* **Resiliencia**: Circuit Breaking, reintentos, tiempos de espera

### Ejemplos de uso práctico

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/noistio.svg" alt="Application without Istio"><br><em>Application without Istio</em></p>

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/withistio.svg" alt="Application with Istio"><br><em>Application with Istio - Envoy Proxy deployed as Sidecar to each service</em></p>

Estos diagramas de Bookinfo ilustran el modo sidecar. La inyección automática añade Envoy únicamente a los Pods que se creen en namespaces o workloads que habiliten la opción; el modo ambient no inyecta un sidecar.

## ¿Realmente necesitas un Service Mesh?

Los umbrales de cantidad de servicios y las puntuaciones de la lista de comprobación que aparecen a continuación son referencias para el debate, no requisitos de Istio. Una mesh pequeña puede estar justificada por necesidades de seguridad. Los diagramas de decisión utilizan los mismos umbrales ilustrativos.

Un service mesh es una herramienta potente, pero no es adecuada para todas las situaciones. Antes de adoptarla, es necesario considerar cuidadosamente sus implicaciones.

### Flujo de decisión

![Flujo de decisión para adoptar un service mesh: comprobar si se usa una arquitectura de microservicios, si hay más de 10 servicios, si existen necesidades complejas de tráfico/seguridad/observabilidad y si se cuenta con recursos operativos. Estas comprobaciones llevan a recomendar una mesh, descartarla, considerar alternativas o realizar una evaluación cuidadosa.](../../.gitbook/assets/en-service-mesh-istio-overview-0.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-0.html)

### Cuándo se necesita un Service Mesh ✅

#### 1. Entorno complejo de microservicios

![Comparación lado a lado de cuatro servicios que configuran manualmente mTLS, reintentos y registros sin una mesh, frente a un Service Mesh que gestiona y controla automáticamente la comunicación entre los mismos cuatro servicios.](../../.gitbook/assets/en-service-mesh-istio-overview-1.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-1.html)

**Criterios recomendados**:

* ✅ 10 microservicios o más
* ✅ Comunicación frecuente entre servicios (tráfico este-oeste)
* ✅ Uso de varios lenguajes de programación (políglota)
* ✅ Varios equipos que desarrollan servicios de forma independiente

#### 2. Requisitos de seguridad de confianza cero

**El Service Mesh proporciona**:

* Cifrado mTLS automático entre servicios
* Gestión de identidades basada en SPIFFE
* Políticas de autenticación y autorización detalladas
* Tráfico de mesh cifrado cuando se aplica mTLS; el mTLS automático por sí solo no rechaza a los clientes que usan texto sin cifrar

**Difícil de lograr sin alternativas**:

* Duplicación de la implementación de la lógica de seguridad en cada servicio
* Complejidad de la gestión manual de certificados
* Políticas de seguridad incoherentes

#### 3. Gestión avanzada del tráfico

```yaml
# Canary Deployment (Traffic Distribution)
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  - route:
    - destination:
        host: reviews
        subset: v1
      weight: 90
    - destination:
        host: reviews
        subset: v2
      weight: 10  # Only 10% to new version
```

**Cuándo se necesita**:

* Despliegues Canary y pruebas A/B
* Enrutamiento basado en encabezados o rutas
* Replicación del tráfico (pruebas en sombra)
* Inyección de fallos (ingeniería del caos)
* Circuit Breaking, reintentos y tiempos de espera

#### 4. Observabilidad unificada

**Ventajas del Service Mesh**:

* Recopilación automática de métricas sin modificar el código de la aplicación
* Segmentos de traza generados por los proxies; las aplicaciones deben propagar los encabezados de traza para correlacionar las solicitudes
* Formato unificado de registros
* Visualización de la topología de los servicios (Kiali)

### Cuándo no se necesita un Service Mesh ❌

#### 1. Arquitectura sencilla

![Una solicitud de usuario pasa a través de un balanceador de carga (Ingress Controller) hasta una única aplicación monolítica y su base de datos; la arquitectura es lo bastante sencilla como para que baste con un controlador de ingreso, sin un service mesh.](../../.gitbook/assets/en-service-mesh-istio-overview-2.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-2.html)

**Usa en su lugar**:

* Una API de Kubernetes Gateway o un controlador Ingress con mantenimiento activo
* Un balanceador de carga sencillo
* Una implementación a nivel de aplicación

#### 2. Pocos microservicios (<10)

**La sobrecarga es mayor**:

* La complejidad operativa del Service Mesh supera los beneficios obtenidos
* De 5 a 10 servicios se pueden gestionar manualmente
* NetworkPolicy puede proporcionar aislamiento L3/L4 cuando el CNI lo aplica; no proporciona mTLS ni autorización HTTP

**Alternativa**:

```yaml
# L3/L4 ingress isolation; requires a NetworkPolicy-capable CNI
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
spec:
  podSelector:
    matchLabels:
      app: backend
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
```

#### 3. Recursos operativos insuficientes

**Requisitos operativos del Service Mesh**:

* Experiencia con Istio/Envoy
* Supervisión y gestión del plano de control
* Gestión de actualizaciones y parches
* Capacidad para solucionar problemas (la depuración es más compleja)

**Preparación necesaria del equipo**:

* Al menos 1-2 especialistas en Service Mesh
* Aprendizaje continuo y seguimiento de actualizaciones
* Entorno de pruebas suficiente

#### 4. Cuando el rendimiento es extremadamente crítico

**Sobrecarga del Service Mesh**:

Mide la latencia, la CPU y la memoria con tráfico representativo, configuración de proxy y ajustes de telemetría. La [página oficial sobre rendimiento](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/) recoge una prueba de rendimiento de Istio 1.24; esos resultados históricos no son garantías para otras versiones o workloads.

**Considera alternativas**:

* Modo ambient (proxies L4 compartidos; el ahorro depende del tráfico y del despliegue de los waypoints)
* Soluciones basadas en CNI (Cilium)
* Optimización a nivel de aplicación

### Comparación de soluciones alternativas

| Característica             | Service Mesh                                  | CNI (Cilium)    | Ingress Controller | A nivel de aplicación   |
| -------------------------- | --------------------------------------------- | --------------- | ------------------ | ----------------------- |
| **Gestión del tráfico L7** | ✅ Compatibilidad completa                    | ⚠️ Limitada     | ⚠️ Solo ingreso    | ✅ Posible              |
| **Automatización de mTLS** | ✅ Compatibilidad completa                    | ⚠️ La autenticación mutua y el cifrado son independientes      | ❌ No compatible | ❌ Implementación manual |
| **Trazas distribuidas**    | ⚠️ Requiere propagación del contexto de traza | ❌ No compatible | ❌ No compatible    | ⚠️ Implementación manual |
| **Políticas L3/L4**        | ✅ Compatible                                 | ✅ Compatibilidad completa | ❌ No compatible | ❌ No compatible         |
| **Complejidad operativa**  | 🔴 Alta                                       | 🟡 Media        | 🟢 Baja            | 🟡 Media                |
| **Sobrecarga de recursos** | <p>🔴 Alta (Sidecar)<br>🟢 Baja (Ambient)</p> | 🟢 Baja         | 🟢 Baja            | 🟢 Ninguna              |
| **Escala adecuada**        | Depende de los requisitos                     | Todas las escalas | Escala pequeña    | Escala pequeña          |

### Solución basada en CNI (Cilium)

Cilium proporciona muchas funciones a **nivel de red** basadas en eBPF:

![Comparación entre el service mesh basado en proxy L7 de Istio y el CNI de Cilium a nivel de kernel mediante eBPF, junto con los escenarios de uso: la lógica L7 compleja favorece al service mesh, las políticas y el rendimiento favorecen a Cilium, y las grandes empresas usan ambos.](../../.gitbook/assets/en-service-mesh-istio-overview-3.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-3.html)

**Cuándo Cilium es más adecuado**:

* El propósito principal son las políticas de red L3/L4
* El rendimiento medido con los ajustes requeridos de políticas y cifrado satisface las necesidades del workload
* Se reutiliza un despliegue de Cilium existente cuyas funciones compatibles cumplen los requisitos
* Las necesidades principales son las políticas de red y la observabilidad; la autenticación mutua fuera de banda de Cilium requiere cifrado WireGuard/IPsec por separado para garantizar la confidencialidad de los datos

Cilium 1.20.1 también proporciona una [versión beta independiente de cifrado transparente con ztunnel](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst), que se selecciona con `encryption.type: ztunnel`. Proporciona mTLS para workloads TCP con incorporación por namespace; ambos extremos deben estar incorporados. Excluye ClusterMesh y los Pods que usan la red del host. Además, la guía publicada advierte que las políticas L4 normales no funcionan en esta ruta, salvo cuando se dirigen al puerto HBONE 15008. Esta es una opción de despliegue distinta, con sus propios requisitos de CA y arranque.

El diagrama destaca la función del CNI; Cilium también ofrece funciones L7 de Envoy. La cantidad de componentes y el coste operativo dependen del modo elegido.

**Referencia**: [Documentación de Cilium](../../networking/cilium/README.md)

### Lista de comprobación para la decisión

Responde a las siguientes preguntas antes de adoptar la solución:

**Arquitectura**:

* [ ] ¿Tienes 10 microservicios o más?
* [ ] ¿Es compleja la comunicación entre servicios?
* [ ] ¿Se utilizan varios lenguajes de programación?

**Seguridad**:

* [ ] ¿Se necesita un modelo de seguridad de confianza cero?
* [ ] ¿Es obligatorio el cifrado mTLS entre servicios?
* [ ] ¿Se necesita un control de acceso detallado?

**Gestión del tráfico**:

* [ ] ¿Se necesitan despliegues Canary y pruebas A/B?
* [ ] ¿Se necesitan reglas de enrutamiento avanzadas?
* [ ] ¿Se necesitan Circuit Breaking y reintentos para muchos servicios?

**Observabilidad**:

* [ ] ¿Son obligatorias las trazas distribuidas?
* [ ] ¿Se necesita una recopilación unificada de métricas?
* [ ] ¿Se necesita visualizar la topología de los servicios?

**Operaciones**:

* [ ] ¿Tienes especialistas en Service Mesh?
* [ ] ¿Puedes gestionar la complejidad operativa?
* [ ] ¿Puedes aceptar la sobrecarga de recursos?

**Resultados**:

* ✅ 10 o más respuestas marcadas: se recomienda encarecidamente un Service Mesh
* 🟡 De 5 a 9 respuestas marcadas: se necesita una evaluación cuidadosa; empieza a pequeña escala (se recomienda el modo ambient)
* ❌ 4 respuestas marcadas o menos: considera soluciones alternativas (CNI, Ingress, a nivel de aplicación)

### Estrategia de adopción gradual

Si determinas que necesitas un Service Mesh, adopta la solución gradualmente:

![Despliegue en cuatro fases: primero la recopilación de métricas solo para observabilidad, luego la seguridad mTLS, después la gestión del tráfico Canary y, por último, el conjunto completo de funciones avanzadas. Cada fase está condicionada a una validación.](../../.gitbook/assets/en-service-mesh-istio-overview-4.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-4.html)

**Orden recomendado**:

1. **Proyecto piloto** (1-2 namespaces)
2. **Primero la observabilidad** (métricas, registros, trazas)
3. **Aplicar seguridad** (mTLS PERMISSIVE → STRICT)
4. **Gestión del tráfico** (VirtualService, DestinationRule)
5. **Ampliación a toda la empresa**

### Funciones principales

1.  **Gestión del tráfico**

    VirtualService selecciona las rutas; DestinationRule define los subconjuntos y las políticas de tráfico de destino.

    * Enrutamiento inteligente y balanceo de carga
    * Pruebas A/B, despliegues Canary y despliegues Blue/Green
    * Circuit Breaking, reintentos y control de tiempos de espera
    * Replicación del tráfico e inyección de fallos
2.  **Seguridad**

    <div align="center"><img src="https://istio.io/latest/docs/concepts/security/arch-sec.svg" alt="Security Architecture" width="600"></div>

    * Cifrado mTLS automático entre servicios
    * Autenticación y autorización sólidas
    * Políticas de control de acceso detalladas
    * Aislamiento de red y políticas de seguridad
3.  **Observabilidad**

    <div align="center"><img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="700"></div>

    * Métricas de los proxies y registros de acceso y trazas configurables
    * Integración con Prometheus, Grafana, Jaeger y Kiali
    * Visualización de la topología de los servicios
    * Supervisión del tráfico en tiempo real
4. **Resiliencia**
   * Patrón Circuit Breaker
   * Limitación de velocidad
   * Detección de valores atípicos
   * Enrutamiento con conocimiento de las zonas

### Arquitectura de Istio

<div align="center"><img src="https://istio.io/latest/docs/ops/deployment/architecture/arch.svg" alt="Istio Architecture" width="700"></div>

Istio consta de un plano de control y un plano de datos:

![Plano de control y plano de datos de Istio: Pilot de istiod envía la configuración de enrutamiento y Citadel emite certificados al sidecar Envoy de cada Pod; los proxies Envoy interceptan las solicitudes de la aplicación e intercambian tráfico cifrado con mTLS.](../../.gitbook/assets/en-service-mesh-istio-overview-5.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-5.html)

**Plano de control (istiod)**:

* Detección de servicios y configuración de proxies (históricamente, Pilot)
* Autoridad de certificación y gestión de identidades (históricamente, Citadel)
* Validación de la configuración; Galley es un componente independiente retirado, no un servicio actual aparte

**Plano de datos**:

* **Modo sidecar**: un Envoy por cada Pod incorporado
* **Modo ambient**: un ztunnel por nodo para la seguridad L4 y proxies waypoint opcionales para el procesamiento L7

### Ventajas de usar Istio en Amazon EKS

1. **Gestión sencilla de microservicios**
   * Gestión del tráfico sin modificar el código de la aplicación
   * Aplicación coherente de políticas con configuración declarativa
   * Usa la API nativa de Kubernetes
2. **Seguridad mejorada**
   * Cifrado automático entre servicios
   * Acceso a las API de AWS mediante EKS Pod Identity o IRSA; la identidad de los workloads de Istio sigue basándose en cuentas de servicio
   * Control detallado de permisos
3. **Observabilidad mejorada**
   * Integración con Amazon CloudWatch
   * Trazas distribuidas mediante AWS X-Ray
   * Métricas y registros detallados
4. **Integración con servicios de AWS**
   * Integración con Application Load Balancer (ALB)
   * Integración con AWS Certificate Manager (ACM)
   * Compatible con Amazon EBS CSI Driver

### Primeros pasos

[Guía de Gateway API](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)

Si eres nuevo en Istio, lee los documentos en el siguiente orden:

1. [**Instalación y configuración inicial**](01-installation.md): instala Istio en el clúster de EKS
2. [**Conceptos básicos**](02-basic-concepts.md): comprende los conceptos fundamentales de Istio
3. [**Gestión del tráfico**](traffic-management/README.md): aprende sobre Gateway, VirtualService y DestinationRule
4. [**Seguridad**](security/README.md): configura mTLS, autenticación y autorización
5. [**Observabilidad**](observability/README.md): recopila métricas, registros y trazas
6. [**Prácticas recomendadas**](best-practices.md): recomendaciones para entornos de producción

### Ejemplos prácticos

Estos fragmentos de enrutamiento requieren Services y subconjuntos de DestinationRule correspondientes (`v1`/`v2`); consulta los capítulos sobre gestión del tráfico.

Cada sección incluye ejemplos YAML funcionales. Todos los ejemplos están preparados para copiarse con un clic:

```yaml
# Example VirtualService
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  - route:
    - destination:
        host: reviews
        subset: v1
```

### Referencias

* [Documentación oficial de Istio](https://istio.io/latest/docs/)
* [Istio en GitHub](https://github.com/istio/istio)
* [Guía de Istio para la plataforma EKS](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
* [Comunidad de Istio](https://istio.io/latest/get-involved/)


* [Propagación de trazas y encabezados de aplicación](https://istio.io/latest/docs/tasks/observability/distributed-tracing/overview/)
* [Funciones de Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
* [Autenticación mutua de Cilium](https://docs.cilium.io/en/stable/network/servicemesh/mutual-authentication/mutual-authentication/)

### Cuestionarios

Para comprobar lo que has aprendido en este capítulo, prueba los siguientes cuestionarios:

* [Cuestionario sobre gestión del tráfico](../../quizzes/service-mesh/istio/traffic-management.md)
* [Cuestionario sobre seguridad](../../quizzes/service-mesh/istio/security.md)
* [Cuestionario sobre observabilidad](../../quizzes/service-mesh/istio/observability.md)
* [Cuestionario sobre resiliencia](../../quizzes/service-mesh/istio/resilience.md)
* [Cuestionario sobre temas avanzados](../../quizzes/service-mesh/istio/advanced.md)
