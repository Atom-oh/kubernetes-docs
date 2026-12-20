# Amazon VPC CNI

> **Referencia de revisión**: VPC CNI / Helm chart 1.23.2; agente de políticas de red 1.4.3.
> **Última revisión**: 16 de octubre de 2026 (referencia de versiones).
> **Última actualización**: 15 de diciembre de 2026.
>
> **Listado actual del complemento de EKS**: AWS indica `v1.23.1-eksbuild.1` para Kubernetes 1.31–1.37.
>
> **Versión fijada de ejemplo**: los ejemplos de configuración siguientes usan la versión upstream/Helm 1.23.2. Las versiones upstream, de Helm y de EKS `eksbuild` son identificadores distintos. Comprueba la disponibilidad para la versión real del clúster y la Región.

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

Amazon VPC CNI proporciona redes de Pod nativas de VPC en nodos EC2 estándar de EKS. Los comandos de DaemonSet `aws-node` de esta guía están dirigidos a esa instalación. Auto Mode ejecuta componentes de red administrados como servicios de nodo; Fargate y Windows utilizan rutas de administración distintas. Consulta la [descripción general](README.md) antes de aplicar instrucciones para EC2/Linux a otro modo de cómputo.

Los Pods usan direcciones enrutables de VPC sin necesidad de encapsulación de superposición. El enrutamiento, los grupos de seguridad, las políticas de red, los límites de ENI/IP y el comportamiento de las aplicaciones siguen determinando la conectividad y el rendimiento. EKS admite **direccionamiento IPv4 o IPv6 para Pod/Service**, seleccionado al crear el clúster; no admite Pods ni Services de doble pila. Una VPC de doble pila o el auxiliar de salida IPv4 de un Pod IPv6 son conceptos distintos.

### Arquitectura

| Componente | Responsabilidad |
|---|---|
| Runtime de contenedores / binario CNI | El runtime invoca CNI para el sandbox del Pod; el plugin de AWS solicita una dirección y configura su espacio de nombres de red. |
| IPAMD | Mantiene los pools de direcciones y administra las ENI/IP ordinarias necesarias en los nodos EC2 Linux. |
| Controlador de políticas de red de EKS / agente de nodo | El controlador administrado resuelve los endpoints de las políticas; `aws-eks-nodeagent` aplica las políticas compatibles mediante eBPF cuando está habilitado. |
| Controlador de recursos de VPC | Administra funciones como las interfaces de rama/troncales y la asignación de direcciones de Windows, según sus propios requisitos previos. |

El diagrama anterior identificaba el binario CNI como invocado directamente por kubelet. Actualmente, Kubernetes delega la administración de CNI al runtime de contenedores.

### Modos de asignación de IP

| Propiedad | Direcciones IPv4 secundarias | Delegación de prefijos |
|---|---|---|
| Asignación | Direcciones secundarias individuales en una ENI | Prefijos IPv4 `/28` con 16 direcciones; IPv6 usa prefijos `/80` |
| Capacidad | Limitada por las ranuras de interfaz/dirección y la configuración de kubelet | Más direcciones por ranura, sujeto a hardware compatible, prefijos libres y límites de kubelet/recursos |
| Compensación de la asignación | Asignación de direcciones granular | Asigna un bloque a la vez; los objetivos cálidos pueden reservar direcciones sin usar |
| Selección | Elige según la compatibilidad y la demanda medida | Verifica la compatibilidad con Nitro, la fragmentación de subredes, la rotación de cargas de trabajo y las combinaciones de funciones |

La delegación de prefijos no es un requisito universal para un clúster grande y no crea espacio de direcciones en una subred agotada.

## Modelo de red

### Arquitectura de ENI

En el modo ordinario de IPv4 secundario, cada ENI tiene una dirección principal y direcciones adicionales disponibles para CNI. La ENI principal también transporta la dirección principal del nodo. Las ENI adicionales pueden proporcionar más direcciones secundarias para los Pods. Las redes personalizadas cambian qué interfaces/subredes proporcionan las direcciones de los Pods; los modos de prefijos y ENI de rama tienen reglas de asignación distintas.

```text
Linux EC2 node (ordinary secondary-IPv4 illustration)
├── Primary ENI: node primary IP + secondary IPs for Pods
├── Additional ENI: its primary IP + secondary IPs for Pods
└── Additional ENI: its primary IP + secondary IPs for Pods
```

### Límites de ENI/IP según el tipo de instancia

| Tipo de instancia | Máx. de ENI | Ranuras IPv4 por ENI | maxPods heredado de inicialización con IP secundaria |
|---|---|---|---|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |
| m5.8xlarge | 8 | 30 | 234 |

