# Karpenter

> **Versiones compatibles**: Karpenter 1.14 LTS (por ejemplo, 1.14.1); seleccione las versiones de Kubernetes/EKS usando las tablas de compatibilidad y de compatibilidad del proveedor.
> **Última actualización**: 14 de diciembre de 2026

## Tabla de contenido
- [Introducción](#introduction)
- [Arquitectura](#architecture)
- [Instalación y configuración](#installation-and-configuration)
- [NodePool](#nodepool)
- [Clases de nodo](#node-classes)
- [Gestión de interrupciones](#interruption-handling)
- [Integración](#integration)
- [Integración con Amazon EKS](#integration-with-amazon-eks)
- [Prácticas recomendadas](#best-practices)
- [Solución de problemas](#troubleshooting)
- [Conclusión](#conclusion)

## Introducción

Karpenter es un escalador automático de nodos de código abierto. Este capítulo utiliza su proveedor de AWS, que aprovisiona capacidad de EC2 para cargas de trabajo de Kubernetes compatibles. La disponibilidad y la eficiencia dependen de las restricciones, la capacidad de la nube, la inicialización de los nodos y el diseño de las aplicaciones.

### Ventajas principales de Karpenter

1. **Escalado adaptable**: inicia el aprovisionamiento en respuesta a la demanda de cargas de trabajo que no se pueden programar; no hay una garantía de latencia fija para que los nodos y las aplicaciones estén listos.
2. **Optimización de costos**: selección de los tipos de instancia más adecuados para las cargas de trabajo
3. **Configuración sencilla**: configuración fácil mediante API declarativas
4. **Diseño centrado en las cargas de trabajo**: aprovisionamiento de nodos basado en los requisitos de los Pod
5. **Integración con la nube**: aprovecha las capacidades del proveedor de nube
6. **Empaquetado eficiente**: optimiza la utilización de recursos
7. **Gestión flexible de nodos**: gestión del ciclo de vida de los nodos y gestión integrada de interrupciones

### Comparación con los escaladores automáticos existentes

| Característica | Karpenter | Cluster Autoscaler | Grupos de nodos administrados por el proveedor de nube |
|---------|-----------|-------------------|---------------------------|
| Velocidad de escalado | Depende de la programación, la capacidad de EC2 y la inicialización | Depende del escalado y la inicialización del grupo de nodos | Depende de la política de escalado, la capacidad y la inicialización |
| Selección del tipo de instancia | Dinámica | Basada en grupos de nodos | Basada en grupos de nodos |
| Eficiencia del empaquetado | Depende de las cargas de trabajo y las restricciones | Depende de las cargas de trabajo y los grupos de nodos | Depende del programador y del controlador de escalado |
| Complejidad de configuración | Baja | Media | Baja |
| Integración con la nube | Implementación específica del proveedor | Integraciones con varios proveedores de nube | Nativa del proveedor |
| Gestión de grupos de nodos | No es necesaria | Necesaria | Necesaria |
| Gestión de interrupciones | Gestión de eventos configurada y ciclo de vida de los nodos | Depende de la plataforma o integración | Gestión específica de la plataforma |

> **Nota**: EKS añadió compatibilidad con grupos de espera para Managed Node Groups el 8 de abril de 2026. Las instancias preinicializadas pueden reducir el trabajo de inicialización repetido; los modos Stopped y Running tienen distintos tiempos de transición y costos, y la reutilización al reducir la escala es opcional. Según AWS, la integración con Cluster Autoscaler no requiere configuración adicional. La reanudación, la disponibilidad de los nodos y el inicio de las aplicaciones siguen requiriendo tiempo. Esta es una función de EKS Managed Node Group/Auto Scaling, no un grupo administrado por Karpenter.

Probado en la práctica: [EKS Auto Mode vs. Karpenter 1.15: escalado horizontal, consolidación y deriva, además de interrupciones de Spot en Karpenter](https://blog.atomai.click/eks-automode-karpenter/) (en coreano).

## Arquitectura

Karpenter funciona como un controlador de Kubernetes: detecta los Pod que no se pueden programar y aprovisiona los nodos adecuados.

![Diagrama de arquitectura que muestra el controlador de Karpenter en un clúster de Kubernetes observando los Pod que no se pueden programar, usando los CRD NodePool y EC2NodeClass validados por CEL, y llamando a la API de Kubernetes y a la API de instancias del proveedor de nube para aprovisionar instancias de cómputo.](../.gitbook/assets/en-autoscaling-02-karpenter-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-0.html)

### Flujo de trabajo de Karpenter

El siguiente diagrama muestra cómo funciona Karpenter en un clúster de EKS:

![Diagrama de secuencia que muestra un Pod que no se puede programar llegando al controlador de Karpenter mediante la API de Kubernetes; Karpenter consulta la API de AWS EC2 y solicita un nodo; el nuevo nodo se registra y, finalmente, se programa el Pod.](../.gitbook/assets/en-autoscaling-02-karpenter-1.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-1.html)

### Componentes principales

1. **Controlador de Karpenter**: simula las necesidades de programación, crea NodeClaims y gestiona el ciclo de vida de los nodos; el programador de Kubernetes realiza la vinculación efectiva del Pod.
2. **Validación CEL de los CRD**: NodePool y EC2NodeClass se validan mediante reglas CEL en los CRD (los webhooks de admisión y conversión se eliminaron en Karpenter 1.1).
3. **CRD NodePool y NodeClaim**: NodePool define la política; un NodeClaim registra los requisitos y el ciclo de vida de un nodo aprovisionado individual.
4. **CRD EC2NodeClass**: define la configuración de los nodos que se van a aprovisionar.
5. **Integración con el proveedor de nube**: se integra con las API del proveedor de nube para gestionar los recursos de cómputo.

### Cómo funciona

1. El controlador de Karpenter detecta los Pod que no se pueden programar.
2. Analiza los requisitos del Pod (recursos, selectores de nodo, tolerancias, etc.).
3. Determina los tipos de nodo adecuados según la configuración de NodePool y EC2NodeClass.
4. Llama a la API del proveedor de nube para aprovisionar nodos.
5. El nodo se registra y queda listo; entonces, el programador de Kubernetes puede vincular los Pod que cumplan los requisitos. Karpenter no reemplaza a kube-scheduler.
6. La consolidación, la deriva, la expiración, la eliminación manual y las interrupciones de la nube tienen desencadenadores y medidas de protección distintos; no todos son eventos de interrupción de SQS.

## Instalación y configuración

Los bloques YAML que no incluyen apiVersion/kind son fragmentos de configuración para la especificación de NodePool o EC2NodeClass que se esté tratando; no son documentos independientes para aplicar con kubectl.

Estos son ejemplos de aprendizaje independientes para un clúster existente, no un paquete de implementación listo para producción. Los nombres de objeto repetidos representan alternativas. Antes de la instalación, prepare y verifique IAM/OIDC, el acceso de los nodos, las subredes y los grupos de seguridad aprobados, la capacidad de arranque y la cola de interrupciones. Todo el YAML usa nombres de ejemplo literales como `my-cluster`; kubectl no expande `${CLUSTER_NAME}` dentro de un archivo YAML guardado. La auditoría no aprovisionó recursos de AWS, no instaló Karpenter ni midió el escalado. Los comandos de instalación inicial fallan si esa versión ya está instalada; las instalaciones existentes deben seguir la guía de migración de CRD y actualización correspondiente a la versión.

### Requisitos previos

- Use una versión de Kubernetes compatible con su plataforma y con la matriz de Karpenter. La matriz publicada indica que las versiones mínimas de Karpenter son 1.6 para Kubernetes 1.34, 1.9 para 1.35 y 1.13 para 1.36; esto no significa que se mantengan todas las versiones menores antiguas de Karpenter. La matriz de v1.14 no incluye 1.37, y la matriz de v1.15 requiere Karpenter 1.15.x para Kubernetes 1.37. La disponibilidad y compatibilidad de las versiones de EKS deben verificarse por separado.
- kubectl configurado
- Credenciales y permisos del proveedor de nube
- Helm (opcional)

### Instalación en AWS EKS

#### 1. Configuración del rol y la política de IAM

Los comandos dan por sentado que ya existen un rol del controlador y un rol de nodo, y que el clúster utiliza autenticación de EKS basada en API (API o API_AND_CONFIG_MAP). En un clúster que solo usa CONFIG_MAP, verifique la asignación de nodos existente en aws-auth en lugar de usar list-access-entries; no cambie el modo de autenticación como paso incidental de configuración. El rol de nodo confía en EC2 y necesita permisos de nodo de trabajo y para extraer imágenes de ECR (por ejemplo, AmazonEKSWorkerNodePolicy y AmazonEC2ContainerRegistryPullOnly). Si es compatible, asigne una identidad propia a VPC CNI; los permisos de SSM son opcionales y requieren un agente configurado. AmazonEKSClusterPolicy no sustituye a la política del controlador de Karpenter.

```bash
# Set the existing cluster and Region; these commands only inspect AWS/Kubernetes.
export CLUSTER_NAME="my-cluster"
export AWS_REGION="us-west-2"
export KARPENTER_VERSION="1.14.1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
CLUSTER_ENDPOINT=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.endpoint --output text)
export ACCOUNT_ID CLUSTER_ENDPOINT
kubectl config current-context
aws iam get-role --role-name "KarpenterControllerRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws iam get-role --role-name "KarpenterNodeRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws eks list-access-entries --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME"
```

#### 2. Instalación con Helm

Use una sola vez el ejemplo de instalación inicial, después de preparar la cola mencionada y la capacidad de arranque. Para actualizar, revise la guía de migración de la versión correspondiente y actualice los CRD que correspondan (por ejemplo, mediante el chart karpenter-crd, que se administra por separado); una actualización del chart del controlador por sí sola, por lo general, no actualiza los CRD. Antes de migrar una instalación de CRD existente, verifique quién es su propietario.

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

#### 3. Verificación de la instalación

```bash
kubectl get deployments,pods -n karpenter
kubectl rollout status deployment/karpenter -n karpenter --timeout=180s
kubectl get nodepools,ec2nodeclasses,nodeclaims
```

Salida ilustrativa para las dos réplicas predeterminadas del controlador (no es una ejecución registrada en esta auditoría):
```
NAME                         READY   STATUS    RESTARTS   AGE
karpenter-<hash>-<id-1>      1/1     Running   0          1m
karpenter-<hash>-<id-2>      1/1     Running   0          1m
```

### Configuración básica de NodePool y EC2NodeClass

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
  limits:
    cpu: '1000'
    memory: 1000Gi
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  tags:
    karpenter.sh/discovery: my-cluster
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
```

## NodePool

NodePool es un recurso personalizado de Kubernetes que define cómo aprovisiona nodos Karpenter. Reemplaza al antiguo Provisioner.

### Configuración básica de NodePool

El taint especial que aparece a continuación exige intencionalmente una tolerancia coincidente en la carga de trabajo. startupTaints permanece vacío hasta que haya un inicializador verificado que elimine el taint configurado; inventar un taint de inicio sin asignarle un responsable puede dejar los nodos inutilizables. Los ejemplos de límites, inicialización e interrupciones son alternativas, no cambios acumulativos para un NodePool de producción en ejecución.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    metadata:
      labels:
        environment: training
        app: web
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
      taints:
      - key: example.com/special-taint
        value: 'true'
        effect: NoSchedule
      startupTaints: []
  limits:
    cpu: '1000'
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### Configuración de requisitos

Los requisitos se intersectan entre sí, con EC2NodeClass y con las restricciones de los Pod. Permitir amd64 y arm64 solo es útil si los tipos de instancia, las AMI y las imágenes de contenedor aptos son compatibles con ambas arquitecturas. Una lista de zonas y tipos de capacidad aptos no garantiza una distribución uniforme; para eso, use restricciones de topología de las cargas de trabajo.

Los requisitos definen las características de los nodos que Karpenter aprovisionará:

```yaml
template:
  spec:
    requirements:
    - key: karpenter.sh/capacity-type
      operator: In
      values:
      - on-demand
      - spot
    - key: kubernetes.io/arch
      operator: In
      values:
      - amd64
      - arm64
    - key: node.kubernetes.io/instance-type
      operator: In
      values:
      - m5.large
      - m5.xlarge
      - c5.large
      - m6g.large
      - c6g.large
    - key: topology.kubernetes.io/zone
      operator: In
      values:
      - us-west-2a
      - us-west-2b
      - us-west-2c
    - key: kubernetes.io/os
      operator: In
      values:
      - linux
```

### Configuración de límites

`spec.limits` restringe el total de recursos aprovisionados, pero el aprovisionamiento en paralelo utiliza comprobaciones de consistencia eventual y puede superar temporalmente un límite. No es un tope estricto de facturación. Las cantidades como cadenas evitan diferencias de tipo en las API y en GitOps.

```yaml
limits:
  cpu: '1000'
  memory: 1000Gi
  nvidia.com/gpu: '10'
```

### Seguimiento experimental de asignaciones de DRA (v1.13)

Karpenter v1.13 añadió el seguimiento de la asignación de dispositivos DRA en el núcleo. Esto no garantiza de forma general el aprovisionamiento de DRA en producción: el chart de AWS 1.14.1 establece `settings.ignoreDRARequests: true` de forma predeterminada, y el proyecto upstream indica que DRA aún no tiene el estado GA. Que se requiera Kubernetes 1.29 como mínimo no basta para demostrar la compatibilidad. Valide la API de recursos de Kubernetes concreta, el controlador DRA, ResourceClaims/ResourceSlices y la configuración de Karpenter; no trate las solicitudes DRA como intercambiables con el ejemplo de recurso extendido del complemento de dispositivos que aparece a continuación.

### Configuración de expiración de nodos

`expireAfter` define cuándo comienza el drenaje por expiración; no garantiza el tiempo que tardará en completarse el reemplazo. El `terminationGracePeriod` opcional que aparece a continuación establece un límite para el drenaje, pero puede forzar la eliminación de los Pod restantes, incluidos los bloqueados por PDB. Elija ese plazo solo después de validar los requisitos de apagado y recuperación de la aplicación.

```yaml
spec:
  template:
    spec:
      expireAfter: 720h
      terminationGracePeriod: 30m
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### Reconocimiento de los taints de NodeReadinessController (v1.13)

Karpenter v1.13 reconoce los taints `readiness.k8s.io/` del NodeReadinessController independiente como efímeros durante la simulación de programación de un nodo administrado sin inicializar. Sigue esperando a que esos taints desaparezcan antes de marcar la inicialización como completa; no los elimina ni permite que el programador de Kubernetes los omita. Los taints de otros inicializadores todavía requieren una configuración precisa de `startupTaints` y un controlador que los elimine.

### Actualización de julio de 2026: lanzamiento de v1.14

Karpenter v1.14, lanzado el 11 de julio de 2026, incorpora:

- **Compatibilidad con la API CapacityBuffers**: integración alfa con búferes de capacidad; `CapacityBuffer` está deshabilitado de forma predeterminada y requiere los CRD y la configuración del controlador correspondientes. La capacidad reservada no es capacidad gratuita ni garantiza una latencia determinada.
- **Compatibilidad con tipos de instancia de vista previa**: reconoce ofertas de vista previa aptas; el aprovisionamiento real sigue requiriendo acceso a la cuenta y la región, además de disponibilidad.
- **Compatibilidad con Nitro Enclaves**: el proveedor establece `EnclaveOptions.Enabled` en la plantilla de lanzamiento generada cuando las solicitudes de recursos del NodeClaim incluyen `eks.amazonaws.com/nip-slots`. Siguen siendo requisitos previos las instancias compatibles, la AMI y la configuración del complemento de dispositivos; en 1.14.1 no existe el campo `EC2NodeClass.spec.enclaveOptions`.
- Correcciones de errores: contabilización de la IP principal en las ENI secundarias, garantía de que se haya cargado la caché de Zonal Shift, integración del tiempo de espera del cliente de AWS SDK en la configuración del operador, entre otras.

Consulte las [notas de la versión v1.14.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.0) para obtener más información.

El 17 de julio de 2026, se publicaron parches para ramas anteriores, entre ellos 1.3.8 y 1.11.3. Este retroportado histórico no establece que se sigan manteniendo todas las versiones menores intermedias. La política de soporte actual indica que la versión LTS 1.9 cuenta con soporte hasta febrero de 2027 y la LTS 1.14 hasta julio de 2027; las versiones menores regulares solo tienen soporte hasta la siguiente versión menor. Elija una rama con soporte y siga sus instrucciones de migración en lugar de dar por sentado que una rama antigua sigue mantenida.

El anuncio de AWS del 22 de julio de 2026 añadió configuración de interfaces de red EFA y grupos de ubicación para Karpenter/EKS Auto Mode. En AWS Karpenter 1.14.1, los campos concretos son `EC2NodeClass.spec.networkInterfaces` y `spec.placementGroupSelector` (no son campos de NodePool). Las interfaces solo EFA no consumen direcciones IP de VPC, pero sigue siendo obligatoria una `interface` principal en el índice 0 de dispositivo/tarjeta. Seleccione un grupo de ubicación existente por nombre o ID; su estrategia de clúster, dispersión o partición y las instancias compatibles restringen la ubicación. Este ejemplo no configura ni valida una carga de trabajo de HPC.

### Actualización de agosto de 2026: lanzamiento del parche v1.14.1

[v1.14.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.1), el primer parche de la rama v1.14, se publicó el 21 de agosto de 2026. Es una versión de mantenimiento que actualiza la versión upstream de `sigs.k8s.io/karpenter` e incorpora mediante cherry-pick las correcciones hechas desde v1.14.0.

### Actualización de octubre de 2026: lanzamiento de la versión regular v1.15.0

[v1.15.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0), una versión menor regular (no LTS), se publicó el 10 de octubre de 2026. Cambios principales:

- **La reparación de nodos pasa a ser una interrupción voluntaria**: la reparación de nodos se incorpora al mecanismo de interrupciones, con reparación que termina primero cuando un NodePool con capacidad restringida no puede preparar primero un nodo de reemplazo. Se añade el reinicio mediante `ec2:RebootInstances` como acción de reparación (tras la puerta de función de AWS `RebootForRepair`), y el controlador de reparación anterior sigue disponible mediante la opción `--legacy-node-repair`.
- **Compatibilidad con CEL en KubeletConfiguration**: `maxPodsExpression`, `kubeReserved` y `systemReserved` aceptan expresiones CEL, y se amplían los campos KubeletConfiguration de EC2NodeClass.
- **Mayor compatibilidad con DRA**: compatibilidad con alternativas priorizadas y con DRA para los controladores NVIDIA y EFA.
- También incluye: una opción `--aws-feature-gates`, reconocimiento predeterminado de la distribución de topología de los Pod, contabilización de los límites de volúmenes de los tipos de instancia durante el aprovisionamiento, nuevas métricas de interrupción como `karpenter_pods_disrupted_total` y un controlador de gestión del costo de eliminación de Pod sujeto a una puerta de función.

Según la política de soporte, las versiones menores regulares solo tienen soporte hasta la siguiente versión menor. Por lo tanto, con la publicación de v1.15.0, v1.14 continúa únicamente como rama LTS (hasta julio de 2027); por eso, los ejemplos de este capítulo siguen usando 1.14 LTS (1.14.1). Kubernetes 1.37 requiere Karpenter 1.15.x; por lo tanto, si necesita Kubernetes 1.37 o va a migrar a 1.15, revise primero la [matriz de compatibilidad de v1.15](https://karpenter.sh/v1.15/upgrading/compatibility/) y la guía de actualización. Consulte las [notas de la versión v1.15.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0) para obtener más información.

### Actualización de octubre de 2026: v1.15.1 y lanzamientos de parches LTS

Entre el 20 y el 23 de octubre de 2026, se publicaron versiones de parche para las ramas con soporte: [v1.15.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1) (primer parche de la rama 1.15: entre las correcciones se incluyen relajar las preferencias en vez de aplazar el proceso cuando todas las reservas de capacidad compatibles están llenas, y añadir la reparación de nodos a la cola cuando la etiqueta se sincroniza después de la creación), [v1.14.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.2) y [v1.14.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.3) en la rama 1.14 LTS (entre otras, clasificar `SpotMaxPriceTooLow` como un error ICE y tratar una reserva de capacidad interrumpible que se está recuperando como capacidad no disponible), y [v1.9.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.3) en la rama 1.9 LTS. Las tres ramas también actualizan la cadena de herramientas de Go a 1.26.10, la versión de parche de Go que deja de confiar en los certificados de CA intermedios de eMudhra comprometidos (CVE-2026-111943).

### Actualización de noviembre de 2026: anuncio de compatibilidad con DRA para EKS Auto Mode y Karpenter

El 9 de noviembre de 2026, AWS anunció la compatibilidad con Kubernetes Dynamic Resource Allocation (DRA) para las GPU NVIDIA y los dispositivos de red Elastic Fabric Adapter (EFA) en EKS Auto Mode y Karpenter. Las cargas de trabajo declaran mediante DRA los atributos de dispositivo que necesitan y pueden compartir dispositivos GPU entre Pod. Karpenter admite DRA en todas las versiones de Kubernetes; EKS Auto Mode lo admite en Kubernetes 1.36 y versiones posteriores, salvo en las regiones AWS GovCloud (US) y China. Consulte el [anuncio](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/) para obtener más información.

### Actualización de noviembre de 2026: lanzamiento del parche v1.15.2

[v1.15.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2), publicada el 12 de noviembre de 2026, solo actualiza los metadatos de los tipos de instancia de DRA; no cambia nada a menos que esté habilitada la puerta alfa `settings.awsFeatureGates.draNVIDIAGPU` o `settings.awsFeatureGates.draEFA` (o bien `settings.enableDRA`). Añade metadatos DRA de GPU NVIDIA para `g7` y `g7e` y actualiza los atributos de memoria de GPU de los tipos de instancia GPU existentes; en cambio, los tipos de GPU fraccionaria `g6f` y `gr6f` ya no incluyen metadatos DRA de NVIDIA, por lo que Karpenter no los elegirá para las solicitudes `gpu.nvidia.com`. Los metadatos DRA de EFA ahora abarcan 302 tipos de instancia, frente a los 29 anteriores; las entradas recién añadidas solo establecen `dra.net/pciDevice`, `dra.net/pciVendor` y `dra.net/rdma`. Para compilar desde el código fuente ahora se necesita Go 1.26.11 o posterior.

### Actualización de diciembre de 2026: v1.15.4 y lanzamientos de parches LTS

El 7 de diciembre de 2026, se publicaron versiones de parche para las tres ramas con soporte: [v1.15.4](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.4), [v1.14.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.5) en la rama 1.14 LTS y [v1.9.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.5) en la rama 1.9 LTS. La corrección común a las tres restringe al controlador de Karpenter a **lanzar nodos únicamente desde las plantillas de lanzamiento que él mismo creó**; cada rama también actualiza su versión upstream de `sigs.k8s.io/karpenter`.

### Actualización de diciembre de 2026: comprobación de admisión CapacityBuffer de Kueue

El 8 de diciembre de 2026, el blog de Kubernetes publicó [Kueue ya funciona con Karpenter: admisión con reconocimiento de capacidad mediante CapacityBuffers](https://kubernetes.io/blog/2026/12/08/kueue-karpenter-capacitybuffers/). Karpenter no implementa ProvisioningRequest, por lo que Kueue no tenía forma de solicitarle capacidad y esperar a que estuviera disponible; la comprobación de admisión alfa CapacityBuffer de Kueue v0.21 resuelve esa carencia. Kueue crea un CapacityBuffer que coincide con la configuración de Pod de la carga de trabajo, Karpenter prepara espacio para esos Pod (añadiendo nodos si hace falta) y Kueue admite la carga de trabajo solo cuando el búfer indica que hay espacio. Se requiere Karpenter v1.14 o posterior con la compatibilidad alfa `CapacityBuffer` habilitada (consulte la actualización de julio; está deshabilitada de forma predeterminada), y la comprobación de admisión también es alfa y tiene limitaciones documentadas.

## Clases de nodo

Las clases de nodo definen la configuración de los nodos que Karpenter aprovisiona. En AWS, utiliza el CRD EC2NodeClass.

### Configuración de AWS EC2NodeClass

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  tags:
    karpenter.sh/discovery: my-cluster
    environment: training
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```

### Selección de subredes y grupos de seguridad

Las subredes y los grupos de seguridad se seleccionan mediante términos de selección (varios términos se combinan con OR; las etiquetas de un mismo término se combinan con AND):

```yaml
subnetSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
    Name: private-*
securityGroupSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
```

### Configuración de AMI

Karpenter selecciona las AMI mediante `amiSelectorTerms`. Un alias selecciona una familia o versión; **`@latest` no fija una versión** y puede cambiar las AMI resueltas y activar la deriva. Los ejemplos con `@latest` son para aprendizaje. En producción, resuelva y pruebe una versión explícita de AMI compatible (`al2023@vYYYYMMDD` con una fecha de lanzamiento real) o los ID de AMI aprobados antes del despliegue. Las AMI de AL2 para EKS no se publican para Kubernetes 1.33 y versiones posteriores. Las variantes siguientes son alternativas, y una AMI personalizada requiere una configuración funcional de arranque, taint de registro, kubelet, CNI/runtime e identidad.

```yaml
# Amazon Linux 2023
amiSelectorTerms:
  - alias: al2023@latest
---
# Bottlerocket
amiSelectorTerms:
  - alias: bottlerocket@latest
---
# Custom AMI (by ID): amiFamily is required when no alias term is used
amiFamily: Custom
amiSelectorTerms:
  - id: "ami-0123456789abcdef0"
# Ubuntu: no v1 alias; use amiFamily: Custom with an id/tags/name term
```

### Configuración de dispositivos de bloques

Las asignaciones de dispositivos dependen de la familia de AMI. En estos ejemplos de AL2023 se usa /dev/xvda como dispositivo raíz; compruebe la disposición real para otras AMI. Los volúmenes adicionales requieren un plan explícito de sistema de archivos y montaje o de almacenamiento de la aplicación. Una clave de KMS administrada por el cliente también requiere los permisos adecuados para la clave y para IAM.

Puede definir la configuración de almacenamiento de los nodos:

```yaml
blockDeviceMappings:
- deviceName: /dev/xvda
  ebs:
    volumeSize: 100Gi
    volumeType: gp3
    iops: 3000
    throughput: 125
    deleteOnTermination: true
    encrypted: true
    kmsKeyID: arn:aws:kms:us-west-2:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab
- deviceName: /dev/xvdb
  ebs:
    volumeSize: 500Gi
    volumeType: gp3
    deleteOnTermination: true
    encrypted: true
```

### Configuración de datos de usuario

Estos fragmentos de datos de usuario de shell presuponen AL2023, cuya configuración de arranque/nodeadm generada Karpenter combina con los datos personalizados. No son configuraciones genéricas de arranque válidas para Bottlerocket o Windows. Incluya los paquetes en una AMI y pruébelos en lugar de ejecutar una actualización de paquetes sin restricciones en cada lanzamiento. Instalar e iniciar CloudWatch Agent sin su configuración, IAM y conectividad de red no garantiza la recopilación de telemetría.

```yaml
userData: |
  #!/bin/bash
  set -euo pipefail
  # Only for a workload that requires this setting; keep node packages in a tested AMI.
  cat > /etc/sysctl.d/99-workload-map-count.conf <<'EOF'
  vm.max_map_count=262144
  EOF
  sysctl -p /etc/sysctl.d/99-workload-map-count.conf
```

### Proceso de consolidación de nodos

El siguiente diagrama muestra el proceso de consolidación de nodos de Karpenter. Esta función es importante para optimizar la eficiencia del clúster y reducir los costos:

![Consolidación conceptual: se simula si las cargas de trabajo caben en la capacidad existente o de reemplazo, se prepara cualquier reemplazo necesario y, después, se desalojan y recrean los Pod antes de terminar los nodos antiguos aptos. No es una migración de Pod en vivo ni se garantiza un resultado de tres nodos a uno.](../.gitbook/assets/en-autoscaling-02-karpenter-2.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-2.html)

## Gestión de interrupciones

La gestión configurada de interrupciones intenta reaccionar antes de que se pierda capacidad. El resultado depende de las notificaciones, la capacidad de reemplazo, los plazos de apagado y la recuperación de la aplicación; no se garantiza la disponibilidad ininterrumpida.

### Gestión integrada de interrupciones

La gestión de interrupciones de la nube es independiente de la consolidación y la expiración. Incluye señales como:

1. **Advertencias de interrupción de Spot**: inicia el drenaje y solicita capacidad de reemplazo cuando es posible; el periodo de aviso no garantiza un SLA de recuperación.
2. **Eventos programados de estado/mantenimiento**: reacciona ante las instancias afectadas.
3. **Eventos de detención/terminación de instancias**: concilia la capacidad que deja de prestar servicio.
4. **Fallas de estado de instancias EC2**: comprueba el estado con los permisos necesarios para las API de EC2. Las recomendaciones de rebalanceo por sí solas se publican como eventos, no como operaciones automáticas para aplicar taints, drenar o terminar instancias.

### Configuración de la gestión de interrupciones

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default

      # Node expiration settings
      expireAfter: 720h  # 30 days
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### Configuración del drenaje

Durante el drenaje gradual, Karpenter normalmente utiliza el desalojo. La configuración de Helm define el controlador; los presupuestos de interrupción de NodePool limitan el inicio de la consolidación y la deriva voluntarias, no todas las pérdidas simultáneas de nodos. Un presupuesto del 30 % se redondea hacia arriba y luego se descuentan los nodos que se están eliminando o que no están listos; no es un límite estricto del 30 %. La expiración, las interrupciones y la reparación pueden tener distintos comportamientos de terminación forzada. Configure la cola SQS con nombre, las reglas y los destinos de EventBridge, la política de la cola y los permisos del controlador antes de habilitar `interruptionQueue`; el campo de Helm por sí solo no los crea.

```yaml
settings:
  clusterName: my-cluster
  interruptionQueue: my-cluster
  batchMaxDuration: 10s
  batchIdleDuration: 1s
  featureGates:
    spotToSpotConsolidation: false
controller:
  resources:
    requests:
      cpu: 1
      memory: 1Gi
    limits:
      cpu: '1'
      memory: 1Gi
logLevel: info
```

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
      - nodes: "30%"   # Voluntary budget: round up, then subtract deleting/not-ready nodes
```

### Integración con PDB (PodDisruptionBudget)

Los PDB limitan los desalojos voluntarios según las réplicas en buen estado; no crean réplicas ni garantizan la disponibilidad de la aplicación. El `minAvailable: 2` de abajo requiere suficientes Pod coincidentes en buen estado antes de permitir un desalojo. La pérdida de instancias y los plazos de terminación forzada aún pueden interrumpirlos.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: app-pdb
  namespace: default
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: my-app
```

## Integración

Karpenter se integra con diversos servicios de Kubernetes y de la nube.

### Integración con Kubernetes

#### 1. Restricciones de distribución de topología de Pod

Karpenter tiene en cuenta las restricciones de distribución de topología de Pod al aprovisionar nodos:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web-server
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 2. Afinidad y antiafinidad de Pod

Karpenter tiene en cuenta las reglas de afinidad y antiafinidad de Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: kubernetes.io/hostname
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 3. Taints y tolerancias

El ejemplo de GPU requiere una AMI acelerada compatible, un controlador NVIDIA y un DaemonSet de complemento de dispositivos que tolere el taint de GPU y anuncie nvidia.com/gpu. El Pod BusyBox solo demuestra la reserva de una GPU; no ejecuta ni evalúa CUDA. Valide por separado la imagen real de la aplicación GPU.

Karpenter tiene en cuenta los taints y las tolerancias al aprovisionar nodos:

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: gpu
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - g4dn.xlarge
        - g4dn.2xlarge
      taints:
      - key: nvidia.com/gpu
        value: 'true'
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: gpu-app
  namespace: default
spec:
  replicas: 3
  template:
    spec:
      tolerations:
      - key: nvidia.com/gpu
        operator: Exists
        effect: NoSchedule
      nodeSelector:
        karpenter.sh/nodepool: gpu
      containers:
      - name: gpu-allocation-demo
        image: busybox:1.38.0
        command:
        - sh
        - -c
        - sleep 3600
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            memory: 128Mi
            nvidia.com/gpu: 1
    metadata:
      labels:
        app: gpu-app
  selector:
    matchLabels:
      app: gpu-app
```

### Integración con AWS

#### 1. Instancias EC2 Spot

Karpenter admite instancias EC2 Spot para optimizar los costos:

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

#### 2. Perfiles de instancia EC2

role y instanceProfile son mutuamente excluyentes. Con role, Karpenter administra un perfil de instancia y necesita los permisos y la conectividad correspondientes para la API de IAM. Si el clúster no tiene una ruta al endpoint de IAM, use un instanceProfile aprovisionado de antemano; IAM no tiene un endpoint de PrivateLink. El controlador sigue necesitando PassRole para el rol de nodo, y el acceso de los nodos a EKS es independiente de que tengan credenciales de EC2.

Karpenter utiliza perfiles de instancia EC2 para conceder permisos de IAM a los nodos:

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  instanceProfile: KarpenterNodeInstanceProfile-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

#### 3. Sustitución de plantillas de lanzamiento (EC2NodeClass)

Karpenter v1 no acepta plantillas de lanzamiento de EC2 proporcionadas por el usuario (se eliminó el campo heredado `launchTemplate`). Karpenter genera y administra sus propias plantillas de lanzamiento a partir de EC2NodeClass; por ello, las opciones que se habrían incluido en una plantilla de lanzamiento se expresan directamente en EC2NodeClass:

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: node-config
spec:
  role: KarpenterNodeRole-my-cluster
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```
## Integración con Amazon EKS

El proveedor de AWS de Karpenter puede aprovisionar capacidad de EC2 junto con los recursos de cómputo administrados por EKS, siempre que estén configurados la identidad, la red, el acceso de los nodos y el arranque.

![Diagrama de arquitectura que muestra al controlador de Karpenter en un clúster de Amazon EKS asumiendo un rol de IAM para llamar directamente a la API de EC2, sin pasar por Auto Scaling Groups ni Managed Node Groups, y crear instancias EC2.](../.gitbook/assets/en-autoscaling-02-karpenter-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-3.html)

### Preparación del clúster de EKS

Sustituya de forma coherente todos los nombres de ejemplo. Seleccione únicamente subredes y grupos de seguridad adecuados para nodos de trabajo; etiquetar todas las subredes del plano de control no es una estrategia de detección segura. Verifique las rutas de las subredes, las reglas de seguridad, la capacidad de direcciones IP de CNI y los endpoints privados necesarios antes de permitir el lanzamiento de nodos.

#### 1. Configuración de etiquetas del clúster

Configure las etiquetas de la infraestructura para que se apliquen solo a las subredes de trabajo y los grupos de seguridad aprobados. Las etiquetas de VPC no seleccionan esos recursos. Los valores de detección deben coincidir con los ejemplos (`my-cluster` en este caso); las etiquetas por sí solas no demuestran que haya rutas privadas, reglas de seguridad adecuadas ni suficientes direcciones libres. Inspeccione los recursos y las rutas reales antes de aplicar un NodePool.

```bash
# Inspect resources that your infrastructure configuration has tagged for this cluster.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws ec2 describe-subnets --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'Subnets[].{ID:SubnetId,AZ:AvailabilityZone,FreeIPs:AvailableIpAddressCount,PublicIPOnLaunch:MapPublicIpOnLaunch,VPC:VpcId}'
aws ec2 describe-security-groups --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'SecurityGroups[].{ID:GroupId,VPC:VpcId,Name:GroupName}'
# Inspect explicit and main route-table associations for the intended subnets.
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.resourcesVpcConfig.vpcId --output text)"
```

#### 2. Configuración del rol de IAM

Use la política del controlador específica para esta versión y la referencia de infraestructura que aparecen a continuación, en lugar de la política manual incompleta de permisos generales anterior. Las credenciales del controlador (IRSA en este caso) son independientes de las credenciales de nodo y de las identidades de VPC CNI y de las cargas de trabajo. La relación de confianza del controlador debe coincidir con el proveedor OIDC del clúster, `system:serviceaccount:karpenter:karpenter` y `aud: sts.amazonaws.com`; conceda solo las acciones, los recursos y las condiciones necesarios para esta versión y las funciones elegidas. El rol de nodo debe tener permiso para unirse a EKS, normalmente mediante una entrada de acceso `EC2_LINUX` cuando está habilitada la autenticación basada en API. Los comandos de inspección no crean roles de IAM ni entradas de acceso.

```bash
# Download a versioned reference for review; this does not create a CloudFormation stack.
KARPENTER_VERSION="1.14.1"
curl --fail --show-error --location \
  "https://raw.githubusercontent.com/aws/karpenter-provider-aws/v${KARPENTER_VERSION}/website/content/en/preview/getting-started/getting-started-with-karpenter/cloudformation.yaml" \
  --output karpenter-cloudformation-reference.yaml
# Inspect the existing role's attached and inline policies.
: "${CLUSTER_NAME:?Set the existing cluster name}"
aws iam list-attached-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
aws iam list-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
```

### Instalación de Karpenter en un clúster de EKS

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

### Uso con EKS Managed Node Groups

Karpenter puede coexistir con EKS Managed Node Groups. El siguiente NodePool aprovisiona nodos EC2 separados; no administra Managed Node Group. Mantenga el controlador en una capacidad de arranque fiable (el chart predeterminado excluye los nodos de Karpenter y solicita dos réplicas en hosts distintos).

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: managed-ng
spec:
  template:
    metadata:
      labels:
        managed-by: karpenter
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
      taints:
      - key: managed-by
        value: karpenter
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: managed-ng
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: managed-ng
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  tags:
    karpenter.sh/discovery: my-cluster
```

### Uso con EKS Fargate

Fargate no implementa topologySpreadConstraints de Kubernetes, y las reglas de afinidad y antiafinidad de Kubernetes no se aplican allí. No dé por sentado que las restricciones de ubicación EC2 del chart predeterminado garantizan la separación de Fargate entre zonas de disponibilidad; diseñe y verifique por separado la ubicación del perfil y las subredes.

Un perfil de Fargate seleccionado de forma restringida puede alojar Pod del controlador, mientras que Karpenter aprovisiona nodos de EC2. Karpenter no crea capacidad de Fargate ni administra sus perfiles. Prepare un perfil que seleccione el espacio de nombres `karpenter` y las etiquetas del controlador, en lugar de incluir todo `default`/`kube-system`; la estructura del selector JSON es `[{"namespace":"karpenter","labels":{"app.kubernetes.io/name":"karpenter"}}]`. El perfil necesita su propio rol de ejecución de Pod y subredes privadas, y los permisos de AWS del controlador siguen requiriendo IRSA (EKS Pod Identity no es compatible con Fargate). El siguiente comando solo inspecciona un perfil existente.

```bash
# Inspect an existing, narrowly selected controller Fargate profile.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-fargate-profile --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --fargate-profile-name karpenter-controller
```

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: ec2
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: ec2
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: ec2
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

### Respuesta ante fallas de zona: integración con Amazon ARC Zonal Shift (mayo de 2026)

Karpenter puede integrarse con un recurso de cambio zonal de EKS ARC habilitado. Cuando se activa un cambio zonal manual o un cambio automático configurado, Karpenter evita crear nueva capacidad en la zona de disponibilidad afectada. Esto no equivale a detectar por cuenta propia todas las fallas de zona y no anula un requisito de Pod/PV que fije la carga de trabajo a esa zona.

Durante un cambio activo, se detienen las interrupciones voluntarias en la zona de disponibilidad afectada; también se impiden las interrupciones en zonas en buen estado que dependan de trasladar Pod a esa zona. Esto no detiene incondicionalmente todas las interrupciones voluntarias en todas las zonas en buen estado. Configure los requisitos previos de EKS/ARC, los permisos `eks:DescribeCluster`/ARC y `settings.enableZonalShift: true` (opción de entorno `ENABLE_ZONAL_SHIFT`); el cambio automático también requiere su propia configuración de activación y práctica. No hace falta un CRD de ARC personalizado, y las operaciones se reanudan cuando termina el cambio.

### Optimización de costos de EKS

Puede utilizar Karpenter para optimizar los costos de los clústeres de EKS:

![Comparación conceptual del escalado por grupos de nodos y la selección dinámica de capacidad, la consolidación y las opciones Spot de Karpenter. No se establece ninguna clasificación universal o basada en mediciones de la velocidad de escalado ni del ahorro de costos.](../.gitbook/assets/en-autoscaling-02-karpenter-4.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-4.html)

#### 1. Uso de instancias Spot

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

#### 2. Uso de diversos tipos de instancia

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: flexible
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - m6g.large
        - m6g.xlarge
        - m6g.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - c6g.large
        - c6g.xlarge
        - c6g.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
        - r6g.large
        - r6g.xlarge
        - r6g.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

#### 3. Habilitación de la consolidación de nodos

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
```

## Prácticas recomendadas

![Cuatro listas paralelas de prácticas recomendadas para Karpenter agrupadas por categoría: optimización del rendimiento, optimización de costos, mejora de la disponibilidad y refuerzo de la seguridad.](../.gitbook/assets/en-autoscaling-02-karpenter-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-5.html)

### Optimización del rendimiento

1. **Seleccione los tipos de instancia adecuados**: elija tipos de instancia adecuados para sus cargas de trabajo.
2. **Permita diversos tipos de instancia**: permita varios tipos de instancia para optimizar la disponibilidad y los costos.
3. **Establezca un TTL adecuado**: establezca un TTL que se ajuste a los patrones de sus cargas de trabajo.
4. **Habilite la consolidación de nodos**: habilite la consolidación de nodos para optimizar la utilización de recursos.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: optimized
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### Optimización de costos

1. **Aproveche las instancias Spot**: utilice instancias Spot para ahorrar costos.
2. **Seleccione tamaños de instancia adecuados**: elija tamaños de instancia adecuados para sus cargas de trabajo.
3. **Evalúe la eliminación de nodos vacíos**: los NodePool de nodos de trabajo aptos pueden reducirse a cero; los costos de cómputo del controlador y de arranque, así como otros costos del clúster, permanecen.
4. **Planifique la renovación de nodos**: la expiración renueva la capacidad apta según las restricciones actuales; no selecciona automáticamente tipos de instancia más recientes ni actualiza una AMI fijada.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: cost-optimized
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 168h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### Mejora de la disponibilidad

1. **Utilice varias zonas de disponibilidad**: despliegue nodos en varias zonas de disponibilidad.
2. **Combine instancias bajo demanda y Spot**: equilibre la disponibilidad y los costos.
3. **Establezca PDB adecuados**: proteja frente a desalojos voluntarios dentro de los límites reales de réplicas en buen estado, junto con un diseño de redundancia y recuperación.
4. **Configure y pruebe la gestión de interrupciones**: valide las rutas de notificación, los plazos de apagado y la capacidad de reemplazo sin dar por sentado que el servicio será ininterrumpido.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: high-availability
spec:
  template:
    spec:
      requirements:
      - key: topology.kubernetes.io/zone
        operator: In
        values:
        - us-west-2a
        - us-west-2b
        - us-west-2c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 60s
```

## Solución de problemas

### Problemas comunes

#### 1. Falla el aprovisionamiento de nodos

**Síntoma**: los Pod permanecen en estado Pending y no se aprovisionan nodos.

**Solución**:
- Compruebe los registros de Karpenter.
- Verifique los permisos de IAM.
- Compruebe la configuración de NodePool.

```bash
# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool status
kubectl describe nodepool <name>

# Check pod events
kubectl describe pod <name>
```

#### 2. Problemas al eliminar nodos

**Síntoma**: los nodos no se eliminan como se esperaba.

**Solución**:
- Compruebe la configuración de TTL.
- Verifique la configuración de consolidación de nodos.
- Compruebe el estado del drenaje de los Pod.

```bash
# Check node status
kubectl describe node <name>

# Check node labels
kubectl get node <name> --show-labels

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller --since=30m
```

#### 3. Problemas al seleccionar tipos de instancia

**Síntoma**: se aprovisionan tipos de instancia inesperados.

**Solución**:
- Compruebe los requisitos de NodePool.
- Verifique las solicitudes de recursos de los Pod.
- Compruebe las restricciones de zona de disponibilidad.

```bash
# Check NodePool requirements
kubectl get nodepool <name> -o yaml

# Check pod resource requests
kubectl describe pod <name>

# Check node information
kubectl describe node <name>
```

### Herramientas de depuración

```bash
# Check Karpenter version
kubectl get deployment -n karpenter karpenter -o jsonpath="{.spec.template.spec.containers[0].image}"

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool list
kubectl get nodepools

# Check EC2NodeClass list
kubectl get ec2nodeclasses

# Check events
kubectl get events --sort-by='.lastTimestamp'

# Inspect the installed chart version and values before any optional log-level change.
helm list --namespace karpenter --filter '^karpenter$'
helm get values karpenter --namespace karpenter
kubectl get nodeclaims -o wide
```

## Conclusión

Karpenter automatiza el aprovisionamiento y el ciclo de vida de los nodos según las restricciones de las cargas de trabajo y la infraestructura. Puede mejorar la gestión de capacidad, pero los resultados en disponibilidad, rendimiento y costos requieren validación específica para cada carga de trabajo.

Este documento cubrió los conceptos básicos de Karpenter, los métodos de instalación, la configuración de NodePool y EC2NodeClass, la gestión de interrupciones, distintas integraciones, la integración con Amazon EKS, las prácticas recomendadas y la solución de problemas.

Con Karpenter, puede simplificar la gestión del clúster, optimizar la utilización de recursos y reducir costos. Sobre todo en entornos de Kubernetes administrados en la nube, como Amazon EKS, puede aprovechar al máximo las ventajas de Karpenter.

### Próximos pasos

- Implemente estrategias de optimización de costos con Karpenter.
- Configure NodePool para diversos tipos de cargas de trabajo.
- Diseñe arquitecturas de clúster híbridas.
- Integre Karpenter con otras herramientas de Kubernetes.
- Desarrolle estrategias avanzadas de gestión del ciclo de vida de los nodos.

## Referencias

- [Documentación oficial de Karpenter](https://karpenter.sh/)
- [Repositorio del proveedor de AWS de Karpenter](https://github.com/aws/karpenter-provider-aws)
- [Taller de Amazon EKS: Karpenter](https://www.eksworkshop.com/docs/autoscaling/compute/karpenter/)
- [Blog de AWS: Karpenter](https://aws.amazon.com/blogs/aws/introducing-karpenter-an-open-source-high-performance-kubernetes-cluster-autoscaler/)
- [Prácticas recomendadas para Karpenter](https://aws.github.io/aws-eks-best-practices/karpenter/)
- [Lanzamientos de Karpenter en GitHub](https://github.com/aws/karpenter-provider-aws/releases)
- [Novedades de AWS: compatibilidad de Karpenter con ARC Zonal Shift](https://aws.amazon.com/about-aws/whats-new/2026/05/karpenter-arc-zonal-shift/)
- [Novedades de AWS: compatibilidad de Amazon EKS Managed Node Group con grupos de espera](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-managed-node-groups-ec2-warm-pools/)

## Cuestionario

Para poner a prueba lo que ha aprendido en este capítulo, pruebe el [cuestionario del tema](../quizzes/autoscaling/06-karpenter-quiz.md).

Referencias principales verificadas para esta revisión: [Compatibilidad](https://karpenter.sh/v1.14/upgrading/compatibility/), [NodePool](https://karpenter.sh/v1.14/concepts/nodepools/), [EC2NodeClass](https://karpenter.sh/v1.14/concepts/nodeclasses/), [Interrupciones](https://karpenter.sh/v1.14/concepts/disruption/), [Política de soporte](https://github.com/aws/karpenter-provider-aws/blob/main/SUPPORT.md), [Valores fijados de Helm](https://github.com/aws/karpenter-provider-aws/blob/v1.14.1/charts/karpenter/values.yaml), [Taints de preparación](https://github.com/kubernetes-sigs/karpenter/commit/05431485c90c76a3a662b678a46c1a8da330038d), [Opción DRA fijada](https://github.com/kubernetes-sigs/karpenter/blob/6e7eab7a0f48/pkg/operator/options/options.go), [IAM de nodos de EKS](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html), [Perfiles de Fargate](https://docs.aws.amazon.com/eks/latest/userguide/fargate-profile.html).
