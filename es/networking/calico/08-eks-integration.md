# Parte 8: Integración con EKS

> **Versión de referencia revisada**: Calico 3.32.2 / Tigera Operator 1.42.6 / Kubernetes 1.34–1.36 probadas por Calico. **Última actualización**: 19 de diciembre de 2026

## Descripción general

Esta guía usa Calico para aplicar políticas en **nodos de trabajo Linux EC2 convencionales con Amazon VPC CNI**. VPC CNI asigna IP a los Pod y configura la red de VPC; Calico programa las políticas en el plano de datos del nodo. La instalación que se describe a continuación conserva el plano de datos de Iptables y kube-proxy. La red de Calico y eBPF son opciones de implementación independientes con requisitos previos adicionales.

En el momento de esta revisión, EKS ofrece las versiones 1.35–1.37 con soporte estándar y las versiones 1.32–1.34 con soporte extendido ([ciclo de vida de las versiones de Kubernetes en EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)). El rango publicado de versiones de Kubernetes probadas con Calico 3.32 es 1.34–1.36. La disponibilidad en EKS, las versiones de Kubernetes upstream y la compatibilidad con Calico son comprobaciones independientes; que EKS ofrezca 1.37 no significa que 1.37 forme parte de la matriz probada de Calico 3.32. Antes de la instalación, confirma las versiones de EKS y de los complementos disponibles en la región de destino.

## Arquitectura de VPC CNI + Calico

![VPC CNI administra las interfaces de los Pod y la asignación de IP de VPC, mientras que Felix programa el plano de datos de políticas del nodo; se trata de relaciones de control y configuración, no de una ruta de paquetes que atraviese los procesos.](../../.gitbook/assets/en-networking-calico-08-eks-integration-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-0.html)

La figura resume las responsabilidades de los componentes. Un paquete no atraviesa el contenedor pause ni el proceso Felix como si fueran un proxy de reenvío. Felix programa reglas que evalúa el kernel de Linux. La etiqueta `iptables / eBPF` representa planos de datos alternativos; esta guía instala Iptables. Typha y kube-controllers se ejecutan en capacidad de los nodos de trabajo del cliente, no dentro del plano de control de EKS administrado por AWS.

| Componente | Responsabilidad en esta configuración |
| --- | --- |
| `aws-node` / IPAMD y el complemento VPC CNI | Administran las ENI y la asignación de IP, y configuran la conectividad de los Pod |
| Felix en `calico-node` | Programa reglas de políticas para los endpoints locales |
| Typha | Distribuye actualizaciones del almacén de datos a Felix; el operador administra el escalado |
| kube-controllers | Reconcilia los datos de Calico con los recursos de Kubernetes |
| kube-proxy | Proporciona el reenvío de Service de Kubernetes en esta configuración de referencia |

En el tráfico entre nodos, el kernel evalúa la política aplicable y utiliza la ruta de VPC. El tráfico dentro del mismo nodo puede permanecer en el host. Si se descarta un paquete, se elimina; una regla de descarte de una política no devuelve el paquete al emisor. Tanto los controles de salida aplicables en el origen como los controles de entrada en el destino deben permitir la conexión.

## Elige un motor de políticas y un método de instalación

| Opción | Qué instala | Ciclo de vida y alcance |
| --- | --- | --- |
| Política de red de Amazon VPC CNI | La implementación de políticas de AWS | Configura el complemento `vpc-cni` compatible; no instala Calico |
| Manifiestos de Tigera Operator | El operador y los recursos personalizados de Calico | Fija la versión, administra los CRD y, después, reconcilia Installation |
| Helm Chart de Tigera Operator | El mismo operador, con configuración administrada por Helm | Renderiza y revisa los valores; usa la versión existente para las actualizaciones |
| Manifiestos directos de Calico | Componentes de Calico sin el operador | Conserva la personalización de la plataforma y se hace cargo del procedimiento de actualización |

