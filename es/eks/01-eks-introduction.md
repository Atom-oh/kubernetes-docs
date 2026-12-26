# Introducción a EKS

> **Versiones compatibles**: soporte estándar de Amazon EKS para 1.35–1.37; soporte extendido para 1.32–1.34 (comprobado el 19 de diciembre de 2026)
> **Última actualización**: 19 de diciembre de 2026

Amazon Elastic Kubernetes Service (EKS) es un servicio administrado para ejecutar Kubernetes en AWS. En este capítulo exploraremos los conceptos básicos de EKS, su arquitectura y las diferencias con Kubernetes estándar.

## EKS y Kubernetes

EKS es un servicio administrado que proporciona las API estándar de Kubernetes. Para obtener información detallada sobre los conceptos básicos y el funcionamiento de Kubernetes, consulta el documento [Introducción a Kubernetes](../basics/04-kubernetes-introduction.md).

### Ventajas principales de EKS

1. **Plano de control administrado**: AWS administra la disponibilidad y la escalabilidad del plano de control de Kubernetes.
2. **Seguridad mejorada**: autenticación y autorización mediante la integración con AWS IAM.
3. **Integración con los servicios de AWS**: integración fluida con otros servicios de AWS (ELB, ECR, IAM, etc.).
4. **Diversas opciones de cómputo**: nodos basados en EC2, EKS Auto Mode, Fargate y Hybrid Nodes. Bottlerocket es un sistema operativo para nodos, no un servicio de cómputo independiente.
5. **Escalado automático**: compatibilidad con el escalado automático mediante Cluster Autoscaler, Karpenter, etc.
6. **Grupos de nodos administrados**: administración automatizada del ciclo de vida de los nodos.

## Arquitectura y componentes de EKS

La arquitectura general de Amazon EKS es la siguiente:

### Plano de control

EKS proporciona un plano de control de alta disponibilidad. El plano de control se ejecuta en varias zonas de disponibilidad y consta de los siguientes componentes:

* **API Server**: expone la API de Kubernetes y gestiona la interacción con el clúster.
* **etcd**: almacén distribuido de clave-valor que almacena el estado del clúster.
* **Controller Manager**: ejecuta controladores que administran el estado del clúster.
* **Scheduler**: asigna los Pods a los nodos.

En EKS, AWS administra estos componentes del plano de control, por lo que los usuarios no necesitan administrarlos directamente.

### Plano de datos

El plano de datos de EKS se puede configurar con las siguientes opciones:

1. **Grupos de nodos administrados**: grupos de nodos EC2 cuyo aprovisionamiento y flujo de trabajo de sustitución administra AWS. Los operadores seleccionan e inician las actualizaciones de la versión de los nodos o de la AMI; una actualización del plano de control no actualiza estos nodos automáticamente.
2. **Nodos autoadministrados**: instancias EC2 administradas directamente por el usuario.
3. **AWS Fargate**: cómputo por Pod seleccionado mediante perfiles de Fargate. Los operadores siguen administrando la configuración de las cargas de trabajo y las solicitudes de recursos.
4. **EKS Auto Mode**: AWS administra el aprovisionamiento, el escalado y las actualizaciones de los nodos EC2, además de las capacidades compatibles de redes, balanceo de carga y almacenamiento en bloques.
5. **Hybrid Nodes**: máquinas locales o perimetrales administradas por el cliente se conectan a un plano de control de EKS alojado en AWS; se requiere una conectividad confiable.

### Redes

En los nodos EKS convencionales basados en EC2, Amazon VPC CNI es la opción predeterminada y asigna direcciones de VPC a los Pods normales. Los Pods con `hostNetwork` comparten las redes del nodo. Auto Mode administra su propia capacidad de redes, mientras que Hybrid Nodes utiliza un CNI local compatible en lugar de Amazon VPC CNI.

## Diferencias entre Kubernetes estándar y EKS

### Responsabilidad de la administración

* **Kubernetes autoadministrado**: los operadores administran el plano de control y el plano de datos; otras distribuciones administradas pueden dividir las responsabilidades de otra manera.
* **EKS**: AWS administra el plano de control. La responsabilidad sobre el plano de datos depende de la opción de cómputo. La seguridad, la identidad, la configuración, la disponibilidad y la protección de datos de las cargas de trabajo siguen siendo responsabilidad del cliente.

### Redes

* **Kubernetes estándar**: puedes elegir entre varios complementos CNI.
* **EKS**: los clústeres convencionales basados en EC2 utilizan Amazon VPC CNI de forma predeterminada. Los CNI alternativos y Auto Mode/Hybrid Nodes tienen distintas limitaciones de funcionalidades y compatibilidad.

### Balanceo de carga

* **Kubernetes estándar**: hay que instalar un controlador independiente para utilizar servicios de tipo `LoadBalancer`.
* **EKS**: en un clúster convencional, instala y autoriza AWS Load Balancer Controller para los Services NLB y los Ingresses ALB; el controlador heredado puede crear Classic Load Balancers. Auto Mode proporciona una integración administrada con NLB/ALB mediante sus propias clases y configuraciones compatibles. El tipo de un Service, por sí solo, no identifica el controlador. Fargate es compatible con destinos IP de ALB/NLB.

### Almacenamiento

* **Kubernetes estándar**: hay que instalar y configurar manualmente distintos controladores de almacenamiento.
* **EKS**: en un clúster convencional, instala el controlador o complemento EBS CSI y concede sus permisos de IAM. Auto Mode cuenta con compatibilidad administrada con EBS mediante el aprovisionador `ebs.csi.eks.amazonaws.com`, que es distinto de `ebs.csi.aws.com`. Las integraciones con EFS y FSx tienen requisitos previos independientes; los volúmenes EBS no se pueden montar desde Fargate ni desde Hybrid Nodes.