El cálculo histórico es **`ENIs × (IPv4 slots per ENI − 1) + 2`**. El `+2` representa los dos Pods del sistema con red del host en ese cálculo de inicialización; para m5.large, `3 × 9 + 2 = 29`. Esto no significa que todas las implementaciones actuales tengan siempre exactamente dos Pods con red del host.

Estos son valores heredados de inicialización, no recomendaciones universales actuales de densidad de Pods. La delegación de prefijos, las redes personalizadas, las interfaces de rama, las múltiples tarjetas de red, la CPU/memoria y `maxPods` de kubelet son factores relevantes. Los grupos de nodos administrados de EKS limitan `maxPods` a 110 para instancias con menos de 30 vCPU y a 250 en los demás casos. Inspecciona la capacidad asignable del nodo real.

### Delegación de prefijos

Un fragmento de configuración del complemento administrado de EKS para el modo de prefijo IPv4 en Linux es:

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

Combínalo con la configuración prevista del complemento mediante el procedimiento de administración que aparece más abajo. En una instalación administrada con Helm, la asignación `env` equivalente debe ir en los valores de Helm. Es posible que el administrador elegido reconcilie los cambios directos realizados con `kubectl set env`.

La asignación IPv4 necesita bloques `/28` contiguos adecuados, no solo un valor positivo de `AvailableIpAddressCount`. Verifica las reservas/fragmentación de subredes y las instancias Nitro compatibles. Habilitar los prefijos no aumenta automáticamente el límite de Pods de todos los kubelets existentes ni el límite de Pods con ENI de rama.

## Instalación y configuración

### Determinar la propiedad y la compatibilidad

Usa las credenciales configuradas de AWS CLI y un contexto de Kubernetes para el clúster previsto. Empieza con consultas de solo lectura:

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

Una `ResourceNotFoundException` de EKS para `describe-addon` no demuestra que no haya ningún CNI instalado: puede que sea autoadministrado. Inspecciona el DaemonSet existente, el ServiceAccount, las versiones de Helm, la configuración y el modelo de IAM antes de elegir **un** administrador. Las redes de Auto Mode no se instalan mediante este flujo de trabajo.

### Complemento administrado de EKS existente

Exporta la configuración existente e inspecciona el esquema de la compilación compatible seleccionada:

```bash
umask 077
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni > vpc-cni-before.json
jq -r '.addon.configurationValues // "{}"' vpc-cni-before.json > vpc-cni-config.json
: "${VPC_CNI_ADDON_VERSION:?Select a compatible EKS add-on build from the metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" \
  --addon-name vpc-cni --addon-version "$VPC_CNI_ADDON_VERSION"
```

Revisa las versiones intermedias de actualización necesarias y los cambios de la versión. Edita `vpc-cni-config.json` para conservar la configuración existente prevista e incorporar solo los cambios seleccionados. No des por sentado que una carga parcial o una opción de conflicto conserva automáticamente todos los ajustes. Confirma los permisos de IAM de CNI y el rol de IRSA/Pod Identity configurado; IPv6 necesita los permisos correspondientes.

Para un complemento ya administrado, una actualización revisada puede usar:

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

`PRESERVE` es una opción explícita para gestionar conflictos; verifica el entorno, las imágenes y el comportamiento resultantes. Vuelve a comprobar el ID de actualización registrado hasta que su estado sea `Successful`; si es `Failed` o `Cancelled`, inspecciona los errores antes de continuar. Solo entonces comprueba el complemento y el DaemonSet resultantes:

```bash
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system rollout status daemonset/aws-node --timeout=10m
```

Que se acepte una solicitud a la API o que un DaemonSet anterior esté listo no demuestra que esta actualización ni la validación de red hayan finalizado.

Para crear un complemento administrado que no exista, después de preparar la instalación/la propiedad, la operación de creación es independiente:

```bash
aws eks create-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json
```

No llames repetidamente a `create-addon` para activar funciones individuales y no fuerces `OVERWRITE` sobre una instalación existente personalizada sin un plan de migración.

### Instalación administrada con Helm