Los complementos de EKS no se actualizan automáticamente cuando se publica una versión nueva del complemento o cambia la versión menor del clúster. AWS, Marketplace y los complementos de la comunidad también tienen responsables de soporte distintos. No des por hecho que existe un complemento llamado `calico` ni que un producto de Marketplace es lo mismo que esta instalación de OSS; inspecciona el catálogo, el editor, la versión, la licencia y la compatibilidad de cómputo reales.

**Usa un solo motor de políticas de red para los mismos endpoints.** La guía de Calico para EKS exige que la política de red de AWS VPC CNI esté desactivada. Una migración requiere un traspaso revisado de las políticas, el estado de los nodos y la disponibilidad; cambiar una opción mientras se ejecutan ambos motores no es un procedimiento de migración. AWS advierte que las reglas pueden permanecer después de quitar un agente de políticas y recomienda reemplazar los nodos afectados al migrar desde un motor de terceros. Consulta las [consideraciones sobre políticas de AWS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) y el [procedimiento para desactivarlas](https://docs.aws.amazon.com/eks/latest/userguide/network-policy-disable.html).

## Prepara la instalación existente de VPC CNI

Los siguientes comandos inspeccionan un complemento `vpc-cni` administrado que ya existe. Usa la región y el nombre del clúster reales; una instalación autoadministrada de VPC CNI debe modificarse mediante su propio manifiesto o propietario de Helm.

```bash
EKS_CLUSTER=my-cluster
EKS_REGION=us-east-1
EKS_VERSION=$(aws eks describe-cluster --name "$EKS_CLUSTER" \
  --region "$EKS_REGION" --query cluster.version --output text)

aws eks describe-addon-versions --addon-name vpc-cni \
  --kubernetes-version "$EKS_VERSION" --region "$EKS_REGION" \
  --query 'addons[0].addonVersions[].{version:addonVersion,compatibility:compatibilities,compute:computeTypes}'

aws eks describe-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" > vpc-cni-current.json

VPC_CNI_VERSION=$(jq -r '.addon.addonVersion' vpc-cni-current.json)
aws eks describe-addon-configuration --addon-name vpc-cni \
  --addon-version "$VPC_CNI_VERSION" --region "$EKS_REGION" \
  --query configurationSchema --output text > vpc-cni-schema.json
```

Calico requiere `ANNOTATE_POD_IP=true` para que VPC CNI publique sin demora `vpc.amazonaws.com/pod-ips`. La ServiceAccount `aws-node` necesita permiso para aplicar parches a los Pod. La documentación actual de VPC CNI indica que el complemento de EKS actualiza este permiso automáticamente; verifícalo en lugar de sobrescribir el ClusterRole existente:

```bash
kubectl auth can-i patch pods --all-namespaces \
  --as=system:serviceaccount:kube-system:aws-node
```

Esta comprobación de autorización requiere permiso para suplantar esa ServiceAccount. Si falta el permiso, se puede añadir la regla necesaria con un binding independiente, sin reemplazar las reglas existentes. En una instalación no estándar, usa el nombre real de su ServiceAccount.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-pod-annotations
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-pod-annotations
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-pod-annotations
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

Para la **configuración nueva o ya limitada exclusivamente a políticas** que se revisó, prepara el candidato siguiente y conserva la configuración actual del complemento:

```bash
jq '(.addon.configurationValues // "") as $current
  | (if $current == "" then {} else ($current | fromjson) end)
  | .enableNetworkPolicy = "false"
  | .env.ANNOTATE_POD_IP = "true"
  | del(.env.NETWORK_POLICY_ENFORCING_MODE)' \
  vpc-cni-current.json > vpc-cni-calico.json
```

Este comando espera valores de configuración en formato JSON; si los valores existentes están en YAML, analízalos y conviértelos sin descartar campos antes de preparar el candidato. Detente si se produce un error de análisis. Valida el candidato con el esquema de compilación de EKS recuperado y revisa las diferencias. La variable `NETWORK_POLICY_ENFORCING_MODE` pertenece al agente de políticas de AWS; si se deja configurada cuando ese agente no está presente, puede interrumpir la creación de Pod. Si la política de AWS está activa, completa el plan de migración antes de usar este candidato. Aplica la configuración aprobada mediante el propietario del complemento:

```bash
aws eks update-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" \
  --configuration-values file://vpc-cni-calico.json \
  --resolve-conflicts PRESERVE
```

Inspecciona el estado de la actualización devuelto y el DaemonSet resultante. Un conflicto preservado puede impedir que el campo deseado surta efecto. No consideres que el análisis JSON se haya completado correctamente o que se haya aceptado la solicitud de actualización como prueba de que se están aplicando las políticas.

## Instala Calico con el operador

Para una instalación nueva, elige **una** de las siguientes opciones: manifiestos o Helm. No instales un segundo operador encima de una versión existente. Estos ejemplos presuponen nodos de trabajo Linux EC2 convencionales, acceso a la API de Kubernetes y al DNS, VPC CNI compatible y ningún motor de políticas en conflicto.

### Opción de manifiestos del operador

Calico 3.32 separa los CRD de Calico del manifiesto del operador:

```bash
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/v1_crd_projectcalico_org.yaml
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/tigera-operator.yaml
```

Guarda lo siguiente como `calico-eks-installation.yaml`:

```yaml
apiVersion: operator.tigera.io/v1
kind: Installation
metadata:
  name: default
spec:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Goldmane
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Whisker
metadata:
  name: default
spec: {}
```

```bash
kubectl apply -f calico-eks-installation.yaml
kubectl get tigerastatus
kubectl get pods -n calico-system
```

El servidor de API, el agregador de flujos Goldmane y la interfaz Whisker están disponibles en OSS. Configura su acceso y capacidad de recursos para tu entorno. Al establecer `cni.type: AmazonVPC`, se delega la gestión de direcciones IP y de la red a VPC CNI; `bgp: Disabled` por sí solo no selecciona el CNI. Deja que el operador administre las réplicas de Typha; `typhaDeployment.spec.replicas` no es una anulación de Installation compatible. Consulta los [detalles sobre el escalado](07-advanced-topics.md).

### Opción de Helm

Guarda esto como `calico-eks-values.yaml`. `installation` se asigna a la API Installation. El `nodeSelector` de nivel superior controla el Pod del operador, no todos los componentes de Calico. Helm puede ignorar silenciosamente los valores no admitidos, así que inspecciona los recursos renderizados.

```yaml
installation:
  enabled: true
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
apiServer:
  enabled: true
goldmane:
  enabled: true
whisker:
  enabled: true
manageCRDs: true
```

```bash
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator \
  -f calico-eks-values.yaml > calico-rendered.yaml

# After reviewing the rendered configuration for the prepared cluster:
helm install calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator --create-namespace \
  -f calico-eks-values.yaml
```

Con `manageCRDs: true`, el operador administra los CRD necesarios después de iniciarse. En una actualización que use campos nuevos de inmediato, aplica primero los CRD correspondientes mediante su propietario existente, siguiendo el [procedimiento de actualización de Calico](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade). Una reversión de Helm por sí sola no garantiza que se revierta una migración de CRD o de datos almacenados.

## Política de red nativa de AWS como alternativa

La compatibilidad estándar con NetworkPolicy de AWS VPC CNI comenzó en la **versión 1.14 de VPC CNI**, no en EKS 1.14. La guía actual de AWS requiere VPC CNI **1.21 o posterior para las políticas estándar y de administrador**, versiones compatibles de EKS y de la plataforma, y un kernel de Linux 5.10 o posterior. Usa las indicaciones de compatibilidad actuales, no ejemplos antiguos de las versiones iniciales.

AWS documenta ahora `networking.k8s.aws/v1alpha1` **ClusterNetworkPolicy**, que incluye los niveles Admin y Baseline, además de NetworkPolicy con alcance de espacio de nombres `networking.k8s.io/v1`. Es una API distinta de Calico GlobalNetworkPolicy y de los niveles configurables de Calico. No describas la política nativa como limitada permanentemente a reglas con alcance de espacio de nombres.

| Capacidad | Implementación nativa de AWS | Calico OSS en esta guía |
| --- | --- | --- |
| Kubernetes NetworkPolicy | Compatible con nodos Linux EC2 elegibles | Compatible con endpoints administrados |
| Política de clúster | AWS ClusterNetworkPolicy, con sus propias reglas y requisitos previos | Calico GlobalNetworkPolicy y Tier |
| Observabilidad de políticas | Métricas del agente y registros de eventos; configura por separado cualquier entrega a CloudWatch | Métricas de Felix/Typha, y observabilidad de flujos con Goldmane y Whisker |
| Política de capa de aplicación | No la deduzcas de una política de red L3/L4 | Integración independiente con Dikastes/Istio; esta instalación no la habilita |
| Política DNS/FQDN en Calico | No es una implementación de la API de Calico | La función de políticas basada en dominios documentada requiere una edición comercial de Calico |

Para usar la alternativa nativa, configura `enableNetworkPolicy` mediante los ajustes compatibles del complemento VPC CNI o de Helm. No basta con establecer una variable de entorno inventada llamada `ENABLE_NETWORK_POLICY` en `aws-node`. El modo de inicio nativo `standard` permite inicialmente el tráfico mientras se programan las políticas; `strict` inicia denegándolo y requiere las rutas necesarias, incluido DNS. Estos ajustes de AWS no configuran el comportamiento de inicio de Calico.

La aplicación nativa de políticas tiene límites documentados: solo Linux EC2, solo la interfaz principal del Pod, restricciones de familia de IP y funcionamiento confiable con Pod administrados por controladores. Revisa los límites de puertos y protocolos y los requisitos de puertos de Service. Mantén los recursos PolicyEndpoint administrados por AWS bajo el control del controlador. Usa la [guía mantenida de VPC CNI](../01-vpc-cni.md) para consultar la configuración completa y los detalles de migración.

## Tipos de nodo y perfiles de red

| Perfil | Aplicabilidad |
| --- | --- |
| Nodos Linux EC2 convencionales administrados o autoadministrados + VPC CNI | Instalación de referencia, limitada a políticas, descrita arriba; el modelo de administración por sí solo no determina las capacidades de Calico |
| Nodos EC2 + CNI completo de Calico | Diseño independiente documentado por Tigera; cambian el direccionamiento de los Pod, la accesibilidad al plano de control, la propiedad del CNI y los límites de soporte |
| EKS Fargate | Ni el agente de nodo de Calico ni la política de red nativa de VPC CNI se ejecutan en estos Pod; los grupos de seguridad para Pod son un control independiente compatible |
| EKS Auto Mode | Redes y políticas integradas de AWS; no se admiten CNI alternativos ni complementos de políticas de red |
| EKS Hybrid Nodes | VPC CNI no es compatible; la guía especializada de CNI enumera versiones 1.17/1.18 de Cilium mantenidas por AWS; consulta la aclaración sobre soporte más abajo |
| Nodos Windows | Procedimiento independiente para Windows/VPC CNI y Calico HNS; no hay plano de datos eBPF de Calico; consulta las [limitaciones de Windows](07-advanced-topics.md) |

La guía especializada de CNI para Hybrid enumera versiones de Cilium mantenidas por AWS y enlaza ejemplos de Calico en otros lugares, mientras que la [página general sobre CNI alternativos](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html) sigue describiendo el soporte de Cilium/Calico Core para Hybrid Nodes. No deduzcas que se ha terminado el soporte de Calico por el cambio en los ejemplos ni consideres que cualquier versión upstream cuenta con el soporte de AWS. Confirma los límites de soporte de la distribución o capacidad específica.

Una política de Calico en un endpoint EC2 puede restringir el tráfico de ese endpoint que involucra a un par de Fargate; esto no significa que la política se aplique dentro de Fargate. Los clústeres con cómputo mixto necesitan límites explícitos de planificación y aplicación, en lugar de etiquetar a todos los nodos de trabajo como «compatibles con Calico completo».

El CNI completo de Calico no se habilita estableciendo en false `enableNetworkPolicy` de VPC CNI. El procedimiento de Tigera para clústeres nuevos elimina el CNI en conflicto antes de añadir nodos de trabajo. No elimines `aws-node` de un clúster de producción existente como atajo de conversión. El diseño de superposición documentado también requiere considerar especialmente el tráfico del servidor de API hacia los Pod, por ejemplo, en los webhooks de admisión; los componentes confiables `hostNetwork` son una solución alternativa documentada. Antes de adoptar ese perfil, revisa los CIDR de los Pod, las rutas de retorno, la MTU, el IAM de los nodos y las comprobaciones de origen/destino cuando corresponda, así como los límites de soporte de AWS/Tigera.

En Auto Mode, las variables de entorno de VPC CNI y los ajustes de ENIConfig no configuran el servicio de red administrado. Usa NodeClass. Auto Mode ejecuta CoreDNS como servicio del sistema en el nodo; un clúster exclusivamente Auto Mode no necesita el Deployment tradicional de CoreDNS, mientras que los nodos no Auto Mode de un clúster mixto sí lo necesitan. Las consultas DNS iniciales pueden resolverse localmente aunque el reenvío ascendente siga saliendo del nodo.

## IAM, IRSA y Pod Identity

La instalación básica de Calico limitada a políticas usa Kubernetes RBAC; no requiere un rol amplio de IAM para descubrimiento de EC2 o CloudWatch en `calico-node`. VPC CNI necesita sus propios permisos de AWS documentados. Un exportador de registros independiente o una integración comercial con la nube podría necesitar permisos adicionales en la ServiceAccount **de ese componente**.

IRSA usa el proveedor OIDC del clúster y una política de confianza con el alcance adecuado para obtener credenciales de AWS para una ServiceAccount. EKS Pod Identity es otra opción cuando el componente, el SDK y el tipo de cómputo la admiten. Ni una política de IAM ni un valor inventado de `Installation.spec.nodeMetadata` conectan credenciales con una carga de trabajo. Sigue la configuración del componente propietario y evita entrar en conflicto con las ServiceAccount administradas por el operador. Consulta la [configuración de IAM de VPC CNI](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html).

## Grupos de seguridad y política de Calico

![Los grupos de seguridad, la política de Calico y la autenticación de aplicaciones proporcionan capas distintas de control de acceso.](../../.gitbook/assets/en-networking-calico-08-eks-integration-3.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-3.html)

La figura es un diagrama conceptual de capas, no un orden fijo de evaluación. Calico evalúa las políticas según el nivel, el orden y la semántica de las reglas; NetworkPolicy no siempre precede a GlobalNetworkPolicy. CloudTrail registra la actividad de la API de AWS, no las decisiones sobre paquetes. VPC Flow Logs y las herramientas de registro de políticas configuradas proporcionan distintos tipos de evidencia sobre el tráfico. La autorización/mTLS de las aplicaciones debe implementarse por separado.

Los grupos de seguridad se asocian a las ENI. **Los grupos de seguridad para Pod** pueden seleccionar cargas de trabajo mediante una SecurityGroupPolicy, así que es incorrecto afirmar que «los grupos de seguridad solo seleccionan instancias». Para combinar SG-for-Pods con la política de Calico, AWS requiere VPC CNI 1.11 o posterior y `POD_SECURITY_GROUP_ENFORCING_MODE=standard`; en modo estricto, el tráfico de esos Pod no está sujeto a la aplicación de políticas de Calico. Comprueba la compatibilidad de branch-ENI e instancias y vuelve a crear los Pod afectados después de cambiar el modo. SG-for-Pods no es compatible con Windows ni con Auto Mode.

En modo estándar, con el SNAT externo habitual de VPC CNI habilitado (`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`), el tráfico que sale de la VPC usa la IP de la ENI principal del nodo y sus grupos de seguridad. No des por hecho que las reglas de salida del grupo de seguridad del Pod cubren todas las rutas. Consulta las [condiciones exactas de AWS](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html).

### Política de aplicación con alcance de espacio de nombres

Este ejemplo selecciona únicamente los Pod `app=frontend` de un espacio de nombres `calico-eks-demo` preparado. Permite que un **Pod de gateway dentro del clúster** del mismo espacio de nombres acceda al puerto TCP 8080 y permite que el tráfico de salida de frontend llegue a los Pod backend del mismo espacio de nombres por TCP 8080. El ejemplo presupone Pod de CoreDNS convencionales con `k8s-app=kube-dns`; NodeLocal DNS u otro resolutor requiere destinos distintos. Otras políticas o niveles pueden cambiar el resultado, así que inspecciona el conjunto completo de políticas efectivas.

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: frontend-policy
  namespace: calico-eks-demo
spec:
  selector: app == 'frontend'
  types: [Ingress, Egress]
  ingress:
    - action: Allow
      protocol: TCP
      source:
        selector: app == 'gateway'
      destination:
        ports: [8080]
  egress:
    - action: Allow
      protocol: TCP
      destination:
        selector: app == 'backend'
        ports: [8080]
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
```

Mantén el selector de destino y el puerto bajo el **mismo** mapeo `destination`. Las claves YAML duplicadas pueden eliminar silenciosamente el selector y permitir TCP 8080 hacia endpoints no previstos. Un ALB/NLB no es un Pod de Kubernetes con `app=load-balancer`; ten en cuenta por separado el modo de destino, las comprobaciones de estado y las direcciones de origen observadas, usando la [guía de balanceadores de carga](../03-aws-lb-controller.md).

Una GlobalNetworkPolicy vacía, aplicable a todo el clúster y con el selector `all()`, puede interrumpir DNS, la API, la monitorización y el tráfico de las aplicaciones. Primero crea un comportamiento de denegación predeterminada en un espacio de nombres de prueba seleccionado, con permisos explícitos para las dependencias; consulta [política de red](05-network-policy.md).

## Actualización y recuperación

1. Haz un inventario del plano de control de EKS, el sistema operativo de los nodos y kubelet, VPC CNI, kube-proxy, Calico/operator/CRD y las versiones de calicoctl. Exporta la configuración y las políticas administradas.
2. Elige una versión de Calico compatible con **ambos extremos de la transición prevista**. No hay una regla universal que indique que «siempre hay que actualizar Calico primero/último». Sigue el procedimiento específico de la instalación y las notas de migración de los CRD.
3. Revisa los análisis de actualización de EKS, las API eliminadas y la compatibilidad de todos los complementos. Actualiza el plano de control de EKS una versión menor a la vez y, después, lleva los nodos y los complementos correspondientes a versiones compatibles.
4. Verifica el comportamiento de las políticas y de Service durante la transición gradual, incluidos los casos negativos y los Pod recién creados. Deja claros quién administra la configuración y los requisitos previos de reversión.

```bash
aws eks describe-cluster --name "$EKS_CLUSTER" --region "$EKS_REGION" \
  --query 'cluster.{version:version,platform:platformVersion,status:status}'
kubectl get nodes -o wide
kubectl get daemonset calico-node -n calico-system -o wide
kubectl get tigerastatus
helm get values calico -n tigera-operator -o yaml
```

Actualmente, EKS admite **la reversión condicional a la versión menor anterior dentro de los siete días posteriores a una actualización in situ**. El clúster debe cumplir los requisitos documentados de elegibilidad y preparación; el plazo no equivale a una capacidad general de degradación. Los nodos ordinarios administrados/autoadministrados/híbridos y los complementos incompatibles requieren preparación antes de actualizar el plano de control. Auto Mode se encarga de la reversión de sus nodos; Fargate requiere un tratamiento propio de las cargas de trabajo. Calico y los complementos de EKS no se revierten automáticamente, y conservar los datos de etcd no hace que los recursos incompatibles sean seguros. Sigue el [procedimiento de reversión actual](https://docs.aws.amazon.com/eks/latest/userguide/rollback-cluster.html), sin usar `--force` para ocultar problemas de compatibilidad sin resolver. Fuera del plazo elegible, planifica la migración a otro clúster compatible.

Aplicar un manifiesto anterior del operador o ejecutar `helm rollback` no demuestra que una degradación de Calico sea segura. Comprueba el soporte específico de la versión y los cambios de esquema/datos antes de elegir los pasos de recuperación. `calicoctl node status` informa del estado BGP local del nodo y no es una prueba de aceptación de EKS limitado a políticas.

## Costos y rendimiento

| Factor | Qué evaluar |
| --- | --- |
| Recursos de los nodos de trabajo | Mide Felix, Typha, los controladores y la agregación de flujos con la rotación real de políticas y endpoints; las solicitudes de CPU no constituyen una tarifa independiente de AWS |
| Capacidad de IP de VPC | La delegación de prefijos afecta a la asignación de direcciones y a la densidad, no proporciona automáticamente un descuento por asociación de ENI |
| Registros y métricas | La retención, la ingesta, las consultas y la entrega del exportador tienen costos independientes; las métricas no son registros de flujos |
| Tráfico entre zonas de disponibilidad | Evalúa las rutas reales de origen y destino y los precios del servicio; la localidad también afecta a la disponibilidad |
| Ciclo de vida de EKS | El soporte extendido puede añadir un cargo por clúster; consulta el calendario de soporte actual |

Las estimaciones anteriores de dólares por componente carecían de datos sobre la región, los precios de las instancias y los supuestos de asignación. No constituyen un modelo de costos útil. Usa la demanda de recursos observada y los precios de AWS pertinentes, en lugar de afirmar que se obtienen ahorros mensuales fijos con límites de recursos arbitrarios.

### Delegación de prefijos

En los nodos convencionales de VPC CNI, configura `ENABLE_PREFIX_DELEGATION`, `WARM_PREFIX_TARGET`, `MINIMUM_IP_TARGET` y `WARM_IP_TARGET` en los ajustes **`env`** del complemento o en el DaemonSet/la configuración de Helm que lo administra. Las entradas en minúsculas `enable-prefix-delegation` de un ConfigMap no configuran IPAMD.

Empieza con una estrategia de asignación documentada. `WARM_IP_TARGET` y `MINIMUM_IP_TARGET` prevalecen sobre `WARM_PREFIX_TARGET`; establecer todos esos parámetros no acumula sus efectos. Los prefijos IPv4 requieren espacio contiguo de subred `/28` e instancias adecuadas. Verifica la fragmentación de subredes, las reservas, la configuración de max-Pods/kubelet y el plan de despliegue gradual. Consulta el [procedimiento de prefijos de AWS](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html).

### eBPF de Calico en EKS

Calico documenta la compatibilidad de EKS y de la red de VPC CNI con su plano de datos eBPF, pero esto cambia la gestión de Service y requiere una migración independiente. Sigue la [Parte 6](06-ebpf-dataplane.md): importan las comprobaciones del kernel y la plataforma, el acceso directo al FQDN del servidor de API y el DNS de arranque, quién administra kube-proxy, los puertos de estado y el estado de reversión.

VPC CNI **no requiere universalmente que kube-proxy siga en ejecución**. Si kube-proxy debe coexistir, Calico requiere tanto `bpfKubeProxyIptablesCleanupEnabled: false` como `bpfKubeProxyHealthzPort: 0` para evitar los conflictos documentados. El propietario puede reconciliar un parche genérico al selector del DaemonSet, que no debe sobrescribir otros selectores. DSR no es una optimización predeterminada de EKS: las comprobaciones de subred/origen de direcciones de AWS y las limitaciones de los balanceadores de carga externos requieren una validación independiente. Esta configuración de referencia conserva Iptables y kube-proxy.

Los ajustes genéricos de sysctl, reducir la memoria a un mínimo arbitrario o acortar los tiempos de vida de conntrack no demuestran que el rendimiento vaya a mejorar. Compara el rendimiento con la carga de trabajo real y conserva las rutas de retorno, las conexiones establecidas y la recuperación ante fallos.

## Ejemplo de planificación de clúster con eksctl

Este es un **ejemplo de planificación para nodos Linux administrados convencionales**, no una receta probada para producción ni una conversión de Auto Mode. Confirma las compilaciones de complementos compatibles mediante `describe-addon-versions` y fija en la configuración las compilaciones aprobadas antes de aprovisionar. Si se omite la versión de un complemento, se selecciona una versión predeterminada compatible; esto no significa que todas las versiones futuras estén aprobadas. El acceso privado a la API requiere una ruta de administración hacia la VPC. NAT, registros, capacidad de los nodos de trabajo y rangos de direcciones requieren un diseño específico para cada entorno.

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: calico-eks-demo
  region: us-east-1
  version: "1.36"
iam:
  withOIDC: true
vpc:
  cidr: 10.0.0.0/16
  clusterEndpoints:
    publicAccess: false
    privateAccess: true
managedNodeGroups:
  - name: linux-workers
    instanceType: m5.large
    amiFamily: AmazonLinux2023
    desiredCapacity: 3
    minSize: 3
    maxSize: 6
    privateNetworking: true
    volumeType: gp3
    volumeSize: 100
addons:
  - name: vpc-cni
    attachPolicyARNs:
      - arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy
    configurationValues: |
      enableNetworkPolicy: "false"
      env:
        ANNOTATE_POD_IP: "true"
  - name: coredns
  - name: kube-proxy
cloudWatch:
  clusterLogging:
    enableTypes: [api, audit, authenticator, controllerManager, scheduler]
```

La política de CNI para IPv4 corresponde a la identidad de VPC CNI, no a Calico. Revisa IAM para otras familias de IP y métodos de identidad. Una vez creado el clúster aprobado, realiza las comprobaciones de anotaciones/RBAC y sigue **una** de las opciones de instalación de Calico descritas arriba.

## Valida el resultado

```bash
kubectl get tigerastatus
kubectl rollout status daemonset/calico-node -n calico-system --timeout=300s
kubectl get pods -n calico-system -o wide
kubectl get pods -n calico-eks-demo -o json \
  | jq '.items[] | {name: .metadata.name, ip: .status.podIP,
      annotatedIPs: .metadata.annotations["vpc.amazonaws.com/pod-ips"]}'
kubectl get networkpolicies.projectcalico.org -n calico-eks-demo
```

Usa cargas de trabajo de prueba administradas por controladores y comprueba las conexiones permitidas y denegadas en el mismo nodo, entre nodos y zonas de disponibilidad, después de volver a crear Pod y durante las actualizaciones. Incluye DNS, los endpoints de API/identidad que necesita la aplicación, el tráfico de Service y las comprobaciones de estado del balanceador de carga. Que un Pod esté Running o un nodo Ready no verifica que se produzca la denegación prevista ni que no haya una brecha de políticas durante el inicio. Prueba IPv6 por separado: la guía actual de Calico para EKS excluye la aplicación de políticas para los Pod IPv6 con `ENABLE_V4_EGRESS=true`.

Los ejemplos de este documento se comprobaron con esquemas publicados y gráficos renderizados; no se creó ningún clúster de EKS ni ningún recurso de IAM y no se generó tráfico de producción para validarlos.

## Referencias

- [Calico en EKS](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks)
- [Requisitos de Calico](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)
- [Instalación de Calico con Helm](https://docs.tigera.io/calico/latest/getting-started/kubernetes/helm)
- [Actualizaciones de Calico](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade)
- [Referencia de configuración de VPC CNI 1.23](https://github.com/aws/amazon-vpc-cni-k8s/blob/v1.23.0/README.md)
- [Política de red nativa de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [Actualizaciones de complementos de EKS](https://docs.aws.amazon.com/eks/latest/userguide/updating-an-add-on.html)
- [Ciclo de vida de las versiones de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [Redes de EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [CNI de EKS Hybrid Nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)

## Próximos pasos y cuestionario

Continúa con [operaciones](09-operations.md), repasa los [temas avanzados](07-advanced-topics.md) o el [glosario](glossary.md), y comprueba lo que has aprendido con el [cuestionario sobre la integración con EKS](../../quizzes/networking/calico/08-eks-integration-quiz.md).
