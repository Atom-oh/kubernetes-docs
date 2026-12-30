# Cargas de trabajo de IA/ML

> **Base de revisión**: GPU Operator 26.7.3 / NVIDIA device plugin 0.20.2 / FSx CSI 1.11.0
> **Última actualización**: 19 de diciembre de 2026

Kubernetes es una plataforma potente para ejecutar cargas de trabajo de IA/ML. En este capítulo, aprenderemos a ejecutar cargas de trabajo de IA/ML en EKS y exploraremos las prácticas recomendadas.

## Características de las cargas de trabajo de IA/ML

Las cargas de trabajo de IA/ML tienen características diferentes de las cargas de trabajo de aplicaciones típicas:

![Las etapas de las cargas de trabajo de IA/ML tienen distintos requisitos de GPU, CPU, memoria y red.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-0.html)

1. **Uso intensivo de recursos**: requieren importantes recursos informáticos, incluidas GPU, CPU de alto rendimiento y grandes cantidades de memoria.
2. **Uso intensivo de datos**: requieren acceso rápido a grandes conjuntos de datos.
3. **Procesamiento distribuido**: requieren procesamiento distribuido entre varios nodos para el entrenamiento de modelos a gran escala.
4. **Diversidad de cargas de trabajo**: incluyen varios tipos de cargas de trabajo, como entrenamiento, inferencia y preprocesamiento de datos.

## Distinciones para el diseño de IA/ML

Verifique la compatibilidad con el framework, la imagen, el dispositivo y la versión de Kubernetes seleccionados:

### 1. Implementación de modelos de lenguaje grandes (LLM)

Los modelos de lenguaje grandes (LLM) han sido una de las tecnologías más destacadas de la IA en los últimos años. Consideraciones clave para implementar LLM de forma eficiente en Kubernetes:

- **Fragmentación del modelo**: distribuir modelos grandes entre varias GPU
- **Selección de precisión**: distinguir los cálculos FP16/BF16 de la cuantización INT8/INT4 y validar la precisión y la compatibilidad con los dispositivos
- **Optimización de la inferencia**: mejorar el rendimiento de la inferencia con vLLM, TensorRT, ONNX Runtime, etc.
- **Estrategia de escalado**: aumentar el rendimiento mediante el escalado horizontal

### 2. Frameworks de orquestación de IA

Frameworks de orquestación especializados para administrar cargas de trabajo de IA/ML en Kubernetes:

- **Kubeflow**: plataforma integral para flujos de trabajo de aprendizaje automático
- **Ray en Kubernetes**: framework de computación distribuida
- **KServe**: administración de inferencia con Knative/Standard y otras opciones
- **Seldon Core**: servicio y supervisión de modelos

### 3. Uso compartido y optimización de GPU

Tecnologías para aprovechar los recursos de GPU de forma eficiente:

- **MIG (Multi-Instance GPU)**: partición de GPU NVIDIA A100/H100
- **Enfoques de uso compartido**: MPS y el fraccionamiento temporal difieren entre sí y de MIG en cuanto al aislamiento y la compatibilidad
- **Asignación dinámica**: asignación dinámica de recursos de GPU según sea necesario
- **GPU Operator**: automatización de la administración de GPU en Kubernetes

### 4. Integración de MLOps y GitOps

Aplicación de los principios de DevOps para administrar el ciclo de vida de IA/ML:

- **Control de versiones de modelos**: versionado de modelos integrado con Git
- **Pipelines de CI/CD**: automatización del entrenamiento y la implementación de modelos
- **Pruebas A/B y despliegues canary**: la comparación experimental y el despliegue gradual tienen objetivos y métricas diferentes
- **Supervisión y ciclos de retroalimentación**: supervisión del rendimiento de los modelos y reentrenamiento

### 5. Integración de bases de datos vectoriales

Integración de bases de datos vectoriales para embeddings y búsqueda semántica:

- **Pinecone**: búsqueda vectorial administrada
- **Milvus**: base de datos vectorial de código abierto
- **Faiss**: biblioteca de Facebook AI para la búsqueda eficiente de similitudes
- **OpenSearch**: motor de búsqueda con capacidades de búsqueda vectorial

La inferencia por lotes y la inferencia en línea tienen distintos objetivos de latencia y rendimiento.

## Configuración de la infraestructura de IA/ML en EKS

![Nodos de EKS ilustrativos con almacenamiento, redes e integraciones de AWS configurados explícitamente.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-1.html)

### Selección del tipo de nodo