Fija la versión de todo el chart, que también selecciona los componentes coincidentes de init y del agente de políticas. Sobrescribir solo dos etiquetas de imagen no actualiza el resto del chart:

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm show values eks/aws-vpc-cni --version 1.23.2 > chart-defaults.yaml
helm template aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml > rendered-cni.yaml
```

Prepara `helm-values.yaml` para la familia IP real, el ServiceAccount/IAM de CNI y las funciones seleccionadas. Los ejemplos básicos para Linux de esta guía usan IPv4. Revisa los recursos renderizados antes de aplicarlos:

```bash
helm upgrade --install aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml --wait --timeout 10m
```

Estos comandos presuponen una instalación limpia o administrada con Helm. Los recursos existentes administrados por EKS o por el proceso de inicialización requieren una migración de propiedad planificada. El acceso al registro/partición de EKS y los requisitos previos para extraer imágenes también deben corresponder al entorno.

### Valores de configuración importantes

| Ajuste | Significado | Diferencia entre referencia y valor predeterminado |
|---|---|---|
| `WARM_IP_TARGET` | Direcciones libres deseadas para nuevas asignaciones ordinarias de Pod | No establecido de forma predeterminada; no es un máximo estricto |
| `MINIMUM_IP_TARGET` | Límite mínimo del total de direcciones asignadas | No establecido de forma predeterminada; si se usa, combinar con un objetivo positivo de IP cálidas |
| `WARM_ENI_TARGET` | Capacidad cálida de ENI deseada | Valor predeterminado publicado: 1; los objetivos de IP lo sustituyen |
| `WARM_PREFIX_TARGET` | Prefijos IPv4 libres deseados | El chart/manifest publicado establece 1; la documentación del daemon sin empaquetar indica que no se establece |
| `ENABLE_PREFIX_DELEGATION` | Selecciona la asignación de prefijos | Valor predeterminado del chart para Linux: `"false"` |
| `AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG` | Selecciona el comportamiento de redes personalizadas | Valor predeterminado: `"false"` |
| `ENI_CONFIG_LABEL_DEF` | Clave de etiqueta del nodo que selecciona ENIConfig | Valor predeterminado del daemon: `k8s.amazonaws.com/eniConfig`; los ejemplos basados en zona lo sustituyen |
| `ENABLE_POD_ENI` | Habilita la integración de EC2 Pod-ENI | Valor predeterminado: `"false"`; siguen aplicándose otros requisitos previos de SGPP |
| `POD_SECURITY_GROUP_ENFORCING_MODE` | Comportamiento de enrutamiento/SNAT/grupos de seguridad de SGPP | Valor predeterminado: `strict` |
| `NETWORK_POLICY_ENFORCING_MODE` | Comportamiento de las políticas de red mientras se configuran las reglas de un Pod nuevo | Valor predeterminado: `standard` |

Los dos ajustes de modo de aplicación controlan sistemas diferentes. Los valores de entorno en las cargas de configuración de EKS son cadenas.

### Redes personalizadas (ENIConfig)

Crea subredes de Pod y grupos de seguridad reales en la VPC/AZ prevista y, después, referencia sus ID:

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

Habilita las redes personalizadas y utiliza la etiqueta de zona real del nodo:

```json
{
  "env": {
    "AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG": "true",
    "ENI_CONFIG_LABEL_DEF": "topology.kubernetes.io/zone"
  }
}
```

Una anotación explícita de ENIConfig en el nodo tiene prioridad sobre la etiqueta. Los objetos ENIConfig por sí solos no habilitan las redes personalizadas. Planifica el enrutamiento, las reglas de DNS/seguridad, la capacidad de direcciones y la transición de cargas de trabajo/nodos; los Pods actuales no se trasladan a una subred nueva simplemente porque exista un CIDR o ENIConfig nuevo.

## Administración de direcciones IP

### Ajuste del pool cálido

Usa la demanda y rotación de Pods medidas, el espacio de direcciones disponible y los límites de la API de EC2. Estos son objetivos de ejemplo alternativos, no prescripciones basadas únicamente en el tamaño del clúster:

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

`MINIMUM_IP_TARGET` es un límite mínimo de asignación total; `WARM_IP_TARGET` apunta a las direcciones libres. Tienen prioridad sobre la estrategia de objetivos cálidos de ENI/prefijos. Con la delegación de prefijos, las asignaciones siguen realizándose en unidades del tamaño de un prefijo. Una mayor capacidad cálida puede reducir las esperas de asignación, pero consume direcciones, y los cambios agresivos pueden aumentar las llamadas a la API.

### Adición de un CIDR secundario

Primero revisa las asociaciones existentes, la superposición con las redes conectadas, las restricciones de CIDR de VPC y los requisitos de subred/enrutamiento:

```bash
VPC_ID=vpc-0123456789abcdef0
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

Lo siguiente usa ID y espacio de direcciones ilustrativos; ejecútalo solo como parte del plan de VPC revisado:

```bash
aws ec2 associate-vpc-cidr-block --region "$EKS_REGION" \
  --vpc-id "$VPC_ID" --cidr-block 100.64.0.0/16
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

Confirma que la asociación del nuevo CIDR esté **associated**, y no todavía en proceso de asociación, antes de crear una subred en él:

```bash
aws ec2 create-subnet --region "$EKS_REGION" --vpc-id "$VPC_ID" \
  --cidr-block 100.64.0.0/19 --availability-zone ap-northeast-2a
