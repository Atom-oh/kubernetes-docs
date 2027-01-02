# Guía de laboratorios


> **Última actualización**: 26 de diciembre de 2026

Esta sección ofrece guías prácticas de laboratorio para practicar Kubernetes y tecnologías relacionadas. Cada laboratorio incluye instrucciones paso a paso y métodos de verificación, que te permiten confirmar en un entorno real lo que aprendiste en teoría.

## Lista de laboratorios

| # | Laboratorio | Dificultad | Requisitos previos |
|---|-----|------------|---------------|
| 1 | [Laboratorio de fundamentos de Linux](basics/01-linux-basics-lab.md) | Principiante | Acceso a una terminal de Linux |
| 2 | [Laboratorio de habilidades avanzadas de Linux](basics/02-linux-advanced-lab.md) | Principiante | Haber completado los fundamentos de Linux |
| 3 | [Laboratorio de tecnología de contenedores](basics/03-container-technology-lab.md) | Principiante | Docker instalado |
| 4 | [Laboratorio de Pods y cargas de trabajo](core/02-pods-and-workloads-lab.md) | Principiante | kubectl, clúster de K8s |
| 5 | [Laboratorio de Services y redes](core/03-services-networking-lab.md) | Intermedio | kubectl, clúster de K8s |
| 6 | [Laboratorio de almacenamiento](core/04-storage-lab.md) | Intermedio | kubectl, clúster de K8s |
| 7 | [Laboratorio de ConfigMap y Secret](core/05-configuration-secrets-lab.md) | Principiante | kubectl, clúster de K8s |
| 8 | [Laboratorio de creación de clústeres de EKS](eks/01-eks-cluster-creation-lab.md) | Intermedio | AWS CLI, eksctl |
| 9 | [Observabilidad E2E: introducción a la serie](observability/README.md) | Avanzado | Entorno de AWS aprobado, Helm, Python |
| 10 | [Observabilidad E2E: configuración de la infraestructura](observability/01-infrastructure-setup-lab.md) | Intermedio | Introducción a la serie y red lista |
| 11 | [Observabilidad E2E: stack de observabilidad](observability/02-observability-stack-lab.md) | Avanzado | Parte 1 completada |
| 12 | [Observabilidad E2E: despliegue de MSA y canary](observability/03-msa-deployment-lab.md) | Avanzado | Parte 2 completada |
| 13 | [Observabilidad E2E: pruebas de carga y escalado automático](observability/04-load-testing-scaling-lab.md) | Intermedio | Parte 3 completada |
| 14 | [Observabilidad E2E: alertas y AIOps](observability/05-alerting-aiops-lab.md) | Avanzado | Parte 4 completada |
| 15 | [Observabilidad E2E: análisis de trazas distribuidas](observability/06-distributed-tracing-lab.md) | Avanzado | Parte 5 completada |
| 16 | [Laboratorio de migración de IAM para cargas de trabajo de EKS](security/17-eks-workload-identity-migration-lab.md) | Avanzado | Clúster de EKS existente, AWS CLI, kubectl, jq |
| 17 | [Laboratorio de actualización de volúmenes de ConfigMap y referencias a archivos](kernel/05-configmap-volume-file-reference-lab.md) | Intermedio | Docker, kind, kubectl |
| 18 | [Laboratorio de intercambio de claves SSH, clave de host y clave de usuario](networking/beginner/05-ssh-access-key-principles-lab.md) | Principiante | Docker |
| 19 | [Laboratorio de kernel instalado frente al kernel en ejecución](kernel/06-installed-vs-running-kernel-lab.md) | Principiante | Docker, kind, kubectl |
| 20 | [Laboratorio de listas de paquetes de imágenes y Pods](security/19-image-package-records-lab.md) | Intermedio | Docker, kind, kubectl, jq |
| 21 | [Laboratorio de inicio automático de systemd y origen de archivos](basics/07-systemd-autostart-file-origin-lab.md) | Principiante | Docker, kind, kubectl |

## Ruta de aprendizaje recomendada

1. **Laboratorios básicos** (1→2→3→18→21): Aprende sobre Linux y la tecnología de contenedores. El laboratorio 18 observa una conexión SSH entre dos contenedores, y el laboratorio 21 rastrea los servicios que se inician automáticamente y el origen de sus archivos dentro de un nodo de kind.
2. **Laboratorios principales** (4→19→7→17→5→6): Trabaja con recursos principales de Kubernetes. El laboratorio 19 examina el kernel que comparten los Pods y los nodos, y el laboratorio 17 analiza la actualización del volumen del laboratorio 7 mediante inodos y descriptores de archivos.
3. **Laboratorios de EKS** (8): Opera clústeres en un entorno real de nube.
4. **Laboratorios de observabilidad** (9→10→11→12→13→14→15): Crea y opera un stack de observabilidad de extremo a extremo.
5. **Laboratorios de seguridad** (20→16): El laboratorio 20 relaciona las imágenes que contienen un paquete con los Pods en ejecución en un clúster local de kind, y el laboratorio 16 traslada el IAM de las cargas de trabajo de EKS del rol del nodo a IRSA y Pod Identity.

## Configuración del entorno de laboratorio

### Entorno local (para laboratorios básicos y de contenedores)
- Terminal de Linux (WSL2, Terminal de macOS o Linux)
- Docker Desktop o Docker Engine

### Entorno de Kubernetes (para laboratorios principales)
Instala las herramientas correspondientes a la arquitectura de sistema operativo/CPU que uses y sigue los requisitos de clúster y versión de cada laboratorio. No instales sin cambios un binario para Linux AMD64 en macOS o ARM.

```bash
kubectl version --client
kubectl config current-context
```

### Entorno de AWS (para laboratorios de EKS)
- Cuenta de AWS y AWS CLI configurado
- eksctl instalado

## Consejos para los laboratorios

- Consulta primero los **Requisitos previos** de cada laboratorio.
- Después de ejecutar los comandos, compara el resultado con la **Salida esperada** para verificar que todo funcione correctamente.
- Usa las **pistas** si te quedas atascado.
- Al terminar el laboratorio, ejecuta siempre los comandos de la sección **Limpieza** para eliminar los recursos.