Estos son ejemplos de capacidad, no un catálogo exhaustivo y actualizado ni una clasificación. Compruebe la disponibilidad regional, las cuotas, la arquitectura de CPU, la memoria de GPU y la compatibilidad del software:

1. **Instancias con GPU**:
   - p4d.24xlarge: 8 GPU NVIDIA A100, 320GB de memoria de GPU
   - p3.16xlarge: 8 GPU NVIDIA V100, 128GB de memoria de GPU
   - g5.xlarge~g5.48xlarge: GPU NVIDIA A10G, hasta 8 GPU
   - g4dn.12xlarge: 4 GPU T4; g4dn.16xlarge: 1 GPU T4 (el tamaño y la cantidad de GPU no aumentan de forma monotónica)

2. **Instancias optimizadas para CPU**:
   - c6i.32xlarge: 128 vCPU, 256GB de memoria
   - c7g.16xlarge: 64 vCPU (AWS Graviton3), 128GB de memoria

3. **Instancias optimizadas para memoria**:
   - r6i.32xlarge: 128 vCPU, 1024GB de memoria
   - x2gd.16xlarge: 64 vCPU, 1024GB de memoria

4. **Instancias Inferentia**:
   - inf1.24xlarge: 16 chips AWS Inferentia, 96 vCPU, 192GB de memoria

5. **Instancias Trainium**:
   - trn1.32xlarge: 16 chips AWS Trainium, 128 vCPU, 512GB de memoria

### Configuración de almacenamiento

Las cargas de trabajo de IA/ML requieren almacenamiento de alto rendimiento:

1. **Amazon EBS**:
   - gp3: almacenamiento SSD de uso general predeterminado
   - io2: almacenamiento SSD de alto rendimiento
   - st1: almacenamiento HDD optimizado para el rendimiento

2. **Amazon EFS**:
   - Útil cuando varios nodos necesitan acceder a datos compartidos
   - Modo de rendimiento: se recomienda General Purpose; la opción anterior Max I/O no es compatible con el rendimiento Elastic
   - Modos de rendimiento: Elastic, Provisioned y Bursting; compare las necesidades de la carga de trabajo, los precios y los límites

3. **Amazon FSx for Lustre**:
   - Sistema de archivos paralelo de alto rendimiento
   - Proporciona acceso rápido a grandes conjuntos de datos
   - Simplifica la importación y exportación de datos mediante la integración con S3

4. **Amazon S3**:
   - Almacena grandes conjuntos de datos
   - Almacena datos de entrenamiento y artefactos de modelos

### Configuración de redes

Configuración de redes para el entrenamiento distribuido:

1. **Grupos de ubicación de clúster**:
   - Minimizan la latencia entre nodos
   - Ubican los nodos en la misma zona de disponibilidad

2. **Redes mejoradas**:
   - Elastic Network Adapter (ENA)
   - ENA Express
   - Elastic Fabric Adapter (EFA)

3. **Configuración de VPC CNI**:
   - Administración de direcciones IP para implementaciones de pods a gran escala
   - Configuración de un rango secundario de direcciones IP

## Implementación de cargas de trabajo de IA/ML

![Capas de GPU proporcionadas por la AMI, capacidades administradas por el operador y componentes de entrenamiento y servicio.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-2.html)

### NVIDIA GPU Operator y asignación de dispositivos

Las AMI de EKS AL2023 NVIDIA ya incluyen los controladores y Container Toolkit, por lo que debe deshabilitar su instalación mediante GPU Operator. No incluyen el complemento de dispositivo ni el controlador DRA, cuya configuración es necesaria. Las AMI Bottlerocket NVIDIA incluyen el complemento de dispositivo. Evite instalar propietarios duplicados.

Este comando **renderiza localmente** el chart de Operator revisado. Inspeccione ClusterPolicy/RBAC y los requisitos reales de instalación antes del despliegue.

```bash
# AL2023 NVIDIA AMI profile: host driver/toolkit are already installed.
helm repo add nvidia https://helm.ngc.nvidia.com/nvidia
helm repo update nvidia
helm template gpu-operator nvidia/gpu-operator \
  --version v26.7.3 --namespace gpu-operator \
  --set driver.enabled=false --set toolkit.enabled=false \
  > gpu-operator.rendered.yaml
```

