# Amazon VPC CNI

> **Referencia de revisión**: VPC CNI / Helm chart 1.23.2; agente de políticas de red 1.4.3.
> **Última revisión**: 16 de octubre de 2026 (referencia de versiones).
> **Última actualización**: 15 de diciembre de 2026.
>
> **Listado actual del complemento de EKS**: AWS indica `v1.23.1-eksbuild.1` para Kubernetes 1.31–1.37.
>
> **Versión fijada de ejemplo**: Los ejemplos de configuración siguientes usan la versión upstream/Helm 1.23.2. Las versiones upstream, de Helm y `eksbuild` de EKS son identificadores distintos. Compruebe la disponibilidad para la versión real del clúster y la Región.

## Índice

- [Descripción general de VPC CNI](#vpc-cni-overview)
- [Modelo de red](#networking-model)
- [Instalación y configuración](#installation-and-configuration)
- [Administración de direcciones IP](#ip-address-management)
- [Compatibilidad con políticas de red](#network-policy-support)
- [Funciones avanzadas](#advanced-features)
- [Solución de problemas](#troubleshooting)
- [Prácticas recomendadas](#best-practices)

## Descripción general de VPC CNI

Amazon VPC CNI proporciona redes de Pod nativas de VPC en nodos EC2 estándar de EKS. Los comandos de DaemonSet `aws-node` de esta guía están destinados a esa instalación. Auto Mode ejecuta componentes de red administrados como servicios de nodo; Fargate y Windows utilizan rutas de administración distintas. Consulte la [descripción general](README.md) antes de aplicar instrucciones para EC2/Linux a otro modo de cómputo.

Los Pods usan direcciones enrutable por VPC sin necesidad de encapsulación superpuesta. El enrutamiento, los grupos de seguridad, las políticas de red, los límites de ENI/IP y el comportamiento de las aplicaciones siguen determinando la conectividad y el rendimiento. EKS admite el **direccionamiento IPv4 o IPv6 de Pod/Service**, seleccionado al crear el clúster; no admite Pods ni Services de doble pila. Una VPC de doble pila o un auxiliar de salida IPv4 de un Pod IPv6 son conceptos distintos.

### Arquitectura

| Componente | Responsabilidad |
|---|---|
| Runtime de contenedores / binario CNI | El runtime invoca CNI para el sandbox del Pod; el complemento de AWS solicita una dirección y configura su espacio de nombres de red. |
| IPAMD | Mantiene los grupos de direcciones y administra las ENI/IP ordinarias necesarias en los nodos EC2 Linux. |
| Controlador de políticas de red de EKS / agente de nodo | El controlador administrado resuelve los endpoints de las políticas; `aws-eks-nodeagent` aplica las políticas compatibles mediante eBPF cuando está habilitado. |
| Controlador de recursos de VPC | Administra funciones como las interfaces branch/trunk y la asignación de direcciones de Windows, sujetas a sus propios requisitos previos. |

El diagrama anterior identificaba el binario CNI como si kubelet lo invocara directamente. Actualmente, Kubernetes delega la administración de CNI al runtime de contenedores.

### Modos de asignación de IP

| Propiedad | Direcciones IPv4 secundarias | Delegación de prefijos |
|---|---|---|
| Asignación | Direcciones secundarias individuales en una ENI | Prefijos IPv4 `/28` con 16 direcciones; IPv6 usa prefijos `/80` |
| Capacidad | Limitada por las ranuras de interfaz/dirección y la configuración de kubelet | Más direcciones por ranura, sujeto al hardware compatible, los prefijos disponibles y los límites de kubelet/recursos |
| Compensación de la asignación | Asigna direcciones de forma granular | Asigna un bloque de una vez; los objetivos de reserva pueden mantener direcciones sin usar |
| Selección | Elija según la compatibilidad y la demanda medida | Compruebe la compatibilidad con Nitro, la fragmentación de las subredes, la rotación de las cargas de trabajo y las combinaciones de funciones |

La delegación de prefijos no es un requisito universal para un clúster grande y no crea espacio de direcciones en una subred agotada.

## Modelo de red

### Arquitectura de ENI

En el modo ordinario de IPv4 secundaria, cada ENI tiene una dirección principal y direcciones adicionales disponibles para CNI. La ENI principal también transporta la dirección principal del nodo. Las ENI adicionales pueden proporcionar más direcciones secundarias para los Pods. Las redes personalizadas cambian qué interfaces/subredes proporcionan las direcciones de Pod; los modos de prefijos y de ENI branch tienen reglas de asignación distintas.

```text
Linux EC2 node (ordinary secondary-IPv4 illustration)
├── Primary ENI: node primary IP + secondary IPs for Pods
├── Additional ENI: its primary IP + secondary IPs for Pods
└── Additional ENI: its primary IP + secondary IPs for Pods
```

### Límites de ENI/IP por tipo de instancia

| Tipo de instancia | ENI máximas | Ranuras IPv4 por ENI | maxPods de arranque heredado con IP secundaria |
|---|---|---|---|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |
| m5.8xlarge | 8 | 30 | 234 |

El cálculo histórico es **`ENIs × (IPv4 slots per ENI − 1) + 2`**. El `+2` corresponde a los dos Pods del sistema con red del host incluidos en ese cálculo de arranque; para m5.large, `3 × 9 + 2 = 29`. Esto no significa que todas las implementaciones actuales tengan siempre exactamente dos Pods con red del host.

Estos son valores heredados de arranque, no recomendaciones universales actuales para la densidad de Pods. La delegación de prefijos, las redes personalizadas, las interfaces branch, varias tarjetas de red, la CPU/memoria y `maxPods` de kubelet son factores relevantes. Los grupos de nodos administrados de EKS limitan `maxPods` a 110 para instancias con menos de 30 vCPU y a 250 en los demás casos. Compruebe la capacidad asignable del nodo real.

### Delegación de prefijos

Un fragmento de configuración de un complemento administrado de EKS para el modo de prefijos IPv4 en Linux es:

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

Combine este fragmento con la configuración prevista del complemento mediante el procedimiento de administración que se indica abajo. En una instalación administrada por Helm, la asignación equivalente de `env` debe incluirse en los valores de Helm. Es posible que el administrador elegido reconcilie las modificaciones directas hechas con `kubectl set env`.

La asignación IPv4 necesita bloques `/28` contiguos adecuados, no simplemente un valor positivo de `AvailableIpAddressCount`. Compruebe las reservas y la fragmentación de las subredes, así como las instancias Nitro compatibles. Habilitar los prefijos no aumenta automáticamente el límite de Pods de todos los kubelets existentes ni el límite de Pods con ENI branch.

## Instalación y configuración

### Determinar la propiedad y la compatibilidad

Use las credenciales configuradas de AWS CLI y un contexto de Kubernetes correspondiente al clúster previsto. Empiece con consultas de solo lectura:

```bash
EKS_REGION=ap-northeast-2
CLUSTER_NAME=my-cluster
KUBERNETES_MINOR="$(aws eks describe-cluster --region "$EKS_REGION" \
  --name "$CLUSTER_NAME" --query cluster.version --output text)"
aws eks describe-addon-versions --region "$EKS_REGION" \
  --addon-name vpc-cni --kubernetes-version "$KUBERNETES_MINOR"
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system get daemonset aws-node -o yaml
```

Una `ResourceNotFoundException` de EKS para `describe-addon` no demuestra que no haya ningún CNI instalado: puede ser autoadministrado. Inspeccione el DaemonSet existente, la ServiceAccount, las versiones de Helm, la configuración y el modelo de IAM antes de elegir **un** administrador. Las redes de Auto Mode no se instalan mediante este flujo de trabajo.

### Complemento administrado existente de EKS

Exporte la configuración existente e inspeccione el esquema de la compilación compatible seleccionada:

```bash
umask 077
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni > vpc-cni-before.json
jq -r '.addon.configurationValues // "{}"' vpc-cni-before.json > vpc-cni-config.json
: "${VPC_CNI_ADDON_VERSION:?Select a compatible EKS add-on build from the metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" \
  --addon-name vpc-cni --addon-version "$VPC_CNI_ADDON_VERSION"
```

Revise las versiones intermedias de actualización obligatorias y los cambios de la versión. Edite `vpc-cni-config.json` para conservar la configuración existente prevista e incorporar únicamente los cambios seleccionados. No dé por sentado que una carga parcial o una opción de conflicto conserva automáticamente toda la configuración. Confirme los permisos de IAM de CNI y el rol de IRSA/Pod Identity que tiene configurado; IPv6 requiere los permisos correspondientes.

Para un complemento que ya está administrado, se puede usar la siguiente actualización revisada:

```bash
set -eu
VPC_CNI_UPDATE_ID="$(aws eks update-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json --resolve-conflicts PRESERVE \
  --query update.id --output text)"
aws eks describe-update --region "$EKS_REGION" --name "$CLUSTER_NAME" \
  --addon-name vpc-cni --update-id "$VPC_CNI_UPDATE_ID"
```

`PRESERVE` es una opción explícita para gestionar conflictos; compruebe el entorno, las imágenes y el comportamiento resultantes. Vuelva a consultar el ID de actualización capturado hasta que su estado sea `Successful`; si es `Failed` o `Cancelled`, inspeccione los errores antes de continuar. Solo entonces compruebe el complemento resultante y el DaemonSet:

```bash
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system rollout status daemonset/aws-node --timeout=10m
```

Que se haya aceptado una solicitud de API o que el DaemonSet anterior estuviera listo no demuestra que esta actualización ni la validación de red hayan finalizado.

Si el complemento administrado no existe, tras preparar la instalación y determinar su propiedad, la operación de creación es independiente:

```bash
aws eks create-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json
```

No invoque `create-addon` repetidamente para activar funciones individuales ni fuerce `OVERWRITE` sobre una instalación existente y personalizada sin un plan de migración.

### Instalación administrada por Helm

Fije la versión de todo el chart, que también selecciona los componentes correspondientes de init y del agente de políticas. Anular solo dos etiquetas de imagen no actualiza el resto del chart:

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm show values eks/aws-vpc-cni --version 1.23.2 > chart-defaults.yaml
helm template aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml > rendered-cni.yaml
```

Prepare `helm-values.yaml` para la familia de IP real, la ServiceAccount/IAM de CNI y las funciones seleccionadas. Los ejemplos básicos de Linux de esta guía usan IPv4. Revise los recursos renderizados antes de aplicarlos:

```bash
helm upgrade --install aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml --wait --timeout 10m
```

Estos comandos presuponen una instalación nueva o administrada por Helm. Los recursos existentes administrados por EKS o por el proceso de arranque requieren una migración de propiedad planificada. El acceso a la partición/registro de EKS y los requisitos previos para extraer imágenes también deben corresponder al entorno.

### Valores de configuración importantes

| Parámetro | Significado | Distinción entre referencia y valor predeterminado |
|---|---|---|
| `WARM_IP_TARGET` | Cantidad deseada de direcciones libres para nuevas asignaciones ordinarias a Pods | Sin configurar de manera predeterminada; no es un máximo estricto |
| `MINIMUM_IP_TARGET` | Límite inferior para el total de direcciones asignadas | Sin configurar de manera predeterminada; si se usa, debe combinarse con un objetivo positivo de direcciones libres |
| `WARM_ENI_TARGET` | Capacidad ENI de reserva deseada | Valor predeterminado publicado: 1; los objetivos de IP lo anulan |
| `WARM_PREFIX_TARGET` | Cantidad deseada de prefijos IPv4 libres | El chart/manifiesto publicado establece 1; la documentación del daemon sin empaquetar indica que no está configurado |
| `ENABLE_PREFIX_DELEGATION` | Selecciona la asignación de prefijos | Valor predeterminado del chart de Linux: `"false"` |
| `AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG` | Selecciona el comportamiento de red personalizada | Valor predeterminado: `"false"` |
| `ENI_CONFIG_LABEL_DEF` | Clave de etiqueta del nodo que selecciona ENIConfig | Valor predeterminado del daemon: `k8s.amazonaws.com/eniConfig`; los ejemplos basados en zona lo anulan |
| `ENABLE_POD_ENI` | Habilita la integración EC2 Pod-ENI | Valor predeterminado: `"false"`; siguen aplicándose otros requisitos previos de SGPP |
| `POD_SECURITY_GROUP_ENFORCING_MODE` | Comportamiento de enrutamiento/SNAT/grupos de seguridad de SGPP | Valor predeterminado: `strict` |
| `NETWORK_POLICY_ENFORCING_MODE` | Comportamiento de las políticas de red mientras se configuran las reglas de un Pod nuevo | Valor predeterminado: `standard` |

Los dos parámetros del modo de aplicación controlan sistemas distintos. Los valores de entorno en las cargas de configuración de EKS son cadenas.

### Redes personalizadas (ENIConfig)

Cree subredes de Pod y grupos de seguridad reales en la VPC/AZ prevista y, a continuación, haga referencia a sus ID:

```yaml
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2a
spec:
  subnet: subnet-0123456789abcdef0
  securityGroups:
  - sg-0123456789abcdef0
---
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2b
spec:
  subnet: subnet-0abcdef0123456789
  securityGroups:
  - sg-0123456789abcdef0
```

Habilite las redes personalizadas y use la etiqueta de zona real del nodo:

```json
{
  "env": {
    "AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG": "true",
    "ENI_CONFIG_LABEL_DEF": "topology.kubernetes.io/zone"
  }
}
```

Una anotación explícita de nodo ENIConfig tiene precedencia sobre la etiqueta. Los objetos ENIConfig por sí solos no habilitan las redes personalizadas. Planifique el enrutamiento, las reglas de DNS/seguridad, la capacidad de direcciones y la transición de cargas de trabajo/nodos; los Pods existentes no se trasladan a una subred nueva solo porque haya un CIDR o ENIConfig nuevo.

## Administración de direcciones IP

### Ajuste del grupo de reserva

Use la demanda medida de Pods y su rotación, el espacio de direcciones disponible y los límites de la API de EC2. Estos son objetivos de ejemplo alternativos, no recomendaciones basadas únicamente en el tamaño del clúster:

```json
{
  "env": {
    "WARM_IP_TARGET": "2",
    "MINIMUM_IP_TARGET": "4"
  }
}
```

```json
{
  "env": {
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

`MINIMUM_IP_TARGET` es un límite inferior para la asignación total; `WARM_IP_TARGET` establece un objetivo para las direcciones libres. Tienen precedencia sobre la estrategia de objetivos de reserva de ENI/prefijos. Con la delegación de prefijos, las asignaciones siguen realizándose en unidades del tamaño de un prefijo. Una mayor capacidad de reserva puede reducir las esperas de asignación, pero consume direcciones; los cambios agresivos pueden aumentar las llamadas a la API.

### Añadir un CIDR secundario

Primero revise las asociaciones existentes, los solapamientos con redes conectadas, las restricciones de CIDR de VPC y los requisitos de subred/enrutamiento:

```bash
VPC_ID=vpc-0123456789abcdef0
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

El siguiente ejemplo usa ID y espacio de direcciones ilustrativos; ejecútelo solo como parte del plan de VPC revisado:

```bash
aws ec2 associate-vpc-cidr-block --region "$EKS_REGION" \
  --vpc-id "$VPC_ID" --cidr-block 100.64.0.0/16
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

Confirme que la asociación del CIDR nuevo está **asociada**, y no sigue asociándose, antes de crear una subred dentro de él:

```bash
aws ec2 create-subnet --region "$EKS_REGION" --vpc-id "$VPC_ID" \
  --cidr-block 100.64.0.0/19 --availability-zone ap-northeast-2a
```

La subred también necesita su tabla de rutas prevista, reglas de seguridad y selección de CNI. Los Pods existentes conservan su red actual hasta que se realice la transición planificada. RFC 6598 `100.64.0.0/10` es espacio de direcciones compartido, no capacidad privada única a escala mundial; compruebe si hay solapamientos con todos los entornos conectados.

### Configuración de clúster IPv6

Para saber cómo funciona IPv6 en la VPC y EKS, consulte [AWS IPv6 y conectividad de VPC, parte 4](09-aws-ipv6-vpc-part4.md).

La familia de IP se selecciona al crear el clúster y no se puede cambiar después. La interfaz oficial de `eksctl` usa un **archivo de configuración**, no una marca `--ip-family`. Un ejemplo de esquema es:

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: ipv6-example
  region: ap-northeast-2
  version: '1.35'
kubernetesNetworkConfig:
  ipFamily: IPv6
iam:
  withOIDC: true
addons:
- name: vpc-cni
- name: coredns
- name: kube-proxy
managedNodeGroups:
- name: linux-nitro
  amiFamily: AmazonLinux2023
  instanceType: m5.large
  desiredCapacity: 2
  privateNetworking: true
```

Sustituya la versión/Región de ejemplo, elija imágenes de nodo compatibles y revise la configuración de endpoints/acceso de VPC e IAM antes de crear el clúster. Las versiones de los complementos que se omiten aquí se resuelven mediante la ruta compatible de EKS/eksctl; inspeccione y fije las compilaciones compatibles necesarias para una implementación controlada. `iam.withOIDC` y los complementos administrados/grupo de nodos reflejan los requisitos previos documentados de IPv6 para eksctl.

```bash
eksctl create cluster --config-file ipv6-cluster.yaml
```

Esta revisión no creó un clúster. Las comprobaciones locales de la ayuda/esquema de CLI se realizaron con eksctl 0.229.0; no constituyen una validación en vivo de la red, IAM ni las compilaciones disponibles en la Región.

IPv6 requiere rutas compatibles de Linux Nitro/Fargate y asignación de prefijos; Windows no es compatible. Los Pods IPv6 pueden tener una interfaz auxiliar de salida IPv4. La documentación del agente de políticas indica que la política IPv6 de la interfaz principal no protege el tráfico IPv4 de esa interfaz auxiliar. Si el diseño exige eliminar esa ruta, revise `ENABLE_V4_EGRESS`, las dependencias y la actualización progresiva de los Pods, en lugar de suponer que la política IPv6 por sí sola la bloquea.

## Compatibilidad con políticas de red

### Aplicación nativa

La compatibilidad nativa estándar con políticas eBPF se introdujo en VPC CNI 1.14. La documentación actual de EKS indica VPC CNI 1.21.0 o posterior para `NetworkPolicy` estándar y `ClusterNetworkPolicy` de Admin ([requisitos de políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)); la referencia 1.23 revisada aún debe ajustarse al clúster y la plataforma.

```json
{
  "enableNetworkPolicy": "true"
}
```

`"enableNetworkPolicy": "true"` es la configuración documentada cuyo valor es una cadena. Los nodos Linux EC2 compatibles pueden usar esta implementación; Fargate y Windows no utilizan su mecanismo de aplicación. Auto Mode tiene su propia implementación administrada. Los controles de Admin/Baseline de EKS `ClusterNetworkPolicy` y `ApplicationNetworkPolicy` de DNS de Auto Mode son extensiones, no alias de `NetworkPolicy` estándar.

En el modo estándar, los Pods nuevos permiten inicialmente el tráfico mientras se resuelven las reglas de las políticas. Se puede seleccionar deliberadamente un comportamiento de inicio más estricto:

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "NETWORK_POLICY_ENFORCING_MODE": "strict"
  }
}
```

El modo estricto requiere una cobertura correcta de políticas para DNS y el resto del tráfico necesario antes de iniciar las cargas de trabajo. No configura el parámetro independiente de SGPP `POD_SECURITY_GROUP_ENFORCING_MODE`.

### Ejemplo de NetworkPolicy

Requisitos previos: el espacio de nombres `app` contiene cargas de trabajo frontend/backend administradas por controladores; los Pods backend escuchan en TCP 8080. Actualmente, AWS indica que `metadata.ownerReferences` es importante para una aplicación fiable y exige que coincidan los números de puerto del Service y del contenedor (y los nombres, si se usan puertos con nombre).

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
```

El selector del Pod de origen está limitado al mismo espacio de nombres. Esta regla aísla el tráfico de entrada a los Pods backend seleccionados y permite el tráfico coincidente del frontend al puerto 8080; no deniega el tráfico de salida del backend ni autentica a un usuario de la aplicación. Considere otras políticas coincidentes y el comportamiento del nivel Admin. Valide tanto los flujos permitidos como los denegados con Pods administrados por Deployment/Job, en lugar de depender de Pods de diagnóstico independientes.

### Verificación y diagnóstico

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-eks-nodeagent --tail=200
kubectl get networkpolicy -A
kubectl get policyendpoints.networking.k8s.aws -A
```

Estos son registros del **agente de nodo**; el controlador de políticas se ejecuta en el plano de control administrado por EKS. Los objetos PolicyEndpoint son estado generado, no objetos que deban modificarse/eliminarse a la ligera.

En un nodo Linux autorizado con la CLI de políticas instalada:

```bash
sudo /opt/cni/bin/aws-eks-na-cli ebpf progs
sudo /opt/cni/bin/aws-eks-na-cli ebpf maps
```

La herramienta es `aws-eks-na-cli`, no `ebpf-sdk list-maps`. Inspeccione el nodo afectado y distinga los registros de procesos de los registros configurados de eventos de políticas y de la entrega a CloudWatch. Habilitar la entrega de registros externa también requiere la configuración/IAM adecuadas.

## Funciones avanzadas

### Grupos de seguridad para Pods

Los grupos de seguridad seleccionados deben existir ya y tener reglas adecuadas para DNS, API, aplicaciones y rutas de retorno:

```yaml
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata:
  name: my-security-group-policy
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: database
  securityGroups:
    groupIds:
    - sg-0123456789abcdef0
    - sg-0abcdef0123456789
```

Un ejemplo de configuración **EC2** que elige el comportamiento estándar de SGPP es:

```json
{
  "env": {
    "ENABLE_POD_ENI": "true",
    "POD_SECURITY_GROUP_ENFORCING_MODE": "standard"
  }
}
```

Esto no es una instalación completa de SGPP. Verifique los tipos de instancia compatibles con trunking, los permisos del controlador de recursos de VPC del rol del clúster, los permisos de CNI, la capacidad de las subredes y los requisitos previos correspondientes de EKS. Las instancias de la familia T no son compatibles con trunking solo por estar basadas en Nitro. Los Pods seleccionados que se creen o recreen recibirán la configuración prevista.

El controlador de recursos administrado conecta una **ENI trunk adicional** y asocia ENI branch a ella. La trunk no es la ENI `eth0` principal del nodo. Un Pod seleccionado usa una interfaz branch con sus grupos de seguridad; la delegación de prefijos no aumenta el límite de Pods branch. Los grupos de seguridad de Fargate usan una ruta administrada distinta.

| Modo / función | Consecuencia que debe comprobarse |
|---|---|
| SGPP `strict` | Comportamiento de los grupos de seguridad branch y ausencia de NAT de origen para los Pods; NodeLocal DNSCache y el destino de instancia de LoadBalancer/NodePort con `externalTrafficPolicy: Local` tienen restricciones documentadas |
| SGPP `standard` | Admite las rutas combinadas de políticas/DNS documentadas; con el comportamiento predeterminado de SNAT externo, el tráfico fuera de la VPC usa la dirección principal y los grupos de seguridad del nodo |
| Redes personalizadas más SGPP | Los grupos de seguridad del Pod tienen precedencia sobre los grupos de seguridad de ENIConfig |
| IPv6 | Compatible según la guía del servicio de EKS y las condiciones de versión/plataforma, incluido EC2 CNI 1.16 o posterior; la celda antigua “No” de la tabla de funciones del README no debe prevalecer sobre esa guía detallada |
| Windows / Auto Mode | Este mecanismo de SGPP no es compatible; Auto Mode tiene controles de red separados en las clases de nodo |

Los cambios de modo afectan a los Pods recién lanzados; planifique su recreación y verifique la ruta del tráfico. No dé por sentado que los mismos grupos de seguridad rigen todos los paquetes después de SNAT.

### Varias interfaces y Multus

VPC CNI 1.20 o posterior incluye compatibilidad nativa con varias NIC para instancias adecuadas que tengan varias tarjetas de red. `ENABLE_MULTI_NIC` y la configuración de NIC del Pod son distintos de Multus, y las aplicaciones deben usar las interfaces adicionales para aprovechar sus ventajas.

Multus es un complemento meta. La configuración de Multus compatible de AWS usa VPC CNI como **delegado principal**; no se admite usar VPC CNI para interfaces de orden superior. Las interfaces adicionales necesitan su propio complemento compatible, asignación de direcciones y administración del ciclo de vida.

| Requisito para interfaces adicionales | Por qué es importante |
|---|---|
| Interfaz dedicada e identificada | Un `eth1` codificado de forma fija puede hacer referencia a una interfaz administrada por IPAMD |
| `node.k8s.amazonaws.com/no_manage=true` en la ENI adicional | Impide que VPC CNI administre la interfaz de Multus |
| Direcciones asignadas por AWS/enrutables y subred/SG/rutas correctos | Una asignación arbitraria de `192.168.1.0/24` no es automáticamente válida en una ENI de EC2 |
| IPAM coordinado | Un rango compartido de `host-local` puede asignar duplicados en distintos nodos |
| Pruebas de políticas específicas para cada interfaz | Las interfaces adicionales y las rutas auxiliares IPv4 no quedan cubiertas automáticamente por todas las políticas de la interfaz principal |

`spec.config` de un NetworkAttachmentDefinition contiene el JSON de CNI elegido, incluida su versión compatible, el complemento, la interfaz principal real y la configuración de IPAM. El manifiesto genérico anterior de `ipvlan`/`eth1`/`host-local` omitía los requisitos previos anteriores y se ha sustituido por estos requisitos de implementación. Esta guía no afirma que exista una solución de Multus/IPAM implementada.

### Windows

Windows usa la ruta IPAM del controlador de recursos de VPC. Prepare los permisos del rol del clúster, la autenticación/entrada de acceso del rol del nodo Windows (`EC2_WINDOWS` cuando corresponda) y capacidad Linux/Fargate para CoreDNS. Windows Fargate, Auto Mode, Hybrid Nodes, IPv6, las redes personalizadas, SGPP y la política de red nativa de VPC CNI tienen restricciones documentadas.

El ConfigMap resultante del controlador debe incluir la siguiente entrada de IPAM para Windows. Esto muestra los datos requeridos, no indica que deba sobrescribirse un ConfigMap propiedad de un administrador:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: amazon-vpc-cni
  namespace: kube-system
data:
  enable-windows-ipam: 'true'
```

En una instalación **administrada por Helm**, los objetivos de prefijos de Windows usan claves distintas de las de Linux:

```yaml
enableWindowsIpam: 'true'
enableWindowsPrefixDelegation: 'true'
warmWindowsPrefixTarget: 1
warmWindowsIPTarget: 0
minimumWindowsIPTarget: 0
```

Revise el esquema de la compilación correspondiente, la propiedad de los campos y el ConfigMap resultante. No dé por sentado que un valor de Helm se acepta sin cambios como propiedad de configuración de un complemento de EKS. Las marcas del chart de Windows se asignan a `enable-windows-ipam` y `enable-windows-prefix-delegation`; los campos de objetivos de reserva también son específicos de Windows en este caso.

Tras comprobar esos requisitos previos y la AMI/versión, se puede usar el siguiente comando para el grupo de nodos:

```bash
eksctl create nodegroup --region "$EKS_REGION" --cluster "$CLUSTER_NAME" \
  --name windows-example --managed --node-type m5.large --nodes 2 \
  --node-ami-family WindowsServer2022FullContainer
```

El modo de IP secundaria de Windows normalmente usa una sola ENI y su límite de ranuras de direcciones, no la fórmula de varias ENI de Linux. La delegación de prefijos y los límites reales de kubelet requieren un dimensionamiento independiente.

## Solución de problemas

### Asignación de IP y planificación

Compruebe los eventos del Pod para distinguir un fallo de planificación de un fallo de asignación de sandbox/CNI:

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-node --tail=300
kubectl get nodes -o json | jq '.items[] | {name: .metadata.name, allocatablePods: .status.allocatable.pods}'
SUBNET_ID=subnet-0123456789abcdef0
aws ec2 describe-subnets --region "$EKS_REGION" --subnet-ids "$SUBNET_ID" \
  --query 'Subnets[].{SubnetId:SubnetId,AvailableIPs:AvailableIpAddressCount}'
```

`allocatablePods` es la capacidad de planificación de kubelet, no la utilización actual de IP. El recuento de direcciones disponibles de la subred no indica si hay un `/28` contiguo disponible. Compruebe los registros de IPAMD, el modo de asignación, los objetivos de reserva, los límites de ENI, los errores de API y el nodo afectado antes de elegir una solución.

### Cantidad de ENI

```bash
INSTANCE_ID=i-0123456789abcdef0
aws ec2 describe-instances --region "$EKS_REGION" --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AttachedENIs:length(NetworkInterfaces)}'
aws ec2 describe-instance-types --region "$EKS_REGION" --instance-types m5.large \
  --query 'InstanceTypes[].NetworkInfo.{MaxENI:MaximumNetworkInterfaces,IPv4PerENI:Ipv4AddressesPerInterface}'
```

La proyección original contaba una lista anidada de interfaces en vez de las interfaces en sí. La consulta corregida informa un recuento por instancia. Aún es necesario interpretar las tarjetas múltiples, las interfaces no administradas/trunk y los límites específicos de cada instancia.

### Introspección y métricas

Seleccione el Pod `aws-node` real del nodo afectado y mantenga abierta esta sesión de reenvío:

```bash
kubectl -n kube-system get pods -l k8s-app=aws-node -o wide
AWS_NODE_POD=aws-node-example
kubectl -n kube-system port-forward "pod/$AWS_NODE_POD" 61678:61678 61679:61679
```

Desde otra terminal local:

```bash
curl --fail http://127.0.0.1:61679/v1/enis
curl --fail http://127.0.0.1:61678/metrics
```

La introspección de IPAMD usa por defecto el puerto de loopback **61679**; las métricas de Prometheus usan el **61678**. `/v1/enis` no es un endpoint de métricas. Estos comandos usan curl local a través de la ruta de reenvío de Kubernetes; no necesitan un binario curl dentro de la imagen de CNI.

### Clasifique los errores antes de cambiar el clúster

| Observación | Qué investigar antes de actuar |
|---|---|
| `InsufficientFreeAddressesInSubnet` | Direcciones realmente libres, asignación de reserva, subredes seleccionadas y ampliación de capacidad planificada |
| `InsufficientCidrBlocks` | Disponibilidad/fragmentación de prefijos contiguos y reservas de subredes |
| Error de límite de ENI/SG | La cuota concreta, el tipo de instancia/interfaz y los objetos en uso; evite eliminar grupos de seguridad no relacionados |
| Fallo al crear la ENI | Error detallado de AWS, rol de credenciales de CNI, permisos/condiciones, cuota y conectividad de API |
| Espera de una IP para un Pod | Estado de IPAMD, retrasos del controlador/API, limitación de solicitudes, eventos del sandbox y disponibilidad de la dirección |

Reiniciar IPAMD, ampliar una instancia o conceder más permisos al rol del nodo no es una solución universal. Recopile primero las pruebas y aplique un cambio revisado al componente que realmente administra la operación fallida.

### Actualización de diciembre de 2026: identidad de Pod en VPC Flow Logs y estado de la ruta de red de AWS

**Metadatos de EKS en VPC Flow Logs.** Según el [anuncio del 19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-vpc-flow-logs-amazon-eks-metadata/), los registros de flujo pueden identificar el Pod asociado a una dirección, lo que aborda el problema de reutilización de las direcciones de los grupos de reserva y los prefijos tratado en este capítulo: cuando se inicia la investigación, es posible que otro Pod ya use la misma IP. Los campos están disponibles para Pods en instancias EC2 que usan Amazon VPC CNI (Auto Mode de EKS, grupos de nodos administrados y nodos autoadministrados), en todas las Regiones donde está disponible EKS, sin cargos adicionales a los de la entrega y el almacenamiento estándar de registros de flujo. Según [Registros de flujo](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), son campos de formato personalizado de la versión 12:

| Campos | Contenido |
|---|---|
| `eks-cluster-arn`, `eks-pod-name`, `eks-pod-uid`, `eks-pod-namespace`, `eks-node-name` | Clúster, identidad del Pod (el UID permite distinguir un Pod sustituido que tenga el mismo nombre) y nodo |
| `eks-label-app`, `eks-label-app-kubernetes-io-name`, `-instance`, `-managed-by`, `-version`, `-component` | Seis etiquetas comunes como `key=value` |
| `eks-label-1` a `eks-label-4` | Otras etiquetas en orden alfabético por clave, excepto las seis anteriores y las etiquetas del sistema de Kubernetes, como `pod-template-hash`; las claves de más de 128 bytes se truncan |

El Pod es aquel cuya dirección aparece en `pkt-srcaddr` para el tráfico de salida y en `pkt-dstaddr` para el tráfico de entrada; si esa dirección no pertenece a un Pod, el campo contiene `-`. Incluir estos campos requiere permiso para llamar a `eks:ListClusters`. AWS describe los campos de metadatos como aproximaciones de mejor esfuerzo que pueden faltar o ser inexactas, así que correlaciónelos con los registros de IPAMD y las pruebas de eventos anteriores en lugar de sustituirlos.

```text
${version} ${interface-id} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${action} ${eks-pod-namespace} ${eks-pod-name} ${eks-pod-uid} ${eks-node-name}
```

SNAT oculta el Pod. La referencia de registros de flujo resuelve el Pod para el tráfico de salida a partir de la dirección en `pkt-srcaddr` y escribe `-` cuando esa dirección no pertenece a un Pod. El tráfico al que el nodo aplica NAT de origen usando su dirección principal (el comportamiento predeterminado para destinos fuera del CIDR de la VPC; consulte la tabla de SGPP anterior) lleva la dirección del nodo, por lo que sus campos de Pod muestran `-`, aunque lo haya enviado un Pod. Esto se deduce de los dos comportamientos documentados; no se observó en un clúster durante la redacción del documento.

**Monitores de rendimiento de CloudWatch Network Monitoring.** Según el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudwatch-network-path-monitoring/), un monitor de rendimiento informa la latencia por ruta, una puntuación de impacto de red y el volumen de tráfico de las VPC que se seleccionen. Abarca rutas dentro de las zonas de disponibilidad y entre ellas, entre Regiones y hacia servicios de AWS, para TCP, UDP e ICMP, sin agentes y a partir de la telemetría que AWS ya recopila. Cada ruta se puntúa en función de su propio historial y de otras rutas medidas al mismo tiempo. Complementa a los monitores de flujo, que usan agentes en EC2 y EKS para encontrar conexiones afectadas. La [lista de Regiones](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor-Regions.html) incluye Asia Pacífico (Seúl). Úselo en el paso de clasificación anterior: una puntuación de impacto alta en la ruta entre las zonas de disponibilidad de dos Pods apunta a la red de AWS (póngase en contacto con AWS Support); si la ruta está en buen estado, vuelva a investigar IPAMD, NetworkPolicy y la aplicación.

## Prácticas recomendadas

Planifique la capacidad de las subredes según los Pods previstos, los grupos de reserva, el crecimiento y el solapamiento durante fallos o sustituciones. Un rango `/19` o RFC 6598 es una opción de diseño de ejemplo, no un requisito universal. Asocie los CIDR nuevos, cree las subredes/rutas necesarias y planifique conjuntamente la adopción de CNI y de las cargas de trabajo.

Elija una sola estrategia de grupo de reserva. Un ejemplo de prefijos IPv4 que usa objetivos de IP libre e IP total es:

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

No interprete un `WARM_PREFIX_TARGET` adicional como un objetivo efectivo independiente cuando se hayan establecido esos objetivos de IP. Supervise los fallos de asignación y las restricciones reales de recursos, en lugar de deducir que todo está bien basándose únicamente en el tamaño del clúster.

### Métricas y alertas

El código publicado de IPAMD exporta `awscni_total_ip_addresses`, `awscni_assigned_ip_addresses` y el contador `awscni_no_available_ip_addresses`. Las métricas de total/asignadas describen el **grupo asignado por IPAMD**, no el espacio total de subred de la VPC. Con objetivos pequeños de reserva, una proporción alta de asignadas/total puede ser legítima; el período de enfriamiento, las interfaces branch, la familia de IP y la capacidad de kubelet requieren contexto adicional.

Los CRD y selectores de Prometheus Operator deben estar configurados previamente. Para un CNI administrado por Helm, el chart puede crear un PodMonitor con este **ejemplo para un clúster IPv4**:

```yaml
podMonitor:
  create: true
  labels:
    release: prometheus
  interval: 30s
  relabelings:
  - sourceLabels:
    - __meta_kubernetes_pod_node_name
    targetLabel: node
  - targetLabel: cluster
    replacement: example-cluster
  - targetLabel: ip_family
    replacement: ipv4
  - targetLabel: job
    replacement: aws-vpc-cni
```

Sustituya la etiqueta de clúster de ejemplo, adapte el selector `release` y establezca etiquetas de familia de IP que sean veraces; las etiquetas no detectan la familia del clúster. El chart recopila datos del puerto con nombre `metrics` del agente y del puerto `agentmetrics` del agente de políticas habilitado. Un complemento administrado por EKS necesita un recopilador/PodMonitor configurado de forma independiente, en lugar de instalar una segunda versión de CNI de Helm.

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: vpc-cni-signals
  namespace: monitoring
  labels:
    release: prometheus
spec:
  groups:
  - name: vpc-cni
    rules:
    - record: vpc_cni:allocated_ipv4_pool_utilization:ratio
      expr: (awscni_assigned_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"} / awscni_total_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"})
        and (awscni_total_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"} > 0)
    - alert: CniHighAllocatedIPv4PoolUtilization
      expr: vpc_cni:allocated_ipv4_pool_utilization:ratio > 0.9
      for: 5m
      labels:
        severity: info
      annotations:
        summary: Most currently allocated IPAMD IPv4 addresses are assigned
        description: This is allocated-pool utilization, not subnet exhaustion. Check
          warm targets, assignment failures and available subnet space.
    - alert: CniIPAssignmentFailures
      expr: increase(awscni_no_available_ip_addresses{job="aws-vpc-cni"}[5m]) > 0
      for: 1m
      labels:
        severity: warning
      annotations:
        summary: IPAMD could not assign an available IP address
    - alert: CniMetricsScrapeFailed
      expr: up{job="aws-vpc-cni"} == 0
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: A known CNI metrics endpoint cannot be scraped
```

La proporción del grupo se limita a IPv4 y a un denominador observado positivo. Es una señal informativa para ajustar la configuración, no una prueba de agotamiento de la subred. El contador de fallos de asignación indica que se produjo un fallo real de asignación. Un fallo de recopilación es distinto de un destino desaparecido; compare por separado el inventario previsto de nodos/componentes. La falta de datos no significa que el valor sea cero y esté en buen estado. Ajuste los umbrales, las etiquetas y el enrutamiento de notificaciones en el entorno de monitorización real.

## Referencias

- [Documentación de VPC CNI 1.23.2](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [Valores de VPC CNI Helm](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/values.yaml)
- [Metadatos de versión del chart](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/Chart.yaml)
- [Manifiesto publicado de CNI](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/config/master/aws-k8s-cni.yaml)
- [Implementación de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/ipamd.go)
- [Servidor de introspección de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/introspect.go)
- [Almacén de datos de IPAM](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/datastore/data_store.go)
- [Definiciones de métricas de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/utils/prometheusmetrics/prometheusmetrics.go)
- [Agente de políticas de red 1.4.3](https://github.com/aws/aws-network-policy-agent/blob/v1.4.3/README.md)
- [Índice del chart de Helm de AWS](https://aws.github.io/eks-charts/index.yaml)
- [Grupos de seguridad para Pods de EKS](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [Consideraciones operativas de SGPP](https://docs.aws.amazon.com/eks/latest/best-practices/sgpp.html)
- [Límites de compatibilidad de Multus en EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-multus.html)
- [Redes de Windows en EKS](https://docs.aws.amazon.com/eks/latest/userguide/windows-support.html)
- [Compatibilidad con IPv6 de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)
- [Configuración IPv6 de eksctl](https://docs.aws.amazon.com/eks/latest/eksctl/vpc-ip-family.html)
- [Configuración de IAM de CNI](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)
- [Administración de VPC CNI en EKS](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [Condiciones de las políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [Habilitar las políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Límites de asignación de prefijos y capacidad de Pods](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [VPC Flow Logs: registros de flujo](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html) (campos de metadatos de EKS)
- [Monitores de rendimiento de CloudWatch Network Monitoring](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor.html)

## Cuestionario

Compruebe lo que sabe con el [Cuestionario de VPC CNI](../quizzes/networking/01-vpc-cni-quiz.md).