```

La subred también necesita su tabla de rutas prevista, reglas de seguridad y selección de CNI. Los Pods existentes mantienen su red actual hasta que se realice la transición planificada. RFC 6598 `100.64.0.0/10` es espacio de direcciones compartido, no capacidad privada única a nivel global; comprueba si hay superposiciones con todos los entornos conectados.

### Configuración de clúster IPv6

La familia IP se selecciona al crear el clúster y no puede cambiarse después. La interfaz oficial de `eksctl` usa un **archivo de configuración**, no una marca `--ip-family`. Este es un ejemplo de esquema:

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

Sustituye la versión/Región de ejemplo, elige imágenes de nodo compatibles y revisa el acceso y los endpoints de VPC, así como la configuración de IAM, antes de crear el clúster. Las versiones de los complementos omitidas aquí se resuelven mediante la ruta compatible de EKS/eksctl; inspecciona y fija las compilaciones compatibles necesarias para una implementación controlada. `iam.withOIDC` y los complementos administrados/grupo de nodos reflejan los requisitos previos documentados de eksctl para IPv6.

```bash
eksctl create cluster --config-file ipv6-cluster.yaml
```

Esta auditoría no creó ningún clúster. Las comprobaciones locales de ayuda/esquema de CLI se hicieron con eksctl 0.229.0; no constituyen una validación en vivo de las redes, IAM ni las compilaciones disponibles en la Región.

IPv6 requiere rutas compatibles con Linux Nitro/Fargate y asignación de prefijos; Windows no es compatible. Los Pods IPv6 pueden tener una interfaz auxiliar de salida IPv4. La documentación del agente de políticas indica que las políticas IPv6 en la interfaz principal no protegen el tráfico IPv4 de ese auxiliar. Si el diseño requiere eliminar esa ruta, revisa `ENABLE_V4_EGRESS`, las dependencias y la actualización gradual de Pods, en lugar de dar por sentado que la política IPv6 por sí sola la bloquea.

## Compatibilidad con políticas de red

### Aplicación nativa

La compatibilidad estándar con políticas eBPF nativas se introdujo en VPC CNI 1.14. La documentación actual de EKS indica VPC CNI 1.21.0 o posterior para `NetworkPolicy` estándar y `ClusterNetworkPolicy` de administración ([requisitos de políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)); la referencia revisada 1.23 aún debe ajustarse al clúster y la plataforma.

```json
{
  "enableNetworkPolicy": "true"
}
```

`"enableNetworkPolicy": "true"` es la configuración documentada con valor de cadena. Los nodos Linux EC2 compatibles pueden usar esta implementación; Fargate y Windows no usan su mecanismo de aplicación. Auto Mode tiene su propia implementación administrada. Los controles Admin/Baseline de EKS `ClusterNetworkPolicy` y `ApplicationNetworkPolicy` de DNS de Auto Mode son extensiones, no alias de `NetworkPolicy` estándar.

En el modo estándar, los Pods nuevos permiten inicialmente el tráfico mientras se resuelven las reglas de las políticas. Se puede elegir deliberadamente un comportamiento de inicio más estricto:

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "NETWORK_POLICY_ENFORCING_MODE": "strict"
  }
}
```

El modo estricto requiere que la cobertura de políticas para DNS y otro tráfico necesario esté correctamente configurada antes de que se inicien las cargas de trabajo. No configura el ajuste independiente de SGPP `POD_SECURITY_GROUP_ENFORCING_MODE`.

### Ejemplo de NetworkPolicy

Requisitos previos: el espacio de nombres `app` contiene cargas de trabajo frontend/backend administradas por un controlador; los Pods backend escuchan en TCP 8080. AWS indica actualmente que `metadata.ownerReferences` es importante para una aplicación fiable y exige que los números de puerto del Service/contenedor coincidan (y que también coincidan los nombres en el caso de puertos con nombre).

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

El selector de Pod de origen está limitado al mismo espacio de nombres. Esta regla aísla el tráfico de entrada a los Pods backend seleccionados y permite el tráfico coincidente desde frontend al puerto 8080; no deniega el tráfico de salida del backend ni autentica a un usuario de la aplicación. Ten en cuenta otras políticas coincidentes y el comportamiento del nivel Admin. Valida tanto los flujos permitidos como los denegados con Pods administrados por Deployment/Job, en lugar de depender de Pods de diagnóstico independientes.