El recurso extendido de NVIDIA es `nvidia.com/gpu`. Los límites enteros implican una solicitud del mismo valor; si se especifican ambos, deben coincidir. `0.5` no es una asignación válida de GPU. Esta imagen CUDA 12.8 es ilustrativa; verifique la compatibilidad con el controlador del host y la arquitectura, y fije el digest de la imagen antes del despliegue. En esta revisión no se ejecutó ninguna carga de trabajo en GPU.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-allocation-check
spec:
  restartPolicy: Never
  containers:
    - name: check
      image: nvidia/cuda:12.8.1-base-ubuntu22.04
      command: ["nvidia-smi", "-L"]
      resources:
        requests:
          cpu: "100m"
          memory: 128Mi
        limits:
          memory: 256Mi
          nvidia.com/gpu: 1
```

### Kubeflow y entrenamiento distribuido

Use la [guía de instalación 26.03.1](kubeflow/01-architecture-installation.md) fijada para las dependencias, la identidad y el almacenamiento, en lugar de una instalación de una línea desde la rama master. El proyecto de servicio de modelos es KServe; KFServing es su nombre histórico.

La ejecución distribuida puede usar [Trainer](kubeflow/05-training-operator.md), TFJob/PyTorchJob heredados o el MPI Operator independiente. Distinga la API de MPI Operator de Training Operator heredado según las CRD/versión instaladas. Los controladores de trabajos crean Pods; un lanzador MPI o torchrun inicia los procesos.

Un único Pod no puede satisfacer torchrun --nnodes=2, y un nombre DNS de Pod inventado no proporciona un punto de encuentro. Proporcione el código o la imagen de entrenamiento reales, la cantidad de workers, el Service/DNS, los rangos y el backend, la fragmentación de datos y el comportamiento de checkpoints, tiempos de espera e reintentos. La planificación por grupos requiere compatibilidad independiente de políticas y del planificador.

![La creación de Pods y el lanzamiento de procesos son independientes de la comunicación mediante NCCL, AWS OFI NCCL, libfabric y EFA, y de la exportación de checkpoints configurada.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-3.png)

[🔍 Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-3.html)

Para usar NCCL sobre EFA, la ruta es AWS OFI NCCL plugin → libfabric → EFA. MPI puede iniciar procesos sin ser la capa de transporte obligatoria de NCCL. Verifique ENA/EFA, GPUDirect, los grupos de seguridad, la AMI y las bibliotecas por separado. Multus/SR-IOV o los montajes de hostPath de dispositivos por sí solos no configuran EFA/GPUDirect en EKS.

### Servicio de modelos

Compruebe el modo Knative/Standard de [KServe](kubeflow/06-kserve.md), el runtime y el formato del modelo, el acceso a URI, el protocolo y la configuración del dispositivo GPU. Una solicitud de GPU por sí sola no habilita la inferencia en GPU. Triton también necesita un repositorio de modelos, configuración de backend y validación de disponibilidad.

TorchServe no anuncia mantenimiento activo ni correcciones de seguridad previstas, por lo que no es una opción predeterminada mantenida para nuevas implementaciones. No publique juntos los puertos de inferencia, administración y métricas mediante un LoadBalancer sin autenticación. Configure un ingreso autenticado y el acceso interno de administración adecuado.

![Rutas de solicitudes autenticadas, acceso a modelos e imágenes y ajustes independientes de réplicas y recursos.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-4.png)

[🔍 Diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-4.html)

## Optimización de cargas de trabajo de IA/ML

![La optimización de GPU, entrenamiento, almacenamiento y costos requiere mediciones con cargas de trabajo reales.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-5.html)

### Uso compartido de GPU y memoria

El fraccionamiento temporal expone el acceso compartido a la GPU sin aislamiento de memoria ni de fallos, y sin garantías de rendimiento proporcional. MPS usa un daemon de control independiente; la documentación revisada del complemento indica que la compatibilidad es experimental y excluye los dispositivos con MIG habilitado. Un RuntimeClass junto con un Pod MPS privilegiado no configura el uso compartido en todo el nodo.

Esta es una configuración independiente del complemento de dispositivo. Si GPU Operator administra el complemento, use en su lugar la ruta de configuración de ese propietario.

```yaml
# device-plugin-sharing.yaml: NVIDIA device plugin configuration, not a Pod.
version: v1
sharing:
  timeSlicing:
    renameByDefault: true
    failRequestsGreaterThanOne: true
    resources:
      - name: nvidia.com/gpu
        replicas: 2
