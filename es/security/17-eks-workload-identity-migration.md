# Migrar los permisos IAM de los nodos de EKS a IRSA y Pod Identity

> **Última actualización**: 7 de diciembre de 2026

Cuando el permiso de S3 de una aplicación está asociado al perfil de instancia del nodo EC2 —el rol IAM del nodo—, todos los Pod de ese nodo que pueden acceder al servicio de metadatos de instancias (IMDS) obtienen ese mismo permiso. Un permiso que se añade para un Pod de pagos también queda disponible para el reenviador de registros y los Jobs por lotes del nodo. CloudTrail los registra a todos como la misma sesión de instancia del nodo, por lo que no se puede saber qué carga de trabajo hizo una llamada.

Este cuaderno compara las dos formas de trasladar ese permiso a una identidad por carga de trabajo: IRSA (IAM Roles for Service Accounts) y EKS Pod Identity. A continuación, presenta un orden de migración para clústeres de producción y muestra una demostración en vivo que migra en paralelo tres copias de la misma aplicación.

La publicación del blog sobre este experimento: [trasladar los permisos de las aplicaciones del rol del nodo de EKS a IRSA y Pod Identity, y las trampas de la consistencia eventual](https://blog.atomai.click/eks-workload-identity-migration/) (en coreano).

## De dónde proceden las credenciales

![Tres Pod obtienen credenciales mediante tres rutas. El Pod con rol de nodo las obtiene de IMDSv2, el Pod de IRSA de STS AssumeRoleWithWebIdentity, y el Pod de Pod Identity a través del Pod Identity Agent en su nodo y EKS Auth. Cada Pod firma su solicitud de S3 con las credenciales que recibió.](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-0.svg)

Los SDK de AWS y la CLI de AWS dentro de un Pod recorren la [cadena predeterminada de proveedores de credenciales](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html) desde el principio. Las claves estáticas en las variables de entorno, el token de identidad web (IRSA) y el proveedor de credenciales de contenedor (Pod Identity) se prueban antes que IMDS. Por lo tanto, un Pod nuevo al que EKS haya inyectado las variables de IRSA o Pod Identity usa el nuevo rol sin cambios en el código. Un Pod al que no se le haya inyectado nada llega al último paso, IMDS, y recibe el rol del nodo.

| Ruta | Inyectado en el Pod | Llamadas del SDK | Rol resultante |
| --- | --- | --- | --- |
| Perfil de instancia del nodo | Nada | IMDSv2 `169.254.169.254` | Rol IAM del nodo (compartido por todos los Pod del nodo) |
| IRSA | `AWS_ROLE_ARN`, `AWS_WEB_IDENTITY_TOKEN_FILE`, volumen de token | STS regional (Security Token Service) `AssumeRoleWithWebIdentity` | Rol indicado en la anotación del ServiceAccount |
| EKS Pod Identity | `AWS_CONTAINER_CREDENTIALS_FULL_URI`, `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE`, volumen de token | Pod Identity Agent en el mismo nodo, `169.254.170.23` | Rol de la asociación |

**Quién inyecta las variables y cuándo.** Cuando se crea un Pod, el servidor de API autentica y autoriza la solicitud y, a continuación, durante la admisión mutante, llama al webhook `iam-for-pods.amazonaws.com` (amazon-eks-pod-identity-webhook). EKS ejecuta este webhook dentro del plano de control, por lo que no hay ningún Pod de webhook en los nodos. El webhook examina el ServiceAccount del Pod: si hay una asociación, añade las variables de Pod Identity y el volumen de token; si solo hay una anotación de IRSA, añade las variables de IRSA y el volumen de token; y si hay ambas, añade únicamente las de Pod Identity. A continuación, el kubelet solicita el token proyectado para esa audiencia y lo monta. La `MutatingWebhookConfiguration` del clúster de demostración tiene una sola regla, `CREATE pods`, y `failurePolicy: Ignore`. Por eso, los Pod en ejecución no cambian hasta que se haga un despliegue gradual; y, si el webhook no responde, el Pod se crea sin las variables y usa silenciosamente el rol del nodo. Comprueba el resultado mediante el ARN del llamante y, antes de crear Pod, usa `kubectl create --dry-run=server` para ver la especificación del Pod después de que actúe el webhook.

Con un límite de saltos de respuesta de IMDS de 2 o más, un Pod normal sin red del host puede obtener un token IMDSv2 y las credenciales del rol del nodo. Las plantillas de lanzamiento de grupos de nodos administrados suelen establecer este valor en 2. Por eso, el último paso de la migración reduce el límite de saltos a 1.

<a id="irsa-flow"></a>
## Cómo funciona IRSA

![Flujo de IRSA. Un webhook detecta la anotación del ServiceAccount e inyecta variables de entorno y un token proyectado (aud sts.amazonaws.com). El SDK envía el token a STS AssumeRoleWithWebIdentity; STS verifica la firma mediante el proveedor OIDC de IAM, comprueba aud y sub en la política de confianza y devuelve credenciales temporales.](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-1.svg)

1. **Configuración de confianza.** Cada clúster tiene una URL de emisor OIDC (OpenID Connect). Registra ese emisor una vez como proveedor OIDC de IAM en la cuenta. La política de confianza del rol especifica el proveedor como principal `Federated` y establece condiciones para `aud` (`sts.amazonaws.com`) y `sub` (`system:serviceaccount:<namespace>:<serviceaccount>`).
2. **Inyección al crear el Pod.** Cuando el ServiceAccount incluye `eks.amazonaws.com/role-arn`, un webhook mutante de EKS añade `AWS_ROLE_ARN`, `AWS_WEB_IDENTITY_TOKEN_FILE` y un volumen de token proyectado en `/var/run/secrets/eks.amazonaws.com/serviceaccount/token` a cada Pod nuevo. Los Pod en ejecución no cambian, así que es necesario un despliegue gradual.
3. **Emisión y renovación del token.** El kubelet solicita un token de ServiceAccount para la audiencia `sts.amazonaws.com`, lo escribe en el archivo y lo renueva antes de que caduque.
4. **Intercambio de tokens.** El SDK envía el token a STS regional mediante `AssumeRoleWithWebIdentity`. STS verifica su firma con las claves del emisor registradas a través del proveedor OIDC de IAM, comprueba las condiciones `aud` y `sub` y devuelve credenciales temporales. El Pod se comunica directamente con STS, así que necesita una ruta de red hacia STS. [Documentación de AWS sobre IRSA](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)

<a id="pod-identity-flow"></a>
## Cómo funciona EKS Pod Identity

![Flujo de Pod Identity. Una asociación en la API de EKS vincula el ServiceAccount a un rol, y EKS inyecta variables de credenciales de contenedor y un token proyectado (aud pods.eks.amazonaws.com). El SDK llama al Pod Identity Agent de su nodo; el Agent usa el permiso eks-auth del rol del nodo para llamar a EKS Auth AssumeRoleForPodIdentity, y EKS devuelve credenciales para el rol con etiquetas de sesión.](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-2.svg)

1. **Configuración del Agent.** Instala el complemento `eks-pod-identity-agent` una vez por clúster. El Agent es un DaemonSet en la red del host del nodo que usa los puertos 80 y 2703 en la dirección de enlace local `169.254.170.23` (IPv6 `[fd00:ec2::23]`). EKS Auto Mode lo incluye de forma integrada.
2. **Rol y asociación.** El rol confía en la entidad de servicio `pods.eks.amazonaws.com` para `sts:AssumeRole` y `sts:TagSession`. No hay un proveedor por clúster, por lo que el mismo rol funciona en otro clúster sin cambiar la política de confianza. La vinculación es una asociación en la API de EKS (clúster, espacio de nombres, ServiceAccount → rol); no se anota ningún objeto de Kubernetes.
3. **Inyección al crear el Pod.** Para un ServiceAccount con una asociación, EKS inyecta `AWS_CONTAINER_CREDENTIALS_FULL_URI=http://169.254.170.23/v1/credentials`, `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` y un token proyectado para la audiencia `pods.eks.amazonaws.com` en los Pod nuevos.
4. **Búsqueda de credenciales.** El SDK envía el token al Agent de su nodo. El Agent llama a EKS Auth con el permiso `eks-auth:AssumeRoleForPodIdentity` del rol del nodo (parte de `AmazonEKSWorkerNodePolicy`). EKS Auth valida el token y la asociación, asume el rol y devuelve credenciales con etiquetas de sesión como `eks-cluster-arn`, `kubernetes-namespace` y `kubernetes-service-account`. El rol del nodo conserva únicamente el permiso que necesita el Agent para llamar a EKS Auth; el permiso empresarial de la aplicación reside en el rol de Pod Identity. [Cómo funciona Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)

### Actualización de diciembre de 2026: identidad de Agent y de carga de trabajo (versión preliminar)

El 1 de diciembre de 2026, [Amazon EKS anunció la compatibilidad con la identidad de Agent y de carga de trabajo de AWS IAM, en versión preliminar](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/). Sobre la base de EKS Pod Identity, cada Agent o carga de trabajo obtiene su propia identidad IAM verificable que permanece asociada a la carga de trabajo independientemente del rol que utilice. Así, se puede conceder acceso a una carga de trabajo específica y auditar su actividad con una sola identidad tanto dentro como fuera de AWS. Un rol IAM sigue controlando a qué puede acceder un Pod; la versión preliminar añade encima la identidad de la carga de trabajo. Esta función en versión preliminar se anunció junto con [el anuncio correspondiente de IAM](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-iam-agent-workload-identity/): antes de basarte en ella, verifica su alcance, las regiones admitidas y la forma de la API en la documentación de EKS.

## Comparación de IRSA y Pod Identity

AWS recomienda EKS Pod Identity siempre que sea posible. IRSA sigue siendo adecuada para algunos entornos de ejecución y estructuras de equipos. [Comparación de AWS](https://docs.aws.amazon.com/eks/latest/userguide/service-accounts.html)

| Atributo | IRSA | EKS Pod Identity |
| --- | --- | --- |
| Configuración por clúster | Registrar un proveedor OIDC de IAM para cada clúster | Complemento Pod Identity Agent para cada clúster (integrado en Auto Mode) |
| Dónde reside la vinculación | Anotación del ServiceAccount de Kubernetes | Asociación de la API de EKS (sin cambios en objetos de Kubernetes) |
| Política de confianza | Proveedor OIDC `Federated` con condiciones `aud`/`sub`; una declaración más por clúster | Un principal, `pods.eks.amazonaws.com`; no cambia al añadir clústeres |
| Límites de escala | 100 proveedores OIDC por cuenta de forma predeterminada; la política de confianza predeterminada de 2.048 caracteres suele admitir unas cuatro vinculaciones por rol | 5.000 asociaciones por clúster; la política de confianza del rol no aumenta |
| Ruta de credenciales | Pod → STS regional (el Pod consume la cuota de la API de STS) | Pod → Agent del nodo → EKS Auth (el Pod no llama a STS) |
| Información de sesión | Nombre de sesión del rol; sin etiquetas de sesión | Las etiquetas de sesión del clúster, el espacio de nombres y el ServiceAccount permiten ABAC (control de acceso basado en atributos) |
| Entornos de ejecución | EKS en EC2 y Fargate, EKS Anywhere, ROSA, Kubernetes autoadministrado en EC2 | Nodos EC2 Linux en EKS y EKS Hybrid Nodes (requiere el DaemonSet híbrido del Agent y el archivo de credenciales del nodo); no admite Fargate, Windows, Outposts ni EKS Anywhere |
| Entre cuentas | El rol de la cuenta de destino confía en el proveedor OIDC de este clúster | El rol de asociación está en la cuenta del clúster; delega mediante un rol de destino o encadenamiento de roles |
| Separación de funciones | Los administradores de IAM crean el proveedor OIDC; los operadores del clúster añaden anotaciones | IAM administra solo los roles; las vinculaciones residen en la API de EKS |

En resumen, Pod Identity es más sencillo y escala mejor para las nuevas cargas de trabajo de EKS en EC2. Usa IRSA para nodos de Fargate o Windows, o cuando la misma configuración también deba ejecutarse en Kubernetes fuera de EKS. Ambos pueden ejecutarse en un mismo clúster. Cuando un ServiceAccount tiene tanto una anotación de IRSA como una asociación, el webhook de EKS inyecta solo las variables de Pod Identity en los Pod nuevos, no las de IRSA. En el clúster de demostración, una comprobación con `kubectl create --dry-run=server` devolvió `AWS_ROLE_ARN` y `AWS_WEB_IDENTITY_TOKEN_FILE` cuando solo había una anotación, y solo `AWS_CONTAINER_CREDENTIALS_FULL_URI` y `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE` una vez añadida la asociación. Los Pod en ejecución conservan sus variables de IRSA hasta que se vuelven a crear, así que cambia mediante un despliegue gradual y elimina la anotación que ya no se use.

Ambos funcionan en EKS Hybrid Nodes. IRSA solo necesita una ruta desde el Pod hasta STS. El Pod Identity Agent normalmente obtiene sus credenciales del IMDS del nodo, que los nodos híbridos no tienen; por eso, configura `spec.hybrid.enableCredentialsFile: true` en la configuración `nodeadm` del nodo para crear `/eks-hybrid/.aws/credentials`, y habilita `daemonsets.hybrid.create` en la configuración del complemento del Agent (v1.3.3-eksbuild.1 o posterior). Bottlerocket requiere la versión v1.3.7-eksbuild.2 o posterior del complemento, OS 1.39.0 o posterior y `daemonsets.hybrid-bottlerocket.create`. [Configurar complementos para nodos híbridos](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html) · [Arranque del nodo](../eks-hybrid-nodes/04-node-bootstrap.md)

En clústeres privados, asegura una ruta a STS regional para los Pod de IRSA y a EKS Auth (`eks-auth`) para el Pod Identity Agent. Si no hay una ruta a Internet, comprueba los puntos de conexión de interfaz de VPC correspondientes, el DNS y los grupos de seguridad. Si hay un proxy, añade `169.254.170.23` y `[fd00:ec2::23]` a `NO_PROXY`. [Consideraciones sobre Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html) · [Requisitos de clústeres privados](https://docs.aws.amazon.com/eks/latest/userguide/private-clusters.html)

## Orden de migración para clústeres de producción

1. **Inventaría las dependencias.** Compara las políticas del rol del nodo con las sesiones IAM que CloudTrail registra realmente y enumera las API de AWS a las que llaman los Deployment, StatefulSets, DaemonSets, CronJobs y controladores. Para ver en CloudTrail el acceso a objetos de S3, se necesitan eventos de datos en ese bucket. Conserva `AmazonEKSWorkerNodePolicy` para el registro de nodos y el Pod Identity Agent, y `AmazonEC2ContainerRegistryPullOnly` (o un equivalente) para las extracciones de Amazon ECR (Elastic Container Registry). La política `AmazonEKS_CNI_Policy` de VPC CNI (Container Network Interface) se puede trasladar a un rol dedicado para `aws-node`; verifica las credenciales de CNI y la asignación de IP para los Pod nuevos antes de quitarla del rol del nodo. [Rol IAM de nodo de EKS](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html) · [Eventos de S3 en CloudTrail](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)
2. **Crea un rol IAM con alcance restringido y un ServiceAccount dedicado para cada carga de trabajo.** Para IRSA, registra el emisor del clúster como proveedor OIDC de IAM, crea un rol que compruebe la audiencia y el asunto exactos, y añade al ServiceAccount la anotación `eks.amazonaws.com/role-arn`. Para Pod Identity, comprueba que el Agent esté listo y que el nodo tenga permiso para EKS Auth; luego, crea la asociación con un rol cuyo alcance esté restringido mediante etiquetas de solicitud. Confirma la compatibilidad del entorno de cómputo y del SDK. [Versiones de SDK para IRSA](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts-minimum-sdk.html) · [Versiones de SDK para Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-minimum-sdk.html)
3. **Crea Pod canario.** Cambia `serviceAccountName` en la plantilla del Pod o despliega Pod nuevos, y luego comprueba los nombres de las variables inyectadas, el ARN del llamante del proceso en ejecución y las API de AWS que necesita. Nunca registres tokens ni claves. Las credenciales explícitas o un proveedor anterior en la cadena predeterminada pueden tener prioridad. [Cadena predeterminada de proveedores de credenciales](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html)
4. **Cambia las cargas de trabajo de una en una.** Vigila las tasas de error, `AccessDenied`, la renovación de tokens y credenciales, y las ejecuciones programadas. Cuando una carga de trabajo ya no dependa del permiso empresarial del rol del nodo, elimina únicamente esa declaración de política. Conserva la plantilla anterior del Pod y una copia exacta de la política del nodo durante el periodo de reversión. Para revertir después de quitar el permiso, restaura primero esa política mínima, confirma que se haya propagado y, a continuación, despliega los Pod anteriores.
5. **Restringe el acceso a las credenciales del nodo.** Empieza por los grupos de nodos cuya compatibilidad ya hayas probado, exige IMDSv2 y restringe el acceso normal de los Pod a IMDS. En un grupo de nodos administrado con una plantilla de lanzamiento personalizada, establece `HttpTokens=required` y `HttpPutResponseHopLimit=1` en una nueva versión de la plantilla y renueva los nodos. Karpenter usa `EC2NodeClass.spec.metadataOptions`; EKS Auto Mode exige IMDSv2 y un límite de saltos de 1 de forma predeterminada. Los Pod con `hostNetwork` pueden acceder a IMDS independientemente del límite de saltos, así que contrólalos por separado. No desactives IMDS (`HttpEndpoint=disabled`): el propio Pod Identity Agent se ejecuta en la red del host y obtiene del IMDS las credenciales del rol del nodo para llamar a EKS Auth. [Plantillas de lanzamiento de grupos de nodos administrados](https://docs.aws.amazon.com/eks/latest/userguide/launch-templates.html) · [Prácticas recomendadas de IAM de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)

<details>
<summary>Políticas de confianza y comandos para canarios</summary>

La política de confianza del rol de IRSA restringe el emisor del clúster y el ServiceAccount. Para `<OIDC_ISSUER>`, usa el emisor sin `https://`.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/<OIDC_ISSUER>"},
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {"StringEquals": {
      "<OIDC_ISSUER>:aud": "sts.amazonaws.com",
      "<OIDC_ISSUER>:sub": "system:serviceaccount:<NAMESPACE>:<IRSA_SA>"
    }}
  }]
}
```

El rol de Pod Identity confía en la entidad de servicio de EKS. Estas condiciones restringen el clúster, el espacio de nombres y el ServiceAccount mediante etiquetas de sesión, así que mantén habilitadas las etiquetas de sesión en la asociación.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "pods.eks.amazonaws.com"},
    "Action": ["sts:AssumeRole", "sts:TagSession"],
    "Condition": {"StringEquals": {
      "aws:RequestTag/eks-cluster-arn": "<CLUSTER_ARN>",
      "aws:RequestTag/kubernetes-namespace": "<NAMESPACE>",
      "aws:RequestTag/kubernetes-service-account": "<POD_IDENTITY_SA>"
    }}
  }]
}
```

```bash
# If you chose IRSA
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" annotate sa "$IRSA_SA" \
  "eks.amazonaws.com/role-arn=$IRSA_ROLE_ARN"

# If you chose Pod Identity and the Agent is ready
aws eks create-pod-identity-association --region "$AWS_REGION" --cluster-name "$CLUSTER" \
  --namespace "$NAMESPACE" --service-account "$POD_IDENTITY_SA" --role-arn "$POD_IDENTITY_ROLE_ARN"

# Roll out the canary with the ServiceAccount chosen above
SA="$IRSA_SA"   # or "$POD_IDENTITY_SA"
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" set serviceaccount \
  deployment "$CANARY_DEPLOYMENT" "$SA"
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" rollout status \
  "deployment/$CANARY_DEPLOYMENT" --timeout=5m
```

</details>

<a id="live-demo"></a>
## Demostración en vivo: migración de tres copias de una aplicación

![Flujo de la demostración. Al principio, las tres copias de la aplicación orders obtienen el rol del nodo de IMDS y leen de S3. Después de migrate-irsa, una copia obtiene el rol de IRSA de STS; después de migrate-podid, otra obtiene el rol de Pod Identity a través del Agent. Después de que revoke elimina el permiso de S3 del rol del nodo, solo se deniega el acceso a la copia heredada.](../.gitbook/assets/en-security-17-eks-workload-identity-migration-anim-3.svg)

La demostración añade un grupo de nodos administrado dedicado (t3.medium, subredes privadas, con taint) a un clúster EKS 1.36 existente y ejecuta en él tres copias de la misma aplicación orders. Cada 3 segundos, cada copia llama a STS `GetCallerIdentity` y a S3 `GetObject`, e imprime una línea JSON con el origen de las credenciales, el nombre del rol y el resultado de S3. El punto de partida coincide con el grupo de nodos de producción del clúster: IMDSv2 obligatorio con límite de saltos 2, y el rol del nodo tiene el permiso `s3:GetObject` de la aplicación. El Pod heredado es un Pod normal sin red del host. [Código de la demostración y guía para quien la presenta](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/eks-workload-identity) · [Diapositivas (en coreano)](https://presentation.atomai.click/eks-workload-identity/)

```bash
cd examples/security/eks-workload-identity
export AWS_REGION=ap-northeast-2
export CLUSTER=<cluster name> VPC_NAME=<Name tag of the cluster VPC> \
  SUBNET_NAMES=<private subnet Name tag 1>,<private subnet Name tag 2>
export RUN_ID=lab01  # 4-12 lowercase letters or digits
./demo.sh up "$RUN_ID"              # before the talk: node group, roles, bucket, three copies
./demo.sh watch "$RUN_ID"           # second terminal (export RUN_ID there too): live table
./demo.sh migrate-irsa "$RUN_ID"    # ServiceAccount annotation + rollout
./demo.sh migrate-podid "$RUN_ID"   # association + injection check + rollout
./demo.sh diff "$RUN_ID"            # compare injected variables, tokens, trust policies
./demo.sh revoke "$RUN_ID"          # remove the S3 permission from the node role
./demo.sh harden "$RUN_ID"          # (optional, ~15 min) roll the nodes to hop limit 1
./demo.sh restore "$RUN_ID"         # back to the start (rehearse again)
./demo.sh down "$RUN_ID"            # clean up
```

Con `page-up` puedes compartir con el público una página en vivo de solo lectura. La ruta es CloudFront → origen de VPC → ALB interno → Pod del panel; el grupo de seguridad del ALB solo permite el origen de VPC de CloudFront. El Pod del panel no tiene rol IAM, solo un Role que lee los Pod y los registros de este espacio de nombres; y, como el nodo de demostración usa un límite de saltos de 2, una NetworkPolicy le impide acceder a IMDS o al Pod Identity Agent. Ese aislamiento requiere la aplicación de políticas de red de VPC CNI (`enableNetworkPolicy`), que `page-up` comprueba primero.

Todo lo que crea el script incluye el ID de ejecución en su nombre o lleva una etiqueta `LabRun`, y el script solo modifica o elimina recursos que coinciden con ese nombre o esa etiqueta. No crea ninguna VPC, subred, complemento ni proveedor OIDC y solo comprueba que existan; el único grupo de seguridad procede del `page-up` opcional y se usa para el ALB interno. El [laboratorio práctico](../labs/security/17-eks-workload-identity-migration-lab.md) recorre cada paso con comandos, resultados esperados y puntos de comprobación.

### Mediciones en la región de Seúl

Hicimos dos ensayos el 21 de noviembre de 2026 en un clúster EKS 1.36 de `ap-northeast-2`, con AWS CLI 2.35.11 dentro de los Pod. La inyección de Pod Identity falló en el primer ensayo (véase más abajo), por lo que se corrigió el script; la tabla muestra el segundo ensayo, realizado de principio a fin con el script corregido. Solo `harden` corresponde al primer ensayo.

| Paso | orders-legacy | orders-irsa | orders-podid | Tiempo |
| --- | --- | --- | --- | --- |
| Inicio | IMDS · rol del nodo · lectura permitida | IMDS · rol del nodo · lectura permitida | IMDS · rol del nodo · lectura permitida | — |
| `migrate-irsa` | sin cambios | STS · rol de IRSA · lectura permitida | sin cambios | 6 s |
| `migrate-podid` | sin cambios | sin cambios | Agent · rol de Pod Identity · lectura permitida | 11 s (incluye 5 s hasta que la inyección fue visible tras crear la asociación) |
| `revoke` | rol del nodo · **lectura denegada** | lectura permitida | lectura permitida | denegación tras 13 s |
| `harden` (opcional, primer ensayo) | **sin credenciales** (respuesta de IMDS bloqueada) | lectura permitida | lectura permitida | renovación de nodos: 878 s |

`diff` muestra las diferencias entre ambos. Los dos tokens son tokens de ServiceAccount firmados por el mismo emisor del clúster, pero la audiencia y el receptor son distintos.

| Comparación | Pod de IRSA | Pod de Pod Identity |
| --- | --- | --- |
| Variables inyectadas | `AWS_ROLE_ARN`, `AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_STS_REGIONAL_ENDPOINTS` | `AWS_CONTAINER_CREDENTIALS_FULL_URI`, `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE`, `AWS_STS_REGIONAL_ENDPOINTS` |
| `aud` del token | `sts.amazonaws.com` | `pods.eks.amazonaws.com` |
| `sub` del token | `system:serviceaccount:wid-<RUN_ID>:orders-irsa` | `system:serviceaccount:wid-<RUN_ID>:orders-podid` |
| Duración del token | 86,400 s (24 h) | unas 22–24 h (el webhook añade una variación aleatoria; se midieron 79,636 s y 86,171 s) |
| Principal de confianza del rol | `Federated`: proveedor OIDC del clúster, condiciones `aud` y `sub` | `Service`: `pods.eks.amazonaws.com`, tres condiciones de etiquetas de solicitud |

Los ensayos revelaron dos efectos de consistencia eventual. Primero, en el ensayo inicial, un Pod que se desplegó justo después de crear la asociación no tenía variables de Pod Identity y siguió usando el rol del nodo, por lo que también se le denegó el acceso al eliminar la política del nodo. Por eso, `migrate-podid` envía la plantilla del Pod del Deployment mediante `kubectl create --dry-run=server` para comprobar qué inyectan los webhooks mutantes y solo entonces realiza el despliegue gradual. En el segundo ensayo, la inyección se hizo visible 5 segundos después de crear la asociación. Segundo, después de `revoke` en el primer ensayo, se denegó el acceso al Pod heredado en un plazo de 13 segundos, pero unos 4,5 minutos después aparecieron otras dos lecturas permitidas; las 11 lecturas comprobadas durante el minuto siguiente fueron denegadas. En producción, sigue observando durante varios minutos después de quitar una política del nodo antes de llegar a una conclusión.

## Solución de problemas

- **Aparece el rol del nodo.** Comprueba que el Pod sea nuevo, haga referencia al ServiceAccount correcto y tenga la anotación de IRSA o una asociación exacta. Inspecciona la versión del SDK, la cadena predeterminada de proveedores y los nombres de las variables inyectadas.
- **Falla el intercambio del token de IRSA.** Comprueba el proveedor IAM para el emisor del token, las condiciones de confianza `aud`/`sub` y la conectividad con STS.
- **Falla la búsqueda de credenciales de Pod Identity.** Comprueba el Agent de ese nodo, la conectividad con EKS Auth, los permisos IAM del nodo, la propagación de la asociación y las condiciones de confianza del rol basadas en etiquetas de solicitud. Una asociación puede tardar varios segundos en surtir efecto después de su creación.
- **S3 deniega el acceso al rol esperado.** La identidad y el acceso a los recursos son cosas distintas. Comprueba el ARN del objeto, la política del bucket, las SCP (Service Control Policies), los límites de permisos y las políticas de los puntos de conexión de VPC. Para objetos cifrados con una clave de AWS KMS (Key Management Service) (SSE-KMS), comprueba también los permisos de la clave.