### Verificación y diagnóstico

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-eks-nodeagent --tail=200
kubectl get networkpolicy -A
kubectl get policyendpoints.networking.k8s.aws -A
```

Estos son registros del **agente de nodo**; el controlador de políticas se ejecuta en el plano de control administrado por EKS. Los objetos PolicyEndpoint son estado generado, no objetos que se deban editar/eliminar a la ligera.

En un nodo Linux autorizado con la CLI de políticas instalada:

```bash
sudo /opt/cni/bin/aws-eks-na-cli ebpf progs
sudo /opt/cni/bin/aws-eks-na-cli ebpf maps
```

La herramienta es `aws-eks-na-cli`, no `ebpf-sdk list-maps`. Inspecciona el nodo afectado y distingue entre los registros de procesos, los registros de eventos de políticas configurados y la entrega a CloudWatch. Habilitar la entrega de registros externos también requiere la configuración y los permisos de IAM adecuados.

## Funciones avanzadas

### Grupos de seguridad para Pods

Los grupos de seguridad seleccionados ya deben existir con las reglas adecuadas para DNS, API, aplicaciones y rutas de retorno:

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

Este es un ejemplo de configuración de **EC2** que selecciona el comportamiento estándar de SGPP:

```json
{
  "env": {
    "ENABLE_POD_ENI": "true",
    "POD_SECURITY_GROUP_ENFORCING_MODE": "standard"
  }
}
```

No se trata de una instalación completa de SGPP. Verifica los tipos de instancia compatibles con trunking, los permisos del controlador de recursos de VPC del rol del clúster, los permisos de CNI, la capacidad de las subredes y los requisitos previos pertinentes de EKS. Las instancias de la familia T no son compatibles con trunking solo por estar basadas en Nitro. Los Pods seleccionados que se creen o se vuelvan a crear reciben la configuración prevista.

El controlador de recursos administrado adjunta una **ENI troncal adicional** y asocia las ENI de rama a ella. La troncal no es la ENI `eth0` principal del nodo. Un Pod seleccionado usa una interfaz de rama con sus grupos de seguridad; la delegación de prefijos no aumenta el límite de Pods de rama. Los grupos de seguridad de Fargate usan su ruta administrada independiente.

| Modo / función | Consecuencia que se debe verificar |
|---|---|
| SGPP `strict` | Comportamiento de los grupos de seguridad de rama y ausencia de NAT de origen de Pod; NodeLocal DNSCache y el uso de LoadBalancer/NodePort dirigido a instancias con `externalTrafficPolicy: Local` tienen restricciones documentadas |
| SGPP `standard` | Admite las rutas combinadas documentadas de políticas/DNS; con el comportamiento predeterminado de SNAT externo, el tráfico fuera de la VPC usa la dirección principal/grupos de seguridad del nodo |
| Redes personalizadas más SGPP | Los grupos de seguridad del Pod tienen prioridad sobre los grupos de seguridad de ENIConfig |
| IPv6 | Compatible según la guía del servicio EKS, sujeto a las condiciones de versión/plataforma, incluido EC2 CNI 1.16 o posterior; la celda «No» de la tabla de funciones del README anterior no debe prevalecer sobre esas instrucciones detalladas |
| Windows / Auto Mode | Este mecanismo de SGPP no es compatible; Auto Mode tiene controles de red independientes basados en clases de nodo |

Los cambios de modo afectan a los Pods que se inicien después; planifica su recreación y verifica la ruta del tráfico. No supongas que los mismos grupos de seguridad rigen todos los paquetes después de SNAT.

### Varias interfaces y Multus

VPC CNI 1.20 o posterior tiene compatibilidad nativa con varias NIC para instancias adecuadas que tengan varias tarjetas de red. Su configuración `ENABLE_MULTI_NIC` y de NIC de Pod es distinta de Multus, y las aplicaciones deben usar las interfaces adicionales para beneficiarse de ellas.

Multus es un metaplugin. La configuración de Multus compatible con AWS utiliza VPC CNI como **delegado principal**; no se admite usar VPC CNI para interfaces de orden superior. Las interfaces adicionales necesitan su propio plugin compatible, asignación de direcciones y administración del ciclo de vida.

| Requisito para interfaces adicionales | Por qué es importante |
|---|---|
| Interfaz dedicada e identificada | Un `eth1` codificado puede referirse a una interfaz administrada por IPAMD |
| `node.k8s.amazonaws.com/no_manage=true` en la ENI adicional | Impide que VPC CNI administre la interfaz de Multus |
| Direcciones asignadas por AWS/enrutables y subred/SG/rutas correctos | Una asignación arbitraria `192.168.1.0/24` no es automáticamente válida en una ENI de EC2 |
| IPAM coordinado | Un rango compartido de `host-local` puede asignar direcciones duplicadas en distintos nodos |
| Pruebas de políticas específicas para cada interfaz | Las interfaces adicionales y las rutas auxiliares IPv4 no están cubiertas automáticamente por todas las políticas de la interfaz principal |

El `spec.config` de un NetworkAttachmentDefinition contiene el JSON de CNI elegido, incluida su versión compatible, el plugin, la interfaz principal real y la configuración IPAM. El manifest genérico anterior de `ipvlan`/`eth1`/`host-local` omitía los requisitos previos anteriores y se ha sustituido por estos requisitos de implementación. Esta guía no afirma que exista una solución de Multus/IPAM implementada.

### Windows

Windows usa la ruta IPAM del controlador de recursos de VPC. Prepara los permisos del rol del clúster, la autenticación/entrada de acceso del rol de nodo de Windows (`EC2_WINDOWS` cuando corresponda) y la capacidad de Linux/Fargate para CoreDNS. Windows Fargate, Auto Mode, Hybrid Nodes, IPv6, las redes personalizadas, SGPP y las políticas de red nativas de VPC-CNI tienen restricciones documentadas.

El ConfigMap resultante del controlador debe incluir la siguiente entrada de IPAM de Windows. Esto muestra los datos necesarios, no una instrucción para sobrescribir un ConfigMap propiedad de un administrador:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: amazon-vpc-cni
  namespace: kube-system
data:
  enable-windows-ipam: 'true'
```