```

```bash
# Alternative to an operator-owned plugin; do not install a second owner.
helm repo add nvdp https://nvidia.github.io/k8s-device-plugin
helm repo update nvdp
helm template nvdp nvdp/nvidia-device-plugin \
  --version 0.20.2 --namespace nvidia-device-plugin \
  --set config.default=shared \
  --set-file config.map.shared=device-plugin-sharing.yaml \
  > device-plugin.rendered.yaml
```

Esto expone nvidia.com/gpu.shared; los Pods solicitan un valor entero de uno para ese recurso. replicas=2 no garantiza la mitad de la memoria de GPU. Verifique los nodos seleccionados, la asignación y la contención en hardware GPU real.

### Ubicación y topología

Las anotaciones de zona/región no controlan la ubicación de los Pods. Use nodeSelector/affinity con las etiquetas reales de los nodos; los selectores de antiafinidad/distribución también deben coincidir con las etiquetas de los Pods. Sustituya a continuación la AZ por la real. La ubicación en la misma AZ, la distribución entre nodos y la admisión por grupos son restricciones distintas.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: placement-check
  labels:
    app: placement-check
spec:
  restartPolicy: Never
  nodeSelector:
    topology.kubernetes.io/zone: us-west-2a
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: placement-check
            topologyKey: kubernetes.io/hostname
  containers:
    - name: check
      image: python:3.12-slim
      command: ["python", "-c", "print('placement check')"]
      resources:
        requests:
          cpu: "100m"
          memory: 64Mi
        limits:
          cpu: "1"
          memory: 128Mi
```

### Almacenamiento y almacenamiento en caché

El aprovisionamiento estático de FSx CSI conecta un **sistema de archivos existente** mediante PV/PVC. Sustituya el ID del sistema de archivos, el DNS, el nombre del punto de montaje, la capacidad y el espacio de nombres por valores reales. Retain evita la eliminación automática del sistema de archivos; los cargos continúan hasta que se limpie por separado.

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: ml-fsx-existing
spec:
  capacity:
    storage: 1200Gi
  volumeMode: Filesystem
  accessModes: [ReadWriteMany]
  storageClassName: ""
  persistentVolumeReclaimPolicy: Retain
  mountOptions: [flock]
  csi:
    driver: fsx.csi.aws.com
    volumeHandle: fs-0123456789abcdef0
    volumeAttributes:
      dnsname: fs-0123456789abcdef0.fsx.us-west-2.amazonaws.com
      mountname: replace-with-actual-mount-name
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ml-dataset
  namespace: ml-workloads
spec:
  accessModes: [ReadWriteMany]
  storageClassName: ""
  volumeName: ml-fsx-existing
  resources:
    requests:
      storage: 1200Gi
```

El aprovisionamiento dinámico crea un sistema de archivos a partir de un StorageClass/PVC. No incluya la configuración estática de volumeHandle/DNS en el StorageClass ni la mezcle con un recurso fsx.aws.k8s.io/Lustre no definido. Use el [ejemplo de aprovisionamiento dinámico del controlador](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0/examples/kubernetes/dynamic_provisioning) y compruebe las reglas de rendimiento y copias de seguridad específicas del tipo de implementación; SCRATCH_2 no puede usar opciones exclusivas de almacenamiento persistente.

Un DaemonSet de workers de Alluxio por sí solo no constituye una implementación completa de caché. Diseñe los roles de master/worker, las rutas, la memoria, la red, la coherencia y la retención. Evalúe una ruta de prueba independiente en el PVC montado real; FIO sobre un /data no montado no mide el rendimiento de FSx.

## Supervisión y registro

![Métricas de Prometheus, notificaciones de Alertmanager, consultas de Grafana y salidas de registro de Fluent Bit configuradas.](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-6.html)

### Prometheus y Grafana

DCGM Exporter proporciona métricas de GPU, distintas de la capacidad asignable del complemento de dispositivo. Evite duplicar un exporter administrado por un operator con otro DaemonSet. No se necesita un montaje del socket de Docker en una configuración de containerd.

ServiceMonitor selecciona **las etiquetas de Service y los puertos con nombre**, no directamente las etiquetas de los Pods. Haga coincidir estos valores con el Service del exporter instalado y asegúrese también de que Prometheus seleccione el espacio de nombres y las etiquetas de ServiceMonitor.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: gpu-metrics
  namespace: monitoring
spec:
  namespaceSelector:
    matchNames: [gpu-operator]
  selector:
    matchLabels:
      app: nvidia-dcgm-exporter
  endpoints:
    - port: gpu-metrics
      interval: 15s
```