## Estructura de costos de EKS

Los costos de operación de un clúster de EKS son los siguientes:

1. **Costo del plano de control de EKS**: se cobra una tarifa por hora por clúster, con distintos precios para el soporte estándar y el extendido, además de cargos adicionales por los niveles opcionales de plano de control aprovisionado.
2. **Costos de cómputo**:
   * Instancias EC2 (nodos administrados o autoadministrados)
   * Fargate (el costo se calcula según el tiempo de ejecución de los Pods y el uso de recursos)
3. **Costos de almacenamiento**: costos de servicios de almacenamiento como EBS, EFS y FSx.
4. **Costos de red**: costos de transferencia de datos, puertas de enlace NAT, direcciones IPv4 públicas y uso de balanceadores de carga.
5. **Costos de capacidades administradas**: Auto Mode, EKS Capabilities y Hybrid Nodes tienen sus propios cargos, además de los costos correspondientes al clúster y la infraestructura.

### Estrategias de optimización de costos

1. **Usar instancias Spot**: compara los precios Spot actuales y la tolerancia a las interrupciones; los ahorros anunciados no son una garantía para cada carga de trabajo.
2. **Evaluar Fargate**: compara los tamaños de Pod aprovisionados, el tiempo de ejecución, los límites de funcionalidades y el esfuerzo operativo con EC2. Un uso reducido de la aplicación, por sí solo, no garantiza ahorros.
3. **Configurar el escalado automático**: escala automáticamente los nodos según sea necesario.
4. **Enrutamiento por localidad**: cuando sea compatible, prioriza el tráfico dentro de la misma zona y mantén suficiente capacidad y conmutación por error. Los ajustes de enrutamiento y del balanceador de carga determinan los posibles ahorros en transferencia.
5. **EKS Auto Mode**: evalúa los ahorros derivados del escalado automático y la consolidación junto con el cargo de administración de Auto Mode.
6. **Hybrid Nodes**: evalúa la capacidad local existente junto con los cargos de Hybrid Nodes por vCPU y los costos de conectividad y operación. Esta función no es sinónimo de combinar tipos de instancias EC2.

## Integración con los servicios de AWS

EKS se integra con los siguientes servicios de AWS:

![Diagrama de la integración de servicios de AWS en torno a Amazon EKS: IAM, VPC, almacenamiento, CloudWatch, ECR y SageMaker/Bedrock.](../.gitbook/assets/en-eks-01-eks-introduction-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-01-eks-introduction-0.html)

1. **IAM**: las identidades de IAM se autentican en el clúster; las entradas de acceso de EKS autorizan mediante políticas de acceso y/o grupos de Kubernetes RBAC. Pod Identity e IRSA conceden por separado permisos de AWS a las cargas de trabajo.
2. **VPC**: proporciona infraestructura de red.
3. **CloudWatch**: proporciona supervisión y registro.
4. **ALB/NLB**: proporciona balanceo de carga.
5. **ECR**: proporciona un registro de imágenes de contenedor.
6. **EBS/EFS/FSx**: proporciona almacenamiento persistente.
7. **AWS App Mesh**: AWS finalizó el soporte el 30 de septiembre de 2026, y la consola y los recursos de App Mesh ya no son accesibles. Las integraciones existentes deben migrarse; no lo selecciones para un nuevo despliegue.
8. **AWS Certificate Manager**: administra certificados SSL/TLS.
9. **AWS Secrets Manager**: almacena y administra de forma segura información confidencial.
10. **AWS SageMaker**: ejecuta cargas de trabajo de aprendizaje automático.
11. **AWS Bedrock**: aprovecha modelos de IA generativa.

## Prácticas recomendadas para EKS

1. **Diseño del clúster**:
   * Distribuye los nodos en varias zonas de disponibilidad.
   * Selecciona los tipos de instancia adecuados.
   * Define una estrategia para los grupos de nodos.
2. **Seguridad**:
   * Aplica el principio de privilegio mínimo.
   * Implementa políticas de red.
   * Aplica los Pod Security Standards mediante Pod Security Admission y/o políticas de admisión; la API PodSecurityPolicy se eliminó en Kubernetes 1.25.
   * Analiza las imágenes y administra las vulnerabilidades.
3. **Redes**:
   * Diseña adecuadamente las subredes.
   * Configura los grupos de seguridad.
   * Aprovecha el enrutamiento por localidad.
4. **Supervisión y registro**:
   * Habilita CloudWatch Container Insights.
   * Configura el registro del plano de control.
   * Aprovecha Prometheus y Grafana.
5. **Estrategia de actualización**:
   * Planifica actualizaciones periódicas.
   * Considera una estrategia de despliegue blue/green.
   * Realiza pruebas antes de las actualizaciones.

## Referencias oficiales

- [Ciclo de vida de las versiones de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [Cómputo y responsabilidades compartidas](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)
- [AWS Load Balancer Controller](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)
- [EBS CSI y Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/ebs-csi.html)
- [Hybrid Nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [Consideraciones sobre Fargate](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [Aviso de soporte de App Mesh](https://docs.aws.amazon.com/app-mesh/latest/userguide/what-is-app-mesh.html)
- [Precios de EKS](https://aws.amazon.com/eks/pricing/)
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)

## Cuestionario

Para poner a prueba lo que aprendiste en este capítulo, intenta responder el [Cuestionario de introducción a Amazon EKS](../quizzes/eks/01-eks-introduction-quiz.md).