En una instalación **administrada con Helm**, los objetivos de prefijo de Windows usan claves distintas de las de Linux:

```yaml
enableWindowsIpam: 'true'
enableWindowsPrefixDelegation: 'true'
warmWindowsPrefixTarget: 1
warmWindowsIPTarget: 0
minimumWindowsIPTarget: 0
```

Revisa el esquema de la compilación correspondiente, la propiedad de los campos y el ConfigMap resultante. No des por sentado que un valor de Helm se acepta sin cambios como propiedad de configuración del complemento de EKS. Las marcas de Windows del chart corresponden a `enable-windows-ipam` y `enable-windows-prefix-delegation`; los campos de objetivos cálidos también son específicos de Windows en este caso.

Después de comprobar esos requisitos previos y la AMI/versión, se puede usar este comando para un grupo de nodos:

```bash
eksctl create nodegroup --region "$EKS_REGION" --cluster "$CLUSTER_NAME" \
  --name windows-example --managed --node-type m5.large --nodes 2 \
  --node-ami-family WindowsServer2022FullContainer
```

El modo de IP secundaria de Windows suele usar una ENI y su límite de ranuras de direcciones, no la fórmula Linux para varias ENI. La delegación de prefijos y los límites reales de kubelet requieren un dimensionamiento aparte.

## Solución de problemas

### Asignación de IP y programación

Comprueba los eventos del Pod para distinguir entre un error de programación y un error de asignación de sandbox/CNI:

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-node --tail=300
kubectl get nodes -o json | jq '.items[] | {name: .metadata.name, allocatablePods: .status.allocatable.pods}'
SUBNET_ID=subnet-0123456789abcdef0
aws ec2 describe-subnets --region "$EKS_REGION" --subnet-ids "$SUBNET_ID" \
  --query 'Subnets[].{SubnetId:SubnetId,AvailableIPs:AvailableIpAddressCount}'
```

`allocatablePods` es la capacidad de programación de kubelet, no la utilización actual de IP. El recuento de direcciones disponibles de la subred no indica si hay un `/28` contiguo disponible. Comprueba los registros de IPAMD, el modo de asignación, los objetivos cálidos, los límites de ENI, los errores de API y el nodo afectado antes de elegir una solución.

### Recuento de ENI

```bash
INSTANCE_ID=i-0123456789abcdef0
aws ec2 describe-instances --region "$EKS_REGION" --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AttachedENIs:length(NetworkInterfaces)}'
aws ec2 describe-instance-types --region "$EKS_REGION" --instance-types m5.large \
  --query 'InstanceTypes[].NetworkInfo.{MaxENI:MaximumNetworkInterfaces,IPv4PerENI:Ipv4AddressesPerInterface}'