Observe la utilización, la memoria y los errores de GPU junto con las solicitudes, los errores y los histogramas de latencia de la aplicación. La precisión requiere una ruta de evaluación con datos de referencia; agregar réplicas no mejora la calidad del modelo. Sustituya el JSON antiguo de gráficos/Flot de Grafana por formatos actuales de series temporales/indicadores y UID reales de fuentes de datos, y después valide la importación.

### Recopilación de registros

El encuadre de registros CRI de containerd y el JSON de la aplicación son capas distintas. Configure el análisis de CRI y de varias líneas de Fluent Bit, las rutas, la base de datos de posiciones y la rotación, y el RBAC de metadatos de Kubernetes. No copie tipos de documento de Elasticsearch/OpenSearch retirados ni nombres de analizadores no definidos. Las integraciones con CloudWatch y otros destinos de salida necesitan complementos de imagen, IAM de la carga de trabajo y acceso a la red. Administre los payloads sensibles de los modelos y el crecimiento de los búferes de reintentos. Consulte la ruta de recopilación seleccionada en la [guía de observabilidad](../observability/README.md).

## Optimización de costos

### Spot y aprovisionamiento de nodos

Las interrupciones de Spot y la falta de capacidad requieren checkpoints externos, reintentos, idempotencia y validación del tiempo de recuperación. Use la configuración actual de NodePool/EC2NodeClass de la [guía de Karpenter](../autoscaling/02-karpenter.md), incluidas la revisión de la imagen/AMI, las taints/tolerations, los límites y la gestión de interrupciones. Mezclar grupos de nodos de CPU/GPU no es lo mismo que el producto EKS Hybrid Nodes.

### HPA y métricas

Use métricas de recursos de HPA para la CPU/memoria proporcionadas por metrics-server. La asignación de nvidia.com/gpu no es una métrica de recursos de utilización de GPU. Las señales de GPU/solicitudes requieren exporters y un adaptador de métricas personalizadas/externas.

Este ejemplo usa RPS expuesto **por espacio de nombres/Pod** mediante un adaptador. El Deployment de destino y el adaptador requieren instalaciones independientes; 100 RPS es un objetivo ilustrativo que debe calibrarse mediante mediciones. Asigne un único responsable del escalado en lugar de permitir que varios HPA/controladores de KEDA controlen la misma cantidad de réplicas.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inference-hpa
  namespace: ml-workloads
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inference-service
  minReplicas: 1
  maxReplicas: 10
  metrics:
    - type: Pods
      pods:
        metric:
          name: inference_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
```

Una agregación o agrupación de etiquetas incorrecta puede impedir que un adaptador devuelva valores por Pod. Los percentiles de histogramas o la precisión del modelo no son automáticamente señales proporcionales adecuadas para HPA. Mida conjuntamente la carga, la cola, la latencia, la utilización y el rendimiento alcanzado. Reducir la cantidad de Pods puede dejar cargos de EC2 hasta que finalice el nodo; la hora del día por sí sola no reduce las tarifas On-Demand.

### Acceso a datos y modelos

RBAC de Kubernetes controla el acceso a la API; los permisos de S3/KMS usan IAM de la carga de trabajo. Use almacenamiento de objetos, cifrado y credenciales basadas en archivos en lugar de Secrets grandes para modelos o claves de descifrado en variables de entorno. La codificación base64 de Secrets no es cifrado. En NetworkPolicy, namespaceSelector y podSelector dentro de un mismo peer se combinan con AND; las entradas separadas se combinan con OR. Permita también las direcciones reales del DNS, el almacenamiento y las métricas.

## Validación y referencias

Este capítulo se corrigió mediante el renderizado oficial de Helm de GPU Operator/device-plugin y la revisión de manifiestos y configuraciones. No se realizaron operaciones reales de GPU, creación o montaje de FSx, entrenamiento distribuido, servicio de modelos ni escalado automático. Valide las versiones de los componentes y los requisitos de los nodos en el entorno de destino.

- [AMI aceleradas de EKS](https://docs.aws.amazon.com/eks/latest/userguide/ml-eks-optimized-ami.html)
- [Planificación de GPU en Kubernetes](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/)
- [NVIDIA device plugin 0.20.2](https://github.com/NVIDIA/k8s-device-plugin/tree/v0.20.2)
- [FSx CSI 1.11.0](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0)
- [Modos de rendimiento de EFS](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
- [HPA de Kubernetes](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)

## Cuestionario

Para comprobar lo que aprendió en este capítulo, pruebe el [cuestionario del tema](../quizzes/ai-ml/03-ai-ml-workloads-quiz.md).
