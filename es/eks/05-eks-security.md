# Seguridad de Amazon EKS

> **Versiones compatibles**: soporte estándar de EKS 1.35–1.37; soporte extendido 1.32–1.34 (verificado el 19 de diciembre de 2026)
> **Última actualización**: 19 de diciembre de 2026

Para ejecutar cargas de trabajo de forma segura en Amazon EKS (Elastic Kubernetes Service), es necesario comprender e implementar varias capas de seguridad y prácticas recomendadas. Este documento abarca conceptos clave, componentes y prácticas recomendadas para reforzar la seguridad de tu clúster de EKS.

## Tabla de contenido

1. [Descripción general de la seguridad de EKS](#eks-security-overview)
2. [Prácticas de seguridad](#security-practices)
3. [IAM y autenticación](#iam-and-authentication)
4. [Análisis detallado del proveedor OIDC](#oidc-provider-deep-dive)
5. [EKS Pod Identity](#eks-pod-identity)
6. [Control de acceso al endpoint del clúster](#cluster-endpoint-access-control)
7. [Seguridad de red](#network-security)
8. [Seguridad de los Pod](#pod-security)
9. [Bottlerocket y sistema operativo de solo lectura](#bottlerocket-and-read-only-os)
10. [Límites de permisos de IAM](#iam-permission-boundaries)
11. [Cifrado y administración de secretos](#encryption-and-secrets-management)
12. [Cumplimiento y auditoría](#compliance-and-auditing)
13. [Supervisión y detección de seguridad](#security-monitoring-and-detection)
14. [Prácticas recomendadas de seguridad de EKS](#eks-security-best-practices)
15. [Consideraciones de seguridad de EKS para los servicios financieros](#eks-security-considerations-for-financial-services)

## Descripción general de la seguridad de EKS

Separa los controles de infraestructura, acceso al clúster y cargas de trabajo. AWS administra el plano de control; la responsabilidad de los nodos y el sistema operativo depende de si se usan nodos autoadministrados o administrados de EC2, Fargate, Auto Mode o Hybrid Nodes. Los clientes siguen siendo responsables de las imágenes de las aplicaciones, las identidades, el manejo de datos y las políticas de las cargas de trabajo. Un diagrama estándar de nodos EC2 no implica que los clientes apliquen parches a los sistemas operativos host de Auto Mode o Fargate.

![Diagrama de arquitectura que muestra cómo AWS administra el plano de control cifrado, etcd, KMS y la autenticación de IAM, mientras que el cliente protege los nodos de trabajo, los Pod, las cuentas de servicio, los grupos de seguridad, las políticas de red y los secretos.](../.gitbook/assets/en-eks-05-eks-security-0.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-0.html)

## Prácticas de seguridad

Usa varios controles con alcances explícitos; ninguna herramienta por sí sola establece la confianza cero ni certifica una carga de trabajo. Verifica la identidad de quien realiza la llamada o de la carga de trabajo, autoriza la operación prevista, restringe las rutas de red y recopila evidencia adecuada al modelo de amenazas.

<!-- Diagram repair pending: network policies filter traffic; posture findings are not continuous request authentication or complete zero-trust enforcement.
![Architecture diagram mapping five Zero Trust principles to the EKS implementation methods that satisfy each one, from encrypted communication via service mesh mTLS and least privilege via IRSA to traffic inspection via default-deny network policies.](../.gitbook/assets/en-eks-05-eks-security-1.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-1.html)
-->

### Controles de identidad y red

IRSA y Pod Identity proporcionan credenciales de AWS a las cargas de trabajo; NetworkPolicy ofrece filtrado de red compatible; un motor de admisión comprueba las solicitudes de Kubernetes configuradas. Una malla de servicios compatible y con mantenimiento puede añadir mTLS y políticas para el tráfico de aplicaciones. AWS App Mesh dejará de recibir soporte el 30 de septiembre de 2026, por lo que las implementaciones existentes necesitan un plan de migración, en lugar de una nueva recomendación predeterminada.

### Seguridad de la cadena de suministro

Usa un proceso de compilación y procedencia revisado, como SLSA, inventaría los componentes con una SBOM, busca vulnerabilidades pertinentes y verifica las firmas de los artefactos con respecto a la identidad del firmante previsto. Syft es una herramienta de SBOM; Grype es un analizador de vulnerabilidades. ECR/Inspector y otros analizadores tienen coberturas y requisitos de actualización específicos. Que una imagen esté firmada o analizada no demuestra que su código sea inofensivo. Protege también la identidad de compilación, el repositorio y la configuración de admisión.

Actualmente, ECR admite la firma administrada de imágenes con AWS Signer, así como la firma manual mediante Notation. La firma y la verificación de admisión son pasos distintos; los filtros del registro, los permisos del perfil de firma y la confianza del verificador deben coincidir con la canalización prevista.

### Detección en tiempo de ejecución y políticas como código

GuardDuty EKS Protection analiza una secuencia independiente de registros de auditoría de EKS. Runtime Monitoring es una capacidad independiente basada en agentes; el soporte actual incluye EKS en EC2 y Auto Mode, con requisitos de plataforma y agente, y excluye EKS Fargate y Hybrid Nodes. La entrega de registros de auditoría a CloudWatch es una configuración aparte. Security Hub CSPM evalúa los controles configurados; Security Hub puede correlacionar los hallazgos. Ninguno sustituye la autorización de aplicaciones ni una evaluación de todos los requisitos normativos.

Usa herramientas de tiempo de ejecución y motores de políticas compatibles, como Falco, Gatekeeper o Kyverno, junto con las integraciones necesarias de kernel, controlador, API y metadatos. Los entornos de ejecución de espacio aislado adicionales, como gVisor/Kata, requieren un diseño compatible de nodos y entorno de ejecución, y no están disponibles en todas las opciones de cómputo de EKS. Las políticas y el refuerzo de imágenes o del sistema operativo reducen riesgos específicos; no garantizan que todos los escapes o acciones maliciosas sean imposibles.

Las herramientas de políticas como código también funcionan en distintas etapas: Gatekeeper/Kyverno pueden evaluar la admisión de Kubernetes, CloudFormation Guard o Sentinel pueden evaluar cambios de infraestructura, y AWS Config evalúa la configuración compatible de los recursos implementados. Las herramientas de investigación, como Detective, dependen de las fuentes de datos configuradas. Mantén estas funciones diferenciadas de la prevención en tiempo de ejecución.

## IAM y autenticación

Los principales de IAM de personas y automatizaciones se autentican mediante la ruta configurada de asignación de IAM o de entradas de acceso; Kubernetes RBAC y las políticas de acceso de EKS autorizan las operaciones de Kubernetes, y los permisos de tipo permitir son aditivos. El rol del clúster de EKS y el rol del nodo se usan para llamadas de AWS realizadas por el servicio y los nodos; no son los permisos de Kubernetes de un desarrollador. El proveedor OIDC de IAM que se usa para IRSA es distinto de un proveedor OIDC externo para iniciar sesión como usuario de Kubernetes, y los permisos de AWS de una aplicación no otorgan permisos para la API de Kubernetes. Conserva las asignaciones de administradores y nodos antes de cambiar el modo de autenticación, y verifica los permisos con el inicio de sesión de IAM real, no con `kubectl --as`.

Detalles: [Autenticación de acceso al clúster de EKS: IAM y entradas de acceso](./05-eks-security-cluster-access.md)

## Análisis detallado del proveedor OIDC

El emisor OIDC del clúster y las claves de firma públicas que publica EKS no crean por sí solos un proveedor OIDC de IAM ni autorizan la asunción de roles. IRSA necesita un proveedor OIDC de IAM en la cuenta del rol, una relación de confianza del rol cuyo alcance esté limitado por el emisor, el sujeto y la audiencia, y un SDK compatible que intercambie el token proyectado mediante STS AssumeRoleWithWebIdentity. EKS rota su clave de firma OIDC cada siete días, por lo que los validadores personalizados deben respetar Cache-Control y gestionar los valores de `kid` desconocidos.

Detalles: [IRSA y el proveedor OIDC](./05-eks-security-irsa-oidc.md)

## EKS Pod Identity

EKS Pod Identity proporciona credenciales temporales de AWS a los Pod mediante una asociación de la API de EKS (clúster, espacio de nombres y ServiceAccount asignados a un rol de IAM) y una relación de confianza del rol para `pods.eks.amazonaws.com`. El SDK llama al endpoint de credenciales del contenedor del agente del nodo, y el agente obtiene credenciales mediante AssumeRoleForPodIdentity en EKS Auth. El rol de asociación debe estar en la cuenta del clúster; se accede a recursos de otras cuentas mediante una cadena de asunción de roles de destino. Para comparar con IRSA, consultar el orden de migración y ver una demostración en vivo, consulta [Migrar los permisos de IAM de los nodos de EKS a IRSA y Pod Identity](../security/17-eks-workload-identity-migration.md).

Detalles: [EKS Pod Identity](./05-eks-security-pod-identity.md)

## Control de acceso al endpoint del clúster

La configuración del endpoint determina la accesibilidad de la red, mientras que la autenticación y la autorización siguen rigiendo las operaciones de la API. Elige la ruta de acceso según los requisitos operativos y examina la configuración real en lugar de dar por sentados los valores predeterminados de una herramienta.

| Público | Privado | Comportamiento de red |
|---|---|---|
| Habilitado | Deshabilitado | Los clientes y nodos necesitan una ruta a la dirección pública; los CIDR restringidos deben incluir las fuentes reales de salida pública |
| Deshabilitado | Habilitado | El acceso necesita la ruta de VPC/privada, DNS y reglas de grupos de seguridad, incluidas las redes conectadas aprobadas |
| Habilitado | Habilitado | Las solicitudes originadas en la VPC del clúster usan la ruta privada; los clientes externos permitidos pueden usar el acceso público |

El direccionamiento público no demuestra por sí solo que el tráfico de EC2 a EKS salga de la red de AWS. El acceso privado no autoriza automáticamente a quienes llaman, configura VPN/DNS ni proporciona una ruta de recuperación. EKS requiere al menos un modo de acceso.

### Inspeccionar y conservar la configuración existente

Ejecuta los bloques relacionados en el mismo shell y conserva el nuevo directorio de revisión. Usa una identidad de administración de AWS que pueda inspeccionar y recuperar la configuración del endpoint, distinta del inicio de sesión de Kubernetes. Esto solo registra los campos modificables de acceso al endpoint para su recuperación; no intenta restaurar configuraciones de VPC no relacionadas ni el modo de salida unidireccional que se describe a continuación.

```bash
set -euo pipefail
umask 077
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set its Region}"
ENDPOINT_REVIEW_DIR=$(mktemp -d -t eks-endpoint-review.XXXXXX)
printf 'Review records: %s\n' "$ENDPOINT_REVIEW_DIR"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster --output json > "$ENDPOINT_REVIEW_DIR/cluster-before.json"
python3 - "$ENDPOINT_REVIEW_DIR" "$CLUSTER_NAME" <<'PY'
import json, pathlib, sys, urllib.parse
root = pathlib.Path(sys.argv[1])
cluster = json.loads((root / "cluster-before.json").read_text())
if cluster["name"] != sys.argv[2] or cluster["status"] != "ACTIVE":
    raise SystemExit("Unexpected cluster or cluster is not ACTIVE")
endpoint = urllib.parse.urlparse(cluster["endpoint"])
if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.password:
    raise SystemExit("Unexpected Kubernetes endpoint")
(root / "endpoint-host.txt").write_text(endpoint.hostname + "\n")
config = cluster["resourcesVpcConfig"]
before = {k: config[k] for k in ["endpointPublicAccess", "endpointPrivateAccess", "publicAccessCidrs"] if k in config}
(root / "endpoint-before.json").write_text(json.dumps(before, indent=2) + "\n")
(root / "endpoint-private.json").write_text(json.dumps({"endpointPublicAccess": False, "endpointPrivateAccess": True}, indent=2) + "\n")
(root / "ssm-remote-host.json").write_text(json.dumps({"host": [endpoint.hostname], "portNumber": ["443"], "localPortNumber": ["6443"]}, indent=2) + "\n")
print(json.dumps(before, indent=2))
PY
```

### Restringir la ruta de la dirección pública

La lista de permitidos pública debe contener las direcciones reales aprobadas de salida pública de NAT/VPN/oficina. Los rangos privados, como 10.0.0.0/8, no describen una dirección de origen pública. Los rangos de documentación, como 203.0.113.0/24, son marcadores de posición, no redes de oficina operativas.

Asigna a PUBLIC_EGRESS_CIDRS una matriz JSON proporcionada por el responsable de la red. Este ejemplo acotado acepta CIDR IPv4 y rechaza rangos privados, predeterminados o de documentación evidentes; no demuestra la titularidad ni que el cliente actual esté incluido. Revisa el alcance, la cuota y la compatibilidad del clúster con la familia de direcciones IP. La configuración de doble pila/IPv6 necesita su propia lista de permitidos verificada.

```bash
set -euo pipefail
: "${ENDPOINT_REVIEW_DIR:?Run the inspection step in this shell first}"
: "${PUBLIC_EGRESS_CIDRS:?Set a JSON array of approved actual public IPv4 egress CIDRs}"
python3 - "$ENDPOINT_REVIEW_DIR" "$PUBLIC_EGRESS_CIDRS" <<'PY'
import ipaddress, json, pathlib, sys
values = json.loads(sys.argv[2])
if not isinstance(values, list) or not values:
    raise SystemExit("Provide a nonempty reviewed CIDR list")
cidrs = []
for value in values:
    network = ipaddress.ip_network(value, strict=True)
    if network.version != 4 or network.prefixlen == 0 or not network.is_global or network.is_multicast or network.is_reserved:
        raise SystemExit("This IPv4 example requires actual public egress CIDRs, not private/default/documentation ranges")
    cidrs.append(str(network))
if len(cidrs) != len(set(cidrs)):
    raise SystemExit("Remove duplicate CIDRs")
desired = {"endpointPublicAccess": True, "endpointPrivateAccess": True, "publicAccessCidrs": cidrs}
path = pathlib.Path(sys.argv[1]) / "endpoint-public-restricted.json"
path.write_text(json.dumps(desired, indent=2) + "\n")
print(json.dumps(desired, indent=2))
PY
```

La configuración prevista con acceso público restringido también habilita el acceso privado. Si no hay acceso privado, las direcciones de salida pública de los nodos/Fargate deben seguir estando permitidas; de lo contrario, la comunicación de los nodos con la API puede fallar. Revisa el JSON generado antes de seleccionar ENDPOINT_CHANGE=public-restricted.

### Rutas de conexión privada

![Diagrama de arquitectura que muestra una estación de trabajo de administración que llega al servidor API del plano de control de EKS a través de un túnel VPN de AWS hacia la VPC del clúster y solo mediante su endpoint privado, sin exponer el servidor API a Internet.](../.gitbook/assets/en-eks-05-eks-security-6.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-6.html)

![Diagrama de arquitectura que muestra una estación de trabajo de administración local que llega al endpoint de API privado del clúster de EKS mediante Direct Connect o una VPN de sitio a sitio hacia un Transit Gateway, que enruta el tráfico a la VPC de EKS.](../.gitbook/assets/en-eks-05-eks-security-7.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-7.html)

VPN, Direct Connect/TGW y un host de administración aprobado son rutas posibles, siempre que se configuren las rutas, DNS, grupos de seguridad y autorización. Un único comando para crear una Client VPN no configura asociaciones de subredes, reglas de autorización, rutas, certificados ni registros de conexión. Un Deployment que ejecuta una imagen de AWS CLI no crea un bastión administrado por SSM ni instala kubectl/SSM Agent.

Para el reenvío de puertos a un host remoto mediante SSM, prepara un host administrado con SSM Agent 3.1.1374.0 o posterior, acceso de IAM y de red a Session Manager, el complemento local de Session Manager y DNS/enrutamiento hacia el endpoint privado de EKS. Verifica que el acceso al endpoint privado esté habilitado y que el host resuelva y alcance realmente su ruta privada. Mantén activa la sesión de reenvío en el primer terminal:

```bash
set -euo pipefail
: "${AWS_REGION:?Set the cluster/managed-instance Region for this example}"
: "${MANAGED_INSTANCE_ID:?Set the prepared SSM-managed instance with a private route to EKS}"
: "${ENDPOINT_REVIEW_DIR:?Use the endpoint inspection directory}"
aws ssm start-session --region "$AWS_REGION" --target "$MANAGED_INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSessionToRemoteHost \
  --parameters "file://$ENDPOINT_REVIEW_DIR/ssm-remote-host.json"
```

Usa en un segundo terminal el kubeconfig del mismo clúster, conservando su CA y la autenticación exec de IAM prevista. Conéctate de forma local conservando el nombre real del servidor TLS. No desactives la validación de certificados para ocultar una discrepancia de nombres de host:

```bash
set -euo pipefail
: "${ENDPOINT_REVIEW_DIR:?Set the same review directory in this second terminal}"
: "${CLUSTER_KUBECONFIG:?Set the kubeconfig for this same EKS cluster and intended IAM identity}"
EKS_ENDPOINT_HOST=$(cat "$ENDPOINT_REVIEW_DIR/endpoint-host.txt")
kubectl --kubeconfig "$CLUSTER_KUBECONFIG" \
  --server https://127.0.0.1:6443 --tls-server-name "$EKS_ENDPOINT_HOST" \
  --request-timeout=10s -n security-demo get pods
```

El documento de host remoto reenvía el tráfico al host de EKS proporcionado. El documento anterior AWS-StartPortForwardingSession reenvía un puerto del propio host administrado; reenviar su puerto 443 no convierte ese host en el servidor API de EKS. La comprobación satisfactoria del túnel o del estado de salud no constituye, por sí sola, una prueba de autorización ni de ruta privada. Verifica la operación de API prevista, los DNS/direcciones privadas y la ruta real antes de quitar el acceso público.

### Aplicar un cambio de endpoint revisado

Después de habilitar el acceso privado y verificar la ruta privada prevista para el cliente, toma una nueva instantánea de inspección antes de elegir ENDPOINT_CHANGE=private. Lo siguiente rechaza un clúster o una cuenta distintos, cambios en la configuración del endpoint o una transición solo a acceso privado antes de habilitar el acceso privado. La lectura y comprobación no son una transacción atómica; coordina los cambios con el responsable.

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Use the inspected cluster}"
: "${AWS_REGION:?Use its Region}"
: "${ENDPOINT_REVIEW_DIR:?Use the review directory}"
: "${ENDPOINT_CHANGE:?Choose public-restricted or private after validating the intended route}"
case "$ENDPOINT_CHANGE" in
  public-restricted|private) ;;
  *) echo "Unexpected endpoint change"; exit 1 ;;
esac
test -f "$ENDPOINT_REVIEW_DIR/endpoint-$ENDPOINT_CHANGE.json"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster --output json > "$ENDPOINT_REVIEW_DIR/cluster-current.json"
python3 - "$ENDPOINT_REVIEW_DIR" "$CLUSTER_NAME" "$ENDPOINT_CHANGE" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
before = json.loads((root / "cluster-before.json").read_text())
current = json.loads((root / "cluster-current.json").read_text())
keys = ["endpointPublicAccess", "endpointPrivateAccess", "publicAccessCidrs"]
if current["name"] != sys.argv[2] or current["arn"] != before["arn"] or current["status"] != "ACTIVE":
    raise SystemExit("Cluster identity/state differs from the reviewed target")
if any(current["resourcesVpcConfig"].get(k) != before["resourcesVpcConfig"].get(k) for k in keys):
    raise SystemExit("Endpoint configuration changed; inspect and review again")
if sys.argv[3] == "private" and current["resourcesVpcConfig"].get("endpointPrivateAccess") is not True:
    raise SystemExit("Enable and verify private access before disabling public access")
PY
aws eks update-cluster-config --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --resources-vpc-config "file://$ENDPOINT_REVIEW_DIR/endpoint-$ENDPOINT_CHANGE.json" \
  --output json > "$ENDPOINT_REVIEW_DIR/update-response.json"
EKS_UPDATE_ID=$(python3 - "$ENDPOINT_REVIEW_DIR/update-response.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    print(json.load(stream)["update"]["id"])
PY
)
UPDATE_DONE=false
for ((attempt=0; attempt<60; attempt++)); do
  STATE=$(aws eks describe-update --name "$CLUSTER_NAME" --region "$AWS_REGION" \
    --update-id "$EKS_UPDATE_ID" --query update.status --output text)
  case "$STATE" in
    Successful) UPDATE_DONE=true; break ;;
    InProgress) sleep 10 ;;
    *) echo "Update $EKS_UPDATE_ID status: $STATE; inspect before further changes"; exit 1 ;;
  esac
done
test "$UPDATE_DONE" = true || { echo "Update still pending; inspect $EKS_UPDATE_ID"; exit 1; }
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.resourcesVpcConfig --output json
```

Usa el ID de actualización devuelto y el estado Successful, no solo ACTIVE del clúster, para confirmar la actualización. Un tiempo de espera agotado significa que debes inspeccionar la operación existente; no envíes otra modificación a ciegas. Después, vuelve a comprobar la ruta real de la API. Mantén disponibles los campos anteriores del endpoint y el acceso de recuperación de administración de AWS; esta revisión no realizó un cambio real en el endpoint.

### Dependencias de servicios privados de AWS

| Ruta | Endpoint o dependencia pertinente |
|---|---|
| API de Kubernetes | Acceso privado al endpoint del clúster y sus rutas/DNS/grupos de seguridad |
| API de administración de AWS EKS | Endpoint de interfaz eks cuando se necesita acceso privado a la administración |
| Agente de Pod Identity | Endpoint de interfaz eks-auth cuando el nodo no puede usar salida pública |
| Herramientas de descubrimiento OIDC/JWKS | Endpoint de interfaz oidc-eks; datos de claves públicas anónimos, solo política de endpoint predeterminada |
| Intercambio de credenciales de IRSA | Endpoint regional de STS, independiente de la recuperación de claves OIDC |
| Descarga de imágenes de ECR | Interfaces ecr.api/ecr.dkr y una ruta funcional de descarga de capas de S3 |
| Otros controladores y aplicaciones | Solo sus dependencias reales de EC2, Logs, Secrets Manager, SSM u otros servicios |

Un endpoint de interfaz de EKS no es el endpoint de la API de Kubernetes. Los endpoints de gateway de S3 usan tablas de rutas; los endpoints de interfaz usan subredes/grupos de seguridad/DNS privado. No crees todos los servicios mediante un único bucle que omita el tipo de endpoint. OIDC PrivateLink no cambia la validación de tokens de STS ni autoriza roles de IRSA. Prepara toda la configuración propia de red, identidad y cómputo mediante los capítulos de creación; los fragmentos de endpoints de aquí no constituyen una implementación de clúster lista para producción.

### Salida del plano de control enrutada por el cliente (junio de 2026)

Anunciado el 18 de junio de 2026, CUSTOMER_ROUTED es un modo compatible de salida del plano de control de EKS. Usa las interfaces de red entre cuentas del clúster existentes en tus subredes, en lugar de crear una ENI de salida independiente. Se aplica a llamadas del servidor API dirigidas al cliente, como webhooks de admisión, descubrimiento OIDC y servidores de API agregados.

**El cambio es unidireccional: después de habilitar CUSTOMER_ROUTED, el clúster no puede volver a AWS_MANAGED.** No presentes una configuración guardada ni una reversión de versión de Kubernetes como forma de deshacer este modo. Corrige las rutas o la conectividad si falla la nueva ruta.

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query 'cluster.{Status:status,Vpc:resourcesVpcConfig,IPFamily:kubernetesNetworkConfig.ipFamily}' --output json
```

Antes de cambiar el modo, inventaría los destinos y puertos de webhooks/API agregadas/OIDC. Verifica las rutas desde las subredes de ENI del clúster, las reglas de salida de los grupos de seguridad, el tráfico de retorno de NACL y DNS. Las opciones DHCP de la VPC deben incluir AmazonProvidedDNS; las zonas privadas de Route53/el reenvío de Resolver y la resolución de DNS externa deben funcionar para los destinos reales. La ruta de salida puede usar NAT, un firewall o enrutamiento centralizado, según los destinos. Los clústeres IPv6 requieren las rutas IPv4 e IPv6 documentadas; una dependencia solo IPv4 sigue necesitando una ruta IPv4 funcional.

Después de completar esa revisión, la siguiente es la opción real de la API. Se comprobó su sintaxis sin conexión; en esta auditoría no se ejecutó contra un clúster de AWS:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the reviewed cluster}"
: "${AWS_REGION:?Set its Region}"
# One-way change: complete subnet route/SG/NACL/DNS and dependency checks first.
aws eks update-cluster-config --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --resources-vpc-config controlPlaneEgressMode=CUSTOMER_ROUTED --output json
```

Registra el ID de actualización devuelto y consulta DescribeUpdate hasta que indique Successful; ACTIVE por sí solo no es suficiente. Después, prueba las rutas reales configuradas para webhooks, OIDC de usuarios y API agregadas. No afirmes que una prueba local del analizador de CLI demuestra la conectividad de la VPC.

| Tráfico | Efecto de este ajuste |
|---|---|
| Salida del servidor API dirigida al cliente | Usa la ruta configurada de la VPC del cliente |
| API de Kubelet en 10250 | Usa la ruta de ENI del clúster/nodo; no el dispositivo de salida externo |
| etcd, CloudWatch Logs, tráfico interno de EKS | Continúa por rutas administradas por EKS |
| Controladores de EKS Capabilities, como ArgoCD/ACK/KRO administrados | Se ejecutan en infraestructura administrada separada; esta función no los vuelve a enrutar |
| Llamadas de aplicaciones a STS/EKS Auth/S3 | Siguen la red de la carga de trabajo/nodo; este modo del servidor API no las controla |

La función está disponible sin cargos adicionales por la función en las regiones de EKS, pero NAT/firewall/PrivateLink/registro tienen sus propios cargos. Se deben configurar Flow Logs si se necesita evidencia del flujo de red; no exponen automáticamente las cargas cifradas ni demuestran la autorización de aplicaciones.

#### Ejemplo de SCP con alcance de solicitud

La clave eks:controlPlaneEgressMode evalúa el modo especificado en las solicitudes CreateCluster/UpdateClusterConfig. Una denegación StringNotEquals sin condición de presencia también se aplica si se omite la clave. El siguiente ejemplo exige el modo para los clústeres nuevos y rechaza un modo explícitamente distinto durante las actualizaciones, a la vez que permite solicitudes de actualización no relacionadas que omitan el modo:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RequireCustomerRoutedForNewClusters",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "StringNotEquals": {
          "eks:controlPlaneEgressMode": "CUSTOMER_ROUTED"
        }
      }
    },
    {
      "Sid": "RejectExplicitOtherEgressMode",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Null": {
          "eks:controlPlaneEgressMode": "false"
        },
        "StringNotEquals": {
          "eks:controlPlaneEgressMode": "CUSTOMER_ROUTED"
        }
      }
    }
  ]
}
```

Este es un control deliberado sobre las solicitudes, no una migración automática de los clústeres existentes. Con este ejemplo, los clústeres AWS_MANAGED existentes aún pueden recibir actualizaciones no relacionadas. Una organización que exija una política de despliegue distinta debe modelarla por separado. Las SCP no conceden permisos de IAM ni configuran el enrutamiento/DNS. Antes de implementarla, revisa la herencia de políticas y prueba solicitudes representativas permitidas y denegadas con el responsable de la organización.

## Seguridad de red

Usa grupos de seguridad, enrutamiento, NetworkPolicy y autenticación de aplicaciones para sus respectivas capas. El diagrama ilustra un diseño de red tradicional; un bastión público y endpoints privados de AWS son componentes opcionales que deben configurarse de verdad, no propiedades inherentes a todos los clústeres de EKS.

![Arquitectura de seguridad de red de EKS que muestra el tráfico de Internet entrando a través de un ALB en una subred pública y un host bastión para llegar a nodos de trabajo en subredes privadas, con cada componente dentro de su propio grupo de seguridad; el plano de control de EKS administra los nodos, las políticas de red rigen el tráfico de los Pod y los nodos de trabajo llegan a ECR, S3 y STS de forma privada mediante endpoints de VPC.](../.gitbook/assets/en-eks-05-eks-security-8.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-8.html)

### Grupos de seguridad y rutas necesarias

Para la ruta de API/nodo, permite los flujos necesarios TCP443 de nodo a API y TCP10250 del plano de control a Kubelet. DNS, los webhooks y las cargas de trabajo pueden necesitar puertos de destino adicionales según el caso. No existe un requisito universal de abrir TCP1025–65535 como «comunicación entre nodos». Los grupos de seguridad tienen estado; las NACL y sus reglas de ruta de retorno son independientes.

Inspecciona los grupos de seguridad asociados a las ENI/nodos reales. Una configuración personalizada de grupos de seguridad en una plantilla de lanzamiento no hereda automáticamente todas las reglas predeterminadas de EKS. Security Groups for Pods y los selectores de grupos de seguridad de Pod de Auto Mode NodeClass son mecanismos distintos, con su propio soporte y comportamiento; los grupos de seguridad no se limitan a una capa abstracta exclusiva de las instancias. Revisa el cómputo/CNI seleccionado y la interfaz de origen real.

### Semántica de NetworkPolicy

NetworkPolicy necesita una implementación de cumplimiento compatible y configurada. Crear solo YAML no filtra paquetes. Usa la capacidad de políticas del CNI de VPC de EKS compatible con el responsable de red existente, o la pila de red compatible que se haya elegido expresamente. No instales un manifiesto de Calico sin versión fija ni una configuración de Cilium no relacionada sobre un clúster existente. Auto Mode administra la red por sí mismo; no es un objetivo para instalar cualquier CNI de reemplazo.

Las políticas son aditivas. Para permitir una conexión aislada, tanto la salida de la fuente como la entrada del destino deben permitirla. El orden de las reglas no es un sistema de prioridad de denegación/permiso. Un podSelector por sí solo selecciona pares en el espacio de nombres de la política; namespaceSelector más podSelector en el mismo par es una condición AND. Las entradas de pares separadas se combinan como alternativas.

### Ejercicio de políticas aisladas

Este ejemplo usa espacios de nombres nuevos de demostración, redes Linux de EC2 con un CNI que aplica las políticas y un Deployment tradicional de CoreDNS con la etiqueta k8s-app=kube-dns en kube-system. Supone que hay Pod preparados de frontend/API/base de datos con las etiquetas app=frontend/api/database; la API escucha en 8080 y expone métricas de demostración en 9090, y la base de datos escucha en 5432. Estas políticas no implementan esas aplicaciones.

La denegación predeterminada incluye ambas direcciones. DNS y cada flujo de origen/destino previsto se especifican explícitamente. No apliques estos supuestos a un espacio de nombres de producción existente sin inventariar todas las dependencias:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-network-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
---
apiVersion: v1
kind: Namespace
metadata:
  name: security-monitoring-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: security-network-demo
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: security-network-demo
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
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
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: database
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-ingress
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: monitor-api
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: security-monitoring-demo
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9090
```

El Pod de supervisión también necesita permiso de salida. Esta política de demostración independiente permite el acceso a las métricas de la API y las rutas de DNS tradicionales; no es una política de red de Prometheus completa para producción:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-demo-api
  namespace: security-monitoring-demo
spec:
  podSelector:
    matchLabels:
      app: prometheus
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: security-network-demo
      podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 9090
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

Auto Mode puro usa CoreDNS local al nodo en lugar del Deployment tradicional, y las rutas de NodeLocal DNS/resolutores personalizados también pueden diferir. Inspecciona la ruta real del resolutor antes de adaptar la regla DNS. Las etiquetas son selectores, no identidades de cargas de trabajo criptográficas; controla quién puede crear o volver a etiquetar cargas de trabajo y usa autorización de aplicaciones cuando sea necesario.

### Destinos externos y límites de validación

La siguiente dirección, destinada únicamente a la documentación, debe sustituirse por un destino real aprobado antes de un ejercicio de conectividad. Ilustra un permiso para una IP/puerto, no una lista de permitidos de servicios/FQDN de AWS:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-https-example
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: external-client
  policyTypes:
  - Egress
  egress:
  - to:
    - ipBlock:
        cidr: 203.0.113.10/32
    ports:
    - protocol: TCP
      port: 443
```

Permitir 0.0.0.0/0 en el puerto 443 permite un conjunto amplio de destinos públicos; excluir los rangos privados y de enlace local no identifica un servicio de confianza. NetworkPolicy nativo no resuelve un dominio en una lista de permitidos duradera ni proporciona autorización de IAM. Las excepciones para nodos/hostNetwork, el orden de NAT y el comportamiento específico de cada implementación también implican que no es el único mecanismo de aislamiento de IMDS.

Prueba las conexiones nuevas positivas y negativas con el CNI real. Los cambios de políticas pueden propagarse de forma asíncrona y el tratamiento de las conexiones existentes depende de la implementación. Los ejemplos de origen se comprobaron con casos sintéticos de selectores/puertos; en esta revisión no se ejecutó ningún filtrado de paquetes, resolución DNS ni tráfico en vivo.

## Seguridad de los Pod

Los estándares de seguridad de Pod definen perfiles; Pod Security Admission (PSA) aplica la política seleccionada del espacio de nombres. PSA es estable desde Kubernetes 1.25. PodSecurityPolicy quedó obsoleto en 1.21 y **se eliminó en 1.25**; no es una API que se pueda implementar en un clúster de EKS actual. Una restricción de Gatekeeper cuyo nombre incluya PSP es un recurso personalizado independiente, no la API eliminada.

![Diagrama que muestra cómo los estándares de seguridad de Pod Privileged, Baseline y Restricted seleccionados mediante etiquetas de espacio de nombres (enforce, audit, warn), la configuración securityContext del Pod y las políticas de OPA Gatekeeper o Kyverno aplicadas mediante un webhook de admisión se aplican a Pod privilegiados, de aplicaciones y del sistema.](../.gitbook/assets/en-eks-05-eks-security-9.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-9.html)

### Perfiles con versión y aplicación

| Perfil | Significado |
|---|---|
| Privileged | Este perfil PSS no impone restricciones; siguen aplicándose otros controles de autorización/admisión |
| Baseline | Conjunto básico de restricciones sobre configuraciones conocidas que amplían privilegios |
| Restricted | Añade restricciones más estrictas, incluidos los requisitos compatibles de usuario no raíz/capacidades/seccomp |

La aplicación enforce en el espacio de nombres rechaza las solicitudes de Pod que infringen la política. Audit y warn registran o notifican infracciones; no convierten la aplicación satisfactoria de un controlador en prueba de que sus Pod puedan ejecutarse. En las plantillas de Deployment/Job, audit/warn pueden informar de problemas, mientras que la aplicación se aplica a los Pod resultantes. Comprueba los eventos y el lanzamiento, no solo que kubectl apply termine correctamente. Cambiar la política del espacio de nombres no expulsa retroactivamente los Pod existentes.

### Ejemplo completo de contexto de seguridad de Linux

Lo siguiente es una pequeña demostración de identidad/contexto de seguridad de Linux que usa una imagen real y no tiene rutas de tiempo de ejecución de la aplicación con permiso de escritura. No es una implementación de la aplicación nginx. Usa la versión PSS adecuada para el clúster real; este ejemplo se fija en la política de EKS 1.36 revisada.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.36
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.36
---
apiVersion: v1
kind: Pod
metadata:
  name: security-context-demo
  namespace: security-demo
spec:
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: busybox:1.38.0
    command:
    - sh
    - -c
    args:
    - id && sleep 3600
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        cpu: 10m
        memory: 16Mi
      limits:
        cpu: 100m
        memory: 64Mi
```

La configuración runAsUser/runAsGroup/runAsNonRoot/seccomp a nivel de Pod es distinta de allowPrivilegeEscalation y capabilities a nivel de contenedor. fsGroup es un ajuste de propiedad de volúmenes a nivel de Pod cuyo comportamiento depende del controlador y del sistema de archivos; no es una capacidad del contenedor. readOnlyRootFilesystem es un refuerzo adicional compatible con la aplicación, no un requisito universal de PSS Restricted, y no hace que todos los PVC montados sean de solo lectura.

Para una aplicación real, prepara el UID/GID de la imagen, los volúmenes temporales/de caché/de sockets con permisos de escritura y los puertos de sondeo. No des por sentado que una imagen de nginx diseñada para ejecutarse como root se inicia con un UID arbitrario y un sistema de archivos raíz de solo lectura sin esas rutas. Los controles estándar reducen los riesgos, pero no demuestran que todos los escapes de kernel/entorno de ejecución sean imposibles.

### Ejemplo de política de admisión

Usa una instalación de motor de políticas compatible y bajo tu responsabilidad, junto con sus CRD reales. Kyverno 1.19.1 sirve la API ValidatingPolicy de policies.kyverno.io/v1; el formato anterior de ClusterPolicy está obsoleto en esa versión. El siguiente ejemplo acotado se aplica solo a security-demo y comprueba contenedores normales, de inicialización y efímeros. Si se omite privileged, el valor predeterminado es false y se acepta; se rechaza privileged:true.

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: demo-disallow-privileged
spec:
  validationActions:
  - Deny
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      resources:
      - pods
      - pods/ephemeralcontainers
      operations:
      - CREATE
      - UPDATE
      scope: Namespaced
  matchConditions:
  - name: demo-namespace
    expression: has(object.metadata.namespace) && object.metadata.namespace == 'security-demo'
  validations:
  - expression: object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false) && (!has(object.spec.initContainers)
      || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false)) && (!has(object.spec.ephemeralContainers)
      || object.spec.ephemeralContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false))
    message: Privileged containers, including init and ephemeral containers, are not
      allowed in security-demo.
```

Esta regla no sustituye por completo un perfil PSS ni la verificación de firmas de imágenes. Mantén los agentes de CSI/monitorización de la plataforma y las excepciones deliberadas bajo una responsabilidad revisada por separado; no apliques una política de demostración general a kube-system. Una alternativa de Gatekeeper también requiere la ConstraintTemplate correspondiente, el esquema de la restricción y un comportamiento probado, no solo un tipo de restricción supuesto.

La política CEL se comprobó con la CRD publicada y la CLI real de Kyverno mediante casos de valores omitidos/false, true para contenedores normales/de inicialización/efímeros y otro espacio de nombres. No se ejecutó ningún webhook de admisión en vivo, implementación de Pod ni aplicación de políticas. Antes de aplicar la política en producción, revisa los recursos existentes y el lanzamiento del controlador.

## Bottlerocket y sistema operativo de solo lectura

Bottlerocket es un host Linux para contenedores con una superficie de software host reducida, ajustes administrados por API y actualizaciones basadas en imágenes. Su sistema de archivos raíz de solo lectura no hace inmutable todo el almacenamiento ni elimina las vulnerabilidades del kernel/entorno de ejecución.

### Configuración mediante API

El host suele administrarse mediante su API, no con un servidor SSH o un gestor de paquetes instalado. Los contenedores host de control y administración tienen accesos y privilegios distintos. Protege las rutas de entrada SSM/SSH, el IAM de los nodos y el acceso al socket de la API local; el acceso a ese socket puede cambiar la configuración del host. Habilitar el contenedor de control por sí solo no configura el registro de SSM, los permisos ni la conectividad de red.

```bash
# Run inside an authorized Bottlerocket control container.
apiclient get settings.host-containers.admin
apiclient get settings.updates
apiclient get settings.motd
```

Un cambio de configuración aprobado expresamente puede usar `apiclient set motd="EKS Bottlerocket node"`. El comando `set` **confirma y aplica automáticamente**, lo que puede reiniciar los servicios afectados. No existe un comando independiente `apiclient commit`. Las transacciones de bajo nivel en etapas usan, en su lugar, la operación de confirmación y aplicación de transacciones de la API.

Los datos de usuario usan TOML, no Bash. Este es un fragmento de configuración que se debe combinar con la configuración de arranque generada para el clúster real; no proporciona el endpoint del clúster, la CA ni todos los requisitos de arranque:

```toml
[settings]
motd = "EKS Bottlerocket node"

[settings.host-containers.admin]
enabled = false
```

### SELinux e integridad del sistema de archivos

SELinux se ejecuta en modo de aplicación y restringe el acceso según las etiquetas de procesos y archivos. Los servicios del host previstos siguen necesitando acceso privilegiado, y los usuarios con suficientes privilegios pueden cambiar algunas etiquetas. Estos controles reducen riesgos; no demuestran que se eviten todos los escapes de contenedores.

En EKS Kubernetes 1.37, los montajes de volúmenes SELinux son estables y están habilitados de forma predeterminada para las configuraciones compatibles. El comportamiento se aplica cuando el Pod establece `seLinuxOptions` y el controlador CSI declara `seLinuxMount: true`. Como un montaje lleva una sola etiqueta SELinux, un Pod puede permanecer en `ContainerCreating` cuando otro Pod del mismo nodo ya utiliza ese volumen con una etiqueta SELinux, `seLinuxChangePolicy` o nivel de privilegio distinto; los nodos sin SELinux habilitado no se ven afectados. Antes de actualizar, busca controladores con `seLinuxMount: true` y armoniza `seLinuxOptions.level` y `seLinuxChangePolicy` en los Pod que comparten un volumen (`Recursive` mantiene el comportamiento anterior de volver a etiquetar). Consulta la sección de Kubernetes 1.37 de las [notas de la versión de soporte estándar de EKS](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html).

El sistema de archivos raíz usa dm-verity: los bloques protegidos se verifican con respecto al árbol hash al leerse. Esto no afirma que todos los archivos se hayan analizado al arrancar. Los registros, las imágenes de contenedores, los volúmenes de aplicaciones y los ajustes incluyen almacenamiento modificable; partes de `/etc` son efímeras y deben configurarse mediante mecanismos compatibles.

![Diagrama de dm-verity que verifica el sistema de archivos raíz de solo lectura: se calcula el hash de cada bloque leído, se compara con el valor almacenado en el árbol de Merkle y se permite el acceso si coincide o se deniega si no coincide.](../.gitbook/assets/en-eks-05-eks-security-11.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-11.html)

### Actualizaciones: en el lugar o sustitución de nodos

Bottlerocket **admite actualizaciones de imágenes en el lugar**. `apiclient update check` busca una actualización válida; `apiclient update apply` escribe en la partición alternativa y la selecciona para el siguiente arranque. El reinicio es un paso disruptivo aparte, salvo que se combine explícitamente con la actualización. Los comandos directos de actualización de apiclient/SSM no desalojan las cargas de trabajo de Kubernetes.

Para Kubernetes, la documentación de Bottlerocket recomienda Brupop para orquestar las actualizaciones en el lugar. Las actualizaciones de grupos de nodos administrados de EKS pueden, en cambio, sustituir instancias. Elige un único responsable coordinado para una flota, revisa la compatibilidad de versión/variante, la capacidad, los PDB, los datos locales y el estado de las cargas de trabajo, y valida una implementación pequeña antes de continuar. Las particiones A/B admiten mecanismos de recuperación, pero no garantizan la recuperación automática de todos los fallos de aplicaciones o de arranque.

`settings.updates.version-lock` acepta una versión completa, como `1.64.0`, o `latest`; `1.15.%` no es un bloqueo comodín compatible. Un bloqueo controla la selección de actualizaciones, no el calendario ni la finalización correcta de una actualización automática. Conserva los ajustes del repositorio de actualizaciones de la variante, salvo que se opere intencionadamente un repositorio personalizado verificado. No sustituyas estos valores por una URL genérica de actualizaciones.

### Ejemplo de grupo de nodos administrado de EKS

Guarda lo siguiente como `bottlerocket-nodegroup.yaml` después de sustituir el nombre del clúster, la región y la versión, y ajustar el tamaño para un clúster existente bajo tu responsabilidad. Usa la configuración de grupos de nodos administrados de eksctl y los ajustes de arranque generados. Antes de crear recursos, verifica que la variante de AMI de Bottlerocket admita la versión del clúster y la arquitectura de instancia, la salida/endpoints de las subredes privadas, el rol del nodo y las identidades independientes de cargas de trabajo/CNI. El número de versión del sistema operativo usado arriba es un ejemplo de sintaxis, no una instrucción para actualizar todos los nodos a esa versión.

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: secure-cluster
  region: us-west-2
  version: "1.36"
managedNodeGroups:
  - name: bottlerocket-ng
    amiFamily: Bottlerocket
    instanceType: m5.large
    privateNetworking: true
    minSize: 2
    desiredCapacity: 3
    maxSize: 5
    volumeSize: 100
    volumeType: gp3
    volumeEncrypted: true
    updateConfig:
      maxUnavailable: 1
    bottlerocket:
      enableAdminContainer: false
      settings:
        motd: "EKS Bottlerocket node"
        host-containers:
          control:
            enabled: true
```

Para una implementación revisada, el comando de creación es `eksctl create nodegroup --config-file bottlerocket-nodegroup.yaml`. No asignes permisos de Secrets Manager de aplicaciones ni permisos de administración de volúmenes de controladores CSI a todos los nodos solo para completar un ejemplo de límites de nodos. Asigna a esas cargas de trabajo sus propias identidades compatibles. Revisa los permisos necesarios del nodo para EKS Auth/registro/SSM según las funciones habilitadas.

Antes de modificar una flota, inspecciona su grupo de nodos administrado y el sistema operativo que los nodos indican realmente. Asegúrate de que el contexto de kubectl apunte al mismo clúster bajo tu responsabilidad:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the owned cluster name}"
: "${NODEGROUP_NAME:?Set the owned managed node group name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-nodegroup --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --nodegroup-name "$NODEGROUP_NAME" \
  --query 'nodegroup.{Name:nodegroupName,Status:status,AMIType:amiType,Release:releaseVersion,Kubernetes:version,Role:nodeRole,Update:updateConfig,Health:health.issues}'
kubectl get nodes -l "eks.amazonaws.com/nodegroup=$NODEGROUP_NAME" \
  -o custom-columns='NAME:.metadata.name,OS:.status.nodeInfo.osImage,KUBELET:.status.nodeInfo.kubeletVersion'
```

Una versión de AMI no constituye un registro de auditoría completo de los cambios posteriores de configuración de API o de las actualizaciones del sistema operativo en el lugar. Conserva los ajustes deseados, los resultados de las actualizaciones y el inventario de nodos en ejecución. La sustitución de nodos requiere un plan explícito de estado de salud/reversión; no encadenes un drenaje sin verificar con la eliminación de emptyDir y la eliminación del grupo de nodos.

La validación de aquí abarcó la sintaxis TOML, el esquema publicado de configuración de eksctl y la sintaxis del shell. No se creó ni probó ningún nodo Bottlerocket, actualización, sesión SSM o grupo de nodos.

Referencias principales: [Cliente de API de Bottlerocket](https://github.com/bottlerocket-os/bottlerocket-core-kit/tree/v15.0.0/sources/api/apiclient), [actualizaciones en el lugar](https://bottlerocket.dev/en/os/1.64.x/update/methods/in-place/), [sustitución de nodos](https://bottlerocket.dev/en/os/1.64.x/update/methods/node-replacement/), [bloqueos de versión](https://bottlerocket.dev/en/os/1.64.x/update/locking-to-a-specific-release/), [dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html).

## Límites de permisos de IAM

Un límite de permisos restringe lo que las políticas basadas en identidad pueden conceder a un usuario o rol de IAM; por sí solo no concede permisos. Para la ruta de políticas de identidad, las acciones permitidas son la intersección de la política de identidad y el límite, sujetas a las políticas de sesión/Organizations pertinentes y a las denegaciones explícitas.

![Diagrama que muestra que los permisos efectivos son la intersección de la política basada en identidad y el límite de permisos, con un ejemplo en el que una política que permite s3:*, ec2:* y rds:* se combina con un límite que solo permite s3:* y ec2:Describe*, de modo que s3:* y ec2:Describe* son los permisos efectivos.](../.gitbook/assets/en-eks-05-eks-security-12.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-12.html)

El diagrama ilustra esa ruta de política de identidad, no todos los casos de autorización de IAM. Las políticas de recursos de la misma cuenta que conceden directamente a un ARN de usuario o de sesión de rol pueden comportarse de manera distinta en cuanto a denegaciones implícitas. Una denegación explícita sigue teniendo efecto. Revisa el principal exacto y la política de recursos; no des por sentado que un límite es un techo incondicional para todas las concesiones posibles basadas en recursos. Evita combinar `NotPrincipal` con `Deny` en una política de recursos para principales con límites; usa en su lugar el patrón documentado de condición de ARN de principal.

### Un límite acotado para una carga de trabajo

Este límite ilustrativo solo permite enumerar un bucket y leer sus objetos. Sustituye el bucket por un recurso propio y proporciona una política de identidad independiente y la relación de confianza correcta para IRSA/Pod Identity. Para objetos SSE-KMS, revisa también los permisos específicos de la clave KMS y su política; este límite exclusivo de S3 no concede ni permite acciones de KMS intencionadamente.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOwnedBucket",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket"
    },
    {
      "Sid": "ReadOwnedObjects",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket/*"
    }
  ]
}
```

Aplica un límite revisado mediante el proceso existente de infraestructura como código y responsabilidad del rol, y verifica los casos permitidos y denegados. Un rol de Pod puede usar un límite, pero aun así debe cumplir los requisitos de asociación, confianza y sesión. Impide que los administradores delegados sustituyan/eliminar su límite obligatorio o cambien la versión de su política.

No adjuntes este límite a un rol de nodo de EKS. Los requisitos de los nodos dependen de las funciones habilitadas y pueden incluir descubrimiento de nodos de EKS, descarga del registro, `eks-auth:AssumeRoleForPodIdentity` y operaciones de SSM. Una lista de permitidos escrita a mano e incompleta puede impedir que funcionen los nodos o las credenciales. Antes de probar un límite de nodo en una canary, inventaría las políticas reales de los nodos y las dependencias de las funciones. Mantén los permisos de secretos de aplicaciones y los permisos de controladores CSI/CNI en las identidades compatibles de sus cargas de trabajo, en lugar de añadirlos a todos los nodos.

### Patrones de privilegio mínimo

**Acceso a espacios de nombres de Kubernetes:** usa la entrada de acceso con políticas de acceso de EKS limitadas al espacio de nombres, o un Role/RoleBinding de RBAC, como se muestra en [Autenticación de acceso al clúster de EKS](./05-eks-security-cluster-access.md#access-entries-and-namespace-authorization). `eks:AccessKubernetesApi` permite ver objetos de Kubernetes mediante la consola de EKS; no es un permiso general de RBAC para espacios de nombres en kubectl. `eks:namespaces` es una condición ArrayOfString en solicitudes `AssociateAccessPolicy`/`DisassociateAccessPolicy`, no en `AccessKubernetesApi`. `DescribeCluster`/`ListClusters` de IAM por sí solos no autorizan operaciones de Kubernetes. Las concesiones múltiples son aditivas; una asociación limitada no elimina una concesión existente para todo el clúster.

**Descargas limitadas a un repositorio:** las acciones de lectura de imágenes se pueden limitar a los ARN de repositorios aprobados. `GetAuthorizationToken` requiere `Resource: "*"`; ese permiso de autenticación por sí solo no concede acceso a imágenes.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PullApprovedRepository",
      "Effect": "Allow",
      "Action": [
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:BatchCheckLayerAvailability"
      ],
      "Resource": "arn:aws:ecr:us-west-2:123456789012:repository/approved-*"
    },
    {
      "Sid": "RegistryAuthentication",
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    }
  ]
}
```

**ABAC de bucket de S3:** actualmente, los buckets de uso general de S3 admiten condiciones basadas en etiquetas del bucket para operaciones como ListBucket/GetObject, pero **primero se debe habilitar ABAC en ese bucket**. Está deshabilitado de forma predeterminada. La siguiente política de IAM usa la etiqueta Environment del bucket, no una etiqueta de objeto:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListMatchingEnvironment",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Environment": "${aws:PrincipalTag/Environment}"
        }
      }
    },
    {
      "Sid": "ReadMatchingEnvironment",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Environment": "${aws:PrincipalTag/Environment}"
        }
      }
    }
  ]
}
```

Un principal/sesión sujeto a una gobernanza independiente debe tener realmente la etiqueta Environment coincidente. Etiquetar un objeto de Kubernetes o un recurso de asociación de Pod Identity no proporciona automáticamente esa etiqueta arbitraria de principal. Audita las políticas existentes del bucket antes de habilitar ABAC y restringe quién puede cambiar las etiquetas o el estado de ABAC. Después de habilitarlo, usa `TagResource`/`UntagResource` de S3 para cambiar las etiquetas del bucket; `PutBucketTagging`/`DeleteBucketTagging` dejan de funcionar. Lee el estado con `aws s3api get-bucket-abac --bucket YOUR_OWNED_BUCKET --region YOUR_REGION`. Este ejemplo no habilita ABAC ni modifica un bucket.

### Barreras de protección de SCP de Organizations

Las SCP restringen los principales pertinentes en las cuentas miembro; no conceden permisos y no se aplican a la cuenta de administración ni a los roles vinculados a servicios. Una SCP no sustituye RBAC de Kubernetes ni los controles de red. Prueba en una OU/cuenta limitada y conserva una ruta de recuperación propia antes de adjuntarla de forma más amplia. Un ejemplo que solo deniega supone que la jerarquía de Organizations sigue teniendo las políticas Allow necesarias.

Por ejemplo, esta barrera contra la eliminación deja fuera de esta Deny a un rol de operador con nombre explícito. Sustitúyelo por el principal de recuperación revisado de la cuenta/rol; la excepción en sí no concede permiso de eliminación:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RestrictClusterDeletion",
      "Effect": "Deny",
      "Action": "eks:DeleteCluster",
      "Resource": "*",
      "Condition": {
        "ArnNotEquals": {
          "aws:PrincipalArn": "arn:aws:iam::123456789012:role/EKSDeletionOperator"
        }
      }
    }
  ]
}
```

### Siete nuevas claves de condición de IAM de EKS (abril de 2026)

El anuncio del 20 de abril de 2026 es válido. Usa cada condición solo con las acciones que la exponen en la referencia de autorización de servicios actual:

| Clave | Tipo | Alcance de las acciones compatibles |
|---|---|---|
| `eks:endpointPublicAccess`, `eks:endpointPrivateAccess` | Bool | CreateCluster, UpdateClusterConfig |
| `eks:encryptionConfigProviderKeyArns` | ArrayOfARN | CreateCluster, AssociateEncryptionConfig |
| `eks:kubernetesVersion` | String | CreateCluster, UpdateClusterVersion |
| `eks:controlPlaneScalingTier` | String | CreateCluster, UpdateClusterConfig |
| `eks:deletionProtection` | Bool | CreateCluster, UpdateClusterConfig |
| `eks:zonalShiftEnabled` | Bool | CreateCluster, UpdateClusterConfig |

Lo siguiente es un **ejemplo de barrera para solicitudes**, no una política organizativa completa. Exige ajustes explícitos de endpoint solo privado y una clave administrada por el cliente al crear el clúster, rechaza el debilitamiento explícito del endpoint durante las actualizaciones y usa una lista ilustrativa de versiones aprobadas de esta revisión. Mantén esa lista al día a medida que cambien las políticas organizativas y las ventanas de soporte; no es un comando para actualizar clústeres existentes.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RequireExplicitPrivateOnlyCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "BoolIfExists": {
          "eks:endpointPublicAccess": "true"
        }
      }
    },
    {
      "Sid": "RequireExplicitPrivateEndpointCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "BoolIfExists": {
          "eks:endpointPrivateAccess": "false"
        }
      }
    },
    {
      "Sid": "DenyEnablingPublicEndpoint",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "eks:endpointPublicAccess": "true"
        }
      }
    },
    {
      "Sid": "DenyDisablingPrivateEndpoint",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "eks:endpointPrivateAccess": "false"
        }
      }
    },
    {
      "Sid": "RequireCustomerKeyAtCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "Null": {
          "eks:encryptionConfigProviderKeyArns": "true"
        }
      }
    },
    {
      "Sid": "RequireReviewedVersion",
      "Effect": "Deny",
      "Action": [
        "eks:CreateCluster",
        "eks:UpdateClusterVersion"
      ],
      "Resource": "*",
      "Condition": {
        "StringNotEquals": {
          "eks:kubernetesVersion": [
            "1.34",
            "1.35",
            "1.36"
          ]
        }
      }
    }
  ]
}
```

Las instrucciones de creación deniegan deliberadamente los campos de endpoint omitidos, incluso cuando de otro modo podría aplicarse un valor predeterminado de la API. Las instrucciones de actualización usan Bool sin IfExists, de modo que una actualización no relacionada que omita esos campos no se deniega por estas instrucciones. Estas condiciones inspeccionan la solicitud, no el estado completo del clúster, y no corrigen los clústeres existentes.

La condición de clave del cliente solo comprueba su presencia; una lista de permitidos de claves aprobadas requiere operadores de conjunto/ARN adecuados y gestión de valores ausentes para la clave ArrayOfARN. No es válida en UpdateClusterConfig. Exigir una clave del cliente es un requisito de control/titularidad: EKS 1.28 y versiones posteriores ya cifran todos los datos de la API de Kubernetes de forma predeterminada mediante el mecanismo KMS v2 propiedad de AWS. CreateCluster no admite limitar el alcance por ARN de recurso del clúster, por lo que su instrucción usa `Resource: "*"` junto con condiciones de solicitud.

Se comprobaron localmente el JSON y tablas de verdad de condiciones específicas. No se adjuntó ninguna SCP, modificó ningún rol de IAM ni ejecutó ninguna simulación de autorización de políticas de AWS; antes del despliegue, valida el contexto completo de la organización y las políticas de recursos.

Referencias principales: [Límites de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html), [Efectos de las SCP](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html), [Referencia de autorización de EKS](https://docs.aws.amazon.com/service-authorization/latest/reference/list_eks.html), [Anuncio de claves de condición de EKS](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-iam-condition-keys/), [Habilitación de ABAC en S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/buckets-tagging-enable-abac.html), [Condiciones para etiquetas de bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/buckets-tagging.html).

## Cifrado y administración de secretos

### Cifrado predeterminado y titularidad de claves del cliente

Los clústeres de EKS con Kubernetes 1.28 o posterior cifran **todos los datos de la API de Kubernetes**, incluidos Secrets y ConfigMaps, con cifrado de sobre KMS v2 predeterminado y una clave propiedad de AWS. Esto es independiente del cifrado de disco de etcd existente. Una clave KMS administrada por el cliente cambia quién es titular de la clave y quién la controla; no convierte en cifrado un clúster actual de EKS que, de otro modo, tendría datos en texto sin formato. Revisa las concesiones, la disponibilidad de la clave, la rotación y la protección contra eliminación antes de elegir una clave del cliente. Este control no cifra los datos de aplicaciones en nodos, volúmenes EBS/EFS ni conexiones de red.

La codificación Base64 en un manifiesto Secret no es cifrado. Siguen siendo pertinentes la autorización de la API, los permisos de admisión, las copias de seguridad, el acceso a nodos y el acceso de las cargas de trabajo: un principal autorizado a leer el Secret mediante la API recibe su contenido pese al cifrado en reposo.

<!-- Audit: parent diagram repair needed: KMS v2 AWS-owned default versus customer key; ESO sync versus ASCP file mount are distinct paths.
![Architecture diagram of EKS encryption options showing AWS KMS adding an extra encryption layer over default etcd encryption, and secrets management solutions such as AWS Secrets Manager, Parameter Store, HashiCorp Vault and Mozilla SOPS feeding Kubernetes Secrets through the External Secrets Operator, ASCP and Secrets Store CSI Driver before being consumed by pods via mounts, environment variables and init containers.](../.gitbook/assets/en-eks-05-eks-security-13.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-13.html)
-->

### Elige una ruta de entrega de secretos

| Integración | Resultado y límite operativo |
|---|---|
| External Secrets Operator (ESO) | Lee el backend configurado y escribe un Secret de Kubernetes; las aplicaciones usan después los volúmenes Secret o las referencias de entorno normales |
| ASCP con Secrets Store CSI Driver | Monta valores del backend como archivos; la sincronización opcional de Secrets de Kubernetes es una función del controlador que se habilita por separado |
| SOPS | Cifra archivos para almacenarlos/revisarlos; un proceso de implementación controlado debe descifrarlos antes de aplicar datos utilizables de Secret de Kubernetes |

No permitas que ESO y la sincronización de CSI sean propietarios del mismo Secret de destino. Verifica la compatibilidad actual del nodo y el mecanismo de identidad del proveedor/controlador seleccionado; los complementos de nodo de CSI no están disponibles universalmente en Fargate ni en todas las configuraciones híbridas.

### ESO con una identidad IRSA limitada al espacio de nombres

Para una **instalación nueva y bajo tu responsabilidad**, este ejemplo fija la versión del chart/aplicación en 2.10.0 y su API `external-secrets.io/v1`. Antes, inspecciona las versiones de Helm y la titularidad de CRD existentes; para una instalación existente, revisa el procedimiento de migración en lugar de ejecutar un segundo controlador. El chart se renderizó localmente para Kubernetes 1.36, pero no se implementó en EKS.

```bash
helm repo add external-secrets https://charts.external-secrets.io
helm repo update external-secrets
helm install external-secrets external-secrets/external-secrets \
  --version 2.10.0 --namespace external-secrets --create-namespace \
  --set installCRDs=true --wait --timeout 5m
```

Prepara, mediante el proceso aprobado para introducir secretos, un secreto JSON de Secrets Manager con las propiedades `username` y `password`. Sustituye en todos los ejemplos su ARN exacto, cuenta, región y rol. La confianza IRSA del rol debe usar el proveedor OIDC de IAM real y el asunto exacto de espacio de nombres/cuenta de servicio. Sustituye **todo el nombre de host y la ruta del emisor**, incluida cualquier forma de emisor de doble pila:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID:aud": "sts.amazonaws.com",
          "oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID:sub": "system:serviceaccount:security-secrets-demo:eso-reader"
        }
      }
    }
  ]
}
```

La política de lectura para las claves remotas explícitas de abajo puede limitarse a ese secreto. Si usa una clave KMS administrada por el cliente, añade el permiso `kms:Decrypt` adecuado para esa clave y cumple con su política; el siguiente ejemplo no contiene ninguna concesión de KMS:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret"
      ],
      "Resource": "arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123"
    }
  ]
}
```

El ServiceAccount, SecretStore y ExternalSecret comparten un espacio de nombres. ESO solicita un token de corta duración para el ServiceAccount referenciado; deshabilitar el montaje automático de tokens en esa cuenta no impide la operación TokenRequest. El controlador necesita el RBAC de Kubernetes que requiere el chart y acceso de red a la API de Kubernetes, STS regional y Secrets Manager.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-secrets-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: eso-reader
  namespace: security-secrets-demo
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/EKSSecretReader
automountServiceAccountToken: false
---
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: aws-secretsmanager
  namespace: security-secrets-demo
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: eso-reader
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: db-credentials
  namespace: security-secrets-demo
spec:
  refreshPolicy: Periodic
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secretsmanager
    kind: SecretStore
  target:
    name: eso-db-credentials
    creationPolicy: Owner
    deletionPolicy: Retain
  data:
    - secretKey: username
      remoteRef:
        key: arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123
        property: username
    - secretKey: password
      remoteRef:
        key: arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123
        property: password
```

Aquí, `creationPolicy: Owner` hace que ExternalSecret sea responsable de `eso-db-credentials`; al eliminar ExternalSecret, el recolector de basura puede eliminar ese Secret. `deletionPolicy: Retain` se refiere a la ausencia de un secreto en el backend, no a la protección contra la recolección de basura del propietario. Comprueba las condiciones Ready y los eventos de SecretStore/ExternalSecret sin imprimir los datos de Secret.

**Alternativa de Pod Identity:** asocia el ServiceAccount del propio controlador de ESO con su rol y omite el bloque `auth` del almacén para usar la cadena de credenciales del controlador. No mantengas `auth.jwt.serviceAccountRef` esperando que ESO suplante una cuenta arbitraria asociada a Pod Identity. IRSA por almacén y Pod Identity del controlador son rutas de autenticación distintas; revisa el límite de confianza resultante que afecta a todo el controlador.

### Rotación y recarga de aplicaciones

La rotación del backend, la sincronización y la recarga de aplicaciones son pasos independientes. Secrets Manager admite la rotación configurada para los secretos compatibles; Parameter Store no ofrece el mismo flujo integrado de rotación de credenciales. El intervalo de una hora de ESO aquí no garantiza una actualización inmediata. Un volumen Secret suele actualizarse con el tiempo, pero un montaje subPath no recibe esas actualizaciones y las variables de entorno existentes no cambian. La aplicación debe volver a abrir/recargar los archivos o usar un lanzamiento controlado, con una superposición/reversión adecuada a las credenciales.

`aws secretsmanager rotate-secret` rota inmediatamente de forma predeterminada. `--no-rotate-immediately` sigue probando la configuración de rotación de Lambda y puede crear/eliminar una versión AWSPENDING; una rotación anterior programada por frecuencia o día puede producirse igualmente. No es un comando de validación de solo lectura. Revisa la función de rotación configurada, los permisos, la ruta de red y el calendario antes de invocarlo. En esta revisión no se rotó ningún secreto.

### SOPS para archivos cifrados

El proyecto getsops mantiene SOPS; «Mozilla SOPS» es su origen histórico. Usa una versión/herramienta instalada y verificada. La siguiente sintaxis de SOPS 3.13.3 cifra los campos data/stringData de un Secret de Kubernetes con una clave KMS de AWS revisada. Mantén el texto sin cifrar fuera de Git, no pases valores secretos como argumentos de comandos y no habilites el seguimiento del shell:

```bash
set -euo pipefail
umask 077
: "${SOPS_KMS_ARN:?Set the reviewed KMS key ARN}"
: "${PLAINTEXT_FILE:?Set a protected YAML file outside the Git working tree}"
: "${ENCRYPTED_FILE:?Set a new output path for the encrypted YAML}"
test -f "$PLAINTEXT_FILE"
test ! -e "$ENCRYPTED_FILE"
sops encrypt --kms "$SOPS_KMS_ARN" \
  --input-type yaml --output-type yaml \
  --encrypted-regex '^(data|stringData)$' \
  --output "$ENCRYPTED_FILE" "$PLAINTEXT_FILE"
```

Esta expresión regular deja visibles los metadatos y otros campos; es específica para archivos Secret de Kubernetes, no para YAML arbitrario. Si usas reglas de creación `.sops.yaml`, `path_regex` coincide con la ruta de entrada (o `--filename-override`), no con el destino de una redirección del shell. Inspecciona la salida cifrada antes de prepararla para confirmación. El acceso a KMS sigue requiriendo los permisos del llamador real y la política de la clave.

Para una comprobación local autorizada, descifra en un archivo temporal privado y elimínalo al salir; no imprimas texto sin cifrar en los registros de CI:

```bash
set -euo pipefail
umask 077
: "${ENCRYPTED_FILE:?Set the reviewed encrypted YAML path}"
review_dir=$(mktemp -d "${TMPDIR:-/tmp}/eks-secret-review.XXXXXXXX")
trap 'rm -rf -- "$review_dir"' EXIT
sops decrypt --output "$review_dir/secret.yaml" "$ENCRYPTED_FILE"
# Use this private file only in an authorized local validation step.
# Do not print it, commit it, or enable shell tracing.
test -s "$review_dir/secret.yaml"
```

Eliminar un archivo temporal no garantiza su borrado seguro en todos los sistemas de archivos. Protege el entorno de ejecución y las copias de seguridad. Terraform `sensitive` oculta cierta salida mostrada, pero por sí sola no mantiene el valor secreto fuera del estado; evita incluir valores secretos reales en recursos de Terraform de ejemplo o artefactos de plan/estado desprotegidos.

La validación usa las CRD/chart publicados de ESO, el esquema nativo de Kubernetes y datos sintéticos de SOPS cifrados localmente con age. El cifrado/descifrado de AWS KMS, la recuperación de secretos, la reconciliación del controlador y la rotación de aplicaciones siguen requiriendo comprobaciones específicas del entorno que no se ejecutaron.

Referencias principales: [Cifrado de sobre de EKS](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html), [Autenticación de AWS de ESO 2.10](https://github.com/external-secrets/external-secrets/blob/v2.10.0/docs/provider/aws-access.md), [Versión de ESO](https://github.com/external-secrets/external-secrets/releases/tag/helm-chart-2.10.0), [Secrets de Kubernetes](https://kubernetes.io/docs/concepts/configuration/secret/), [CLI de rotación de Secrets Manager](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/rotate-secret.html), [SOPS](https://getsops.io/docs/).

## Cumplimiento y auditoría

### Registros de auditoría del plano de control de EKS

Los registros de auditoría de Kubernetes registran las solicitudes seleccionadas por la política y el nivel de auditoría; no constituyen un registro incondicional de cada cuerpo de solicitud ni de cada acción de una carga de trabajo. CloudTrail registra la actividad de la API de AWS, mientras que el acceso a los datos de aplicaciones puede requerir registros específicos de la aplicación/servicio. Estas fuentes se complementan.

Antes, inspecciona la configuración de registro real del clúster. La entrega de registros del plano de control de EKS a CloudWatch es de mejor esfuerzo, suele producirse en cuestión de minutos y tiene costos de ingesta/almacenamiento. Configura la retención, los controles de acceso, la entrega posterior y la detección de registros faltantes. Habilitar la exportación no crea retrospectivamente registros de eventos que no se exportaron.

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the owned cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query 'cluster.{ARN:arn,Status:status,Logging:logging}'
```

<!-- Audit: parent diagram repair needed: Security Hub receives findings, not all raw logs; Config/Inspector checks do not certify CIS Kubernetes or regulatory compliance.
![Architecture diagram of the compliance and auditing flow: control-plane, audit, CloudTrail and Fluent Bit logs are collected in Amazon CloudWatch, stored and analyzed, and passed through AWS Security Hub to alerting and reporting, while AWS Config and Amazon Inspector findings are evaluated against the CIS Kubernetes Benchmark to confirm compliance with standards such as PCI DSS, HIPAA, GDPR, SOC 2 and ISO 27001.](../.gitbook/assets/en-eks-05-eks-security-14.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-14.html)
-->

Para un cambio de registro aprobado, lo siguiente habilita los cinco tipos de registro e inspecciona la actualización devuelta. Primero deben revisarse los requisitos de IP de subredes, la identidad de cuenta/clúster y el estado de actualización existente:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the reviewed cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
UPDATE_ID=$(aws eks update-cluster-config \
  --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --logging '{"clusterLogging":[{"types":["api","audit","authenticator","controllerManager","scheduler"],"enabled":true}]}' \
  --query 'update.id' --output text)
if [[ -z "$UPDATE_ID" || "$UPDATE_ID" == None ]]; then
  printf '%s\n' 'No update ID returned; inspect the request result.' >&2
  exit 1
fi
aws eks describe-update --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --update-id "$UPDATE_ID" \
  --query 'update.{ID:id,Status:status,Errors:errors}'
```

La llamada final a DescribeUpdate comprueba el estado, pero no espera a que termine. Repítela hasta que indique Successful o un fallo terminal; después confirma los tipos configurados y la llegada real de los registros a `/aws/eks/CLUSTER_NAME/cluster`. No informes de un despliegue satisfactorio solo porque UpdateClusterConfig devolviera un ID.

### AWS Config y Security Hub CSPM

Usa la regla administrada exacta y sus parámetros/disponibilidad regional. Las dos reglas de registro con nombres similares son válidas:

| Regla | Qué comprueba |
|---|---|
| `eks-cluster-logging-enabled` | Comprueba periódicamente que todos los tipos de registro del plano de control estén habilitados; sin parámetros |
| `eks-cluster-log-enabled` | Comprobación de cambios de configuración; el CSV opcional `logTypes` selecciona tipos de registro |
| `eks-cluster-oldest-supported-version` | Compara con el parámetro `oldestVersionSupported` proporcionado; mantén ese parámetro, no un catálogo de soporte que se actualice automáticamente |
| `eks-endpoint-no-public-access` | Comprueba si se puede acceder públicamente al endpoint |
| `eks-secrets-encrypted` | Comprueba encryptionConfig/secrets explícitos y `kmsKeyArns` opcional; un hallazgo no demuestra que los datos actuales de la API de EKS se almacenen en texto sin cifrar |

Security Hub CSPM evalúa los controles compatibles en estándares habilitados, como AWS Foundational Security Best Practices (FSBP) y los estándares CIS AWS Foundations compatibles. FSBP no es CIS Kubernetes Benchmark. Un control o una puntuación aprobados no certifican una aplicación, no constituyen una auditoría completa de refuerzo de Kubernetes ni demuestran el cumplimiento de PCI DSS/HIPAA/leyes de privacidad. El registro de AWS Config, la cobertura de recursos/regiones compatibles, el estado de los controles y la configuración administrada centralmente influyen en los resultados.

Para una cuenta/región de CSPM propia que ya esté habilitada, inspecciona `aws securityhub describe-hub --region YOUR_REGION` y `aws securityhub get-enabled-standards --region YOUR_REGION`. El ARN de suscripción a FSBP termina en `standards/aws-foundational-security-best-practices/v/1.0.0`; no etiquetes esa suscripción como CIS. Si se usa una configuración central, coordina la habilitación y los cambios de estándares con el administrador delegado.

El flujo actual de hallazgos OCSF de Security Hub y los eventos CSPM ASFF tienen esquemas distintos. En EventBridge, CSPM usa `Security Hub Findings - Imported`; el evento V2 es `Findings Imported V2`. Adecúa la coincidencia al esquema real y prueba un evento representativo. Ninguna integración implica que todos los registros sin procesar de CloudWatch se ingieran automáticamente como hallazgos.

## Supervisión y detección de seguridad

Usa controles separados para la detección de amenazas basada en auditorías, la telemetría de tiempo de ejecución basada en agentes, la evaluación de la postura y la respuesta a incidentes. Que un servicio esté habilitado no demuestra que la cobertura del clúster/nodo sea completa ni que las notificaciones se entreguen correctamente.

![Diagrama de arquitectura que muestra servicios de seguridad de AWS (GuardDuty, Security Hub, CloudWatch) y herramientas de seguridad de Kubernetes (Falco, kube-audit) que cubren detección de tiempo de ejecución, red, identidad y configuración y alimentan un flujo de detección de amenazas de recopilación, análisis, detección, respuesta y corrección, con hallazgos notificados de vuelta a Security Hub.](../.gitbook/assets/en-eks-05-eks-security-15.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-15.html)

### Cobertura de auditoría y tiempo de ejecución de GuardDuty

**EKS Protection** analiza registros de auditoría de Kubernetes mediante la secuencia independiente de GuardDuty. Habilitar la exportación de los registros de auditoría del cliente a CloudWatch es útil para la investigación, pero no es un requisito previo para el análisis de auditoría de EKS de GuardDuty.

**Runtime Monitoring** usa el agente de seguridad de GuardDuty y su endpoint de datos. La cobertura actual de tiempo de ejecución de EKS admite nodos respaldados por EC2 y EKS Auto Mode, pero no EKS Fargate ni Hybrid Nodes. Comprueba la matriz publicada de agente/SO/Kubernetes y el estado de cobertura de los recursos reales. Las entradas técnicas de un sistema operativo antiguo en una matriz de agentes no prolongan el ciclo de soporte de ese sistema operativo.

```bash
set -euo pipefail
: "${AWS_REGION:?Set the reviewed Region}"
: "${DETECTOR_ID:?Select the owned regional detector; do not pick an arbitrary first result}"
aws guardduty get-detector --region "$AWS_REGION" --detector-id "$DETECTOR_ID" \
  --query '{Status:Status,Features:Features}'
aws guardduty list-coverage --region "$AWS_REGION" --detector-id "$DETECTOR_ID"
```

Para una configuración de funciones revisada, los nombres actuales son distintos:

```json
[
  {
    "Name": "EKS_AUDIT_LOGS",
    "Status": "ENABLED"
  },
  {
    "Name": "RUNTIME_MONITORING",
    "Status": "ENABLED"
  }
]
```

Esta es una carga útil de ejemplo de funciones, no un despliegue completo de cuenta. Antes, inventaría el detector regional existente y la política de la organización. Si está habilitado el modo antiguo `EKS_RUNTIME_MONITORING`, sigue la migración documentada a `RUNTIME_MONITORING`; no habilites a la vez modos antiguos y nuevos incompatibles.

Elige deliberadamente entre la administración manual y automática de agentes. La administración automática puede implementar agentes y crear endpoints de datos/grupos de seguridad de GuardDuty; las etiquetas de inclusión/exclusión y los permisos para editarlas afectan la cobertura. La administración manual necesita el agente compatible y un endpoint de datos accesible. Prueba la cobertura y una ruta controlada de hallazgo/notificación; no deduzcas que la protección funciona solo por una respuesta satisfactoria de la API.

### Reglas de tiempo de ejecución de Falco

Falco evalúa eventos de tiempo de ejecución con respecto a las reglas. Los siguientes valores de entrenamiento usan el chart estable 9.2.0 / Falco 0.45.0, un nodo Linux de EC2 compatible con eBPF moderno y el complemento de metadatos de contenedores del chart. No es un despliegue validado para Fargate, Hybrid Nodes ni todas las configuraciones de Auto Mode. Antes de la instalación, inspecciona el acceso con privilegios/host renderizado, los sockets del entorno de ejecución, los requisitos de kernel/BTF, la programación y las excepciones de admisión de espacios de nombres.

Guárdalo como `falco-demo-values.yaml`. Añade una regla de auditoría de shell con un nombre único, en lugar de redefinir la regla Terminal shell in container incluida de serie. Incluye los eventos exec satisfactorios y una comprobación de terminal; pueden coincidir shells administrativos legítimos. La salida evita los argumentos de línea de comandos y no supone que el enriquecimiento de metadatos de Kubernetes esté habilitado:

```yaml
driver:
  kind: modern_ebpf
  loader:
    enabled: false
falcoctl:
  artifact:
    follow:
      enabled: false
customRules:
  eks-shell-demo.yaml: |
    - rule: Interactive shell in container - EKS demo
      desc: Audit successful shell execution with a terminal; tune expected administrative use.
      condition: evt.type in (execve, execveat) and evt.rawres=0 and container.id != host and proc.name in (bash,
        sh, dash, ash, zsh, ksh) and proc.tty != 0
      output: Interactive container shell | container_id=%container.id user_uid=%user.uid process=%proc.name parent=%proc.pname
        terminal=%proc.tty
      priority: NOTICE
      source: syscall
      tags:
      - container
      - audit
```

Para una instalación nueva bajo tu responsabilidad, después de esas comprobaciones, usa `helm install falco falcosecurity/falco --version 9.2.0 --namespace falco --create-namespace -f falco-demo-values.yaml --wait --timeout 5m`, con el repositorio `falcosecurity` configurado como `https://falcosecurity.github.io/charts`. Las versiones existentes requieren el procedimiento de actualización de su responsable.

Deshabilitar el seguimiento de artefactos detiene las actualizaciones periódicas de reglas; el chart sigue instalando los artefactos de reglas/complementos configurados al iniciar el Pod. Su referencia predeterminada `falco-rules:5` es una etiqueta de versión principal, por lo que fijar la versión del chart no basta para obtener un paquete de reglas inmutable. Revisa/fija los artefactos OCI reales antes de un despliegue de producción. La salida de Pod/espacio de nombres necesita el colector/complemento de metadatos de Kubernetes compatible y RBAC; no se proporciona simplemente escribiendo `%k8s.pod.name` en una regla.

La regla personalizada y un control negativo de macro no definida se comprobaron con Falco 0.45.0 real y el complemento de contenedores 0.7.4, en modo `--validate` con todos los colectores de tiempo de ejecución deshabilitados. Se eliminó la condición obsoleta `evt.dir` tras la advertencia del analizador. Se comprobó el renderizado de Helm; no se ejecutó ninguna captura de llamadas al sistema, controlador de kernel, conexión BPF, instalación de clúster ni alerta real.

Referencias principales: [Registros de EKS](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html), [Regla de Config para todos los tipos](https://docs.aws.amazon.com/config/latest/developerguide/eks-cluster-logging-enabled.html), [Regla de Config para tipos seleccionados](https://docs.aws.amazon.com/config/latest/developerguide/eks-cluster-log-enabled.html), [Estándares de CSPM](https://docs.aws.amazon.com/securityhub/latest/userguide/standards-view-manage.html), [Eventos ASFF](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-cwe-event-formats.html), [Eventos V2](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-cwe-event-formats.html), [EKS Protection de GuardDuty](https://docs.aws.amazon.com/guardduty/latest/ug/kubernetes-protection.html), [tiempo de ejecución de GuardDuty](https://docs.aws.amazon.com/guardduty/latest/ug/how-runtime-monitoring-works-eks.html), [Falco chart 9.2.0](https://github.com/falcosecurity/charts/releases/tag/falco-9.2.0).

## Prácticas recomendadas de seguridad de EKS

### Refuerzo de la seguridad del clúster

1. **Mantén una versión compatible y respaldada**: planifica las actualizaciones de EKS dentro de las ventanas de soporte de AWS, tras comprobar la compatibilidad de cargas de trabajo, nodos, CNI/CSI y complementos; no selecciones automáticamente la versión más reciente de Kubernetes upstream
2. **Usa un endpoint de API privado**: restringe el acceso al servidor API desde la Internet pública
3. **Aplica el principio de privilegio mínimo**: aplica el principio de privilegio mínimo a los roles de IAM y RBAC
4. **Restringe los grupos de seguridad**: configura los grupos de seguridad para permitir solo los puertos necesarios
5. **Implementa políticas de red**: aplica políticas de red para restringir la comunicación entre Pod

### Seguridad de nodos y contenedores

1. **Mantén imágenes de nodos actualizadas con parches**: selecciona un sistema operativo/AMI compatible con el clúster y la arquitectura, y valida la actualización en una canary
2. **Analiza y verifica las imágenes**: usa el analizador de ECR/Inspector configurado u otro, y verifica la procedencia/firmas de las imágenes en las etapas requeridas; ningún análisis demuestra la ausencia de toda puerta trasera o vulnerabilidad
3. **Coordina las actualizaciones de nodos**: usa una sustitución de instancias controlada o una orquestación compatible de actualizaciones Bottlerocket en el lugar; comprueba la capacidad, los PDB, los datos locales y el estado de las cargas de trabajo antes de retirar la capacidad antigua
4. **Ejecuta los contenedores como usuario no raíz**: ejecuta los contenedores como usuario no raíz para limitar los privilegios
5. **Usa un sistema de archivos de solo lectura**: monta como solo lectura el sistema de archivos raíz del contenedor cuando sea posible

### Supervisión continua de seguridad

1. **Habilita el registro de auditoría**: habilita los registros de auditoría del plano de control de EKS
2. **Verifica la cobertura de GuardDuty**: distingue el análisis de auditoría de EKS Protection de Runtime Monitoring basado en agentes y verifica la cobertura real de los nodos
3. **Integración de Security Hub**: revisa los controles de CSPM y la ingesta/esquema de hallazgos; después, prueba el enrutamiento de incidentes y la responsabilidad de respuesta
4. **Evaluaciones periódicas de seguridad**: usa el benchmark CIS/EKS y la versión pertinentes, y registra las excepciones del servicio administrado y las comprobaciones manuales
5. **Establece un plan de respuesta a incidentes**: establece y prueba un plan de respuesta a incidentes de seguridad para el clúster de EKS

## Consideraciones de seguridad de EKS para los servicios financieros

Lo siguiente son consideraciones de diseño para una carga de trabajo financiera acotada, no una lista de verificación de certificación ni una afirmación de que este ejemplo se haya probado en producción. Determina la jurisdicción, los tipos de datos, los requisitos contractuales y la evidencia de control aplicables con los responsables de seguridad/cumplimiento correspondientes.

### Cumplimiento normativo

1. **PCI DSS**: cumplimiento de los requisitos de PCI DSS para cargas de trabajo que procesan datos de pagos con tarjeta
2. **GDPR/CCPA**: cumplimiento de las normas de protección de datos personales identificables (PII)
3. **Normativas financieras**: cumplimiento de los requisitos normativos financieros nacionales (por ejemplo, las directrices del Financial Supervisory Service)

### Seguridad de los datos

1. **Cifrado en tránsito**: selecciona protocolos/cifrados TLS actuales aprobados y verifica cada salto; TLS solo en el listener de un ALB no cifra una conexión de ALB a Pod que esté en texto sin cifrar
2. **Cifrado de datos en reposo**: configura y verifica el cifrado/la titularidad de las claves para cada almacén de datos, volumen, copia de seguridad y ruta de datos de la API
3. **Clasificación de datos**: clasifica los datos según su confidencialidad y aplica los controles de seguridad adecuados
4. **Registro de acceso a datos**: define la cobertura de auditoría y la retención necesarias, verifica la entrega y protege los registros para que no expongan credenciales ni cargas sensibles

### Alta disponibilidad y recuperación ante desastres

1. **Implementación en varias zonas de disponibilidad**: distribuye las réplicas de cargas de trabajo y verifica el comportamiento ante fallos de almacenamiento/bases de datos/zonas de disponibilidad; un plano de control administrado en varias zonas de disponibilidad no hace que todas las aplicaciones sean altamente disponibles
2. **Plan de recuperación ante desastres**: establece un plan de recuperación ante desastres que incluya copias de seguridad periódicas y pruebas de recuperación
3. **Continuidad del negocio**: define el RTO (objetivo de tiempo de recuperación) y el RPO (objetivo de punto de recuperación) adecuados para los servicios financieros

### Ejemplo de arquitectura de seguridad de EKS para servicios financieros

![Diagrama de arquitectura de una VPC de servicios financieros en la que el tráfico de Internet pasa por AWS WAF y un Application Load Balancer para llegar a Pod de aplicaciones y sidecars de seguridad en subredes privadas; los Pod acceden a servicios de datos RDS, S3 y DynamoDB cifrados con claves de AWS KMS; y GuardDuty, Security Hub, AWS Config y CloudTrail supervisan el clúster de EKS.](../.gitbook/assets/en-eks-05-eks-security-16.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-16.html)

Este es un diagrama lógico de ubicación de controles: WAF se asocia al recurso de entrada compatible, no es un salto independiente de red enrutada. Define la terminación/renegociación TLS real, las rutas de red, los permisos de servicios de datos, la cobertura de hallazgos y los procedimientos de respuesta. El diagrama no demuestra el cumplimiento normativo ni que esté listo para producción y probado.

## Conclusión

La seguridad de EKS combina IAM y autorización de Kubernetes, admisión de cargas de trabajo, controles de red, cifrado, imágenes de nodos mantenidas y una respuesta a incidentes observable. Cada control tiene su propio alcance y modos de fallo; verifica el comportamiento y las excepciones implementados en lugar de considerar una función habilitada o un manifiesto de ejemplo como prueba de protección.

En sectores con normativas estrictas, como los servicios financieros, se deben considerar controles de seguridad y requisitos de cumplimiento adicionales. Es importante mantener la postura de seguridad del entorno de EKS mediante evaluaciones de seguridad periódicas, análisis de vulnerabilidades y supervisión continua.

## Referencias

- [Prácticas recomendadas de seguridad de Amazon EKS](https://docs.aws.amazon.com/eks/latest/best-practices/security.html)
- [Prácticas recomendadas de seguridad de Kubernetes](https://kubernetes.io/docs/concepts/security/overview/)
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes)
- [AWS Security Hub](https://aws.amazon.com/security-hub/)
- [Amazon GuardDuty](https://aws.amazon.com/guardduty/)
- [Salida del plano de control de Amazon EKS enrutada por el cliente (2026-06-18)](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-eks-customer-routed-control-plane-egress/)
- [Nuevas claves de condición de IAM de Amazon EKS (2026-04-20)](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-iam-condition-keys/)

## Cuestionario

Para poner a prueba lo que aprendiste en este capítulo, prueba el [cuestionario del tema](../quizzes/eks/05-eks-security-quiz.md).
