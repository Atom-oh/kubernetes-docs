# Linkerd

> **Última actualización**: 30 de noviembre de 2026 · Ejemplos públicos de la CLI comprobados con edge-26.10.1

El proyecto upstream publica artefactos edge; las distribuciones estables y su ciclo de soporte provienen de los proveedores. Linkerd 2.20 es un hito de funcionalidades, no una cadena de versión universal para la CLI descargada. Elige una distribución/versión exacta y comprueba su compatibilidad con Kubernetes y Gateway API. El ejemplo público actual aquí es edge-26.10.1 (proxy v2.370.0), publicado el 5 de octubre de 2026. En edge-26.9.1 se corrigieron la aceptación de exec-auth-provider con credenciales remotas en multiclúster y el manejo de conflictos de IP de destino que permiten reintentos. Consulta la [versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.1) y el [modelo de versiones](https://linkerd.io/releases/).

Las siguientes entradas conservan el contexto histórico de las versiones. La versión máxima de Kubernetes probada con edge-26.8.2 no amplía automáticamente la matriz de soporte de una distribución estable de un proveedor.

### Actualización de noviembre de 2026: edge-26.11.3

La versión edge-26.11.3, publicada el 27 de noviembre de 2026, es una versión edge orientada al mantenimiento. Incluye dos correcciones del controlador de destino (mantener los endpoints federados cuando se cierra un flujo y gestionar los tombstones de eliminación de Server), añade una advertencia a nivel de Kubernetes para los puertos malformados en las anotaciones, actualiza la compilación a Go 1.26.11 y actualiza las dependencias. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3) para obtener más detalles.

### Actualización de octubre de 2026: edge-26.10.2

La versión edge-26.10.2, publicada el 29 de octubre de 2026, aumenta la ventana de conexión gRPC HTTP/2 del controlador de políticas para evitar mensajes GOAWAY, garantiza que los clientes que se conectan al servidor de la API tap proporcionen TLS, incluye proxy v2.372.0, actualiza la compilación a Go 1.26.9 y actualiza proxy-init a v2.4.11 y el complemento CNI a v1.7.1. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2) para obtener más detalles.

### Actualización de agosto de 2026: edge-26.8.4

La versión edge-26.8.4, publicada el 25 de agosto de 2026, protege contra un ExternalWorkload nulo al gestionar protocolos opacos, hace que el controlador de políticas negocie con el clúster la versión de la API TLSRoute y actualiza Go a 1.26.7. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.4) para obtener más detalles.

### Actualización de agosto de 2026: edge-26.8.2 (compatibilidad con Gateway API 1.5.1)

La versión edge-26.8.2, publicada el 14 de agosto de 2026, añade compatibilidad con Gateway API 1.5.1 (mediante linkerd-kubert 0.27.0) y aumenta a 1.36 la versión máxima de Kubernetes probada. También incluye correcciones de estabilidad: elimina un informador Job duplicado en el controlador de destino y hace que el controlador de políticas termine si se interrumpe su tarea de observación del arrendamiento. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.8.2) para obtener más detalles.

### Actualización de julio de 2026: edge-26.7.1 (se rechazan las solicitudes a puertos de Service no definidos)

