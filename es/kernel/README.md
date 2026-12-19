# Descripción general del kernel de Linux

> **Versiones compatibles**: Linux 6.1 / 6.12 / 6.18 (Amazon Linux 2023), Kubernetes 1.33+ (Amazon EKS)
> **Última actualización**: 12 de septiembre de 2026

## Qué abarca esta sección

- Sobre qué se ejecutan realmente los contenedores y Kubernetes: las funciones del kernel que hay detrás de los espacios de nombres, los cgroups, netfilter y conntrack
- La ruta que sigue un paquete dentro del kernel desde un Pod hasta la NIC, y qué se puede observar y ajustar en cada punto
- Cómo afectan los parámetros del kernel al rendimiento y la estabilidad de las cargas de trabajo en los nodos de EKS, y qué cambiar frente a qué dejar como está

## Por qué existe esta sección

La mayoría de la documentación de Kubernetes explica las cosas **por encima de una API declarativa**. Crea un Pod y se inician los contenedores; crea un Service y se distribuye el tráfico; establece un límite de recursos y el contenedor no usa más de esa cantidad.

Pero los conocimientos que necesitas para diagnosticar un incidente están una capa más abajo.

| Síntoma que encuentras en producción | La realidad en la capa del kernel |
|---|---|
| "El Pod terminó con OOMKilled, pero la memoria del contenedor estaba por debajo del límite" | `memory.current` de cgroup v2 incluye la caché de páginas. Mirar solo el RSS no basta |
| "Las nuevas conexiones en el nodo se descartan sin aviso" | Investiga el recuento y el máximo de conntrack, los contadores de inserciones y descartes, y los registros del kernel, además de otras causas de pérdida de paquetes |
| "Establecí un límite de CPU y el p99 empezó a presentar picos" | Limitación de CFS/EEVDF. La utilización es baja, pero la tarea se detiene a la fuerza en cada período |
| "La comunicación entre Pods en el mismo nodo es inusualmente rápida" | Solo atraviesa el par de veth y nunca llega a la NIC |
| "Tenemos miles de reglas de Service y aumentó la latencia" | Evaluación lineal de reglas en kube-proxy en modo iptables |

**Ninguno de estos casos tiene una causa visible en la capa de la API de Kubernetes.** El propósito de esta sección es cerrar esa brecha.

## Público y supuestos

- Ingenieros de infraestructura con experiencia operativa en EKS/Kubernetes que necesitan diagnosticar directamente las restricciones de recursos y los fallos de red
- Suponemos que conoces los comandos básicos de Linux y los conceptos de procesos
- Leer el código fuente del kernel o escribir módulos queda fuera del alcance. Nos centramos en **lo que un operador puede observar y ajustar**

## Estructura del documento

| # | Documento | Pregunta a la que responde |
|---|----------|---------------------|
| Introducción | [Qué hace el kernel cuando cat lee un archivo](./00-cat-system-calls.md) | ¿Quién decide si un proceso puede leer un archivo? |
| 1 | [Funciones del kernel que hay detrás de los contenedores](./01-container-primitives.md) | ¿De qué está compuesto un contenedor? ¿Por qué es importante desde el punto de vista operativo el cambio de cgroup v1 → v2? |
| 2 | [Pila de red del kernel](./02-network-stack.md) | ¿Qué ruta sigue un paquete desde el socket hasta la NIC? ¿Dónde se pueden conectar hooks? |
| 3 | [Ajuste del kernel de los nodos de EKS](./03-eks-node-tuning.md) | ¿Qué parámetros deberías cambiar y cuándo? ¿Cuándo conviene dejar los valores predeterminados? |

## Cómo leer esta sección

El documento 1 es un requisito previo para los documentos 2 y 3. Sin conocer los cgroups y los espacios de nombres, los elementos de ajuste del documento 3 no tendrán sentido en los contextos en que aparecen.

Si llegaste aquí para diagnosticar un problema de red, **basta con el documento 2 y la sección de redes del documento 3**. Para los problemas de recursos (OOM, limitación de CPU), sigue esta ruta: **la sección de cgroups del documento 1 → las secciones de memoria/CPU del documento 3**.

## Documentos relacionados

- [Conceptos básicos de Linux](../basics/01-linux-basics.md) / [Operaciones de Linux](../basics/02-linux-advanced.md): comandos y operaciones básicas
- [Tecnología de contenedores](../basics/03-container-technology.md): entornos de ejecución de contenedores y capas de imágenes
- [Fundamentos de eBPF](../basics/05-ebpf-fundamentals.md): tipos y usos de programas eBPF
- [Fundamentos de redes, parte 1](../basics/06-network-fundamentals-part1.md): desde los modelos de capas hasta la nube
- [Prueba comparativa de redes de Pod](../networking/06-pod-network-benchmark.md): mediciones relacionadas con la teoría de esta sección
- [Optimización de recursos](../ops/10-resource-optimization.md): diseño de solicitudes/límites
- [Ruta de datos del kernel de VPC Lattice](../service-mesh/vpc-lattice/07-kernel-datapath.md): la capa del kernel de la interceptación de enlace local

## Nota sobre la precisión

El comportamiento del kernel cambia entre versiones y, en particular, **los parámetros ajustables cambian de ubicación y de nombre entre versiones del kernel** (de sysctl a debugfs, entre otros cambios). Esta sección se basa en las series del kernel que incluye AL2023 (6.1 / 6.12 / 6.18), y los elementos que dependen de la versión indican a cuál se refieren.

Todo lo que no se haya confirmado en la documentación oficial se marca con un bloque `Needs verification` en lugar de presentarse como un hecho. **Antes de aplicar cualquier parámetro a un clúster de producción, comprueba directamente el valor real en la versión del kernel de ese nodo.**
