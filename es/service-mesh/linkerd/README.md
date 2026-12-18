# Linkerd

> **Última actualización**: 14 de diciembre de 2026 · Ejemplos públicos de la CLI verificados con edge-26.10.1

El proyecto upstream publica artefactos edge; las distribuciones estables y su ciclo de soporte provienen de los proveedores. Linkerd 2.20 es un hito de funcionalidades, no una cadena de versión universal para la CLI descargada. Elige una distribución/versión exacta y comprueba su compatibilidad con Kubernetes y Gateway API. El ejemplo público actual aquí es edge-26.10.1 (proxy v2.370.0), publicado el 5 de octubre de 2026. En edge-26.9.1 se corrigieron la aceptación de credenciales remotas de exec-auth-provider en multiclúster y la gestión de conflictos de IP de destino que permiten reintentos. Consulta la [versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.1) y el [modelo de versiones](https://linkerd.io/releases/).

Las siguientes entradas conservan el contexto histórico de las versiones. La versión máxima de Kubernetes probada con edge-26.8.2 no amplía automáticamente la matriz de compatibilidad de una distribución estable de un proveedor.

### Actualización de diciembre de 2026: las anclas federadas simplifican la confianza multiclúster

El 10 de diciembre de 2026, el blog de CNCF publicó [Anclas federadas: simplificar la confianza multiclúster y la rotación de certificados en Linkerd](https://www.cncf.io/blog/2026/12/10/federated-anchors-simplifying-linkerd-multicluster-trust-and-certificate-rotation/). El modelo multiclúster habitual —una ancla de confianza compartida con un emisor de identidad por clúster— obliga a mantener sincronizada la copia del paquete de confianza de cada clúster cada vez que se rota el ancla. La publicación propone el patrón de anclas federadas, aprovechando que el Secret del emisor de identidad también es un paquete que puede contener varios certificados: cada clúster tiene su propia ancla de clúster y su propio emisor de identidad, y cada clúster añade su ancla de clúster delante de su emisor de identidad. Así, la rotación del ancla de confianza sigue el procedimiento de rotación de un solo clúster sin tener que modificar todos los clústeres. Se trata de una descripción de un patrón operativo, no de una nueva versión ni de una marca de funcionalidad.

### Actualización de diciembre de 2026: edge-26.12.1

La versión edge-26.12.1, publicada el 4 de diciembre de 2026, corrige el escape JSON de los valores de metadatos de parches inject, conserva los endpoints federados cuando se desmantela un flujo de destino, gestiona las lápidas de eliminación de Server en el controlador de destino, hace que la inyección herede la anotación beta de native-sidecar del espacio de nombres y actualiza la compilación a Go 1.26.11. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.12.1) para obtener más información.

### Actualización de noviembre de 2026: edge-26.11.3

La versión edge-26.11.3, publicada el 27 de noviembre de 2026, es una versión edge de mantenimiento. Incluye dos correcciones para el controlador de destino (conservar los endpoints federados cuando se desmantela un flujo y gestionar las lápidas de eliminación de Server), añade una advertencia a nivel de Kubernetes para los puertos malformados en las anotaciones, actualiza la compilación a Go 1.26.11 y actualiza las dependencias. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3) para obtener más información.

### Actualización de octubre de 2026: edge-26.10.2

La versión edge-26.10.2, publicada el 29 de octubre de 2026, aumenta la ventana de conexión HTTP/2 de gRPC del controlador de políticas para evitar mensajes GOAWAY, garantiza que los clientes que se conectan al servidor de la API tap proporcionen TLS, incluye proxy v2.372.0, actualiza la compilación a Go 1.26.9 y actualiza proxy-init a v2.4.11 y el complemento CNI a v1.7.1. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2) para obtener más información.

### Actualización de agosto de 2026: edge-26.8.4

La versión edge-26.8.4, publicada el 25 de agosto de 2026, protege contra un ExternalWorkload nil al gestionar protocolos opacos, hace que el controlador de políticas negocie con el clúster la versión de la API TLSRoute y actualiza Go a 1.26.7. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.4) para obtener más información.

### Actualización de agosto de 2026: edge-26.8.2 (compatibilidad con Gateway API 1.5.1)

La versión edge-26.8.2, publicada el 14 de agosto de 2026, añade compatibilidad con Gateway API 1.5.1 (mediante linkerd-kubert 0.27.0) y aumenta a 1.36 la versión máxima de Kubernetes probada. También incluye correcciones de estabilidad: elimina un informer duplicado de Job en el controlador de destino y hace que el controlador de políticas se cierre si falla su tarea de observación de la concesión. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.2) para obtener más información.