La versión de GitHub de edge-26.7.1 se publicó el 21 de julio de 2026. Incluye una corrección que cambia el comportamiento y rechaza las solicitudes a puertos que no estén declarados por el Service de destino, incluso cuando exista un ServiceProfile. Comprueba las declaraciones reales de puertos del Service antes de actualizar. La versión también añade una comprobación de instalación de Gateway API. Consulta las [notas de la versión](https://github.com/linkerd/linkerd2/releases/tag/edge-26.7.1).

## Descripción general

Linkerd es una malla de servicios graduada de CNCF con un proxy del plano de datos escrito en Rust. CNCF registra su primera confirmación en 2016 y su graduación en 2021. Evalúa su modelo operativo, compatibilidad con protocolos y uso de recursos según la carga de trabajo real, en lugar de asumir que «simple» o «ligero» son garantías.

### Propuestas de valor principales

| Capacidad | Qué verificar |
|---|---|
| mTLS predeterminado para las cargas de trabajo | Ambos pares están en la malla y el tráfico no evita el proxy; el texto sin cifrar de pares fuera de la malla requiere una política de autorización explícita |
| Proxy Rust | Solicitudes, límites y uso de memoria/CPU con las conexiones y el tráfico previstos |
| Enrutamiento HTTP/gRPC | Tipos de Gateway API compatibles, vinculación y detección de protocolos |
| Operaciones | Ciclo de vida de los certificados, alta disponibilidad, compatibilidad de actualizaciones y responsabilidad por las extensiones |
| Rendimiento | Mediciones de latencia, errores y carga específicas de la carga de trabajo; no hay una promesa universal de 10 MB o de latencia inferior a un milisegundo |

## Descripción general de la arquitectura de Linkerd

| Componente | Función |
|---|---|
| Controladores de destino y de políticas | Detectan endpoints y distribuyen políticas de enrutamiento/autorización a los proxies |
| Identidad | Valida las solicitudes de identidad y emite certificados de corta duración para las cargas de trabajo usando las credenciales de confianza configuradas |
| Inyector de proxy | Modifica los Pods recién creados que cumplen los requisitos para añadirles el proxy |
| linkerd-proxy | Intercepta el tráfico TCP configurado, autentica/cifra las rutas de la malla que cumplen los requisitos y ofrece el comportamiento L7 compatible |
| Extensiones/backends opcionales | Métricas y panel de Viz, integración multiclúster y recopilación/almacenamiento de trazas configurados por separado |

Esta arquitectura no implica una huella de memoria ni una sobrecarga de latencia fijas. Mide esas propiedades para la carga de trabajo y la configuración elegidas.

## Comparación de mallas de servicios

| Aspecto | Linkerd | Istio | Cilium |
|---|---|---|---|
| Plano de datos | Sidecars Rust | Sidecars Envoy o ztunnel más waypoints | Redes eBPF con Envoy para las funciones L7 compatibles |
| Enrutamiento HTTP | Rutas de Gateway API; ServiceProfiles siguen siendo compatibles con flujos de trabajo anteriores | API de Istio o vinculación compatible con Gateway API | Gateway API y funciones de políticas/controlador de Cilium |
| Seguridad | mTLS automático entre pares TCP de la malla que cumplen los requisitos; los controles de autorización gestionan otros orígenes | mTLS automático, aplicación de políticas de entrada y autorización son controles distintos | La autenticación de pares y el cifrado del contenido deben evaluarse por separado |
| Observabilidad | Métricas del proxy más Viz/backends configurados | Telemetría específica del modo más backends configurados | Hubble y backends L7/métricas configurados |
| Multiclúster | Replicación/federación y configuración explícita de confianza/red | Configuraciones de malla específicas de cada topología compatible | ClusterMesh y sus requisitos de plataforma/red |
| Selección | Probar las funciones y operaciones necesarias | Probar las funciones y operaciones necesarias | Probar las funciones y operaciones necesarias |

SMI TrafficSplit es un flujo de trabajo heredado, no una descripción completa del enrutamiento actual de Linkerd. Linkerd puede enrutar HTTP/gRPC según las propiedades de las solicitudes mediante Gateway API. Las clasificaciones de memoria fija, p99 y dotación de personal/complejidad no son comparables sin una carga de trabajo reproducible y mediciones con versiones especificadas.

## Cuándo elegir Linkerd

Linkerd es una opción cuando su integración predeterminada con Kubernetes, la identidad de las cargas de trabajo y el comportamiento HTTP/gRPC/TCP compatible se ajustan a las necesidades de la aplicación. Compara el uso eficiente de recursos y la latencia con una carga realista, y planifica la rotación de la CA, las políticas de acceso y las actualizaciones. El cifrado automático del transporte por sí solo no constituye un programa completo de confianza cero o de cumplimiento normativo.

Valida las funciones exactas de enrutamiento/filtros/extensibilidad necesarias antes de elegir una malla. Los protocolos que no son HTTP pueden pasar por el proxy como TCP; esto no les proporciona enrutamiento ni métricas de nivel HTTP. Las conexiones iniciadas primero por el servidor o inactivas pueden requerir la configuración de puertos opacos o appProtocol, y el TLS originado por la aplicación permanece opaco para la inspección HTTP. El tráfico opaco sigue pasando por el proxy; los puertos excluidos lo evitan.

La integración con máquinas virtuales y físicas está disponible mediante la [expansión de malla](https://linkerd.io/docs/tasks/adding-non-kubernetes-workloads/), que incluye el registro de ExternalWorkload y una ruta externa de identidad/inicialización. No carece de compatibilidad de forma categórica. La accesibilidad de red, el DNS, la instalación del proxy y el diseño de confianza añaden requisitos que van más allá de la inyección habitual en Pods; los atajos de inicialización del tutorial upstream no constituyen un diseño de producción.

## Estructura de la documentación

| Documento | Descripción |
|---|---|
| [Instalación y configuración](01-installation.md) | Versión/compatibilidad exactas, CLI/Helm, credenciales de confianza, alta disponibilidad y extensiones |
| [Arquitectura](02-architecture.md) | Controladores, proxies y jerarquía de certificados |
| [Gestión del tráfico](03-traffic-management.md) | Gateway API, ServiceProfiles heredados, reintentos/tiempos de espera y división del tráfico |
| [Seguridad](04-security.md) | Límites de mTLS, autorización y rotación de la CA |
| [Observabilidad](05-observability.md) | Métricas, Viz, backends externos y trazas |
| [Multiclúster](06-multi-cluster.md) | Replicación/federación, rutas de red, confianza y credenciales |
| [Prácticas recomendadas](07-best-practices.md) | Validación operativa, rendimiento y solución de problemas |

## Inicio rápido

### 1. Seleccionar la CLI y los requisitos previos

Sigue la [guía de instalación](01-installation.md) para el sistema operativo/arquitectura y la versión exacta elegidos. Comprueba que el resultado de la CLI corresponda a la distribución prevista; no des por sentado que un instalador sin versión fijada producirá una versión estable anterior. Las CRD de Gateway API son un requisito previo, y el paquete instalado debe ser compatible con todos los controladores que lo utilicen.

```bash
linkerd version --client
kubectl config current-context
kubectl get crd httproutes.gateway.networking.k8s.io   -o 'jsonpath={.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version}'
linkerd check --pre
```

### 2. Generar, revisar e instalar los manifiestos

En un laboratorio nuevo y controlado, con la CLI y los requisitos previos seleccionados, la CLI genera los manifiestos:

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

La configuración predeterminada de la CLI genera credenciales de confianza con una duración limitada. No es una configuración de confianza compartida multiclúster lista para usar. Para instalaciones repetibles y de larga duración, sigue el proceso documentado del ciclo de vida de Helm/CA. Esta revisión comprobó la generación sin conexión y la sintaxis de la CLI, no una instalación activa.

### 3. Añadir la aplicación prevista

Para un namespace y un Deployment existentes que hayas seleccionado, sustituye ambos nombres my-app por los destinos reales:

```bash
kubectl annotate namespace my-app linkerd.io/inject=enabled
kubectl -n my-app rollout restart deployment/my-app
kubectl -n my-app rollout status deployment/my-app
linkerd check --proxy -n my-app
```

Revisa las anotaciones existentes que entren en conflicto en lugar de sobrescribirlas automáticamente. Solo los Pods nuevos reciben la inyección, y un reinicio gradual necesita las salvaguardas de disponibilidad/capacidad del workload. Como alternativa, la inyección manual puede aplicarse al manifiesto de la aplicación revisado; no reproceses todos los Deployment activos mediante inject/apply como solución general.

### 4. Añadir Viz si es necesario

```bash
linkerd viz install > linkerd-viz.yaml
# Review the extension's backend, resources and retention.
kubectl apply -f linkerd-viz.yaml
linkerd viz check
linkerd viz dashboard
```

Viz es opcional y tiene su propio ciclo de vida. La configuración predeterminada de sus métricas no es un diseño universal de retención/alta disponibilidad para producción.

## Comprobar el estado de los componentes de Linkerd

```bash
# Core installation/control-plane checks.
linkerd check
# Data-plane proxy checks in the selected namespace.
linkerd check --proxy -n my-app
# Requires the configured Viz extension.
linkerd viz stat deploy -n my-app
linkerd viz tap deploy/my-app -n my-app
```

Tap observa eventos de solicitudes HTTP compatibles; no demuestra todas las rutas TCP, todos los paquetes ni todos los límites de cifrado.

## Conceptos básicos

### Proxy del plano de datos

linkerd-proxy, escrito en Rust, se ejecuta junto a las cargas de trabajo inscritas. Procesa las rutas TCP configuradas; los puertos excluidos, los endpoints fuera de la malla y las restricciones de la plataforma deben comprobarse por separado. El comportamiento de nivel HTTP requiere HTTP visible/detectable. Mide el uso de recursos y la latencia en lugar de suponer una huella constante por Pod.

### Detección de servicios

Los componentes de destino y de políticas observan el estado de Service/endpoints y proporcionan información de enrutamiento. ServiceProfiles y Gateway API son rutas de configuración distintas, con precedencia y compatibilidad de funciones que dependen de la versión. Asegúrate de que todos los puertos previstos del Service estén declarados; consulta arriba la nota histórica sobre el cambio incompatible.

### mTLS automático

La duración predeterminada documentada de los certificados de cargas de trabajo es de 24 horas, con renovación automática. La identidad está vinculada al ServiceAccount del Pod, no es una identidad única para cada Pod. Los anclajes de confianza y las credenciales del emisor tienen ciclos de vida separados; las credenciales generadas por la CLI de forma predeterminada caducan al cabo de un año y requieren una rotación planificada.

Los pares TCP de la malla usan mTLS, pero el tráfico hacia/desde pares fuera de la malla y los puertos excluidos quedan fuera de esa garantía automática. La política de entrada predeterminada acepta texto sin cifrar de pares fuera de la malla; usa una política de autorización si eso debe rechazarse. Para la comunicación multiclúster se requieren confianza compartida y conectividad explícita.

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
- [GitHub de Linkerd](https://github.com/linkerd/linkerd2), [comunidad](https://slack.linkerd.io/), [blog de Buoyant](https://buoyant.io/blog)
