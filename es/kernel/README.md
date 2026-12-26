# Descripción general del kernel de Linux

> **Versiones compatibles**: Linux 6.1 / 6.12 / 6.18 (Amazon Linux 2023), Kubernetes 1.33+ (Amazon EKS)
> **Última actualización**: 25 de diciembre de 2026

## Qué abarca esta sección

- En qué se ejecutan realmente los contenedores y Kubernetes: las funciones del kernel que sustentan los namespaces, los cgroups, netfilter y conntrack
- La ruta que sigue un paquete dentro del kernel desde un Pod hasta la NIC, y qué puedes observar y ajustar en cada punto
- Cómo afectan los parámetros del kernel al rendimiento y la estabilidad de las cargas de trabajo en los nodos de EKS, y qué conviene cambiar y qué dejar como está

## Por qué existe esta sección

La mayoría de la documentación de Kubernetes explica las cosas **por encima de una API declarativa**. Creas un Pod y se inician los contenedores; creas un Service y el tráfico se distribuye; estableces un límite de recursos y el contenedor no consume más de lo permitido.

Pero los conocimientos que necesitas para diagnosticar un incidente se encuentran un nivel más abajo.

| Síntoma que encuentras en producción | La realidad en la capa del kernel |
|---|---|
| «El Pod terminó por OOMKilled, pero la memoria del contenedor estaba por debajo del límite» | `memory.current` de cgroup v2 incluye la caché de páginas. Mirar solo el RSS no es suficiente |
| «Las conexiones nuevas en el nodo se descartan silenciosamente» | Investiga el recuento y el máximo de conntrack, los contadores de inserciones y descartes, y los registros del kernel, además de otras posibles causas de pérdida de paquetes |
| «Establecí un límite de CPU y el p99 empezó a tener picos» | Limitación de CFS/EEVDF. El uso es bajo, pero la tarea se detiene a la fuerza en cada periodo |
| «La comunicación entre Pods en el mismo nodo es inusualmente rápida» | Solo atraviesa el par veth y nunca llega a la NIC |
| «Tenemos miles de reglas de Service y aumentó la latencia» | Evaluación lineal de reglas en kube-proxy en modo iptables |

**Ninguna de estas causas es visible en la capa de la API de Kubernetes.** El propósito de esta sección es cerrar esa brecha.

## Público y supuestos

- Ingenieros de infraestructura con experiencia operativa en EKS/Kubernetes que deben diagnosticar directamente las restricciones de recursos y los fallos de red
- Damos por sentado que conoces los comandos básicos de Linux y los conceptos de procesos
- Leer el código fuente del kernel o escribir módulos queda fuera del alcance. Nos centramos en **lo que un operador puede observar y ajustar**

## Estructura del documento

| # | Documento | Pregunta que responde |
|---|----------|---------------------|
| Intro | [Qué hace el kernel cuando cat lee un archivo](./00-cat-system-calls.md) | ¿Quién decide si un proceso puede leer un archivo? |
| 1 | [Funciones del kernel detrás de los contenedores](./01-container-primitives.md) | ¿De qué está hecho un contenedor? ¿Por qué es importante desde el punto de vista operativo el cambio de cgroup v1 → v2? |
| 2 | [Pila de red del kernel](./02-network-stack.md) | ¿Qué recorrido sigue un paquete desde el socket hasta la NIC? ¿Dónde se pueden conectar hooks? |
| 3 | [Ajuste del kernel de los nodos de EKS](./03-eks-node-tuning.md) | ¿Qué parámetros deberías cambiar y cuándo? ¿Cuándo es mejor dejar el valor predeterminado? |
| 4 | [Contenedores que comparten el kernel](./04-containers-share-kernel.md) | Después de aplicar namespaces, seccomp y cgroups, ¿qué siguen compartiendo los contenedores? |
| 5 | [Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](./05-configmap-volume-file-reference.md) | ¿Por qué un proceso en ejecución lee el valor anterior cuando la ruta del archivo de configuración ya muestra el nuevo? |
| 6 | [Principios de los kernels instalados y en ejecución](./06-installed-vs-running-kernel.md) | ¿Por qué `uname -r` sigue mostrando lo mismo después de instalar un kernel nuevo? ¿Implementar una imagen nueva cambia el kernel del nodo? |

## Cómo leer esta sección

El documento 1 es un requisito previo para los documentos 2 y 3. Sin conocer los cgroups y los namespaces, los elementos de ajuste del documento 3 no tendrán sentido en los contextos en los que aparecen.

Si has llegado aquí para diagnosticar un problema de red, **bastan el documento 2 y la sección de redes del documento 3**. Para problemas de recursos (OOM, limitación de CPU), sigue **la sección de cgroups del documento 1 → las secciones de memoria/CPU del documento 3**.

Lee el documento 4 después del documento 1. En él se miden las funciones que explica el documento 1 y se tratan los límites de confinar código no confiable usando solo un contenedor.

Si has llegado aquí porque una aplicación sigue usando un valor anterior después de un cambio de configuración, **bastan la introducción y el documento 5**. El documento 5 aplica a los volúmenes ConfigMap los conceptos de descriptores de archivo de la introducción.

Si has llegado aquí porque la versión no cambió después de una actualización del kernel, empieza por **el documento 6**. Si no sabías que los contenedores comparten un kernel, continúa con el documento 4.

## Documentos relacionados

- [Fundamentos de Linux](../basics/01-linux-basics.md) / [Operaciones de Linux](../basics/02-linux-advanced.md): comandos y operaciones básicas
- [Tecnología de contenedores](../basics/03-container-technology.md): runtimes de contenedores y capas de imágenes
- [Fundamentos de eBPF](../basics/05-ebpf-fundamentals.md): tipos y usos de programas eBPF
- [Fundamentos de redes, parte 1](../basics/06-network-fundamentals-part1.md): de los modelos por capas a la nube
- [Pruebas comparativas de redes de Pods](../networking/06-pod-network-benchmark.md): mediciones correspondientes a la teoría de esta sección
- [Optimización de recursos](../ops/10-resource-optimization.md): diseño de requests/limits
- [Datapath del kernel de VPC Lattice](../service-mesh/vpc-lattice/07-kernel-datapath.md): la capa del kernel de la interceptación de enlace local

## Nota sobre la precisión

El comportamiento del kernel cambia entre versiones y, en particular, **los parámetros ajustables cambian de ubicación y de nombre entre versiones del kernel** (sysctl → debugfs, entre otros). Esta sección se basa en las series de kernel que incluye AL2023 (6.1 / 6.12 / 6.18), y los elementos que dependen de la versión indican a cuál se refieren.

Todo lo que no se haya confirmado con documentación oficial se marca con un bloque `Needs verification` en lugar de presentarse como un hecho. **Antes de aplicar cualquier parámetro a un clúster de producción, comprueba directamente el valor real en la versión del kernel de ese nodo.**