### Actualización de julio de 2026: edge-26.7.1 (se prohíben las solicitudes a puertos de Service no definidos)

La versión de GitHub de edge-26.7.1 se publicó el 21 de julio de 2026. Incluye una corrección que cambia el comportamiento: rechaza las solicitudes a puertos no declarados por el Service de destino, incluso cuando existe un ServiceProfile. Antes de actualizar, comprueba las declaraciones reales de los puertos del Service. La versión también añade una comprobación de instalación de Gateway API. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.7.1).

## Descripción general

Linkerd es una malla de servicios graduada por CNCF que cuenta con un proxy Rust para el plano de datos. CNCF registra su primer commit en 2016 y su graduación en 2021. Evalúa su modelo operativo, compatibilidad con protocolos y uso de recursos en función de la carga de trabajo real, en lugar de considerar «simple» o «ligero» como una garantía.

### Propuestas de valor principales

| Capacidad | Qué verificar |
|---|---|
| mTLS predeterminado para las cargas de trabajo | Ambos pares están integrados en la malla y el tráfico no evita el proxy; el tráfico sin cifrar de pares no integrados requiere una política de autorización explícita |
| Proxy Rust | Solicitudes, límites y uso de memoria/CPU con los niveles esperados de conexiones y tráfico |
| Enrutamiento HTTP/gRPC | Tipos de Gateway API compatibles, asociación y detección de protocolos |
| Operaciones | Ciclo de vida de los certificados, HA, compatibilidad de actualización y responsabilidad sobre las extensiones |
| Rendimiento | Mediciones de latencia, errores y carga específicas de la carga de trabajo; no existe una promesa universal de 10 MB o latencia inferior a un milisegundo |

## Descripción general de la arquitectura de Linkerd

| Componente | Función |
|---|---|
| Controladores de destino y de políticas | Detectan endpoints y distribuyen políticas de enrutamiento/autorización a los proxies |
| Identity | Valida las solicitudes de identidad y emite certificados de corta duración para las cargas de trabajo mediante las credenciales de confianza configuradas |
| Proxy Injector | Modifica los Pods recién creados que cumplan los requisitos para añadirles el proxy |
| linkerd-proxy | Intercepta el tráfico TCP configurado, autentica/cifra las rutas de malla que cumplen los requisitos y ofrece el comportamiento L7 compatible |
| Extensiones/backends opcionales | Métricas/panel de Viz, integración multiclúster y recopilación/almacenamiento de trazas configurados por separado |

Esta arquitectura no implica una huella de memoria ni una sobrecarga de latencia fijas. Mide esas propiedades para la carga de trabajo y la configuración seleccionadas.

## Comparación de mallas de servicios

| Aspecto | Linkerd | Istio | Cilium |
|---|---|---|---|
| Plano de datos | Sidecars Rust | Sidecars Envoy o ztunnel más waypoints | Redes eBPF con Envoy para las funciones L7 compatibles |
| Enrutamiento HTTP | Rutas de Gateway API; ServiceProfiles siguen siendo compatibles con flujos de trabajo anteriores | API de Istio o asociación compatible de Gateway API | Gateway API y funciones de políticas/controladores de Cilium |
| Seguridad | mTLS automático entre pares TCP integrados en la malla que cumplan los requisitos; los controles de autorización regulan otras fuentes | El mTLS automático, la aplicación de políticas de entrada y la autorización son controles distintos | La autenticación de pares y el cifrado de la carga útil deben evaluarse por separado |
| Observabilidad | Métricas del proxy más Viz/backends configurados | Telemetría según el modo más backends configurados | Hubble y backends L7/métricas configurados |
| Multiclúster | Réplica/federación y configuración explícita de confianza/red | Configuraciones de malla específicas de las topologías compatibles | ClusterMesh y sus requisitos de plataforma/red |
| Selección | Prueba las funcionalidades y operaciones necesarias | Prueba las funcionalidades y operaciones necesarias | Prueba las funcionalidades y operaciones necesarias |

SMI TrafficSplit es un flujo de trabajo heredado, no una descripción completa del enrutamiento actual de Linkerd. Linkerd puede enrutar HTTP/gRPC según las propiedades de las solicitudes mediante Gateway API. Las comparaciones de memoria fija, p99 y clasificación de personal/complejidad no son válidas sin una carga de trabajo reproducible y mediciones con versiones identificadas.