```

La consulta original contaba una lista anidada de interfaces, no las propias interfaces. La consulta corregida muestra un recuento por instancia. Aún hay que interpretar las múltiples tarjetas, las interfaces no administradas/de troncal y los límites específicos de cada instancia.

### Inspección y métricas

Selecciona el Pod `aws-node` real del nodo afectado y mantén abierta esta sesión de reenvío:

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

La introspección de IPAMD usa de forma predeterminada el puerto loopback **61679**; las métricas de Prometheus usan **61678**. `/v1/enis` no es un endpoint de métricas. Estos comandos usan curl local a través de la ruta de reenvío de Kubernetes; no requieren un binario curl dentro de la imagen de CNI.

### Clasifica los errores antes de cambiar el clúster

| Observación | Qué investigar antes de actuar |
|---|---|
| `InsufficientFreeAddressesInSubnet` | Direcciones libres reales, asignación cálida, subredes seleccionadas y ampliación de capacidad prevista |
| `InsufficientCidrBlocks` | Disponibilidad/fragmentación de prefijos contiguos y reservas de subredes |
| Error de límite de ENI/SG | La cuota específica, el tipo de instancia/interfaz y los objetos en uso; evita eliminar grupos de seguridad no relacionados |
| Error al crear una ENI | Error detallado de AWS, rol de credenciales de CNI, permisos/condiciones, cuota y conectividad de la API |
| Espera de una IP para el Pod | Estado de IPAMD, retrasos del controlador/API, limitación de solicitudes, eventos del sandbox y disponibilidad de direcciones |

Reiniciar IPAMD, ampliar una instancia o conceder más permisos al rol del nodo no es una solución universal. Recopila primero pruebas y aplica un cambio revisado al componente que realmente controla la operación fallida.

### Actualización de diciembre de 2026: identidad del Pod en los registros de flujo de VPC y estado de la ruta de red de AWS

**Metadatos de EKS en los registros de flujo de VPC.** Según el [anuncio del 19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-vpc-flow-logs-amazon-eks-metadata/), los registros de flujo pueden identificar el Pod asociado a una dirección, lo que resuelve el problema de reutilización de los pools cálidos y los prefijos descrito en este capítulo: cuando investigas, es posible que otro Pod ya esté usando la misma IP. Los campos están disponibles para Pods en instancias EC2 que usan Amazon VPC CNI (EKS Auto Mode, grupos de nodos administrados y nodos autoadministrados), en todas las Regiones donde EKS está disponible, sin cargos adicionales a los de la entrega y el almacenamiento estándar de registros de flujo. Según [Registros de flujo](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), son campos personalizados de la versión 12:

| Campos | Contenido |
|---|---|
| `eks-cluster-arn`, `eks-pod-name`, `eks-pod-uid`, `eks-pod-namespace`, `eks-node-name` | Clúster, identidad del Pod (el UID distingue un Pod reemplazado con el mismo nombre) y nodo |
| `eks-label-app`, `eks-label-app-kubernetes-io-name`, `-instance`, `-managed-by`, `-version`, `-component` | Seis etiquetas comunes como `key=value` |
| `eks-label-1` a `eks-label-4` | Otras etiquetas en orden alfabético de clave, excluyendo las seis anteriores y las etiquetas del sistema de Kubernetes, como `pod-template-hash`; las claves de más de 128 bytes se truncan |

El Pod es aquel cuya dirección aparece en `pkt-srcaddr` para el tráfico de salida y en `pkt-dstaddr` para el de entrada; si esa dirección no pertenece a un Pod, el campo es `-`. Para incluir estos campos se necesita permiso para llamar a `eks:ListClusters`. AWS describe los campos de metadatos como aproximaciones de mejor esfuerzo que pueden faltar o ser inexactas, así que correlaciónalos con las pruebas de IPAMD y de eventos anteriores, en lugar de sustituirlas por ellos.

```text
${version} ${interface-id} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${action} ${eks-pod-namespace} ${eks-pod-name} ${eks-pod-uid} ${eks-node-name}
```

SNAT oculta el Pod. La referencia del registro de flujo resuelve el Pod para el tráfico de salida a partir de la dirección de `pkt-srcaddr y escribe `-` cuando esa dirección no pertenece a un Pod. El tráfico al que el nodo aplica NAT de origen usando su dirección principal (valor predeterminado para destinos fuera del CIDR de VPC; consulta la tabla de SGPP anterior) lleva la dirección del nodo, por lo que sus campos de Pod muestran `-` aunque lo haya enviado un Pod. Esto se deduce de los dos comportamientos documentados; no se observó en un clúster durante la redacción.

**Monitores de rendimiento de CloudWatch Network Monitoring.** Según el [anuncio del 18 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudwatch-network-path-monitoring/), un monitor de rendimiento informa de la latencia por ruta, una puntuación de impacto de red y el volumen de tráfico de las VPC seleccionadas. Cubre rutas dentro de las Zonas de disponibilidad y entre ellas, entre Regiones y hacia servicios de AWS para TCP, UDP e ICMP, sin agentes y a partir de la telemetría que AWS ya recopila. Cada ruta se evalúa frente a su propio historial y frente a otras rutas medidas al mismo tiempo. Complementa los monitores de flujo, que usan agentes en EC2 y EKS para encontrar conexiones afectadas. La [lista de Regiones](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor-Regions.html) incluye Asia Pacífico (Seúl). Úsalo en el paso de clasificación anterior: una puntuación de impacto alta en la ruta entre las Zonas de disponibilidad de dos Pods apunta a la red de AWS (ponte en contacto con AWS Support), mientras que una ruta en buen estado te devuelve a IPAMD, NetworkPolicy y la aplicación.

