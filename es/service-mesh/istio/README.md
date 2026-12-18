# Istio

> **Última actualización**: 7 de diciembre de 2026

Una guía práctica para utilizar Istio Service Mesh en Amazon EKS.

### Actualización de diciembre de 2026: versiones de parche 1.32.1, 1.31.5 y 1.30.9

El 2 de diciembre de 2026 se publicaron versiones de parche para las tres ramas compatibles: [1.32.1](https://istio.io/news/releases/1.32.x/announcing-1.32.1/), [1.31.5](https://istio.io/news/releases/1.31.x/announcing-1.31.5/) y [1.30.9](https://istio.io/news/releases/1.30.x/announcing-1.30.9/): el primer conjunto de parches desde que la versión 1.32.0 alcanzó la disponibilidad general el 9 de noviembre. Antes de actualizar, consulta la lista de correcciones del anuncio de lanzamiento de cada rama; los comandos y ejemplos de instalación nueva de esta guía siguen orientados a la versión 1.31.

### Actualización de noviembre de 2026: lanzamiento de Istio 1.32.0

**Istio 1.32.0** alcanzó la disponibilidad general el 9 de noviembre de 2026 ([notas de la versión](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/), [versión de GitHub](https://github.com/istio/istio/releases/tag/1.32.0)), después de 1.32.0-beta.0, publicada el 22 de octubre, y de rc.0 a rc.2, entre el 28 de octubre y el 6 de noviembre. Esa misma semana (el 6 de noviembre) se publicaron las versiones de parche [1.31.4](https://istio.io/news/releases/1.31.x/announcing-1.31.4/) y 1.30.8 para las ramas compatibles. Cuando una nueva versión menor alcanza la disponibilidad general, la política de soporte de Istio acerca las ramas anteriores al fin de su vida útil; por eso, antes de instalar o actualizar, consulta la [matriz de soporte](https://istio.io/latest/docs/releases/supported-releases/) para verificar el rango de versiones de Kubernetes compatibles con 1.32 y el estado de cada rama. Los comandos y ejemplos de instalación nueva de esta guía siguen orientados a la versión 1.31.

### Actualización de seguridad de octubre de 2026: versiones 1.31.3, 1.30.7 y 1.29.10

El 22 de octubre de 2026 se publicaron versiones de parche de seguridad para [ISTIO-SECURITY-2026-008](https://istio.io/latest/news/security/istio-security-2026-008/) (CVE-2026-111943): **1.31.3**, **1.30.7** y **1.29.10**; esta última fue una versión excepcional, ya que la versión 1.29 llegó al fin de su vida útil el 15 de octubre de 2026. El 20 de octubre de 2026 se divulgó que las claves privadas de ocho certificados de CA intermedia de eMudhra estaban comprometidas; Envoy, Go y ztunnel no aplican la Transparencia de certificados, por lo que quien tuviera esas claves podría emitir certificados para cualquier dominio considerado de confianza mediante los paquetes de CA públicas incluidos en las imágenes de Istio. Los parches eliminan las CA intermedias comprometidas de los paquetes de CA de las imágenes, compilan istiod, `istioctl` y `pilot-agent` con Go 1.26.10 en las versiones 1.30 y 1.31 (que rechaza las cadenas que contienen las claves comprometidas) y actualizan `rustls-webpki` de ztunnel. Las configuraciones que confían en el paquete de CA del sistema podrían verse afectadas; por ejemplo, un `DestinationRule` con `tls.mode: SIMPLE` y sin `caCertificates`, o las solicitudes de obtención de `jwksUri` de `RequestAuthentication`. Los certificados mTLS de la propia malla de Istio no se ven afectados. Istio 1.32.0-beta.0 se publicó ese mismo día.

### Revisión de octubre de 2026: versiones compatibles

Istio 1.31.0 está disponible de forma general; su [anuncio de lanzamiento](https://istio.io/latest/news/releases/1.31.x/announcing-1.31/) se publicó el 31 de agosto de 2026. El parche actual es **1.31.3**, publicado el 22 de octubre (consulta la actualización de seguridad de octubre de 2026 anterior). El parche 1.31.2, publicado el 15 de octubre, incluye las correcciones de seguridad de [ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/) ([anuncio de lanzamiento](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.2/)). Un parche anterior, 1.31.1, se publicó el 21 de septiembre; su [anuncio de lanzamiento](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/) documenta una corrección que impide que una referencia de CA sin resolver de `BackendTLSPolicy` recurra a conexiones de texto sin cifrar con el backend.

Los comandos de instalación nueva de esta guía usan la versión 1.31.2. El rango de compatibilidad publicado de Istio 1.31 para Kubernetes es de 1.32 a 1.37; el soporte estándar de EKS abarca actualmente las versiones 1.34 a 1.37. El intervalo de compatibilidad entre ambos soportes estándar es de 1.34 a 1.37; de las versiones de EKS con soporte extendido (1.31–1.33), las versiones 1.32 y 1.33 también están dentro del rango de Istio 1.31. Antes de instalar, vuelve a consultar la [matriz de soporte de Istio](https://istio.io/latest/docs/releases/supported-releases/) y el [ciclo de vida de las versiones de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html).

Istio 1.30 y 1.29 siguen apareciendo como compatibles en la matriz al momento de esta revisión; la fecha de fin de vida útil de 1.29 figura como el 12 de octubre de 2026 (prevista). Verifica su estado antes de instalar o actualizar. Las instalaciones existentes en esas ramas necesitan al menos la versión 1.30.4 o 1.29.7 para [ISTIO-SECURITY-2026-006](https://istio.io/latest/news/security/istio-security-2026-006/), que abarca vulnerabilidades de Envoy, una política BackendTLSPolicy que falla en modo abierto y una denegación de servicio del plano de control causada por EnvoyFilter. [ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/), publicado el 15 de octubre, afecta a las versiones 1.31.0–1.31.1, 1.30.0–1.30.5 y 1.29.0–1.29.8; las primeras versiones que la matriz indica como libres de CVE conocidas son 1.31.2, 1.30.6 y 1.29.9. Istio 1.28 ya no cuenta con soporte. Los Helm Charts de Istio 1.31 usan `https://blob.istio.io/istio-release/charts`; el repositorio anterior, alojado en Google, ya no recibe nuevas versiones.

### Actualización de septiembre de 2026: versiones de parche 1.31.1, 1.30.5 y 1.29.8

El 21 de septiembre de 2026 se publicaron versiones de parche para las tres ramas compatibles: [1.31.1](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/), 1.30.5 y 1.29.8. La versión 1.31.1 incluye la corrección de seguridad [GHSA-qm8v-g4f9-qhjx](https://github.com/istio/istio/security/advisories/GHSA-qm8v-g4f9-qhjx) (CVSS 6.8, moderada): `BackendTLSPolicy` falla en modo abierto y permite texto sin cifrar en los proxies sidecar cuando su referencia de CA no se puede resolver. Otras correcciones incluyen el cambio del backend iptables autodetectado (legacy o nft) por parte del agente CNI del modo ambient entre reinicios del agente, el aumento del uso de CPU de istiod a medida que crece el número de `AuthorizationPolicies` y una fuga de memoria en el modo ambient multinube al rotar las credenciales de un clúster remoto. Las instalaciones nuevas y las instalaciones existentes de la versión 1.31 deben actualizarse a 1.31.1.

## Tabla de contenido

1. [¿De verdad necesitas un Service Mesh?](#do-you-really-need-a-service-mesh)
2. [Instalación y configuración inicial](01-installation.md)
3. [Conceptos básicos](02-basic-concepts.md)
4. [Arquitectura](03-architecture.md)
5. [Integración con AWS](04-aws-integration.md)
6. [Glosario](glossary.md)
7. [Gestión del tráfico](traffic-management/README.md)
8. [Seguridad](security/README.md)
9. [Observabilidad](observability/README.md)
10. [Resiliencia](resilience/README.md)
11. [Avanzado](advanced/README.md)
12. [Solución de problemas](troubleshooting/common-errors.md)
13. [Prácticas recomendadas](best-practices.md)
14. [Comparación de alternativas](comparison/README.md)

## ¿Qué es Istio?

Istio es una plataforma de service mesh de código abierto que permite conectar, proteger, controlar y observar microservicios. Gestiona la comunicación entre servicios en arquitecturas complejas de microservicios y proporciona control del tráfico, seguridad y observabilidad.

### Concepto de Service Mesh

<div align="center"><img src="https://istio.io/latest/img/service-mesh.svg" alt="Istio Service Mesh" width="800"></div>

Un service mesh es una capa de infraestructura que gestiona la comunicación entre microservicios. Istio admite sidecars de Envoy y el modo ambient (ztunnel a nivel de nodo y waypoints L7 opcionales). Los proxies gestionan el tráfico incorporado a la malla; el tráfico excluido y los protocolos no compatibles quedan fuera de esa cobertura. Esto proporciona las siguientes capacidades sin modificar el código de la aplicación:

* **Enrutamiento del tráfico**: enrutamiento inteligente, balanceo de carga y despliegues canary
* **Seguridad**: mTLS automático, autenticación y autorización
* **Observabilidad**: métricas, registros y trazas distribuidas
* **Resiliencia**: interrupción de circuitos, reintentos y tiempos de espera

### Ejemplos prácticos de uso

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/noistio.svg" alt="Application without Istio"><br><em>Aplicación sin Istio</em></p>

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/withistio.svg" alt="Application with Istio"><br><em>Aplicación con Istio: Envoy Proxy implementado como sidecar para cada servicio</em></p>

Estos diagramas de Bookinfo muestran el modo sidecar. La inyección automática añade Envoy únicamente a los Pods que se creen en espacios de nombres o cargas de trabajo que la habiliten; el modo ambient no inyecta un sidecar.

## ¿De verdad necesitas un Service Mesh?

Los umbrales de cantidad de servicios y las puntuaciones de las listas de verificación que aparecen a continuación sirven para iniciar el debate; no son requisitos de Istio. Una malla pequeña puede seguir estando justificada por necesidades de seguridad. Los diagramas de decisión usan los mismos umbrales ilustrativos.

Un service mesh es una herramienta potente, pero no es adecuada para todas las situaciones. Antes de adoptarla, es necesario analizar cuidadosamente la decisión.

### Flujo de decisión

![Flujo de decisión para adoptar un service mesh: comprobar, en orden, si existe una arquitectura de microservicios, si hay 10 o más servicios, si hay necesidades complejas de tráfico, seguridad u observabilidad y si se cuenta con recursos operativos suficientes. El resultado puede ser recomendar la malla, no necesitarla, considerar alternativas o hacer una evaluación cuidadosa.](../../.gitbook/assets/en-service-mesh-istio-overview-0.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-0.html)

### Cuándo se necesita un Service Mesh ✅

#### 1. Entorno complejo de microservicios

![Comparación lado a lado: cuatro servicios configuran manualmente mTLS, los reintentos y el registro sin una malla, frente a un Service Mesh que gestiona y controla automáticamente la comunicación entre los mismos cuatro servicios.](../../.gitbook/assets/en-service-mesh-istio-overview-1.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-1.html)

**Criterios recomendados**:

* ✅ 10 o más microservicios
* ✅ Comunicación frecuente entre servicios (tráfico este-oeste)
* ✅ Uso de varios lenguajes de programación (políglota)
* ✅ Varios equipos desarrollan servicios de forma independiente

#### 2. Requisitos de seguridad de confianza cero

**Un Service Mesh proporciona**:

* Cifrado mTLS automático entre servicios
* Gestión de identidades basada en SPIFFE
* Políticas detalladas de autenticación y autorización
* Tráfico de malla cifrado cuando se aplica mTLS; por sí solo, mTLS automático no rechaza a los clientes que usan texto sin cifrar

**Dificultades para lograrlo sin alternativas**:

* Duplicación de la lógica de seguridad en cada servicio
* Complejidad de gestionar manualmente los certificados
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

* Despliegues canary y pruebas A/B
* Enrutamiento basado en encabezados o rutas
* Replicación del tráfico (pruebas en sombra)
* Inyección de fallos (ingeniería del caos)
* Interrupción de circuitos, reintentos y tiempos de espera

#### 4. Observabilidad unificada

**Ventajas de un Service Mesh**:

* Recopilación automática de métricas sin modificar el código de la aplicación
* Intervalos de traza generados por los proxies; las aplicaciones deben propagar los encabezados de traza para correlacionar las solicitudes
* Formato de registro unificado
* Visualización de la topología de los servicios (Kiali)

### Cuándo no se necesita un Service Mesh ❌

#### 1. Arquitectura sencilla

![Una solicitud de usuario pasa por un balanceador de carga (Ingress Controller) hasta una aplicación monolítica y su base de datos; la arquitectura es lo bastante sencilla como para que baste un Ingress Controller, sin necesidad de un service mesh.](../../.gitbook/assets/en-service-mesh-istio-overview-2.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-2.html)

**En su lugar, usa**:

* Una API de Kubernetes Gateway o un Ingress Controller con mantenimiento
* Un balanceador de carga sencillo
* Una implementación a nivel de aplicación

#### 2. Pocos microservicios (<10)

**Los costos operativos son mayores**:

* La complejidad operativa del Service Mesh supera los beneficios obtenidos
* Se pueden gestionar manualmente entre 5 y 10 servicios
* NetworkPolicy puede proporcionar aislamiento L3/L4 cuando lo aplica el CNI; no proporciona mTLS ni autorización HTTP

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

**Requisitos operativos de Service Mesh**:

* Experiencia con Istio y Envoy
* Supervisión y gestión del plano de control
* Gestión de actualizaciones y parches
* Capacidad para solucionar problemas (mayor complejidad de depuración)

**Preparación necesaria del equipo**:

* Al menos 1 o 2 especialistas en Service Mesh
* Aprendizaje continuo y seguimiento de las actualizaciones
* Entorno de pruebas suficiente

#### 4. Cuando el rendimiento es extremadamente crítico

**Sobrecarga de Service Mesh**:

Mide la latencia, la CPU y la memoria con tráfico representativo y con los ajustes de configuración del proxy y de telemetría que se usarán. La [página oficial de rendimiento](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/) registra una prueba de rendimiento de Istio 1.24; esos resultados históricos no garantizan el rendimiento de otras versiones o cargas de trabajo.

**Considera alternativas**:

* Modo ambient (proxies L4 compartidos; el ahorro depende del tráfico y de la implementación de waypoints)
* Soluciones basadas en CNI (Cilium)
* Optimización a nivel de aplicación

### Comparación de soluciones alternativas

| Característica              | Service Mesh                                 | CNI (Cilium)    | Ingress Controller | A nivel de aplicación       |
| -------------------------- | -------------------------------------------- | --------------- | ------------------ | ------------------------ |
| **Gestión del tráfico L7** | ✅ Compatibilidad completa                    | ⚠️ Limitada     | ⚠️ Solo Ingress    | ✅ Posible                |
| **Automatización de mTLS** | ✅ Compatibilidad completa                    | ⚠️ La autenticación mutua y el cifrado son independientes      | ❌ No compatible    | ❌ Implementación manual   |
| **Trazas distribuidas**    | ⚠️ Requiere propagación del contexto de traza | ❌ No compatible | ❌ No compatible    | ⚠️ Implementación manual |
| **Políticas L3/L4**        | ✅ Compatible                                 | ✅ Compatibilidad completa | ❌ No compatible    | ❌ No compatible          |
| **Complejidad operativa**  | 🔴 Alta                                      | 🟡 Media        | 🟢 Baja            | 🟡 Media                 |
| **Sobrecarga de recursos** | <p>🔴 Alta (Sidecar)<br>🟢 Baja (Ambient)</p> | 🟢 Baja         | 🟢 Baja            | 🟢 Ninguna               |
| **Escala adecuada**        | Depende de los requisitos                    | Todas las escalas | Escala pequeña     | Escala pequeña           |

### Solución basada en CNI (Cilium)

Cilium proporciona muchas funciones a **nivel de red** basadas en eBPF:

![Comparación entre el service mesh de Istio basado en proxy L7 y el CNI de Cilium a nivel de kernel basado en eBPF, junto con los escenarios de uso: la lógica L7 compleja favorece un service mesh, las políticas y el rendimiento favorecen Cilium, y las grandes empresas usan ambos.](../../.gitbook/assets/en-service-mesh-istio-overview-3.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-3.html)

**Cuándo Cilium es más adecuado**:

* Las políticas de red L3/L4 son el objetivo principal
* El rendimiento medido con los ajustes de políticas y cifrado necesarios satisface las necesidades de la carga de trabajo
* Se quiere reutilizar una implementación de Cilium existente cuyas funciones compatibles satisfacen los requisitos
* Las políticas de red y la observabilidad son necesidades principales; la autenticación mutua fuera de banda de Cilium requiere cifrado independiente con WireGuard/IPsec para mantener la confidencialidad del contenido de la carga útil

Cilium 1.20.1 también ofrece una [versión beta independiente de cifrado transparente con ztunnel](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst), que se selecciona con `encryption.type: ztunnel`. Proporciona mTLS para cargas de trabajo TCP con incorporación de espacios de nombres; ambos extremos deben estar incorporados. Excluye ClusterMesh y los Pods que usan la red del host, y la guía publicada advierte que las políticas L4 habituales no funcionan en esta ruta, salvo cuando se dirigen al puerto HBONE 15008. Esta es una opción de implementación distinta con sus propios requisitos de CA e inicialización.

El diagrama destaca la función del CNI; Cilium también incluye funciones L7 de Envoy. La cantidad de componentes y el costo operativo dependen del modo seleccionado.

**Referencia**: [Documentación de Cilium](../../networking/cilium/README.md)

### Lista de verificación para la decisión

Antes de adoptarlo, responde las siguientes preguntas:

**Arquitectura**:

* [ ] ¿Tienes 10 o más microservicios?
* [ ] ¿Es compleja la comunicación entre servicios?
* [ ] ¿Se usan varios lenguajes de programación?

**Seguridad**:

* [ ] ¿Se necesita un modelo de seguridad de confianza cero?
* [ ] ¿Es obligatorio el cifrado mTLS entre servicios?
* [ ] ¿Se necesita un control de acceso detallado?

**Gestión del tráfico**:

* [ ] ¿Se necesitan despliegues canary y pruebas A/B?
* [ ] ¿Se necesitan reglas de enrutamiento avanzadas?
* [ ] ¿Se necesitan interrupción de circuitos y reintentos para muchos servicios?

**Observabilidad**:

* [ ] ¿Son obligatorias las trazas distribuidas?
* [ ] ¿Se necesita la recopilación unificada de métricas?
* [ ] ¿Se necesita visualizar la topología de los servicios?

**Operaciones**:

* [ ] ¿Tienes especialistas en Service Mesh?
* [ ] ¿Puedes gestionar la complejidad operativa?
* [ ] ¿Puedes aceptar la sobrecarga de recursos?

**Resultados**:

* ✅ 10 o más casillas marcadas: se recomienda encarecidamente un Service Mesh
* 🟡 De 5 a 9 casillas marcadas: hace falta una evaluación cuidadosa; empieza a pequeña escala (se recomienda el modo ambient)
* ❌ 4 casillas o menos marcadas: considera soluciones alternativas (CNI, Ingress o a nivel de aplicación)

### Estrategia de adopción gradual

Si determinas que necesitas un Service Mesh, adóptalo gradualmente:

![Despliegue en cuatro fases: comenzar con la recopilación de métricas para observabilidad únicamente, pasar a la seguridad mTLS, continuar con la gestión del tráfico canary y, por último, habilitar el conjunto completo de funciones avanzadas; cada fase requiere validación antes de avanzar.](../../.gitbook/assets/en-service-mesh-istio-overview-4.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-4.html)

**Orden recomendado**:

1. **Proyecto piloto** (1 o 2 espacios de nombres)
2. **Primero, observabilidad** (métricas, registros y trazas)
3. **Aplicar seguridad** (mTLS PERMISSIVE → STRICT)
4. **Gestión del tráfico** (VirtualService, DestinationRule)
5. **Ampliación a toda la empresa**

### Funciones principales

1.  **Gestión del tráfico**

    VirtualService selecciona las rutas; DestinationRule define los subconjuntos y las políticas de tráfico de destino.

    * Enrutamiento inteligente y balanceo de carga
    * Pruebas A/B, despliegues canary y despliegues blue/green
    * Control de interrupción de circuitos, reintentos y tiempos de espera
    * Replicación del tráfico e inyección de fallos
2.  **Seguridad**

    <div align="center"><img src="https://istio.io/latest/docs/concepts/security/arch-sec.svg" alt="Security Architecture" width="600"></div>

    * Cifrado mTLS automático entre servicios
    * Autenticación y autorización sólidas
    * Políticas detalladas de control de acceso
    * Aislamiento de red y políticas de seguridad
3.  **Observabilidad**

    <div align="center"><img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="700"></div>

    * Métricas del proxy, registros de acceso configurables y trazas
    * Integración con Prometheus, Grafana, Jaeger y Kiali
    * Visualización de la topología de los servicios
    * Supervisión del tráfico en tiempo real
4. **Resiliencia**
   * Patrón de interrupción de circuitos
   * Limitación de velocidad
   * Detección de valores atípicos
   * Enrutamiento con reconocimiento de zonas

### Arquitectura de Istio

<div align="center"><img src="https://istio.io/latest/docs/ops/deployment/architecture/arch.svg" alt="Istio Architecture" width="700"></div>

Istio consta de un plano de control y un plano de datos:

![Plano de control y plano de datos de Istio: Pilot de istiod envía la configuración de enrutamiento y Citadel emite certificados al sidecar de Envoy de cada Pod; los Envoy interceptan las solicitudes de la aplicación e intercambian tráfico cifrado con mTLS.](../../.gitbook/assets/en-service-mesh-istio-overview-5.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-5.html)

**Plano de control (istiod)**:

* Descubrimiento de servicios y configuración de proxies (antes, Pilot)
* Autoridad de certificación y gestión de identidades (antes, Citadel)
* Validación de la configuración; Galley es un componente independiente retirado, no un servicio actual separado

**Plano de datos**:

* **Modo sidecar**: un Envoy por cada Pod incorporado
* **Modo ambient**: un ztunnel por nodo para la seguridad L4 y proxies waypoint opcionales para el procesamiento L7

### Ventajas de usar Istio en Amazon EKS

1. **Gestión sencilla de microservicios**
   * Gestión del tráfico sin modificar el código de la aplicación
   * Aplicación coherente de políticas mediante configuración declarativa
   * Uso de la API nativa de Kubernetes
2. **Seguridad mejorada**
   * Cifrado automático entre servicios
   * Acceso a la API de AWS mediante EKS Pod Identity o IRSA; la identidad de las cargas de trabajo de Istio sigue basándose en cuentas de servicio
   * Control detallado de permisos
3. **Observabilidad mejorada**
   * Integración con Amazon CloudWatch
   * Trazas distribuidas mediante AWS X-Ray
   * Métricas y registros detallados
4. **Integración con servicios de AWS**
   * Integración con Application Load Balancer (ALB)
   * Integración con AWS Certificate Manager (ACM)
   * Compatibilidad con Amazon EBS CSI Driver

### Primeros pasos

[Guía de Gateway API](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)

Si no conoces Istio, lee los documentos en el siguiente orden:

1. [**Instalación y configuración inicial**](01-installation.md): instalar Istio en un clúster de EKS
2. [**Conceptos básicos**](02-basic-concepts.md): comprender los conceptos fundamentales de Istio
3. [**Gestión del tráfico**](traffic-management/README.md): aprender sobre Gateway, VirtualService y DestinationRule
4. [**Seguridad**](security/README.md): configurar mTLS, autenticación y autorización
5. [**Observabilidad**](observability/README.md): recopilar métricas, registros y trazas
6. [**Prácticas recomendadas**](best-practices.md): recomendaciones para entornos de producción

### Ejemplos prácticos

Estos fragmentos de configuración de enrutamiento requieren los Services y los subconjuntos correspondientes de DestinationRule (`v1`/`v2`); consulta los capítulos sobre gestión del tráfico.

Cada sección incluye ejemplos de YAML funcionales. Todos los ejemplos están preparados para copiarse con un clic:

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


* [Trazas y propagación de encabezados de aplicaciones](https://istio.io/latest/docs/tasks/observability/distributed-tracing/overview/)
* [Funciones de NetworkPolicy de Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
* [Autenticación mutua de Cilium](https://docs.cilium.io/en/stable/network/servicemesh/mutual-authentication/mutual-authentication/)

### Cuestionarios

Para comprobar lo que has aprendido en este capítulo, prueba los siguientes cuestionarios:

* [Cuestionario sobre gestión del tráfico](../../quizzes/service-mesh/istio/traffic-management.md)
* [Cuestionario sobre seguridad](../../quizzes/service-mesh/istio/security.md)
* [Cuestionario sobre observabilidad](../../quizzes/service-mesh/istio/observability.md)
* [Cuestionario sobre resiliencia](../../quizzes/service-mesh/istio/resilience.md)
* [Cuestionario avanzado](../../quizzes/service-mesh/istio/advanced.md)