## Cuándo elegir Linkerd

Linkerd es una opción candidata cuando su integración predeterminada con Kubernetes, la identidad de las cargas de trabajo y el comportamiento compatible de HTTP/gRPC/TCP satisfacen las necesidades de la aplicación. Compara la eficiencia de recursos y la latencia con una carga realista, y planifica la rotación de la CA, la política de acceso y las actualizaciones. El cifrado automático del transporte por sí solo no constituye un programa completo de confianza cero ni de cumplimiento normativo.

Antes de elegir una malla, valida que incluya las funciones necesarias de enrutamiento/filtros/extensibilidad. Los protocolos no HTTP se pueden procesar como TCP; esto no les proporciona enrutamiento ni métricas de nivel HTTP. Las conexiones iniciadas primero por el servidor o inactivas pueden requerir una configuración de puerto opaco o appProtocol, y el TLS originado por la aplicación sigue siendo opaco para la inspección HTTP. El tráfico opaco sigue pasando por el proxy; los puertos omitidos lo evitan.

La integración con máquinas virtuales y físicas está disponible mediante [mesh expansion](https://linkerd.io/docs/tasks/adding-non-kubernetes-workloads/), incluido el registro de ExternalWorkload y una ruta externa de identidad/inicialización. No carece de soporte de forma categórica. La accesibilidad de red, el DNS, la instalación del proxy y el diseño de confianza añaden requisitos que van más allá de la inyección habitual en Pods; las simplificaciones de inicialización del tutorial upstream no constituyen un diseño de producción.

## Estructura de la documentación

| Documento | Descripción |
|---|---|
| [Instalación y configuración](01-installation.md) | Versión/compatibilidad exactas, CLI/Helm, credenciales de confianza, HA y extensiones |
| [Arquitectura](02-architecture.md) | Controladores, proxies y jerarquía de certificados |
| [Gestión del tráfico](03-traffic-management.md) | Gateway API, ServiceProfiles heredados, reintentos/tiempos de espera y división del tráfico |
| [Seguridad](04-security.md) | Límites de mTLS, autorización y rotación de la CA |
| [Observabilidad](05-observability.md) | Métricas, Viz, backends externos y trazas |
| [Multiclúster](06-multi-cluster.md) | Réplica/federación, rutas de red, confianza y credenciales |
| [Prácticas recomendadas](07-best-practices.md) | Validación operativa, rendimiento y solución de problemas |

## Inicio rápido

### 1. Selecciona la CLI y los requisitos previos

Sigue la [guía de instalación](01-installation.md) para el sistema operativo/arquitectura y la versión exactos que hayas elegido. Verifica que la salida de la CLI corresponda a la distribución prevista; no des por sentado que un instalador sin versión fijada producirá una versión estable anterior. Las CRD de Gateway API son un requisito previo, y el paquete instalado debe ser compatible con todos los controladores que lo utilicen.

```bash
linkerd version --client
kubectl config current-context
kubectl get crd httproutes.gateway.networking.k8s.io   -o 'jsonpath={.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}'
linkerd check --pre
```

### 2. Renderiza, revisa e instala

Para un laboratorio nuevo y controlado con la CLI y los requisitos previos seleccionados, la CLI genera los manifiestos:

```bash
set -euo pipefail
linkerd install --crds > linkerd-crds.yaml
# Review CRD ownership/version before applying.
kubectl apply -f linkerd-crds.yaml
linkerd install > linkerd-control-plane.yaml
# Review trust credentials and deployment settings before applying.
kubectl apply -f linkerd-control-plane.yaml
linkerd check
```

La configuración predeterminada de la CLI genera credenciales de confianza con una duración limitada. No es una configuración multiclúster de confianza compartida lista para usar. Para instalaciones repetibles y de larga duración, sigue el proceso documentado de Helm y ciclo de vida de la CA. Esta revisión verificó la generación sin conexión y la sintaxis de la CLI, no una instalación activa.

### 3. Añade la aplicación prevista

Para un espacio de nombres y un Deployment existentes que hayas seleccionado, reemplaza los dos nombres my-app por los destinos reales:

```bash
kubectl annotate namespace my-app linkerd.io/inject=enabled
kubectl -n my-app rollout restart deployment/my-app
kubectl -n my-app rollout status deployment/my-app
linkerd check --proxy -n my-app
```

Si ya existe una anotación incompatible, revísala en lugar de sobrescribirla automáticamente. Solo se inyecta en los Pods nuevos, y para un reinicio progresivo se necesitan las salvaguardas de capacidad y disponibilidad del workload. Como alternativa, la inyección manual puede operar sobre el manifiesto de la aplicación revisado; no sometas todos los Deployment activos al ciclo inject/apply como solución general.

### 4. Añade Viz si hace falta

```bash
linkerd viz install > linkerd-viz.yaml
# Review the extension's backend, resources and retention.
kubectl apply -f linkerd-viz.yaml
linkerd viz check
linkerd viz dashboard
```

Viz es opcional y tiene su propio ciclo de vida. Su configuración predeterminada de métricas no constituye un diseño universal de retención/HA para producción.

## Comprobación del estado de los componentes de Linkerd

```bash
# Core installation/control-plane checks.
linkerd check
# Data-plane proxy checks in the selected namespace.
linkerd check --proxy -n my-app
# Requires the configured Viz extension.
linkerd viz stat deploy -n my-app
linkerd viz tap deploy/my-app -n my-app
```

Tap observa eventos de solicitudes HTTP compatibles; no demuestra todas las rutas TCP, paquetes ni límites de cifrado.

## Conceptos básicos

### Proxy del plano de datos

linkerd-proxy, escrito en Rust, se ejecuta junto a las cargas de trabajo inscritas. Procesa las rutas TCP configuradas; los puertos omitidos, los endpoints que no pertenecen a la malla y las restricciones de la plataforma deben comprobarse por separado. El comportamiento de nivel HTTP requiere HTTP visible o detectable. Mide el uso de recursos y la latencia en lugar de suponer una huella constante por Pod.

### Detección de servicios

Los componentes de destino y de políticas observan el estado de Service/endpoints y proporcionan información de enrutamiento. ServiceProfiles y Gateway API son rutas de configuración distintas, con precedencia y compatibilidad de funciones que varían según la versión. Asegúrate de que estén declarados todos los puertos de Service previstos; consulta más arriba la nota histórica sobre cambios incompatibles.

### mTLS automático

La duración predeterminada documentada de los certificados de las cargas de trabajo es de 24 horas, con renovación automática. La identidad está vinculada al ServiceAccount del Pod, no es una identidad única para cada Pod. Las anclas de confianza y las credenciales del emisor tienen ciclos de vida distintos; las credenciales predeterminadas generadas por la CLI caducan al cabo de un año y requieren una rotación planificada.

Los pares TCP integrados en la malla utilizan mTLS, pero el tráfico hacia o desde pares que no pertenecen a la malla y los puertos omitidos quedan fuera de esa garantía automática. La política de entrada predeterminada acepta tráfico sin cifrar de pares que no pertenecen a la malla; usa una política de autorización si ese tráfico debe rechazarse. La comunicación multiclúster requiere confianza compartida y conectividad explícita.

## Próximos pasos

1. [Instalación y configuración](01-installation.md)
2. [Arquitectura](02-architecture.md)
3. [Cuestionario de instalación](../../quizzes/service-mesh/linkerd/installation.md), [Cuestionario de arquitectura](../../quizzes/service-mesh/linkerd/architecture.md), [Cuestionario de tráfico](../../quizzes/service-mesh/linkerd/traffic-management.md)
4. [Cuestionario de seguridad](../../quizzes/service-mesh/linkerd/security.md), [Cuestionario de observabilidad](../../quizzes/service-mesh/linkerd/observability.md), [Cuestionario de multiclúster](../../quizzes/service-mesh/linkerd/multi-cluster.md)

## Referencias

- [Documentación de Linkerd](https://linkerd.io/docs/overview/)
- [Canales de versiones](https://linkerd.io/releases/) e [instalación](https://linkerd.io/docs/tasks/install/)
- [Gateway API](https://linkerd.io/docs/features/gateway-api/) y [enrutamiento de solicitudes](https://linkerd.io/docs/features/request-routing/)
- [mTLS automático y salvedades](https://linkerd.io/docs/features/automatic-mtls/) y [gestión de TCP/protocolos](https://linkerd.io/docs/features/protocol-detection/)
- [Registro del proyecto CNCF](https://www.cncf.io/projects/linkerd/)
- [Linkerd en GitHub](https://github.com/linkerd/linkerd2), [comunidad](https://slack.linkerd.io/), [blog de Buoyant](https://buoyant.io/blog)