## Prácticas recomendadas

Planifica la capacidad de las subredes según los Pods previstos, los pools cálidos, el crecimiento y la superposición de fallos/reemplazos. Un rango `/19` o RFC 6598 es una opción de diseño de ejemplo, no un requisito universal. Asocia CIDR nuevos, crea las subredes/rutas necesarias y planifica conjuntamente la adopción de CNI y de las cargas de trabajo.

Elige una estrategia de pool cálido. Este es un ejemplo de prefijo IPv4 que utiliza objetivos de IP libres y de IP total:

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

No interpretes que añadir `WARM_PREFIX_TARGET` proporciona un objetivo efectivo independiente cuando se establecen esos objetivos de IP. Supervisa los fallos de asignación y las restricciones reales de recursos, en lugar de deducir que todo es seguro únicamente por el tamaño del clúster.

### Métricas y alertas

El código publicado de IPAMD exporta `awscni_total_ip_addresses`, `awscni_assigned_ip_addresses` y el contador `awscni_no_available_ip_addresses`. Las métricas de direcciones totales/asignadas describen el **pool asignado por IPAMD**, no todo el espacio de subred de VPC. Unos objetivos cálidos pequeños pueden producir legítimamente una proporción alta de asignadas/total; el periodo de enfriamiento, las interfaces de rama, la familia IP y la capacidad de kubelet requieren contexto adicional.

Las CRD y los selectores de Prometheus Operator deben estar configurados previamente. Para un CNI administrado con Helm, el chart puede crear un PodMonitor con este **ejemplo de clúster IPv4**:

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

Sustituye la etiqueta de clúster de ejemplo, adapta el selector `release` y establece correctamente las etiquetas de familia IP; las etiquetas no detectan la familia del clúster. El chart recopila métricas del puerto con nombre `metrics` del Agent y del puerto `agentmetrics` del agente de políticas habilitado. Un complemento administrado por EKS necesita un recopilador/PodMonitor configurado por separado, en lugar de instalar una segunda versión de CNI con Helm.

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

La proporción del pool se limita a IPv4 y a un denominador observado positivo. Es una señal informativa para el ajuste, no una prueba de agotamiento de la subred. El contador de fallos de asignación señala una asignación realmente fallida. Un error de recopilación es distinto de un objetivo desaparecido; compara por separado el inventario previsto de nodos/componentes. La ausencia de datos no significa que el valor sea cero y esté en buen estado. Ajusta los umbrales, las etiquetas y el enrutamiento de notificaciones en el entorno de monitorización real.

## Referencias

- [Documentación de VPC CNI 1.23.2](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [Valores de Helm de VPC CNI](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/values.yaml)
- [Metadatos de versión del chart](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/Chart.yaml)
- [Manifest de CNI publicado](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/config/master/aws-k8s-cni.yaml)
- [Implementación de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/ipamd.go)
- [Servidor de introspección de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/introspect.go)
- [Almacén de datos de IPAM](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/datastore/data_store.go)
- [Definiciones de métricas de IPAMD](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/utils/prometheusmetrics/prometheusmetrics.go)
- [Agente de políticas de red 1.4.3](https://github.com/aws/aws-network-policy-agent/blob/v1.4.3/README.md)
- [Índice de Helm charts de AWS](https://aws.github.io/eks-charts/index.yaml)
- [Grupos de seguridad para Pods de EKS](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [Consideraciones operativas de SGPP](https://docs.aws.amazon.com/eks/latest/best-practices/sgpp.html)
- [Límites de compatibilidad de Multus en EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-multus.html)
- [Redes de Windows en EKS](https://docs.aws.amazon.com/eks/latest/userguide/windows-support.html)
- [Compatibilidad con IPv6 en EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)
- [Configuración IPv6 de eksctl](https://docs.aws.amazon.com/eks/latest/eksctl/vpc-ip-family.html)
- [Configuración de IAM de CNI](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)
- [Administración de VPC CNI en EKS](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [Condiciones de las políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [Habilitar políticas de red de EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Límites de asignación de prefijos y capacidad de Pods](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [VPC Flow Logs: registros de flujo](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html) (campos de metadatos de EKS)
- [Monitores de rendimiento de CloudWatch Network Monitoring](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor.html)

## Cuestionario

Comprueba lo que sabes con el [cuestionario de VPC CNI](../quizzes/networking/01-vpc-cni-quiz.md).
