> [Versión en coreano](https://www.atomai.click/kubernetes-docs/ko/)

# Contenido de formación sobre Kubernetes y Amazon EKS
[![GitBook](https://img.shields.io/static/v1?message=Documented%20on%20GitBook&logo=gitbook&logoColor=ffffff&label=%20&labelColor=5c5c5c&color=3F89A1)](https://www.gitbook.com/preview?utm_source=gitbook_readme_badge&utm_medium=organic&utm_campaign=preview_documentation&utm_content=link)

Este repositorio es una guía integral sobre la nube que abarca los fundamentos de Linux y los contenedores, Kubernetes y Amazon EKS, redes, service mesh, almacenamiento, bases de datos, canalizaciones de datos, IA/ML y seguridad y operaciones. Además de los materiales de aprendizaje, incluye datos de referencia medidos en entornos reales de AWS, cuestionarios por tema y laboratorios prácticos seleccionados.

## Materiales de aprendizaje y cuestionarios

Este contenido de formación incluye cuestionarios para cada tema, junto con los materiales de aprendizaje. Puedes poner a prueba y reforzar lo que has aprendido mediante los cuestionarios. Cada cuestionario tiene respuestas desplegables que permanecen ocultas, para que puedas intentar responder las preguntas antes de mostrarlas.

- [Índice de materiales de aprendizaje](#table-of-contents) - Materiales de aprendizaje por tema
- [Colección de cuestionarios](./quizzes/README.md) - Cuestionarios por tema
- [Hoja de ruta de la guía](./roadmap.md) - Mapa de aprendizaje completo y rutas de aprendizaje recomendadas | [Cuestionario](./quizzes/roadmap-quiz.md)
- [Lectura con LLM](./llm-guide.md) - Encuentra y lee material de origen mediante llms.txt, el manifiesto y MCP | [Cuestionario](./quizzes/llm-guide-quiz.md)

## Índice

### Noticias
- [Noticias semanales](./news/README.md) - Resúmenes de las últimas noticias del ecosistema de Kubernetes/EKS

### Linux y contenedores
1. [Fundamentos de Linux](./basics/01-linux-basics.md) | [Cuestionario](./quizzes/basics/01-linux-basics-quiz.md) | [Laboratorio](./labs/basics/01-linux-basics-lab.md)
2. [Habilidades de operación de Linux](./basics/02-linux-advanced.md) | [Cuestionario](./quizzes/basics/02-linux-advanced-quiz.md) | [Laboratorio](./labs/basics/02-linux-advanced-lab.md)
3. [Tecnología de contenedores](./basics/03-container-technology.md) | [Cuestionario](./quizzes/basics/03-container-technology-quiz.md) | [Laboratorio](./labs/basics/03-container-technology-lab.md)
4. [Fundamentos de eBPF y aplicaciones prácticas](./basics/05-ebpf-fundamentals.md) | [Cuestionario](./quizzes/basics/05-ebpf-fundamentals-quiz.md)
5. [Principios del inicio automático de systemd y del origen de los archivos](./basics/07-systemd-autostart-file-origin.md) | [Cuestionario](./quizzes/basics/07-systemd-autostart-file-origin-quiz.md) | [Laboratorio](./labs/basics/07-systemd-autostart-file-origin-lab.md)

### Kernel de Linux
1. [Descripción general del kernel de Linux](./kernel/README.md)
2. [Qué hace el kernel cuando cat lee un archivo](./kernel/00-cat-system-calls.md) | [Cuestionario](./quizzes/kernel/00-cat-system-calls-quiz.md)
3. [Funciones del kernel que hacen posibles los contenedores](./kernel/01-container-primitives.md) | [Cuestionario](./quizzes/kernel/01-container-primitives-quiz.md)
4. [Pila de redes del kernel](./kernel/02-network-stack.md) | [Cuestionario](./quizzes/kernel/02-network-stack-quiz.md)
5. [Ajuste del kernel de los nodos de EKS](./kernel/03-eks-node-tuning.md) | [Cuestionario](./quizzes/kernel/03-eks-node-tuning-quiz.md)
6. [Contenedores que comparten el kernel](./kernel/04-containers-share-kernel.md) | [Cuestionario](./quizzes/kernel/04-containers-share-kernel-quiz.md)
7. [Principios de las actualizaciones de volúmenes ConfigMap y las referencias a archivos](./kernel/05-configmap-volume-file-reference.md) | [Cuestionario](./quizzes/kernel/05-configmap-volume-file-reference-quiz.md) | [Laboratorio](./labs/kernel/05-configmap-volume-file-reference-lab.md)
8. [Principios de los kernels instalados y en ejecución](./kernel/06-installed-vs-running-kernel.md) | [Cuestionario](./quizzes/kernel/06-installed-vs-running-kernel-quiz.md) | [Laboratorio](./labs/kernel/06-installed-vs-running-kernel-lab.md)

### Conceptos básicos de Kubernetes
1. [Introducción a Kubernetes](./basics/04-kubernetes-introduction.md) | [Cuestionario](./quizzes/basics/04-kubernetes-introduction-quiz.md)
2. [Arquitectura del clúster](./core/01-cluster-architecture.md) | [Cuestionario](./quizzes/core/01-cluster-architecture-quiz.md)
3. [Pods y cargas de trabajo](./core/02-pods-and-workloads.md) | [Cuestionario](./quizzes/core/02-pods-and-workloads-quiz.md)
4. [Services y redes](./core/03-services-networking.md) | [Cuestionario](./quizzes/core/03-services-networking-quiz.md)
5. [Almacenamiento](./core/04-storage.md) | [Cuestionario](./quizzes/core/04-storage-quiz.md)
6. [Configuración](./core/05-configuration-secrets.md) | [Cuestionario](./quizzes/core/05-configuration-secrets-quiz.md)
7. [Seguridad](./core/06-security.md) | [Cuestionario](./quizzes/core/06-security-quiz.md)
8. [Políticas](./core/07-policies.md) | [Cuestionario](./quizzes/core/07-policies-quiz.md)
9. [Programación, prioridad y desalojo](./core/08-scheduling-preemption-eviction.md) | [Cuestionario](./quizzes/core/08-scheduling-preemption-eviction-quiz.md) | [Laboratorio](./labs/core/08-scheduling-preemption-eviction-lab.md)
10. [Administración de clústeres](./core/09-cluster-administration.md) | [Cuestionario](./quizzes/core/09-cluster-administration-quiz.md)
11. [Windows en Kubernetes](./core/10-windows-in-kubernetes.md) | [Cuestionario](./quizzes/core/10-windows-in-kubernetes-quiz.md)
12. [Ampliación de Kubernetes](./core/11-extending-kubernetes.md) | [Cuestionario](./quizzes/core/11-extending-kubernetes-quiz.md)
13. Programador personalizado
   - [Parte 1: Fundamentos de un programador personalizado](./scheduling/01-custom-scheduler-part1.md) | [Cuestionario](./quizzes/scheduling/02-custom-scheduler-part1-quiz.md)
   - [Parte 2: Extensiones y framework del programador](./scheduling/02-custom-scheduler-part2.md) | [Cuestionario](./quizzes/scheduling/02-custom-scheduler-part2-quiz.md)
   - [Parte 3: Ejemplos de implementación y supervisión de un programador personalizado](./scheduling/03-custom-scheduler-part3.md) | [Cuestionario](./quizzes/scheduling/02-custom-scheduler-part3-quiz.md)
14. Escalado automático
   - [KEDA](./autoscaling/01-keda.md) | [Cuestionario](./quizzes/autoscaling/05-keda-quiz.md)
   - [Karpenter](./autoscaling/02-karpenter.md) | [Cuestionario](./quizzes/autoscaling/06-karpenter-quiz.md)
   - [Knative](./autoscaling/03-knative.md) | [Cuestionario](./quizzes/autoscaling/03-knative-quiz.md)
1. [Establecimiento mediante mediciones de un umbral de seguimiento del objetivo de CPU](./autoscaling/04-cpu-target-tracking-threshold.md) | [Cuestionario](./quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)

### Amazon EKS
1. [Introducción a EKS](./eks/01-eks-introduction.md) | [Cuestionario](./quizzes/eks/01-eks-introduction-quiz.md)
2. Creación de clústeres de EKS
   - [Parte 1: Requisitos previos](./eks/02-eks-cluster-creation-part1.md) | [Cuestionario](./quizzes/eks/02-eks-cluster-creation-part1-quiz.md)
   - [Parte 2: Creación de clústeres con eksctl](./eks/02-eks-cluster-creation-part2.md) | [Cuestionario](./quizzes/eks/02-eks-cluster-creation-part2-quiz.md)
   - [Parte 3: Creación de clústeres con la consola de administración de AWS y la CLI](./eks/02-eks-cluster-creation-part3.md) | [Cuestionario](./quizzes/eks/02-eks-cluster-creation-part3-quiz.md)
   - [Parte 4: Creación de clústeres con Terraform y CDK](./eks/02-eks-cluster-creation-part4.md) | [Cuestionario](./quizzes/eks/02-eks-cluster-creation-part4-quiz.md)
   - [Parte 5: Acceso al clúster, validación, actualización y eliminación](./eks/02-eks-cluster-creation-part5.md) | [Cuestionario](./quizzes/eks/02-eks-cluster-creation-part5-quiz.md)
3. Redes de EKS
   - [Parte 1: Conceptos básicos y configuración de VPC](./eks/03-eks-networking-part1.md) | [Cuestionario](./quizzes/eks/03-eks-networking-part1-quiz.md)
   - [Parte 2: Services, balanceo de carga y políticas de red](./eks/03-eks-networking-part2.md) | [Cuestionario](./quizzes/eks/03-eks-networking-part2-quiz.md)
   - [Parte 3: Optimización del rendimiento, solución de problemas y casos de uso avanzados](./eks/03-eks-networking-part3.md) | [Cuestionario](./quizzes/eks/03-eks-networking-part3-quiz.md)
4. Almacenamiento de EKS
   - [Parte 1: Conceptos básicos, EBS y EFS](./eks/04-eks-storage-part1.md) | [Cuestionario](./quizzes/eks/04-eks-storage-part1-quiz.md)
   - [Parte 2: FSx for Lustre, S3, instantáneas, ampliación de volúmenes y optimización del rendimiento](./eks/04-eks-storage-part2.md) | [Cuestionario](./quizzes/eks/04-eks-storage-part2-quiz.md)
   - [Parte 3: Supervisión, solución de problemas, optimización de costos y seguridad](./eks/04-eks-storage-part3.md) | [Cuestionario](./quizzes/eks/04-eks-storage-part3-quiz.md)
5. [Seguridad de EKS](./eks/05-eks-security.md) | [Cuestionario](./quizzes/eks/05-eks-security-quiz.md)
   - [Autenticación para el acceso al clúster: IAM y entradas de acceso](./eks/05-eks-security-cluster-access.md) | [Cuestionario](./quizzes/eks/05-eks-security-cluster-access-quiz.md)
   - [IRSA y el proveedor OIDC](./eks/05-eks-security-irsa-oidc.md) | [Cuestionario](./quizzes/eks/05-eks-security-irsa-oidc-quiz.md)
   - [Pod Identity de EKS](./eks/05-eks-security-pod-identity.md) | [Cuestionario](./quizzes/eks/05-eks-security-pod-identity-quiz.md)
6. [Supervisión y registro de EKS](./eks/06-eks-monitoring-logging.md) | [Cuestionario](./quizzes/eks/06-eks-monitoring-logging-quiz.md)
7. [Optimización de costos de EKS](./eks/07-eks-cost-optimization.md) | [Cuestionario](./quizzes/eks/07-eks-cost-optimization-quiz.md)
8. [Actualizaciones de EKS](./eks/08-eks-upgrades.md) | [Cuestionario](./quizzes/eks/08-eks-upgrades-quiz.md)
9. [Solución de problemas de EKS](./eks/09-eks-troubleshooting.md) | [Cuestionario](./quizzes/eks/09-eks-troubleshooting-quiz.md)
10. [Resiliencia y alta disponibilidad de EKS](./eks/10-eks-resiliency.md) | [Cuestionario](./quizzes/eks/10-eks-resiliency-quiz.md)
11. [Depuración avanzada de EKS](./eks/11-eks-advanced-debugging.md) | [Cuestionario](./quizzes/eks/11-eks-advanced-debugging-quiz.md)
12. [Funciones y hoja de ruta de las versiones de Kubernetes](./eks/12-kubernetes-version-roadmap.md) | [Cuestionario](./quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
13. [Capacidades de EKS: Argo CD administrado, kro y ACK](./eks/13-eks-capabilities.md) | [Cuestionario](./quizzes/eks/13-eks-capabilities-quiz.md)

### Nodos híbridos de EKS
1. [Introducción a los nodos híbridos de EKS](./eks-hybrid-nodes/README.md)
2. [Requisitos previos](./eks-hybrid-nodes/01-prerequisites.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/01-prerequisites-quiz.md)
3. [Configuración de red](./eks-hybrid-nodes/02-network-configuration.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/02-network-configuration-quiz.md)
4. [Configuración con acceso a Internet restringido](./eks-hybrid-nodes/03-airgap-setup.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/03-airgap-setup-quiz.md)
5. [Arranque del nodo](./eks-hybrid-nodes/04-node-bootstrap.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/04-node-bootstrap-quiz.md)
6. [Integración de servidores GPU](./eks-hybrid-nodes/05-gpu-integration.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/05-gpu-integration-quiz.md)
7. [Estrategias de ubicación de cargas de trabajo](./eks-hybrid-nodes/06-workload-placement.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/06-workload-placement-quiz.md)
8. [Administración del ciclo de vida de los nodos](./eks-hybrid-nodes/07-node-lifecycle.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/07-node-lifecycle-quiz.md)
9. [Operaciones y mantenimiento](./eks-hybrid-nodes/08-operations.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/08-operations-quiz.md)
10. [Configuración del sistema operativo en bare metal](./eks-hybrid-nodes/09-bare-metal-os-setup.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
11. [Puerta de enlace de nodos híbridos](./eks-hybrid-nodes/10-hybrid-nodes-gateway.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)
12. [Revisión de seguridad de la separación de redes](./eks-hybrid-nodes/11-network-separation-security.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/11-network-separation-security-quiz.md)
13. [Conectividad de Pods sin SNAT ni PrivateLink](./eks-hybrid-nodes/12-connectivity-validation.md) | [Cuestionario](./quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

### EKS Auto Mode
1. [Introducción a EKS Auto Mode](./eks-auto-mode/README.md)
2. [Primeros pasos](./eks-auto-mode/01-getting-started.md) | [Cuestionario](./quizzes/eks-auto-mode/01-getting-started-quiz.md)
3. [Configuración de NodePool](./eks-auto-mode/02-nodepool-configuration.md) | [Cuestionario](./quizzes/eks-auto-mode/02-nodepool-configuration-quiz.md)
4. [Comportamiento del escalado](./eks-auto-mode/03-scaling-behavior.md) | [Cuestionario](./quizzes/eks-auto-mode/03-scaling-behavior-quiz.md)
5. [Estrategias para instancias Spot](./eks-auto-mode/04-spot-strategies.md) | [Cuestionario](./quizzes/eks-auto-mode/04-spot-strategies-quiz.md)
6. [Operaciones y administración](./eks-auto-mode/05-operations.md) | [Cuestionario](./quizzes/eks-auto-mode/05-operations-quiz.md)
7. [Administración de costos](./eks-auto-mode/06-cost-management.md) | [Cuestionario](./quizzes/eks-auto-mode/06-cost-management-quiz.md)
8. [Ciclo de vida de los nodos](./eks-auto-mode/07-node-lifecycle.md) | [Cuestionario](./quizzes/eks-auto-mode/07-node-lifecycle-quiz.md)
9. [Optimización de cargas de trabajo](./eks-auto-mode/08-workload-optimization.md) | [Cuestionario](./quizzes/eks-auto-mode/08-workload-optimization-quiz.md)
10. [Guía de migración](./eks-auto-mode/09-migration-guide.md) | [Cuestionario](./quizzes/eks-auto-mode/09-migration-guide-quiz.md)

### Redes

1. [Redes de Linux desde cero](./networking/beginner/README.md)
   - [1. Linux y la CLI](./networking/beginner/01-linux-cli.md) | [Cuestionario](./quizzes/networking/beginner/01-linux-cli-quiz.md)
   - [2. Direcciones e interfaces](./networking/beginner/02-addressing-interfaces.md) | [Cuestionario](./quizzes/networking/beginner/02-addressing-interfaces-quiz.md)
   - [3. Configuración de red persistente](./networking/beginner/03-persistent-configuration.md) | [Cuestionario](./quizzes/networking/beginner/03-persistent-configuration-quiz.md)
   - [4. DNS y conectividad](./networking/beginner/04-dns-connectivity.md) | [Cuestionario](./quizzes/networking/beginner/04-dns-connectivity-quiz.md)
   - [5. Acceso remoto con SSH](./networking/beginner/05-ssh-access.md) | [Cuestionario](./quizzes/networking/beginner/05-ssh-access-quiz.md)
     - [Principios del intercambio de claves SSH, las claves de host y las claves de usuario](./networking/beginner/05-ssh-access-key-principles.md) | [Cuestionario](./quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md) | [Laboratorio](./labs/networking/beginner/05-ssh-access-key-principles-lab.md)
   - [6. Firewalls y seguridad del host](./networking/beginner/06-firewalls-host-security.md) | [Cuestionario](./quizzes/networking/beginner/06-firewalls-host-security-quiz.md)
   - [7. Supervisión y rendimiento](./networking/beginner/07-monitoring-performance.md) | [Cuestionario](./quizzes/networking/beginner/07-monitoring-performance-quiz.md)
   - [8. Proyecto final y conexiones a la nube](./networking/beginner/08-container-cloud-capstone.md) | [Cuestionario](./quizzes/networking/beginner/08-container-cloud-capstone-quiz.md)
2. [Ruta avanzada de redes](./networking/expert/README.md)
   - [1. Proyectos de protocolos](./networking/expert/01-protocol-projects.md) | [Cuestionario](./quizzes/networking/expert/01-protocol-projects-quiz.md)
   - [2. Política de enrutamiento y convergencia](./networking/expert/02-routing-policy-convergence.md) | [Cuestionario](./quizzes/networking/expert/02-routing-policy-convergence-quiz.md)
   - [3. EVPN/VXLAN para centros de datos](./networking/expert/03-datacenter-evpn.md) | [Cuestionario](./quizzes/networking/expert/03-datacenter-evpn-quiz.md)
   - [4. Rutas de paquetes y rendimiento en Linux](./networking/expert/04-linux-performance.md) | [Cuestionario](./quizzes/networking/expert/04-linux-performance-quiz.md)
   - [5. Diseño de la nube y CNI](./networking/expert/05-cloud-cni-design.md) | [Cuestionario](./quizzes/networking/expert/05-cloud-cni-design-quiz.md)
   - [6. Automatización y evaluación final](./networking/expert/06-automation-capstone.md) | [Cuestionario](./quizzes/networking/expert/06-automation-capstone-quiz.md)
   - [7. Diseño de conectividad WAN e híbrida](./networking/expert/07-wan-hybrid-connectivity.md) | [Cuestionario](./quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)
   - [8. Diseño de entrega de CDN y edge](./networking/expert/08-cdn-edge-delivery.md) | [Cuestionario](./quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)
   - [9. Seguridad en el edge: defensa con WAF y contra DDoS](./networking/expert/09-edge-security-waf-ddos.md) | [Cuestionario](./quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)
   - [10. Switches L3 y L4: hardware de reenvío y balanceo de carga](./networking/expert/10-l3-l4-switching-load-balancing.md) | [Cuestionario](./quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)
   - [11. Ingeniería de reglas de WAF: estructura de las reglas, OWASP CRS y ajuste de AWS WAF](./networking/expert/11-waf-rule-engineering.md) | [Cuestionario](./quizzes/networking/expert/11-waf-rule-engineering-quiz.md)
3. [Descripción general de las redes de Kubernetes](./networking/README.md) | [Cuestionario](./quizzes/networking/00-networking-overview-quiz.md)
4. [Fundamentos de redes: 25 protocolos](./basics/06-network-fundamentals-part1.md)
   - [Parte 1: El modelo por capas, las capas de enlace y de enrutamiento](./basics/06-network-fundamentals-part1.md) | [Cuestionario](./quizzes/basics/06-network-fundamentals-part1-quiz.md)
   - [Parte 2: La capa de transporte y TLS](./basics/06-network-fundamentals-part2.md) | [Cuestionario](./quizzes/basics/06-network-fundamentals-part2-quiz.md)
   - [Parte 3: Protocolos de aplicación](./basics/06-network-fundamentals-part3.md) | [Cuestionario](./quizzes/basics/06-network-fundamentals-part3-quiz.md)
   - [Parte 4: El recorrido de una solicitud y la nube](./basics/06-network-fundamentals-part4.md) | [Cuestionario](./quizzes/basics/06-network-fundamentals-part4-quiz.md)
   - [Parte 5: Dispositivos de red y fundamentos de LAN y WAN](./basics/06-network-fundamentals-part5.md) | [Cuestionario](./quizzes/basics/06-network-fundamentals-part5-quiz.md)
5. [Práctica de diagnóstico de redes en Linux](./networking/07-linux-network-diagnostics.md) | [Cuestionario](./quizzes/networking/07-linux-network-diagnostics-quiz.md)
6. [VPC CNI](./networking/01-vpc-cni.md) | [Cuestionario](./quizzes/networking/01-vpc-cni-quiz.md)
7. **Análisis detallado de Cilium**
   - [Introducción a Cilium](./networking/cilium/README.md)
   - [Parte 1: Introducción](./networking/cilium/01-introduction.md) | [Cuestionario](./quizzes/networking/cilium/01-introduction-quiz.md)
   - [Parte 2: eBPF](./networking/cilium/02-ebpf.md) | [Cuestionario](./quizzes/networking/cilium/02-ebpf-quiz.md)
   - [Parte 3: Redes](./networking/cilium/03-networking.md) | [Cuestionario](./quizzes/networking/cilium/03-networking-quiz.md)
   - [Parte 4: IPAM y políticas](./networking/cilium/04-ipam-policy.md) | [Cuestionario](./quizzes/networking/cilium/04-ipam-policy-quiz.md)
   - [Parte 5: Redes L2-L7](./networking/cilium/05-l2-l7-networking.md) | [Cuestionario](./quizzes/networking/cilium/05-l2-l7-networking-quiz.md)
   - [Parte 6: Seguridad y visibilidad](./networking/cilium/06-security-visibility.md) | [Cuestionario](./quizzes/networking/cilium/06-security-visibility-quiz.md)
   - [Parte 7: Temas avanzados](./networking/cilium/07-advanced-topics.md) | [Cuestionario](./quizzes/networking/cilium/07-advanced-topics-quiz.md)
   - [Parte 8: Internals del datapath de eBPF](./networking/cilium/08-ebpf-datapath-internals.md) | [Cuestionario](./quizzes/networking/cilium/08-ebpf-datapath-internals-quiz.md)
   - [Parte 9: Enrutamiento overlay y nativo](./networking/cilium/09-overlay-native-routing.md) | [Cuestionario](./quizzes/networking/cilium/09-overlay-native-routing-quiz.md)
   - [Parte 10: Análisis detallado de IPAM](./networking/cilium/10-ipam-deep-dive.md) | [Cuestionario](./quizzes/networking/cilium/10-ipam-deep-dive-quiz.md)
   - [Parte 11: BGP, IP de Load Balancer y salida](./networking/cilium/11-bgp-lb-egress-edge.md) | [Cuestionario](./quizzes/networking/cilium/11-bgp-lb-egress-edge-quiz.md)
   - [Parte 12: mTLS, cifrado e identidad](./networking/cilium/12-mtls-encryption-identity.md) | [Cuestionario](./quizzes/networking/cilium/12-mtls-encryption-identity-quiz.md)
   - [Parte 13: Versiones, instalación/actualización y Cluster Mesh](./networking/cilium/13-clustermesh-install-upgrade.md) | [Cuestionario](./quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)
   - [Conceptos de redes](./networking/cilium/networking-concepts.md) | [Cuestionario](./quizzes/networking/cilium/networking-concepts-quiz.md)
   - [Glosario](./networking/cilium/glossary.md) | [Cuestionario](./quizzes/networking/cilium/glossary-quiz.md)
8. **Análisis detallado de Calico**
   - [Introducción a Calico](./networking/calico/README.md)
   - [Parte 1: Introducción](./networking/calico/01-introduction.md) | [Cuestionario](./quizzes/networking/calico/01-introduction-quiz.md)
   - [Parte 2: Arquitectura](./networking/calico/02-architecture.md) | [Cuestionario](./quizzes/networking/calico/02-architecture-quiz.md)
   - [Parte 3: Modos de red](./networking/calico/03-networking-modes.md) | [Cuestionario](./quizzes/networking/calico/03-networking-modes-quiz.md)
   - [Parte 4: Análisis detallado de BGP](./networking/calico/04-bgp-deep-dive.md) | [Cuestionario](./quizzes/networking/calico/04-bgp-deep-dive-quiz.md)
   - [Parte 5: Política de red](./networking/calico/05-network-policy.md) | [Cuestionario](./quizzes/networking/calico/05-network-policy-quiz.md)
   - [Parte 6: Dataplane de eBPF](./networking/calico/06-ebpf-dataplane.md) | [Cuestionario](./quizzes/networking/calico/06-ebpf-dataplane-quiz.md)
   - [Parte 7: Temas avanzados](./networking/calico/07-advanced-topics.md) | [Cuestionario](./quizzes/networking/calico/07-advanced-topics-quiz.md)
   - [Parte 8: Integración con EKS](./networking/calico/08-eks-integration.md) | [Cuestionario](./quizzes/networking/calico/08-eks-integration-quiz.md)
   - [Parte 9: Operaciones](./networking/calico/09-operations.md) | [Cuestionario](./quizzes/networking/calico/09-operations-quiz.md)
   - [Glosario](./networking/calico/glossary.md) | [Cuestionario](./quizzes/networking/calico/glossary-quiz.md)
9. [VPC Lattice](./networking/02-vpc-lattice.md) | [Cuestionario](./quizzes/networking/02-vpc-lattice-quiz.md)
10. [AWS Load Balancer Controller](./networking/03-aws-lb-controller.md) | [Cuestionario](./quizzes/networking/03-aws-lb-controller-quiz.md)
11. [Gateway API](./networking/04-gateway-api.md) | [Cuestionario](./quizzes/networking/04-gateway-api-quiz.md)
12. [ELB para Envoy](./networking/08-elb-for-envoy.md) | [Cuestionario](./quizzes/networking/08-elb-for-envoy-quiz.md)
13. [Conectividad de VPC entre organizaciones](./networking/05-cross-org-vpc-connectivity.md) | [Cuestionario](./quizzes/networking/05-cross-org-vpc-connectivity-quiz.md)
14. IPv6 de AWS y conectividad de VPC
    - [Parte 1: Direccionamiento y protocolos IPv6](./networking/09-aws-ipv6-vpc-part1.md) | [Cuestionario](./quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)
    - [Parte 2: IPv6 en una VPC](./networking/09-aws-ipv6-vpc-part2.md) | [Cuestionario](./quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)
    - [Parte 3: Conectividad de VPC, híbrida y de servicios](./networking/09-aws-ipv6-vpc-part3.md) | [Cuestionario](./quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)
    - [Parte 4: Clústeres IPv6 de EKS](./networking/09-aws-ipv6-vpc-part4.md) | [Cuestionario](./quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)
15. [Prueba de rendimiento de la red de Pods](./networking/06-pod-network-benchmark.md) | [Cuestionario](./quizzes/networking/06-pod-network-benchmark-quiz.md)

### Service Mesh
1. [Istio](./service-mesh/istio/README.md) | [Cuestionario](./quizzes/service-mesh/02-istio-quiz.md)
2. **Linkerd**
   - [Introducción a Linkerd](./service-mesh/linkerd/README.md)
   - [Instalación](./service-mesh/linkerd/01-installation.md) | [Cuestionario](./quizzes/service-mesh/linkerd/installation.md)
   - [Arquitectura](./service-mesh/linkerd/02-architecture.md) | [Cuestionario](./quizzes/service-mesh/linkerd/architecture.md)
   - [Administración del tráfico](./service-mesh/linkerd/03-traffic-management.md) | [Cuestionario](./quizzes/service-mesh/linkerd/traffic-management.md)
   - [Seguridad](./service-mesh/linkerd/04-security.md) | [Cuestionario](./quizzes/service-mesh/linkerd/security.md)
   - [Observabilidad](./service-mesh/linkerd/05-observability.md) | [Cuestionario](./quizzes/service-mesh/linkerd/observability.md)
   - [Varios clústeres](./service-mesh/linkerd/06-multi-cluster.md) | [Cuestionario](./quizzes/service-mesh/linkerd/multi-cluster.md)
   - [Prácticas recomendadas](./service-mesh/linkerd/07-best-practices.md)
3. **Cilium Service Mesh**
   - [Introducción a Cilium Service Mesh](./service-mesh/cilium-service-mesh/README.md)
   - [Arquitectura](./service-mesh/cilium-service-mesh/01-architecture.md) | [Cuestionario](./quizzes/service-mesh/cilium-service-mesh/architecture.md)
   - [Administración del tráfico](./service-mesh/cilium-service-mesh/02-traffic-management.md) | [Cuestionario](./quizzes/service-mesh/cilium-service-mesh/traffic-management.md)
   - [Seguridad](./service-mesh/cilium-service-mesh/03-security.md) | [Cuestionario](./quizzes/service-mesh/cilium-service-mesh/security.md)
   - [Observabilidad](./service-mesh/cilium-service-mesh/04-observability.md) | [Cuestionario](./quizzes/service-mesh/cilium-service-mesh/observability.md)
   - [Gateway de entrada](./service-mesh/cilium-service-mesh/05-ingress-gateway.md) | [Cuestionario](./quizzes/service-mesh/cilium-service-mesh/ingress-gateway.md)
   - [Prácticas recomendadas](./service-mesh/cilium-service-mesh/06-best-practices.md)

4. **Análisis detallado de VPC Lattice**
   - [Descripción general del análisis detallado de VPC Lattice](./service-mesh/vpc-lattice/README.md)
   - [Arquitectura de App Mesh frente a VPC Lattice](./service-mesh/vpc-lattice/01-appmesh-vs-lattice.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
   - [Análisis del impacto en la latencia](./service-mesh/vpc-lattice/02-latency.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/02-latency-quiz.md)
   - [Flujo de autenticación de IAM](./service-mesh/vpc-lattice/03-auth-flow.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/03-auth-flow-quiz.md)
   - [Fundamentos: enlace local y SNI](./service-mesh/vpc-lattice/04-networking-basics.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/04-networking-basics-quiz.md)
   - [Migración de identidad de cargas de trabajo](./service-mesh/vpc-lattice/05-spiffe-to-iam.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
   - [Restricciones y puntos de decisión](./service-mesh/vpc-lattice/06-constraints.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/06-constraints-quiz.md)
   - [Datapath del kernel](./service-mesh/vpc-lattice/07-kernel-datapath.md) | [Cuestionario](./quizzes/service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### Almacenamiento
1. [Descripción general del almacenamiento](./storage/README.md)
2. [Prueba de rendimiento medida de EBS gp2 frente a gp3](./storage/01-ebs-gp2-gp3-benchmark.md) | [Cuestionario](./quizzes/storage/01-ebs-gp2-gp3-benchmark-quiz.md)
3. [Montajes de archivos de Amazon S3: sincronización, ruta de lectura, concurrencia y costo](./storage/02-s3-files-mount.md) | [Cuestionario](./quizzes/storage/02-s3-files-mount-quiz.md)
4. [Conmutación por error de bases de datos autoadministradas en EC2 con volúmenes EBS Multi-AZ](./storage/03-ebs-multi-az-db-failover.md) | [Cuestionario](./quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
5. [Almacenamiento de archivos en fragmentos en S3 y DynamoDB](./storage/04-chunked-file-storage.md) | [Cuestionario](./quizzes/storage/04-chunked-file-storage-quiz.md)

### Bases de datos
1. [Descripción general de las bases de datos en Kubernetes](./database/README.md)
2. [Prueba de rendimiento medida de ClickHouse en EKS](./database/01-clickhouse-on-eks.md) | [Cuestionario](./quizzes/database/01-clickhouse-on-eks-quiz.md)
3. [Recall, latencia y costo de la búsqueda vectorial de DynamoDB y S3 Vectors](./database/02-vector-search-recall.md) | [Cuestionario](./quizzes/database/02-vector-search-recall-quiz.md)
4. [Administración de la caché de búferes y la caché del clúster tras una conmutación por error de Aurora PostgreSQL](./database/03-aurora-failover-cold-cache.md) | [Cuestionario](./quizzes/database/03-aurora-failover-cold-cache-quiz.md)

### Serverless
1. [Descripción general de AWS Lambda](./serverless/README.md)
2. [Concurrencia, estado global y costo en funciones web de Lambda](./serverless/01-lambda-web-functions-concurrency.md) | [Cuestionario](./quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
3. [Punto de equilibrio para instancias administradas de Lambda](./serverless/02-lambda-managed-instances-break-even.md) | [Cuestionario](./quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)

### Blockchain
1. [Descripción general de blockchain](./blockchain/README.md)
2. [Fundamentos de blockchain](./blockchain/01-fundamentals.md) | [Cuestionario](./quizzes/blockchain/01-fundamentals-quiz.md)
3. [Ejecución de nodos blockchain en EKS](./blockchain/02-nodes-on-eks.md) | [Cuestionario](./quizzes/blockchain/02-nodes-on-eks-quiz.md)
4. [Amazon Managed Blockchain](./blockchain/03-managed-blockchain.md) | [Cuestionario](./quizzes/blockchain/03-managed-blockchain-quiz.md)
5. [Perspectiva de los servicios financieros](./blockchain/04-financial-services.md) | [Cuestionario](./quizzes/blockchain/04-financial-services-quiz.md)

### Canalización de datos
1. [Descripción general de Data on EKS](./data-on-eks/README.md)
   - [Anatomía de una canalización de datos moderna](./data-on-eks/01-data-pipeline-anatomy.md) | [Cuestionario](./quizzes/data-on-eks/01-data-pipeline-anatomy-quiz.md)
   - [Gobernanza de SageMaker Unified Studio](./data-on-eks/sagemaker-unified-studio/README.md)
   - [Parte 4: Gobernanza de dominios, proyectos y membresías](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [Cuestionario](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
2. **Análisis detallado de Kafka en EKS**
   - [Introducción a Kafka en EKS](./data-on-eks/kafka/README.md)
   - [Parte 1: Fundamentos de Kafka](./data-on-eks/kafka/01-kafka-fundamentals.md) | [Cuestionario](./quizzes/data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
   - [Parte 2: Strimzi Operator](./data-on-eks/kafka/02-strimzi-operator.md) | [Cuestionario](./quizzes/data-on-eks/kafka/02-strimzi-operator-quiz.md)
   - [Parte 3: Operaciones de Kafka](./data-on-eks/kafka/03-kafka-operations.md) | [Cuestionario](./quizzes/data-on-eks/kafka/03-kafka-operations-quiz.md)
   - [Parte 4: Schema Registry](./data-on-eks/kafka/04-schema-registry.md) | [Cuestionario](./quizzes/data-on-eks/kafka/04-schema-registry-quiz.md)
   - [Parte 5: Kafka Connect y MirrorMaker](./data-on-eks/kafka/05-kafka-connect-mirrormaker.md) | [Cuestionario](./quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
   - [Parte 6: Integración con MSK](./data-on-eks/kafka/06-msk-integration.md) | [Cuestionario](./quizzes/data-on-eks/kafka/06-msk-integration-quiz.md)
   - [Parte 7: Supervisión](./data-on-eks/kafka/07-monitoring.md) | [Cuestionario](./quizzes/data-on-eks/kafka/07-monitoring-quiz.md)
   - [Parte 8: Prácticas recomendadas](./data-on-eks/kafka/08-best-practices.md) | [Cuestionario](./quizzes/data-on-eks/kafka/08-best-practices-quiz.md)
   - [Parte 9: Prueba de rendimiento medida de Kafka](./data-on-eks/kafka/09-kafka-benchmark.md) | [Cuestionario](./quizzes/data-on-eks/kafka/09-kafka-benchmark-quiz.md)
3. **Análisis detallado de Spark en EKS**
   - [Introducción a Spark en EKS](./data-on-eks/spark/README.md)
   - [Parte 1: Fundamentos de Spark en Kubernetes](./data-on-eks/spark/01-spark-fundamentals.md) | [Cuestionario](./quizzes/data-on-eks/spark/01-spark-fundamentals-quiz.md)
   - [Parte 2: Spark Operator](./data-on-eks/spark/02-spark-operator.md) | [Cuestionario](./quizzes/data-on-eks/spark/02-spark-operator-quiz.md)
   - [Parte 3: Amazon EMR en EKS](./data-on-eks/spark/03-emr-on-eks.md) | [Cuestionario](./quizzes/data-on-eks/spark/03-emr-on-eks-quiz.md)
   - [Parte 4: Ajuste del rendimiento y los costos](./data-on-eks/spark/04-performance-tuning.md) | [Cuestionario](./quizzes/data-on-eks/spark/04-performance-tuning-quiz.md)
   - [Parte 5: Prácticas recomendadas y seguridad](./data-on-eks/spark/05-best-practices.md) | [Cuestionario](./quizzes/data-on-eks/spark/05-best-practices-quiz.md)
4. **Análisis detallado de Airflow en EKS**
   - [Introducción a Airflow en EKS](./data-on-eks/airflow/README.md)
   - [Parte 1: Arquitectura de Airflow en Kubernetes](./data-on-eks/airflow/01-architecture.md) | [Cuestionario](./quizzes/data-on-eks/airflow/01-architecture-quiz.md)
   - [Parte 2: Implementación con Helm y elección del executor](./data-on-eks/airflow/02-helm-deployment.md) | [Cuestionario](./quizzes/data-on-eks/airflow/02-helm-deployment-quiz.md)
   - [Parte 3: Patrones de DAG y KubernetesPodOperator](./data-on-eks/airflow/03-dag-patterns.md) | [Cuestionario](./quizzes/data-on-eks/airflow/03-dag-patterns-quiz.md)
   - [Parte 4: Integración con Amazon MWAA](./data-on-eks/airflow/04-mwaa-integration.md) | [Cuestionario](./quizzes/data-on-eks/airflow/04-mwaa-integration-quiz.md)
   - [Parte 5: Operaciones y seguridad](./data-on-eks/airflow/05-operations.md) | [Cuestionario](./quizzes/data-on-eks/airflow/05-operations-quiz.md)
5. **Análisis detallado de Flink en EKS**
   - [Introducción a Flink en EKS](./data-on-eks/flink/README.md)
   - [Parte 1: Arquitectura de Flink en Kubernetes](./data-on-eks/flink/01-architecture.md) | [Cuestionario](./quizzes/data-on-eks/flink/01-architecture-quiz.md)
   - [Parte 2: Flink Kubernetes Operator](./data-on-eks/flink/02-flink-kubernetes-operator.md) | [Cuestionario](./quizzes/data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
   - [Parte 3: Estado, puntos de control y patrones de streaming](./data-on-eks/flink/03-state-checkpointing-streaming.md) | [Cuestionario](./quizzes/data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
   - [Parte 4: Operaciones, alta disponibilidad y Flink administrado](./data-on-eks/flink/04-operations-ha.md) | [Cuestionario](./quizzes/data-on-eks/flink/04-operations-ha-quiz.md)

### IA/ML
1. [Cargas de trabajo de IA/ML](./ai-ml/01-ai-ml-workloads.md) | [Cuestionario](./quizzes/ai-ml/03-ai-ml-workloads-quiz.md)
2. [Infraestructura de IA](./ai-ml/06-ai-infrastructure.md) | [Cuestionario](./quizzes/ai-ml/06-ai-infrastructure-quiz.md)
3. [Entrenamiento de modelos en EKS](./ai-ml/05-model-training.md) | [Cuestionario](./quizzes/ai-ml/05-model-training-quiz.md)
4. [Frameworks de inferencia](./ai-ml/04-inference-frameworks.md) | [Cuestionario](./quizzes/ai-ml/04-inference-frameworks-quiz.md)
5. [Implementación y optimización de vLLM](./ai-ml/02-vllm-deployment.md) | [Cuestionario](./quizzes/ai-ml/04-vllm-deployment-quiz.md)
6. [Plataforma de IA agéntica en EKS](./ai-ml/03-agentic-ai-platform.md) | [Cuestionario](./quizzes/ai-ml/08-agentic-ai-platform-quiz.md)
7. [Prácticas recomendadas de IA/ML](./ai-ml/07-ai-ml-best-practices.md) | [Cuestionario](./quizzes/ai-ml/07-ai-ml-best-practices-quiz.md)
8. **Análisis detallado de Ray en EKS**
   - [Introducción a Ray en EKS](./ai-ml/ray/README.md)
   - [Parte 1: Arquitectura de Ray](./ai-ml/ray/01-architecture.md) | [Cuestionario](./quizzes/ai-ml/ray/01-architecture-quiz.md)
   - [Parte 2: KubeRay Operator](./ai-ml/ray/02-kuberay-operator.md) | [Cuestionario](./quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
   - [Parte 3: Ray Train y Ray Tune](./ai-ml/ray/03-ray-train-tune.md) | [Cuestionario](./quizzes/ai-ml/ray/03-ray-train-tune-quiz.md)
   - [Parte 4: Ray Serve](./ai-ml/ray/04-ray-serve.md) | [Cuestionario](./quizzes/ai-ml/ray/04-ray-serve-quiz.md)
9. **Análisis detallado de Kubeflow en EKS**
   - [Introducción a Kubeflow en EKS](./ai-ml/kubeflow/README.md)
   - [Parte 1: Arquitectura e instalación de Kubeflow en EKS](./ai-ml/kubeflow/01-architecture-installation.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/01-architecture-installation-quiz.md)
   - [Parte 2: Kubeflow Pipelines](./ai-ml/kubeflow/02-pipelines.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/02-pipelines-quiz.md)
   - [Parte 3: Kubeflow Notebooks](./ai-ml/kubeflow/03-notebooks.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/03-notebooks-quiz.md)
   - [Parte 4: Katib (ajuste de hiperparámetros y AutoML)](./ai-ml/kubeflow/04-katib.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/04-katib-quiz.md)
   - [Parte 5: Kubeflow Trainer y entrenamiento distribuido](./ai-ml/kubeflow/05-training-operator.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/05-training-operator-quiz.md)
   - [Parte 6: KServe (serving de modelos en Kubernetes)](./ai-ml/kubeflow/06-kserve.md) | [Cuestionario](./quizzes/ai-ml/kubeflow/06-kserve-quiz.md)
10. **Análisis detallado de MLflow en EKS**
   - [Introducción a MLflow en EKS](./ai-ml/mlflow/README.md)
   - [Parte 1: Seguimiento de MLflow](./ai-ml/mlflow/01-tracking.md) | [Cuestionario](./quizzes/ai-ml/mlflow/01-tracking-quiz.md)
   - [Parte 2: Registro de modelos de MLflow](./ai-ml/mlflow/02-model-registry.md) | [Cuestionario](./quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
   - [Parte 3: Implementación de MLflow en EKS](./ai-ml/mlflow/03-eks-deployment.md) | [Cuestionario](./quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
11. **Guía de SageMaker AI Qwen PII**
   - [Introducción a la guía](./ai-ml/sagemaker-ai/README.md)
   - [Parte 1: Arquitectura de la plataforma](./ai-ml/sagemaker-ai/01-platform-architecture.md) | [Cuestionario](./quizzes/ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
   - [Parte 2: Datos PII sintéticos y tokenización](./ai-ml/sagemaker-ai/02-pii-data-tokenization.md) | [Cuestionario](./quizzes/ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
   - [Parte 3: Ejecución de SageMaker AI y MLflow](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution.md) | [Cuestionario](./quizzes/ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
   - [Parte 4: Gobernanza de Unified Studio](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [Cuestionario](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
   - [Parte 5: Resultados de la validación factual](./ai-ml/sagemaker-ai/04-validation-results.md) | [Cuestionario](./quizzes/ai-ml/sagemaker-ai/04-validation-results-quiz.md)
12. [Análisis detallado de LLM Gateway (Inference Gateway)](./ai-ml/08-llm-gateway.md) | [Cuestionario](./quizzes/ai-ml/08-llm-gateway-quiz.md)
13. [Sandbox de agentes en EKS](./ai-ml/09-agent-sandbox.md) | [Cuestionario](./quizzes/ai-ml/09-agent-sandbox-quiz.md)
14. [Puntos de integración y límites de una API de comprobación de prompt injection](./ai-ml/10-prompt-injection-detection.md) | [Cuestionario](./quizzes/ai-ml/10-prompt-injection-detection-quiz.md)
15. [Autorización externa al modelo de las llamadas a herramientas de agentes de IA](./ai-ml/11-agent-tool-call-authorization.md) | [Cuestionario](./quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
16. [Elección de un umbral de detección de fraude según el costo de los errores](./ai-ml/12-fraud-threshold-selection.md) | [Cuestionario](./quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
17. [Verificación de la equivalencia de salida del código heredado migrado con IA](./ai-ml/13-legacy-code-migration-verification.md) | [Cuestionario](./quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
18. [Evaluación y verificación de la preparación para llamadas API de agentes de IA](./ai-ml/14-agent-readiness-assessment.md) | [Cuestionario](./quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
19. [Tamaño del catálogo de habilidades de agentes y precisión de selección](./ai-ml/15-agent-skill-catalog-selection.md) | [Cuestionario](./quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
20. [Comprobación de fundamentación a nivel de oración para respuestas de IA a clientes](./ai-ml/16-reply-grounding-check.md) | [Cuestionario](./quizzes/ai-ml/16-reply-grounding-check-quiz.md)

### Seguridad y políticas
1. [Administración de políticas con Kyverno](./security/01-kyverno-policy-management.md) | [Cuestionario](./quizzes/security/01-kyverno-policy-management-quiz.md)
2. [Autenticación y autorización de Kubernetes](./security/02-kubernetes-auth-authz.md) | [Cuestionario](./quizzes/security/02-kubernetes-auth-authz-quiz.md)
3. [Estándares de seguridad de Pods](./security/03-pod-security-standards.md) | [Cuestionario](./quizzes/security/03-pod-security-standards-quiz.md)
4. [Políticas de red](./security/04-network-policies.md) | [Cuestionario](./quizzes/security/04-network-policies-quiz.md)
5. [Administración de secretos](./security/05-secrets-management.md) | [Cuestionario](./quizzes/security/05-secrets-management-quiz.md)
6. [Prácticas recomendadas de seguridad de EKS](./security/06-eks-security-best-practices.md) | [Cuestionario](./quizzes/security/06-eks-security-best-practices-quiz.md)
7. [Seguridad de imágenes](./security/07-image-security.md) | [Cuestionario](./quizzes/security/07-image-security-quiz.md)
8. [Seguridad en tiempo de ejecución](./security/08-runtime-security.md) | [Cuestionario](./quizzes/security/08-runtime-security-quiz.md)
9. [OPA Gatekeeper](./security/09-opa-gatekeeper.md) | [Cuestionario](./quizzes/security/09-opa-gatekeeper-quiz.md)
10. [cert-manager](./security/10-cert-manager.md) | [Cuestionario](./quizzes/security/10-cert-manager-quiz.md)
11. [Kubescape](./security/11-kubescape.md) | [Cuestionario](./quizzes/security/11-kubescape-quiz.md)
12. [SPIFFE/SPIRE](./security/12-spiffe-spire.md) | [Cuestionario](./quizzes/security/12-spiffe-spire-quiz.md)
13. [Defensa en profundidad y respuesta ante incidentes](./security/13-defense-in-depth-incident-response.md) | [Cuestionario](./quizzes/security/13-defense-in-depth-incident-response-quiz.md)
14. [Protección de WAF, edge, API y origen](./security/14-waf-edge-api-security.md) | [Cuestionario](./quizzes/security/14-waf-edge-api-security-quiz.md)
15. [NGFW de Palo Alto y Fortinet](./security/15-ngfw-paloalto-fortinet.md) | [Cuestionario](./quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)
16. [Validación de rutas y fallos de GWLB y GENEVE](./security/16-gwlb-geneve-inspection.md) | [Cuestionario](./quizzes/security/16-gwlb-geneve-inspection-quiz.md)
17. [Migración de los permisos IAM de nodos de EKS a IRSA y Pod Identity](./security/17-eks-workload-identity-migration.md) | [Cuestionario](./quizzes/security/17-eks-workload-identity-migration-quiz.md) | [Laboratorio](./labs/security/17-eks-workload-identity-migration-lab.md)
18. [AWS Continuum: administración validada de la exposición para equipos de EKS](./security/18-aws-continuum.md) | [Cuestionario](./quizzes/security/18-aws-continuum-quiz.md)
19. [Principios de las listas de paquetes en imágenes de contenedor](./security/19-image-package-records.md) | [Cuestionario](./quizzes/security/19-image-package-records-quiz.md) | [Laboratorio](./labs/security/19-image-package-records-lab.md)
20. [Elección de límites de aislamiento para la ejecución de código no confiable](./security/20-code-execution-isolation.md) | [Cuestionario](./quizzes/security/20-code-execution-isolation-quiz.md)
21. [Alcance de las garantías del aislamiento de VM verificado formalmente](./security/21-verified-vm-isolation.md) | [Cuestionario](./quizzes/security/21-verified-vm-isolation-quiz.md)
22. [Identidad de cargas de trabajo de EKS: emisión, control de acceso y autenticación de API externas](./security/22-eks-workload-identity-for-agents.md) | [Cuestionario](./quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
23. [Criterios para la aprobación automática de cambios en políticas de IAM](./security/23-iam-policy-auto-approval.md) | [Cuestionario](./quizzes/security/23-iam-policy-auto-approval-quiz.md)
24. [Inventario y administración de la propiedad de agentes de IA](./security/24-ai-agent-inventory.md) | [Cuestionario](./quizzes/security/24-ai-agent-inventory-quiz.md)
25. [Priorización de parches de vulnerabilidades con CVSS, EPSS y KEV](./security/25-patch-prioritization.md) | [Cuestionario](./quizzes/security/25-patch-prioritization-quiz.md)
26. [Bloqueo y detección de la exfiltración de datos mediante consultas DNS](./security/26-dns-exfiltration-firewall.md) | [Cuestionario](./quizzes/security/26-dns-exfiltration-firewall-quiz.md)
27. [Bloqueo de la suplantación de SNI mediante la validación de IP resuelta por Route 53](./security/27-sni-egress-control.md) | [Cuestionario](./quizzes/security/27-sni-egress-control-quiz.md)
28. [De la detección a la alerta en GuardDuty: latencia, agregación y comprobaciones de brechas](./security/28-guardduty-detection-alerting.md) | [Cuestionario](./quizzes/security/28-guardduty-detection-alerting-quiz.md)
29. [Verificación de TLS poscuántico en ALB y API de AWS](./security/29-post-quantum-tls-alb.md) | [Cuestionario](./quizzes/security/29-post-quantum-tls-alb-quiz.md)
30. [Bloqueo del acceso de Pods a las credenciales de nodos y revocación de sesiones](./security/30-node-credential-exposure-response.md) | [Cuestionario](./quizzes/security/30-node-credential-exposure-response-quiz.md)

### GitOps
1. [Descripción general de GitOps](./gitops/README.md)
2. **ArgoCD**
   - [Introducción a ArgoCD](./gitops/argocd/README.md) | [Cuestionario](./quizzes/gitops/01-argocd-quiz.md)
   - [Instalación](./gitops/argocd/01-installation.md) | [Cuestionario](./quizzes/gitops/argocd/01-installation-quiz.md)
   - [Aplicaciones](./gitops/argocd/02-applications.md) | [Cuestionario](./quizzes/gitops/argocd/02-applications-quiz.md)
   - [Estrategias de sincronización](./gitops/argocd/03-sync-strategies.md) | [Cuestionario](./quizzes/gitops/argocd/03-sync-strategies-quiz.md)
   - [ApplicationSets](./gitops/argocd/04-applicationsets.md) | [Cuestionario](./quizzes/gitops/argocd/04-applicationsets-quiz.md)
   - [Administración del tráfico](./gitops/argocd/05-traffic-management.md) | [Cuestionario](./quizzes/gitops/argocd/05-traffic-management-quiz.md)
   - [Proyectos y RBAC](./gitops/argocd/06-projects-rbac.md) | [Cuestionario](./quizzes/gitops/argocd/06-projects-rbac-quiz.md)
   - [Seguridad](./gitops/argocd/07-security.md) | [Cuestionario](./quizzes/gitops/argocd/07-security-quiz.md)
   - [Notificaciones](./gitops/argocd/08-notifications.md) | [Cuestionario](./quizzes/gitops/argocd/08-notifications-quiz.md)
   - [Prácticas recomendadas](./gitops/argocd/09-best-practices.md) | [Cuestionario](./quizzes/gitops/argocd/09-best-practices-quiz.md)
   - [Análisis detallado de experimentos de Rollouts](./gitops/argocd/10-rollouts-experiment.md) | [Cuestionario](./quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)
3. [FluxCD](./gitops/02-fluxcd.md) | [Cuestionario](./quizzes/gitops/02-fluxcd-quiz.md)
4. [Comparación de herramientas GitOps](./gitops/03-gitops-comparison.md) | [Cuestionario](./quizzes/gitops/03-gitops-comparison-quiz.md)
5. [Entrega progresiva con Flagger](./gitops/04-flagger.md) | [Cuestionario](./quizzes/gitops/04-flagger-quiz.md)
6. [Feature flags y OpenFeature](./gitops/05-feature-flags.md) | [Cuestionario](./quizzes/gitops/05-feature-flags-quiz.md)

### Gobernanza de la nube empresarial
1. [Descripción general de la gobernanza](./governance/00-governance-overview.md) | [Cuestionario](./quizzes/governance/00-governance-overview-quiz.md)
2. [Landing Zone, OU y control organizativo](./governance/01-landing-zone-and-ou.md) | [Cuestionario](./quizzes/governance/01-landing-zone-and-ou-quiz.md)
3. [Estructura de cuentas y límites de IAM](./governance/02-account-and-iam.md) | [Cuestionario](./quizzes/governance/02-account-and-iam-quiz.md)
4. [Arquitectura de EKS con varias cuentas y varios clústeres](./governance/03-eks-multi-account-multi-cluster.md) | [Cuestionario](./quizzes/governance/03-eks-multi-account-multi-cluster-quiz.md)
5. [VPC compartida y conectividad](./governance/04-shared-vpc-and-connectivity.md) | [Cuestionario](./quizzes/governance/04-shared-vpc-and-connectivity-quiz.md)
6. [Límites de datos y seguridad](./governance/05-data-security-boundaries.md) | [Cuestionario](./quizzes/governance/05-data-security-boundaries-quiz.md)
7. [Marco de decisión y diseño de PoC](./governance/06-decision-framework-and-poc.md) | [Cuestionario](./quizzes/governance/06-decision-framework-and-poc-quiz.md)

### Ingeniería de plataformas
0. [Descripción general de la ingeniería de plataformas](./platform-engineering/00-platform-engineering-overview.md) | [Cuestionario](./quizzes/platform-engineering/00-platform-engineering-overview-quiz.md)
1. [Helm](./platform-engineering/01-helm.md) | [Cuestionario](./quizzes/platform-engineering/01-helm-quiz.md)
2. [AWS Controllers for Kubernetes (ACK)](./platform-engineering/02-ack.md) | [Cuestionario](./quizzes/platform-engineering/02-ack-quiz.md)
3. [Kubernetes Resource Operator (KRO)](./platform-engineering/03-kro.md) | [Cuestionario](./quizzes/platform-engineering/03-kro-quiz.md)
4. [Mecanismos de extensión de Kubernetes](./platform-engineering/04-kubernetes-extensions.md) | [Cuestionario](./quizzes/platform-engineering/04-kubernetes-extensions-quiz.md)
5. [ExampleCorp: ejemplo de integración de ACK + KRO](./platform-engineering/05-example-corp-app.md)
6. [Backstage IDP](./platform-engineering/06-backstage-idp.md) | [Cuestionario](./quizzes/platform-engineering/06-backstage-idp-quiz.md)
7. [Crossplane](./platform-engineering/07-crossplane.md) | [Cuestionario](./quizzes/platform-engineering/07-crossplane-quiz.md)
8. [vCluster](./platform-engineering/08-vcluster.md) | [Cuestionario](./quizzes/platform-engineering/08-vcluster-quiz.md)

### Registro de contenedores
1. [Descripción general de los registros de contenedores](./container-registry/README.md)
2. [Docker Hub](./container-registry/01-docker-hub.md) | [Cuestionario](./quizzes/container-registry/01-docker-hub-quiz.md)
3. [Amazon ECR](./container-registry/02-amazon-ecr.md) | [Cuestionario](./quizzes/container-registry/02-amazon-ecr-quiz.md)
4. [Harbor](./container-registry/03-harbor.md) | [Cuestionario](./quizzes/container-registry/03-harbor-quiz.md)
5. [Prácticas recomendadas para registros de contenedores](./container-registry/04-best-practices.md) | [Cuestionario](./quizzes/container-registry/04-best-practices-quiz.md)

### Observabilidad
1. [Descripción general de la observabilidad](./observability/README.md)
2. **Métricas**
   - [Descripción general de las métricas](./observability/metrics/README.md) | [Cuestionario](./quizzes/observability/metrics/00-metrics-overview-quiz.md)
   - [Prometheus](./observability/metrics/01-prometheus.md) | [Cuestionario](./quizzes/observability/metrics/01-prometheus-quiz.md)
   - [VictoriaMetrics](./observability/metrics/02-victoriametrics.md) | [Cuestionario](./quizzes/observability/metrics/02-victoriametrics-quiz.md)
   - [Grafana Mimir](./observability/metrics/03-mimir.md) | [Cuestionario](./quizzes/observability/metrics/03-mimir-quiz.md)
   - [Métricas de CloudWatch](./observability/metrics/04-cloudwatch-metrics.md) | [Cuestionario](./quizzes/observability/metrics/04-cloudwatch-metrics-quiz.md)
   - [Datadog](./observability/metrics/05-datadog.md) | [Cuestionario](./quizzes/observability/metrics/05-datadog-quiz.md)
3. **Registro**
   - [Descripción general del registro](./observability/logging/README.md) | [Cuestionario](./quizzes/observability/logging/README-quiz.md)
   - [Grafana Loki](./observability/logging/01-loki.md) | [Cuestionario](./quizzes/observability/logging/01-loki-quiz.md)
   - [OpenSearch](./observability/logging/02-opensearch.md) | [Cuestionario](./quizzes/observability/logging/02-opensearch-quiz.md)
   - [Registros de CloudWatch](./observability/logging/03-cloudwatch-logs.md) | [Cuestionario](./quizzes/observability/logging/03-cloudwatch-logs-quiz.md)
   - [ClickHouse](./observability/logging/04-clickhouse.md) | [Cuestionario](./quizzes/observability/logging/04-clickhouse-quiz.md)
   - [Recolectores de registros](./observability/logging/05-collectors.md) | [Cuestionario](./quizzes/observability/logging/05-collectors-quiz.md)
4. **Trazas**
   - [Descripción general de las trazas](./observability/tracing/README.md)
   - [Grafana Tempo](./observability/tracing/01-tempo.md) | [Cuestionario](./quizzes/observability/tracing/01-tempo-quiz.md)
   - [AWS X-Ray](./observability/tracing/02-xray.md) | [Cuestionario](./quizzes/observability/tracing/02-xray-quiz.md)
   - [OpenTelemetry](./observability/tracing/03-opentelemetry.md) | [Cuestionario](./quizzes/observability/tracing/03-opentelemetry-quiz.md)
   - [Dynatrace](./observability/tracing/04-dynatrace.md) | [Cuestionario](./quizzes/observability/tracing/04-dynatrace-quiz.md)
5. **Alertas**
   - [Descripción general de las alertas](./observability/alerting/README.md)
   - [Alertmanager](./observability/alerting/01-alertmanager.md) | [Cuestionario](./quizzes/observability/alerting/01-alertmanager-quiz.md)
   - [Alarmas de CloudWatch](./observability/alerting/02-cloudwatch-alarms.md) | [Cuestionario](./quizzes/observability/alerting/02-cloudwatch-alarms-quiz.md)
   - [Grafana OnCall](./observability/alerting/03-grafana-oncall.md) | [Cuestionario](./quizzes/observability/alerting/03-grafana-oncall-quiz.md)
6. [Grafana](./observability/grafana/README.md) | [Cuestionario](./quizzes/observability/grafana/grafana-quiz.md)
7. [Guía de optimización de la observabilidad](./observability/09-observability-optimization.md) | [Cuestionario](./quizzes/observability/09-observability-optimization-quiz.md)

### Guía de operaciones
1. [Configuración de la infraestructura](./ops/01-infrastructure-setup.md) | [Cuestionario](./quizzes/ops/01-infrastructure-setup-quiz.md)
2. [Infraestructura avanzada](./ops/02-infrastructure-advanced.md) | [Cuestionario](./quizzes/ops/02-infrastructure-advanced-quiz.md)
3. [Canalizaciones de CI](./ops/03-ci-pipelines.md) | [Cuestionario](./quizzes/ops/03-ci-pipelines-quiz.md)
4. [GitOps para varios clústeres](./ops/04-gitops-multi-cluster.md) | [Cuestionario](./quizzes/ops/04-gitops-multi-cluster-quiz.md)
5. [Automatización de GitOps](./ops/05-gitops-automation.md) | [Cuestionario](./quizzes/ops/05-gitops-automation-quiz.md)
6. [Estrategias de escalado](./ops/06-scaling-strategies.md) | [Cuestionario](./quizzes/ops/06-scaling-strategies-quiz.md)
7. [Alertas de observabilidad](./ops/07-observability-alerts.md) | [Cuestionario](./quizzes/ops/07-observability-alerts-quiz.md)
8. [Análisis de observabilidad](./ops/08-observability-analysis.md) | [Cuestionario](./quizzes/ops/08-observability-analysis-quiz.md)
9. [Pila de observabilidad](./ops/09-observability-stack.md) | [Cuestionario](./quizzes/ops/09-observability-stack-quiz.md)
10. [Optimización de recursos](./ops/10-resource-optimization.md) | [Cuestionario](./quizzes/ops/10-resource-optimization-quiz.md)
11. [Operaciones de actualización](./ops/11-upgrade-operations.md) | [Cuestionario](./quizzes/ops/11-upgrade-operations-quiz.md)
12. [Guía operativa para planificar la capacidad de eventos](./ops/12-event-capacity-planning.md) | [Cuestionario](./quizzes/ops/12-event-capacity-planning-quiz.md)
13. [Plataforma de visibilidad de costos de FinOps](./ops/13-finops-cost-platform.md) | [Cuestionario](./quizzes/ops/13-finops-cost-platform-quiz.md)
14. [Tekton Pipelines](./ops/14-tekton-pipelines.md) | [Cuestionario](./quizzes/ops/14-tekton-pipelines-quiz.md)
15. [Operaciones de clústeres zonales](./ops/15-zonal-operations-guide.md) | [Cuestionario](./quizzes/ops/15-zonal-operations-guide-quiz.md)
16. [Guía operativa de solución de problemas](./ops/16-troubleshooting-playbook.md) | [Cuestionario](./quizzes/ops/16-troubleshooting-playbook-quiz.md)
17. [Experimentos de Spot en producción de EKS y evaluación de resultados](./ops/17-spot-production-experiments.md) | [Cuestionario](./quizzes/ops/17-spot-production-experiments-quiz.md)

## Guías de laboratorio

Ofrecemos guías de laboratorios prácticos para practicar en entornos reales después de aprender la teoría.

- [Lista de guías de laboratorio](./labs/README.md)
- Fundamentos: fundamentos de Linux, operaciones de Linux y laboratorios de contenedores
- Núcleo: laboratorios de Pod, Service, almacenamiento y ConfigMap
- EKS: laboratorio de creación de clústeres

### Laboratorios integrales de observabilidad
1. [Introducción a la serie de laboratorios](./labs/observability/README.md)
2. [Parte 1: Configuración de la infraestructura](./labs/observability/01-infrastructure-setup-lab.md) | [Cuestionario](./quizzes/observability/labs/01-infrastructure-setup-quiz.md)
3. [Parte 2: Pila de observabilidad](./labs/observability/02-observability-stack-lab.md) | [Cuestionario](./quizzes/observability/labs/02-observability-stack-quiz.md)
4. [Parte 3: Implementación de MSA y canary](./labs/observability/03-msa-deployment-lab.md) | [Cuestionario](./quizzes/observability/labs/03-msa-deployment-quiz.md)
5. [Parte 4: Pruebas de carga y escalado automático](./labs/observability/04-load-testing-scaling-lab.md) | [Cuestionario](./quizzes/observability/labs/04-load-testing-scaling-quiz.md)
6. [Parte 5: Alertas y AIOps](./labs/observability/05-alerting-aiops-lab.md) | [Cuestionario](./quizzes/observability/labs/05-alerting-aiops-quiz.md)
7. [Parte 6: Análisis de trazas distribuidas](./labs/observability/06-distributed-tracing-lab.md) | [Cuestionario](./quizzes/observability/labs/06-distributed-tracing-quiz.md)

## Guía de aprendizaje

### Ruta de aprendizaje para principiantes
1. Estudia en este orden: **Linux y contenedores** -> **Conceptos básicos de Kubernetes** -> **Amazon EKS**
2. Después de leer cada capítulo, responde el cuestionario correspondiente para comprobar tu comprensión
3. Ejecuta comandos y ejemplos de código en un entorno de práctica

### Ruta de aprendizaje para usuarios avanzados
1. Estudia en este orden: **Amazon EKS** -> **IA/ML** -> **Service Mesh** -> **Seguridad y políticas**
2. Profundiza en redes con la sección de **Cilium**
3. Céntrate en herramientas o tecnologías específicas para estudiarlas en profundidad

### Cómo usar los cuestionarios
- Haz clic en el enlace del cuestionario al final de cada documento para comprobar lo que has aprendido
- Intenta responder antes de mostrar las respuestas desplegables
- Consulta el documento correspondiente si respondiste mal alguna pregunta

## Contribuciones

Si quieres contribuir a este proyecto:
1. Envía un issue cuando encuentres errores tipográficos o de contenido
2. Sugiere nuevos temas o mejoras
3. Sugiere adiciones o mejoras a las preguntas de los cuestionarios

## Licencia

Este material de formación se puede usar gratuitamente con fines de aprendizaje.
