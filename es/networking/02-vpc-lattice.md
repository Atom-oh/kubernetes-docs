# VPC Lattice

Amazon VPC Lattice conecta aplicaciones entre VPC y cuentas de AWS. Este capítulo explica el modelo de recursos, una integración con EKS, el enrutamiento, la autorización de IAM, la supervisión y la solución de problemas.

> **Última actualización**: 19 de diciembre de 2026, con AWS Gateway API Controller **v2.4.0** y Gateway API **v1.5.0**. Los ejemplos describen pasos de configuración y validación; no se han implementado en una cuenta de AWS como parte de esta revisión.

## Índice

- [Descripción general](#overview)
- [Arquitectura](#architecture)
- [Integración de EKS y VPC Lattice](#eks-and-vpc-lattice-integration)
- [Instalación y configuración](#installation-and-configuration)
- [Administración de servicios](#service-management)
- [Enrutamiento y administración del tráfico](#routing-and-traffic-management)
- [Seguridad y autenticación](#security-and-authentication)
- [Supervisión y registro](#monitoring-and-logging)
- [Prácticas recomendadas](#best-practices)
- [Solución de problemas](#troubleshooting)
- [Referencias](#references)

## Descripción general

### ¿Qué es VPC Lattice?

VPC Lattice proporciona redes para aplicaciones sin necesidad de tener un proxy junto a cada aplicación. Una **red de servicios** agrupa servicios y configuraciones de recursos y los conecta con consumidores autorizados. Los servicios proporcionan listeners, reglas de enrutamiento, grupos de destino y nombres DNS de servicio.

El producto actual también conecta **configuraciones de recursos** mediante puertas de enlace de recursos, incluidos recursos como bases de datos RDS que usan TCP. Este modelo de acceso a recursos es distinto de un servicio HTTP respaldado por un grupo de destino; las políticas de autenticación de IAM para servicios o redes de servicios no autorizan el tráfico de configuraciones de recursos. Un **punto de conexión de VPC de una red de servicios**, impulsado por PrivateLink, puede proporcionar acceso desde clientes a los que se llega mediante emparejamiento, Transit Gateway, Direct Connect o VPN. Una asociación directa de VPC, por sí sola, no extiende el acceso a los clientes que están detrás de una gateway de tránsito o de una conexión de emparejamiento.

Entre los usos habituales se incluyen las API de aplicaciones entre cuentas, la comunicación entre EKS y otros servicios de cómputo, y el acceso compartido a recursos de datos. La asociación, el enrutamiento, los grupos de seguridad, la autenticación y la autorización de aplicaciones siguen requiriendo configuración.

### Comparación con otros servicios

| Servicio | Responsabilidad principal | Distinción importante |
|---|---|---|
| VPC Lattice | Conectividad privada de aplicaciones y recursos | Enrutamiento de servicios HTTP/HTTPS/gRPC y capacidades TLS/TCP separadas para recursos; no es una puerta de entrada de API a Internet |
| API Gateway | Puntos de conexión de API administrados y administración de API | Las API REST, HTTP o WebSocket tienen características distintas; GraphQL no es un tipo de API de API Gateway independiente |
| AWS App Mesh | Malla de servicios basada en Envoy | El soporte de AWS terminó el **2026-09-30**; ya no se puede acceder a la consola ni a los recursos. Migre las implementaciones existentes; no se debe usar para instalaciones nuevas |
| Transit Gateway | Conectividad de red mediante enrutamiento IP | Conecta redes; no sustituye el enrutamiento HTTP ni la autorización por servicio |
| Istio / Linkerd / Cilium | Capacidades de malla implementadas con sus respectivos planos de datos | Las características y los costos operativos varían. Los sidecars no son obligatorios en todas las arquitecturas de malla |

VPC Lattice elimina la necesidad de operar su plano de datos administrado, pero no garantiza un menor costo total ni una funcionalidad de malla idéntica. Compare los cargos por solicitudes, datos y recursos, las operaciones del controlador, los requisitos de identidad, los reintentos, las características de enrutamiento y la observabilidad para la carga de trabajo real. Consulte la [comparación entre Istio y Lattice](../service-mesh/istio/comparison/02-istio-vs-lattice.md).

## Arquitectura

### Componentes y flujo del tráfico

| Componente | Responsabilidad |
|---|---|
| Red de servicios | Agrupación lógica y asociaciones; límite opcional de autorización de IAM |
| Servicio | Punto de conexión de aplicación con su propio nombre DNS |
| Listener y reglas | Pertenecen a un **servicio**; seleccionan acciones y grupos de destino |
| Grupo de destino | Destinos registrados de instancia, IP, Lambda o ALB, con comportamiento específico para cada tipo de destino |
| Asociación de VPC | Permite que los clientes de una VPC asociada accedan a la red, sujetos a los controles de seguridad |
| Punto de conexión de VPC de una red de servicios | Acceso basado en PrivateLink, incluidas las rutas de tránsito o locales compatibles |
| Configuración de recursos / puerta de enlace de recursos | Modelo independiente de acceso a recursos, incluidos recursos TCP y bases de datos |

![Tres VPC de dos cuentas de AWS se asocian a una red de servicios, cuyos servicios usan grupos de destino para cargas de trabajo de EC2, EKS y Lambda.](../.gitbook/assets/en-networking-02-vpc-lattice-1.png)

[Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-02-vpc-lattice-1.html)

La figura muestra asociaciones lógicas, no un único proceso de enrutador. El acceso también depende de la conectividad de red y de las políticas aplicables. Una solicitud resuelve el nombre DNS del **servicio**, llega a su listener, supera las comprobaciones de autorización aplicables y se enruta a un destino de acuerdo con las reglas del listener. Un grupo de destino describe los destinos; no es otro salto de aplicación.

Use `get-service --query dnsEntry` o la anotación de la ruta del controlador para descubrir el dominio real. No lo construya a partir del nombre del servicio y el ID de la red de servicios. El nombre asignado contiene identificadores específicos del servicio; si se vuelve a crear un servicio, el nombre puede cambiar.

### Modelo de seguridad

El acceso de red, la autorización de IAM y el cifrado son controles independientes. `AWS_IAM` requiere una solicitud firmada compatible y las políticas adecuadas. `NONE` desactiva la autenticación de IAM en esa capa específica; no omite las políticas de IAM, los grupos de seguridad ni la autorización de aplicaciones de otras capas. HTTPS protege el tráfico entre el cliente y Lattice. El HTTP del backend sigue sin cifrar, a menos que se configure explícitamente TLS para el backend.

## Integración de EKS y VPC Lattice

AWS Gateway API Controller reconcilia recursos de Kubernetes para convertirlos en recursos de VPC Lattice:

| Recurso de Kubernetes | Interpretación de Lattice |
|---|---|
| GatewayClass | Selecciona `application-networking.k8s.aws/gateway-api-controller` |
| Gateway | Hace referencia a una red de servicios por el **nombre de Gateway**, sin su espacio de nombres |
| HTTPRoute / GRPCRoute | Crea un servicio con su propio dominio y configuración de listener/enrutamiento |
| Service de backend y sus endpoints | Definen grupos de destino y endpoints de Pods registrados |
| TargetGroupPolicy | Configura el protocolo y las comprobaciones de estado del grupo de destino |
| IAMAuthPolicy | Asocia una política de autenticación a la red de un Gateway o al servicio de una Route |
| AccessLogPolicy | Configura el destino de los registros de acceso de un recurso de destino |

Dos Gateways con el mismo nombre pueden hacer referencia a la misma red de servicios aunque sus espacios de nombres de Kubernetes sean distintos. Un Gateway, por sí solo, **no** crea la red ni una única IP de entrada compartida. La red se puede administrar externamente, con la opción `defaultServiceNetwork` del controlador para casos sencillos, o con la CRD ServiceNetwork del controlador. Elija un único propietario para cada recurso en la nube.

Los ejemplos siguientes usan una red administrada externamente y una asociación de VPC. Dejan `defaultServiceNetwork` sin configurar y no asocian una VpcAssociationPolicy a esa asociación. Si adopta el modelo basado en CRD, administre la red, la asociación de VPC y la autorización como recursos separados; no administre también los mismos recursos con CloudFormation.

## Instalación y configuración

### Requisitos previos

La guía de actualización del controlador v2.1 requiere **Kubernetes 1.31 o posterior** y Gateway API **1.5 o posterior**. El controlador v2.4.0 sigue compilándose con Gateway API **1.5.0** (su `go.mod` fija `sigs.k8s.io/gateway-api v1.5.0`), por lo que este ejemplo fija esa versión. Desde entonces, upstream ha publicado Gateway API 1.6 y 1.7 (v1.7.1 el 18 de diciembre de 2026); las notas de la versión del controlador hasta v2.4.0 no afirman que sean compatibles. Este mínimo no es una matriz de compatibilidad de EKS ni una prueba de compatibilidad con todas las versiones más recientes de Gateway API. Compruebe el ciclo de vida de las versiones de EKS y todos los controladores que comparten las CRD de Gateway API antes de modificarlas. En particular, un controlador v2.0 puede fallar después de la transición de almacenamiento/API de TLSRoute introducida con Gateway API 1.5.

Use un clúster de EKS compatible, versiones coincidentes de `kubectl`, Helm y AWS CLI v2, y un rol de operador con permisos para configurar los recursos previstos. El backend de ejemplo presupone Pods de Linux con IP a las que VPC Lattice pueda llegar. Confirme la CNI del clúster, la capacidad de las subredes, la disponibilidad de los endpoints, el DNS y la configuración de políticas de red.

```bash
export AWS_REGION=us-west-2
export CLUSTER_NAME=my-cluster
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export VPC_ID="$(aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query 'cluster.resourcesVpcConfig.vpcId' --output text)"
export NETWORK_NAME=my-network
export ASSOCIATION_SG_ID=sg-0123456789abcdef0
kubectl config current-context
kubectl version
```

Sustituya el ID de grupo de seguridad de ejemplo. El grupo de seguridad de la asociación de VPC debe permitir el tráfico de **clientes aprobados** por TCP 443. Los grupos de seguridad de los Pods o nodos del backend deben permitir la lista de prefijos administrada de Lattice correspondiente en el puerto real del backend o de comprobación de estado, que aquí es TCP 8080. Inspeccione los grupos asociados a la ENI real del Pod o del nodo, en lugar de suponer que todos los nodos usan el grupo de seguridad del clúster de EKS. Permita también que el plano de control de EKS llegue al webhook del controlador por el puerto requerido. No abra todos los puertos a toda Internet.

### Configuración del rol de IAM

El **rol del controlador** administra recursos de la nube. El **rol del llamador** firma las solicitudes de la aplicación y necesita `vpc-lattice-svcs:Invoke`; son roles diferentes.

Use EKS Pod Identity en nodos compatibles o IRSA. El ejemplo de IRSA siguiente presupone que el proveedor IAM OIDC del clúster ya existe y crea una cuenta de servicio dedicada. Para Pod Identity, use el complemento actual de EKS y una asociación para este mismo espacio de nombres y cuenta de servicio, con la política de confianza adecuada; no dependa también de una anotación de IRSA para el mismo ejemplo.

La política de controlador recomendada para esta versión incluye permisos amplios de `vpc-lattice:*` y permisos de registro y etiquetado. Trátela como un punto de partida de upstream, **no como una política de privilegio mínimo**. Revise el alcance de los recursos y las funciones habilitadas, conserve las condiciones restringidas para el rol vinculado al servicio y guarde la política revisada antes de crearla. En ejecuciones posteriores, reutilice el ARN de una política revisada existente en lugar de crear políticas duplicadas.

```bash
curl --fail --location --output controller-policy-upstream.json \
  https://raw.githubusercontent.com/aws/aws-application-networking-k8s/v2.4.0/files/controller-installation/recommended-inline-policy.json

# Use the policy reviewed for this account and the enabled controller features.
export REVIEWED_POLICY_FILE=controller-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name VPCLatticeControllerPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" \
  --query Policy.Arn --output text)"

# Prerequisite: this cluster's IAM OIDC provider already exists.
eksctl create iamserviceaccount \
  --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace aws-application-networking-system \
  --name gateway-api-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" \
  --approve
```

Una cuenta de servicio existente requiere una migración intencionada de propiedad/rol; el ejemplo no la sobrescribe automáticamente.

### Instalar el controlador publicado

```bash
curl --fail --location --output gateway-api-v1.5.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.0/standard-install.yaml
# Inspect changes first if any Gateway API controller is already installed.
kubectl apply --server-side -f gateway-api-v1.5.0.yaml

helm pull oci://public.ecr.aws/aws-application-networking-k8s/aws-gateway-controller-chart \
  --version v2.4.0
helm show crds ./aws-gateway-controller-chart-v2.4.0.tgz > lattice-crds.yaml
kubectl apply --server-side -f lattice-crds.yaml

helm install gateway-api-controller ./aws-gateway-controller-chart-v2.4.0.tgz \
  --namespace aws-application-networking-system --create-namespace \
  --set serviceAccount.create=false \
  --set serviceAccount.name=gateway-api-controller \
  --set-string awsRegion="$AWS_REGION" \
  --set-string awsAccountId="$AWS_ACCOUNT_ID" \
  --set-string clusterVpcId="$VPC_ID" \
  --set-string clusterName="$CLUSTER_NAME" \
  --wait --timeout 5m

kubectl -n aws-application-networking-system get pods
kubectl -n aws-application-networking-system logs \
  -l control-plane=gateway-api-controller -c manager --tail=100
```

Para una versión instalada de Helm, use un plan de `helm upgrade` revisado con los valores guardados. Helm no actualiza automáticamente las CRD de `crds/`; revise sus cambios por separado. No elimine CRD compartidas de Gateway API ni políticas de admisión para hacer que una actualización se complete.

Para la entrega basada en manifiestos, represente este **mismo chart** con `helm template --include-crds`, usando los mismos valores y la misma selección de cuenta de servicio; luego revise y aplique el manifiesto resultante. Así se conservan los permisos RBAC publicados, la observación de EndpointSlice, los permisos de elección del líder y la configuración del webhook. No use la implementación manual obsoleta v1.0. El chart genera certificados para el webhook a menos que se proporcionen explícitamente o se administren con su opción de cert-manager; durante las actualizaciones, mantenga coherentes el Secret del webhook y el paquete de CA en lugar de regenerar uno de forma independiente.

### Actualización de diciembre de 2026: cambios del controlador de v2.1.4 a v2.4.0

[v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0) (16 de diciembre de 2026) es la versión más reciente del controlador. Al pasar de v2.1.3 se atraviesan versiones que requieren acciones de actualización; según las notas de la versión y la referencia de API de v2.4.0:

- **ReferenceGrant se aplica desde v2.3.0.** Las referencias `backendRefs` entre espacios de nombres en HTTPRoute, GRPCRoute y TLSRoute necesitan un `ReferenceGrant` en el espacio de nombres del backend. Sin él, la ruta obtiene `ResolvedRefs=False` con el motivo `RefNotPermitted` y ese backend no recibe tráfico. Una regla cuyos backends estén todos bloqueados devuelve HTTP 500, y una TLSRoute cuyos backends estén todos bloqueados no obtiene listener. v2.2.0 solo emitía un evento Warning `CrossNamespaceRefNotPermitted`. Antes de actualizar, enumere las referencias entre espacios de nombres con el script de la guía de actualización de ReferenceGrant del controlador y, luego, agregue grants o redirija el `backendRef`. Para aplicar esta medida se necesita la CRD `ReferenceGrant` de Gateway API 1.5 o posterior; si falta cuando se inicia el controlador, se bloquean todas las referencias entre espacios de nombres. En este capítulo, cada Route y sus Services están en `lattice-demo`, por lo que no se necesita ningún grant.
- **RBAC (v2.2.0).** El `ClusterRole` del controlador agrega `get`/`list`/`watch` en `referencegrants`. Aplique el RBAC del chart o del manifiesto de la versión junto con la nueva imagen.
- **Restricción de `target-group-arn` (v2.3.0).** Un ServiceImport que use esta anotación ya no puede indicar un grupo de destino etiquetado con `application-networking.k8s.aws/ManagedBy`. En su lugar, use un `backendRef` con un ReferenceGrant, o un ServiceExport y un ServiceImport. Los grupos de destino externos no se ven afectados.
- **DNS privado de VpcAssociationPolicy (v2.3.0).** Los nuevos campos `privateDnsEnabled` y `dnsOptions` controlan si VPC Lattice aprovisiona zonas alojadas privadas en la VPC del clúster para los nombres de dominio personalizados de las configuraciones de recursos. Helm no actualiza las CRD, por lo que debe aplicar la CRD actualizada con el paso `helm show crds` anterior. Según la referencia de VpcAssociationPolicy del controlador, el DNS privado solo tiene efecto para los recursos asociados a la red de servicios a partir de ese momento; para las asociaciones de recursos existentes, [vuelva a crear la asociación de VPC](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md#recreating-the-vpc-association) o la asociación del recurso. En una red de servicios compartida mediante RAM, el controlador solo actualiza las asociaciones que creó; para las demás asociaciones, deja la configuración sin cambios y establece `Programmed=False` con el motivo `PrivateDnsMismatch`. El ejemplo de este capítulo no asocia ninguna VpcAssociationPolicy.
- **Estado de IAMAuthPolicy.** Desde v2.1.4, una política dirigida a una Route solo se escribe en los servicios de VPC Lattice que administra este controlador; para cualquier otro servicio se obtiene `Accepted=False` con el motivo `Conflicted`. Si se elimina el recurso de destino de una política, ahora se informa `Accepted=False`. Desde v2.4.0, si VPC Lattice rechaza un documento de política (por ejemplo, porque una entidad principal no existe), se muestra `Accepted=False` con el motivo `Invalid`, y la política aceptada anteriormente sigue en vigor. Compruebe el estado después de cada cambio de política.
- **Anotaciones de Route.** `application-networking.k8s.aws/idle-timeout-seconds` (v2.1.4, en HTTPRoute, GRPCRoute y TLSRoute) establece el tiempo de espera de conexión inactiva del servicio de la ruta; el controlador documenta un intervalo de 60 a 600 segundos y un valor predeterminado de VPC Lattice de 60. Si se elimina la anotación, se conserva el último valor aplicado. `application-networking.k8s.aws/dns-endpoint: disabled` (v2.2.0) impide que el controlador administre el `DNSEndpoint` de la ruta y elimina uno existente que sea propiedad del controlador; ExternalDNS elimina el registro DNS solo con `--policy=sync`.

El archivo de política IAM recomendado es idéntico en v2.1.3 y v2.4.0; la única CRD que cambió entre ambas es VpcAssociationPolicy.

### Crear la red de servicios

Elija **CLI o CloudFormation**, pero no ambos para la misma red. El ejemplo de CLI crea una red `AWS_IAM`. Hasta que se instale y propague una política Allow aplicable, las solicitudes se deniegan.

Guarde lo siguiente como `api-auth-policy.json` y sustituya la cuenta y el rol del llamador. La política de red permite deliberadamente solo el endpoint `/api` de esta demostración y sus subrutas. Una red de producción necesita una política revisada que abarque los servicios y llamadores previstos.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:role/MyAppRole"
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/api",
            "/api/*"
          ]
        }
      }
    }
  ]
}
```

```bash
aws vpc-lattice create-service-network --name "$NETWORK_NAME" \
  --auth-type AWS_IAM > service-network.json
export SERVICE_NETWORK_ID="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["id"])')"
export SERVICE_NETWORK_ARN="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["arn"])')"

aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ID" \
  --vpc-identifier "$VPC_ID" --security-group-ids "$ASSOCIATION_SG_ID"

# Save the reviewed policy below as api-auth-policy.json, then compact it.
python3 -c 'import json; print(json.dumps(json.load(open("api-auth-policy.json")),separators=(",",":")))' \
  > api-auth-policy.compact.json
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_NETWORK_ID" \
  --policy file://api-auth-policy.compact.json
aws vpc-lattice get-service-network --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
```

Antes de exponer una ruta, compruebe que la asociación está `ACTIVE`, que la red sigue teniendo `authType: AWS_IAM` y que `get-auth-policy` devuelve la política prevista. La propagación de la política puede tardar unos minutos.

La plantilla equivalente de CloudFormation para la **red y la asociación** es:

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Description: VPC Lattice service network and client VPC association
Parameters:
  NetworkName:
    Type: String
    Default: my-network
    MinLength: 3
    MaxLength: 63
    AllowedPattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
    Description: Must match the Kubernetes Gateway name
  VpcId:
    Type: AWS::EC2::VPC::Id
    Description: VPC containing the intended clients
  AssociationSecurityGroupIds:
    Type: List<AWS::EC2::SecurityGroup::Id>
    Description: Existing security groups allowing approved clients on listener ports
Resources:
  ServiceNetwork:
    Type: AWS::VpcLattice::ServiceNetwork
    Properties:
      Name: {Ref: NetworkName}
      AuthType: AWS_IAM
  ClientAssociation:
    Type: AWS::VpcLattice::ServiceNetworkVpcAssociation
    Properties:
      ServiceNetworkIdentifier: {Ref: ServiceNetwork}
      VpcIdentifier: {Ref: VpcId}
      SecurityGroupIds: {Ref: AssociationSecurityGroupIds}
Outputs:
  ServiceNetworkArn:
    Description: ARN used for authorization and sharing
    Value: {Fn::GetAtt: [ServiceNetwork, Arn]}
  ServiceNetworkId:
    Description: ID used with VPC Lattice API operations
    Value: {Fn::GetAtt: [ServiceNetwork, Id]}
```

Esta plantilla no asocia una política de autenticación. Agregue un recurso de política de autenticación dentro del mismo modelo de propiedad o aplique explícitamente la política de red revisada antes de probar las solicitudes. Obtenga el ID/ARN de la red de las salidas de la pila. Valide la plantilla y revise un conjunto de cambios antes de implementarla; el ejemplo no crea la VPC ni sus grupos de seguridad.

### Gateway y aplicación

Guarde y aplique esto como `gateway.yaml`. El nombre de Gateway debe coincidir con `my-network`, que se creó anteriormente.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lattice-demo
---
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: my-network
  namespace: lattice-demo
spec:
  gatewayClassName: amazon-vpc-lattice
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: unused
```

`certificateRefs: [{name: unused}]` sigue la configuración documentada de este controlador: satisface la configuración TLS de Gateway API, pero este controlador no lee un Secret TLS de Kubernetes en ese lugar. Si no se especifica un nombre de host personalizado, Lattice proporciona un certificado para el dominio generado. Esto es **específico del controlador**, no una receta de administración de certificados portátil.

Guarde lo siguiente como `stable.yaml`. Configura NGINX para que escuche realmente en 8080 y sirva `/health`; declarar solo `containerPort` no haría ninguna de las dos cosas.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-stable
  namespace: lattice-demo
data:
  nginx.conf: |
    worker_processes 1;
    pid /tmp/nginx.pid;
    error_log stderr notice;
    events { worker_connections 1024; }
    http {
        access_log /dev/stdout;
        default_type application/json;
        client_body_temp_path /tmp/client_temp;
        proxy_temp_path /tmp/proxy_temp;
        fastcgi_temp_path /tmp/fastcgi_temp;
        uwsgi_temp_path /tmp/uwsgi_temp;
        scgi_temp_path /tmp/scgi_temp;
        server {
            listen 8080;
            location = /health { return 200 '{"status":"ok"}\n'; }
            location = /api { return 200 '{"version":"stable"}\n'; }
            location /api/ { return 200 '{"version":"stable"}\n'; }
            location / { return 404 '{"error":"not found"}\n'; }
        }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  replicas: 2
  selector:
    matchLabels: &id001
      app: lattice-demo
      version: stable
  template:
    metadata:
      labels: *id001
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: app
        image: nginx:1.30.6-alpine@sha256:970364228b1e4f932abc22d321932816782cca8a20b85a77552a7cfe9acfb3b5
        command:
        - nginx
        args:
        - -c
        - /etc/lattice/nginx.conf
        - -g
        - daemon off;
        ports:
        - name: http
          containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: http
          periodSeconds: 5
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 250m
            memory: 64Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /etc/lattice
          readOnly: true
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: config
        configMap:
          name: service-stable
      - name: tmp
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  selector:
    app: lattice-demo
    version: stable
  ports:
  - name: http
    port: 8080
    targetPort: http
```

Cree `canary.yaml` a partir de los mismos tres objetos. Cambie cada nombre `service-stable` a `service-canary`, las etiquetas `version: stable` de ambos selectores/plantillas a `version: canary` y el valor de la respuesta JSON `"stable"` a `"canary"`. Mantenga sin cambios `app: lattice-demo`, el puerto y el endpoint de comprobación de estado. Aplique ambos archivos en `lattice-demo`. La imagen fijada tiene variantes para Linux AMD64 y ARM64. Las solicitudes de recursos y la cantidad de réplicas son valores de demostración, no medidas de dimensionamiento para producción.

Guarde y aplique la siguiente `TargetGroupPolicy`; cree una política `canary-health` equivalente dirigida a `service-canary`.

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: TargetGroupPolicy
metadata:
  name: stable-health
  namespace: lattice-demo
spec:
  targetRef:
    group: ''
    kind: Service
    name: service-stable
  protocol: HTTP
  protocolVersion: HTTP1
  healthCheck:
    enabled: true
    protocol: HTTP
    protocolVersion: HTTP1
    port: 8080
    path: /health
    intervalSeconds: 30
    timeoutSeconds: 5
    healthyThresholdCount: 2
    unhealthyThresholdCount: 2
    statusMatch: '200'
```

La CRD usa `intervalSeconds`, `timeoutSeconds` y `statusMatch`. AWS CLI usa nombres de campo distintos, que se muestran más adelante. Cambiar el protocolo o la versión puede sustituir un grupo de destino; al eliminar la política, se revierten sus valores, incluido el comportamiento predeterminado HTTP/HTTP1.

## Administración de servicios

### Crear un servicio mediante HTTPRoute

Guarde esto como `api-route.yaml`. Guarde también la IAMAuthPolicy que aparece a continuación como `api-iam.yaml`. Aplique la aplicación y las políticas de comprobación de estado, y después la ruta y la política de autenticación. Mantenga activa la política de red `AWS_IAM` mientras la reconciliación crea y protege el servicio de la ruta.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: api-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:role/MyAppRole"},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/api","/api/*"]}}}]}'
```

`spec.policy` es una **cadena** JSON. Esta CRD habilita `AWS_IAM` en el servicio de destino; una anotación de tipo de autenticación o un ConfigMap que contenga una política no la sustituye. En cambio, una política dirigida a `Gateway` administraría la política de la red, por lo que no debe competir con la política de la red administrada externamente en este ejemplo.

Inspeccione `Accepted` / `ResolvedRefs`, el estado de la política, el estado del recurso de AWS pertinente y la disponibilidad del backend. Que `kubectl apply` se complete correctamente no demuestra que la reconciliación en la nube ni la entrega de registros se hayan realizado correctamente.

```bash
kubectl -n lattice-demo get gateway my-network -o yaml
kubectl -n lattice-demo get httproute api -o yaml
kubectl -n lattice-demo get iamauthpolicy api-caller -o yaml
kubectl -n lattice-demo get endpointslices \
  -l kubernetes.io/service-name=service-stable
kubectl -n lattice-demo rollout status deployment/service-stable --timeout=120s
kubectl -n lattice-demo rollout status deployment/service-canary --timeout=120s

export SERVICE_DNS="$(kubectl -n lattice-demo get httproute api \
  -o jsonpath='{.metadata.annotations.application-networking\.k8s\.aws/lattice-assigned-domain-name}')"
test -n "$SERVICE_DNS"
# A caller inside the associated VPC, with MyAppRole credentials, runs:
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

Configure el cliente firmado de la siguiente sección antes de ejecutar el último comando. Ejecútelo desde una ubicación de red autorizada con credenciales del **rol del llamador**. La estación de trabajo necesita una ruta de red adecuada, además de credenciales de AWS.

### Cliente HTTPS firmado

Guarde esto como `lattice_get.py`. Usa la cadena predeterminada de proveedores de credenciales de AWS, congela las credenciales para cada solicitud, firma para **`vpc-lattice-svcs`** y establece **`UNSIGNED-PAYLOAD`** según lo requiere VPC Lattice. Valida TLS, no sigue redireccionamientos con una firma obsoleta y no reintenta las solicitudes automáticamente.

```python
import argparse
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import BotoCoreError
from botocore.session import Session


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_request(url: str, region: str, credentials) -> Request:
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username
            or parts.password or parts.fragment):
        raise ValueError("Use an HTTPS URL without user info or a fragment")
    request = AWSRequest(method="GET", url=url, headers={
        "x-amz-content-sha256": "UNSIGNED-PAYLOAD",
    })
    request.context["payload_signing_enabled"] = False
    SigV4Auth(credentials, "vpc-lattice-svcs", region).add_auth(request)
    return Request(url, method="GET", headers=dict(request.headers.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", required=True)
    parser.add_argument("url")
    args = parser.parse_args()
    try:
        provider = Session().get_credentials()
        if provider is None:
            raise ValueError("No AWS credentials available")
        request = signed_request(args.url, args.region, provider.get_frozen_credentials())
        opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request, timeout=10) as response:
            print(response.status)
            print(response.read(1048576).decode("utf-8", errors="replace"))
        return 0
    except HTTPError as exc:
        print(f"HTTP {exc.code}; check the policy and access logs", file=sys.stderr)
    except (URLError, BotoCoreError, ValueError) as exc:
        print(f"Request failed: {type(exc).__name__}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

```bash
python3.12 -m venv lattice-client
lattice-client/bin/python -m pip install 'botocore==1.43.93'
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

Este ejemplo de solo lectura GET se comprobó con Python 3.12 y botocore 1.43.93. Las cargas de trabajo deben usar sus credenciales configuradas de Pod Identity o IRSA. No copie credenciales estáticas ni encabezados firmados en manifiestos, registros o solicitudes de soporte. VPC Lattice también admite SigV4A; este ejemplo usa SigV4 regional.

### Administración directa de la API de AWS

Lo siguiente es una **alternativa** para recursos administrados de forma independiente. Use una IP de backend estable y accesible que sirva HTTP en 8080 y `/health`; una IP temporal de Pod requiere que un controlador supervise sus reemplazos. No cambie manualmente un servicio propiedad de HTTPRoute esperando que el controlador conserve el cambio.

```bash
# Separate API-managed example; do not use for controller-managed resources.
export TARGET_IP=10.0.1.25
export TARGET_GROUP_ID="$(aws vpc-lattice create-target-group \
  --name api-manual --type IP \
  --config "{\"port\":8080,\"protocol\":\"HTTP\",\"protocolVersion\":\"HTTP1\",\"vpcIdentifier\":\"${VPC_ID}\"}" \
  --query id --output text)"
aws vpc-lattice register-targets --target-group-identifier "$TARGET_GROUP_ID" \
  --targets "id=$TARGET_IP,port=8080"
export SERVICE_ID="$(aws vpc-lattice create-service \
  --name api-manual --auth-type AWS_IAM --query id --output text)"
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_ID" \
  --policy file://api-auth-policy.compact.json
export LISTENER_ID="$(aws vpc-lattice create-listener \
  --service-identifier "$SERVICE_ID" --name https --protocol HTTPS --port 443 \
  --default-action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TARGET_GROUP_ID}\",\"weight\":1}]}}" \
  --query id --output text)"
aws vpc-lattice create-service-network-service-association \
  --service-identifier "$SERVICE_ID" --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID" --query dnsEntry
```

Espere a que los destinos estén en buen estado y las asociaciones estén activas antes de llamar al dominio HTTPS descubierto. Este ejemplo usa un certificado administrado por AWS para el dominio generado, no un dominio personalizado.

### Actualización y eliminación de servicios

Para los recursos propiedad de Kubernetes, cambie el manifiesto de Route, de la carga de trabajo de backend o de la política, y verifique la reconciliación. Para los recursos propiedad de la API, use la API de actualización correspondiente y compruebe el estado resultante. Capture los ID de los recursos de las respuestas en lugar de seleccionar el primer servicio de la cuenta.

Antes de eliminar recursos, identifique todos los consumidores, las asociaciones de red, los listeners/reglas, las referencias a grupos de destino y la propiedad. Elimine las asociaciones de Route/servicio y los recursos del servicio específicos en el orden de dependencias; después, elimine los grupos de destino que ya no se usen. Un Gateway o una red compartidos pueden afectar a otros espacios de nombres o cuentas. Mantenga el controlador hasta que se completen los finalizers y la limpieza en la nube; no use eliminaciones generales.

**Al eliminar IAMAuthPolicy, se desactiva la autenticación de IAM en su destino (`NONE`) antes de desasociar la política.** No sirve para denegar el acceso ni para revertir de forma segura la autorización. Mantenga una política restrictiva mientras elimina un servicio y verifique los controles restantes de red y de servicio.

## Enrutamiento y administración del tráfico

### Coincidencia de rutas y encabezados

La ruta anterior coincide con `/api` y su subárbol de rutas. Para agregar una regla explícita de canary basada en encabezados, sustituya la **misma** HTTPRoute por lo siguiente:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
      headers:
      - name: x-version
        value: canary
    backendRefs:
    - name: service-canary
      port: 8080
      weight: 1
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

El controlador documenta la coincidencia de rutas sin distinguir mayúsculas de minúsculas, una coincidencia de método por regla, hasta cinco coincidencias de encabezado y ninguna coincidencia de parámetros de consulta. No dé por hecho que se implementan todos los filtros o coincidencias de Gateway API. Una HTTPRoute independiente crea otro servicio/dominio de Lattice, en lugar de agregar automáticamente una regla al primer servicio.

### Enrutamiento ponderado

`backendRefs.weight: 90` y `10` son configuración nativa de Gateway API; no se necesita ninguna anotación de enrutamiento ponderado. Expresan una distribución relativa, no un resultado exacto para diez solicitudes. Antes de aumentar el peso del canary, verifique los endpoints, el estado, los errores y la latencia de ambas versiones con una muestra adecuada.

Para recursos de AWS administrados de forma independiente:

```bash
# TG_STABLE and TG_CANARY are existing target groups managed by this API workflow.
aws vpc-lattice create-rule --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID" --name api-canary --priority 10 \
  --match '{"httpMatch":{"pathMatch":{"match":{"prefix":"/api"},"caseSensitive":false}}}' \
  --action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TG_STABLE}\",\"weight\":90},{\"targetGroupIdentifier\":\"${TG_CANARY}\",\"weight\":10}]}}"
```

La coincidencia de prefijo de la CLI es un prefijo léxico; revise el comportamiento en los límites por separado de la semántica de `PathPrefix` de Kubernetes. Las coincidencias de enrutamiento no son un límite de autorización. No use una prueba de enrutamiento por ruta como prueba de que una política IAM cubre todas las variantes normalizadas o codificadas de una ruta.

### Comprobaciones de estado

El ejemplo de Kubernetes usa `TargetGroupPolicy`. La actualización equivalente de la API es:

```bash
aws vpc-lattice update-target-group --target-group-identifier "$TARGET_GROUP_ID" \
  --health-check '{"enabled":true,"protocol":"HTTP","protocolVersion":"HTTP1","port":8080,"path":"/health","healthCheckIntervalSeconds":30,"healthCheckTimeoutSeconds":5,"healthyThresholdCount":2,"unhealthyThresholdCount":2,"matcher":{"httpCode":"200"}}'
```

Las comprobaciones de estado evalúan la disponibilidad según los umbrales; no garantizan disponibilidad ni cero tiempo de inactividad. Los grupos de destino HTTP1 las habilitan de forma predeterminada, mientras que HTTP2 requiere consideración explícita. Los destinos gRPC usan comprobaciones de estado HTTP1/HTTP2, y los tipos de destino Lambda/ALB tienen un comportamiento distinto para las comprobaciones de estado. Consulte la documentación actual de cada tipo de destino en lugar de aplicar el ejemplo de Pods a todos los destinos.

## Seguridad y autenticación

### Políticas de autenticación y permisos del llamador

`put-auth-policy` / `get-auth-policy` administran la autorización de invocaciones. `put-resource-policy` es una API distinta para administrar y compartir recursos. Use la acción **`vpc-lattice-svcs:Invoke`** para los llamadores.

Cuando tanto la red como el servicio usan `AWS_IAM`, la política de identidad del llamador y **ambas** políticas de autenticación aplicables deben permitir el acceso. Un Deny explícito prevalece. `NONE` en un recurso no anula el requisito de IAM de otro recurso. El tráfico directo a un ClusterIP/Pod IP de Kubernetes omite la autenticación de Lattice; proteja esas rutas con controles de red y de aplicación adecuados.

`StringEquals` no interpreta `/api/*` como un comodín. El ejemplo usa `StringLike` e incluye tanto `/api` como `/api/*`. La coincidencia de condiciones de IAM y la normalización de rutas de la aplicación pueden diferir del enrutamiento del controlador. Para la funcionalidad administrativa, es preferible usar un servicio dedicado y restringido a roles administrativos, y conservar la autorización de la aplicación; no agregue un Allow general amplio suponiendo que un comodín de ruta protege todos los alias.

### Acceso entre cuentas

El uso compartido mediante RAM permite asociarse a la entidad compartida; por sí solo, no concede la invocación de aplicaciones. Las políticas de autenticación de la red o del servicio, los permisos del llamador, los grupos de seguridad de la asociación y la ruta de red aún deben permitir la solicitud.

```bash
# Owner account: choose a verified account ID or the actual Organizations ARN.
export CONSUMER_ACCOUNT_ID=111122223333
aws ram create-resource-share --name lattice-network-share \
  --resource-arns "$SERVICE_NETWORK_ARN" --principals "$CONSUMER_ACCOUNT_ID"

# Consumer account: inspect invitations only when the sharing mode requires one.
aws ram get-resource-share-invitations
# After verifying the owner, resources, and intended permissions:
aws ram accept-resource-share-invitation \
  --resource-share-invitation-arn "$VERIFIED_INVITATION_ARN"

# Run with consumer credentials and that account's VPC/security group values.
aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ARN" \
  --vpc-identifier "$CONSUMER_VPC_ID" \
  --security-group-ids "$CONSUMER_ASSOCIATION_SG_ID"
```

Si se habilita el uso compartido con AWS Organizations, los consumidores de la organización reciben acceso sin invitación. Otros mecanismos de uso compartido compatibles requieren aceptar una invitación. Para compartir con una organización o una OU, use su **ARN real de Organizations**, incluido el identificador de la cuenta de administración, en lugar de construirlo a partir del ID de una cuenta miembro.

Los propietarios pueden compartir servicios, redes y configuraciones de recursos, pero no roles de IAM individuales como consumidores de RAM. Al detener un uso compartido se impiden nuevas asociaciones, pero **no se eliminan las asociaciones existentes**. Revise explícitamente esas asociaciones al revocar el acceso.

### Actualización de noviembre de 2026: puertas de enlace de recursos en subredes compartidas y DNS privado editable

El [historial de cambios](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html) de la Guía del usuario de VPC Lattice registra estos cambios en el modelo de acceso a recursos:

- **Puertas de enlace de recursos en subredes de VPC compartidas (10 de noviembre de 2026).** Una cuenta participante con la que se comparte una subred puede crear en ella una puerta de enlace de recursos, y solo el propietario de la puerta de enlace puede crear configuraciones de recursos para esa puerta de enlace. El participante debe especificar al menos un grupo de seguridad de su propiedad; se rechazan el grupo de seguridad predeterminado de la VPC y los grupos de seguridad compartidos. Los destinos IP y CIDR deben estar dentro de las subredes compartidas con ese participante (cada CIDR dentro de una sola subred), un destino RDS indicado por ARN debe estar en la cuenta del propietario de la puerta de enlace, y se accede a un recurso fuera de las subredes compartidas mediante un destino de nombre de dominio. El propietario de la VPC no puede ver ni modificar estas puertas de enlace; además, la cuota de puertas de enlace de recursos por VPC se contabiliza en la cuenta del propietario de la VPC, que es la única que puede aumentarla.
- **Configuración de DNS privado después de la creación (17 de noviembre de 2026).** Ahora se puede habilitar o deshabilitar el DNS privado y cambiar la preferencia de DNS privado y los dominios especificados en los puntos de conexión de VPC de recursos, los puntos de conexión de VPC de redes de servicios y las asociaciones de VPC de redes de servicios después de su creación. Para una asociación, use `aws vpc-lattice update-service-network-vpc-association` con `--private-dns-enabled` o `--no-private-dns-enabled` y `--dns-options`. Al pasar `--dns-options`, incluya todas las opciones que quiera conservar, porque las opciones omitidas se restablecen a sus valores predeterminados. La desactivación del DNS privado afecta a las configuraciones de recursos que se conecten después; los registros existentes se mantienen hasta que se desconecte la configuración de recursos o se elimine la asociación. También se puede cambiar después de la creación la configuración de resolución DNS de Resource Config de una puerta de enlace de recursos.
- **Prevalece la configuración del propietario de la red.** La configuración de DNS privado de la asociación de recursos de la red de servicios prevalece sobre la del endpoint de la red de servicios o la asociación de VPC. Si el propietario la deja desactivada, VPC Lattice no aprovisiona ninguna zona alojada privada para esa configuración de recursos en ninguna VPC conectada (aclaración añadida a la guía el 26 de noviembre de 2026).

### TLS y dominios personalizados

El Gateway de ejemplo solo expone HTTPS. Para usar un nombre de host personalizado, cree el servicio con ese nombre de host, obtenga un certificado ACM coincidente y configure el DNS para que apunte al dominio asignado real. Solo se admite un dominio personalizado por servicio y no se puede cambiar después de crear el servicio.

Para el controlador, establezca `spec.hostnames` de HTTPRoute y `tls.options["application-networking.k8s.aws/certificate-arn"]` del listener de Gateway, o use el descubrimiento de ACM documentado. No ponga claves privadas en una anotación. La automatización de ExternalDNS también necesita su controlador, permisos y la CRD DNSEndpoint; establecer solo un nombre de host no demuestra que existan registros DNS.

```bash
# For an API-managed service created with the required custom domain name:
aws vpc-lattice update-service --service-identifier "$SERVICE_ID" \
  --certificate-arn "$ACM_CERTIFICATE_ARN"
# Create an HTTPS listener separately if the service does not already have one.
# create-listener uses --protocol HTTPS; there is no --tls mode=STRICT option.
```

HTTPS de cara al cliente y TLS del backend son independientes. Una `TargetGroupPolicy` de backend con `protocol: HTTPS` también necesita que el backend hable TLS realmente y que se use una comprobación de estado HTTPS compatible. VPC Lattice **no valida los certificados del backend**; esto cifra la conexión, pero no autentica la identidad del certificado del backend. Use el modelo independiente de paso directo TLSRoute si ese es el diseño previsto y revise sus limitaciones funcionales.

## Supervisión y registro

### Métricas, panel y alarma de CloudWatch

Las métricas de servicio usan el espacio de nombres **`AWS/VpcLattice`**:

| Métrica | Significado / estadística |
|---|---|
| `TotalRequestCount` | Cantidad de solicitudes; `Sum` |
| `HTTPCode_4XX_Count` | Respuestas 4xx; `Sum` |
| `HTTPCode_5XX_Count` | Respuestas 5xx; `Sum` |
| `RequestTime` | Duración de la solicitud en **milisegundos**; promedio o percentil adecuado |

Las métricas de servicio usan la dimensión `Service`, opcionalmente con `AvailabilityZone`; las métricas de grupos de destino usan `TargetGroup`. Un nombre como `ServiceName=my-service` no identifica estas métricas. Descubra los valores/conjuntos de dimensiones reales:

```bash
aws cloudwatch list-metrics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions Name=Service > metrics.json
python3 - <<'PY'
import json
for metric in json.load(open("metrics.json"))["Metrics"]:
    print(json.dumps(metric["Dimensions"]))
PY
```

Después de que el tráfico haya generado métricas, seleccione la matriz de dimensiones de **todo el servicio** previsto y guárdela como `service-dimensions.json`. No seleccione arbitrariamente el primer resultado ni mezcle una métrica de zona de disponibilidad con un agregado. Verifique el identificador con respecto al servicio que se supervisa. Cree `dashboard.json` con lo siguiente:

```python
import json
import os

dimensions = json.load(open("service-dimensions.json"))
if {d["Name"] for d in dimensions} != {"Service"}:
    raise ValueError("Select the service-wide metric, without AvailabilityZone")
pairs = [item for d in dimensions for item in (d["Name"], d["Value"])]
dashboard = {"widgets": [{
    "type": "metric", "width": 12, "height": 6,
    "properties": {
        "title": "VPC Lattice requests and errors",
        "region": os.environ["AWS_REGION"], "period": 60, "stat": "Sum",
        "metrics": [["AWS/VpcLattice", name, *pairs] for name in
                    ("TotalRequestCount", "HTTPCode_4XX_Count", "HTTPCode_5XX_Count")],
    },
}]}
with open("dashboard.json", "w") as output:
    json.dump(dashboard, output)
```

```bash
aws cloudwatch put-dashboard --dashboard-name VPCLattice \
  --dashboard-body file://dashboard.json
aws cloudwatch put-metric-alarm --alarm-name LatticeApi5xx \
  --namespace AWS/VpcLattice --metric-name HTTPCode_5XX_Count \
  --dimensions file://service-dimensions.json \
  --statistic Sum --period 60 --evaluation-periods 3 --datapoints-to-alarm 2 \
  --threshold 5 --comparison-operator GreaterThanThreshold \
  --treat-missing-data missing
```

La alarma significa **más de cinco respuestas 5xx por minuto en dos de tres períodos**, no una tasa de error del 5 %. Configure por separado acciones de alarma revisadas si se necesitan notificaciones. La opción para datos ausentes es explícita: las métricas se publican después de que comience el tráfico, y NoData no debe tratarse silenciosamente como prueba de buen estado. La configuración del panel y la alarma son ejemplos, no objetivos de nivel de servicio específicos de una carga de trabajo.

### Actualización de noviembre de 2026: métricas de CloudWatch para recursos de VPC

Según el [anuncio del 20 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/), VPC Lattice ahora publica métricas de CloudWatch para el tráfico TCP a través del modelo de acceso a recursos, que anteriormente solo se observaba principalmente mediante registros de acceso a recursos. Las métricas usan el mismo espacio de nombres `AWS/VpcLattice` que las métricas de servicio anteriores, pero con dimensiones diferentes:

- **Propietarios de recursos.** La cuenta propietaria de la puerta de enlace de recursos recibe `BytesProcessed`, `NewFlows`, `ActiveFlows`, `PacketsDropped` y `PortAllocationErrors`. Si la puerta de enlace está en una subred compartida, esa cuenta es la participante, no la propietaria de la VPC. Los conjuntos de dimensiones son `Resource Gateway Id`, `Resource Configuration Id`, `Service Network Resource Association Id` o `VPC Endpoint Association Id`, cada uno con `AvailabilityZone` opcional; no se pueden combinar dimensiones de conjuntos distintos.
- **Consumidores.** La cuenta propietaria del endpoint de VPC de recursos, el endpoint de VPC de la red de servicios o la asociación de VPC de la red de servicios recibe `BytesProcessed`, `NewFlows`, `ActiveFlows` y `PacketsDropped` por `VPC Endpoint Id` o `Service Network VPC Association Id`, cada uno con `AvailabilityZone` opcional. El anuncio sugiere configurar alarmas para detectar que los flujos nuevos bajen a cero o que aumenten los paquetes descartados. Los propietarios de redes de servicios no reciben ninguno de los dos conjuntos.
- **Interpretación.** Estas métricas de recursos solo se notifican en períodos de un minuto con tráfico, por lo que debe elegir deliberadamente cómo tratar los datos ausentes, como en la alarma anterior. El anuncio relaciona `PortAllocationErrors` con la necesidad de más direcciones IPv4 por ENI; la referencia de métricas de la Guía del usuario indica que un aumento suele significar que la puerta de enlace de recursos necesita más direcciones IPv4 por ENI o más zonas de disponibilidad, y que ninguna de estas cosas se puede cambiar en una puerta de enlace existente. Cree una puerta de enlace nueva con la configuración necesaria y vuelva a crear en ella las configuraciones de recursos.

Las métricas están disponibles en todas las regiones donde está disponible VPC Lattice.

### Registro de acceso

Para CloudWatch Logs, use un destino existente o cree un grupo de registros dedicado con una política de retención:

```bash
export LOG_GROUP=/aws/vendedlogs/vpc-lattice/api
aws logs create-log-group --log-group-name "$LOG_GROUP"
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days 30
export LOG_DESTINATION_ARN="arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:${LOG_GROUP}:*"

# API-managed service only; for an HTTPRoute use AccessLogPolicy below instead.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_DESTINATION_ARN"
```

La entidad principal que realiza la configuración también necesita los permisos de entrega de registros documentados. AWS puede crear o actualizar la política de recursos de registro si la entidad principal que realiza la configuración tiene los permisos necesarios; en caso contrario, configúrela previamente. Verifique los permisos de `delivery.logs.amazonaws.com` y las condiciones de cuenta de origen/ARN de origen.

Para la ruta administrada por Kubernetes, use esto **en lugar de** una suscripción creada mediante CLI que compita con ella:

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: AccessLogPolicy
metadata:
  name: api-logs
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  destinationArn: arn:aws:logs:us-west-2:123456789012:log-group:/aws/vendedlogs/vpc-lattice/api:*
```

Sustituya el ARN y confirme el estado de la política y que se hayan entregado eventos reales. Una política puede dirigirse a un Gateway para los registros de red o a una Route para los registros de servicio. Puede haber un destino de cada tipo de destino compatible por cada recurso de destino.

Para S3, use un bucket de destino revisado con Block Public Access, cifrado, reglas de retención/ciclo de vida y permisos de entrega adecuados:

```bash
# Existing reviewed destination bucket; no policy is overwritten by this snippet.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_BUCKET_ARN"
```

La entrega a S3 requiere los permisos documentados `s3:GetBucketAcl` y `s3:PutObject` para `delivery.logs.amazonaws.com`, el prefijo de entrega y las condiciones `aws:SourceAccount` y `aws:SourceArn`. Las políticas existentes deben combinarse, no sobrescribirse. SSE-KMS requiere una clave administrada por el cliente compatible y su política de claves para la entrega. `--destination-name` no es un parámetro de access-log-subscription.

### Análisis de registros y trazas

Los registros de acceso de servicios HTTP contienen campos como `sourceIpPort`, `requestMethod`, `requestPath`, `responseCode`, `durationMS`, `callerPrincipal` y `authDeniedReason`. Los registros de recursos/TCP tienen un esquema distinto.

```bash
END_TIME="$(python3 -c 'import time; print(int(time.time()))')"
START_TIME="$((END_TIME - 3600))"
QUERY_ID="$(aws logs start-query --log-group-name "$LOG_GROUP" \
  --start-time "$START_TIME" --end-time "$END_TIME" \
  --query-string 'fields @timestamp, sourceIpPort, requestMethod, requestPath, responseCode, durationMS, callerPrincipal, authDeniedReason | filter responseCode >= 400 | sort @timestamp desc | limit 100' \
  --query queryId --output text)"
aws logs get-query-results --query-id "$QUERY_ID"
# Repeat get-query-results until Complete; Failed/Cancelled/Timeout are errors.
```

VPC Lattice no tiene una opción `update-service --tracing-config` ni una anotación del controlador que instrumente automáticamente las aplicaciones para X-Ray. Instrumente las aplicaciones con OpenTelemetry/ADOT o el SDK de trazas adecuado, propague el contexto de las trazas y configure la exportación y el muestreo. Correlacione las trazas de la aplicación con los registros de acceso y los ID de solicitud; un ID de solicitud proporcionado por el cliente no es una identidad autenticada.

## Prácticas recomendadas

- **Diseño y propiedad:** Use nombres claros para las redes y los servicios, y establezca límites para los entornos. Tenga en cuenta los Gateways con el mismo nombre en distintos espacios de nombres, los consumidores de redes compartidas, las cuotas y la propiedad de cada política y asociación.
- **Implementación:** Mantenga los backends estables y canary seleccionables de forma independiente. Compruebe los endpoints, el estado de los destinos y la autorización antes de cambiar las ponderaciones. Registre los criterios de reversión y conserve la última configuración conocida.
- **Rendimiento:** Use tiempos de espera acotados y una reutilización de conexiones adecuada. Haga que los endpoints de comprobación de estado sean ligeros y útiles. Almacene en caché o agrupe solicitudes solo cuando la semántica de la aplicación lo permita. Los servicios privados de Lattice no se convierten en orígenes CDN solo por habilitar el almacenamiento en caché.
- **Seguridad:** Separe los roles de administración y del llamador; mantenga las credenciales fuera de los manifiestos. Pruebe los roles permitidos y denegados, las rutas raíz y subrutas, el acceso directo al backend y el comportamiento de TLS. No elimine una CRD de política IAM para denegar el tráfico.
- **Observabilidad:** Supervise por separado el recuento de solicitudes, el recuento/tasa de errores, la latencia, el estado de los destinos y la ausencia de telemetría. Conserve los registros de acceso durante el período requerido e instrumente explícitamente las trazas de la aplicación.
- **Costo:** Revise los cargos regionales actuales por servicios/recursos, solicitudes, procesamiento de datos, endpoints y registros para el modelo elegido. Use etiquetas, elimine únicamente recursos cuya falta de uso se haya confirmado y dimensione el escalado automático del backend por separado del plano de datos administrado de Lattice.

## Solución de problemas

Use los identificadores de las anotaciones/estado del controlador y del inventario de AWS. No suponga que el `$SERVICE_ID` del ejemplo de API directa es el servicio de la ruta de Kubernetes.

```bash
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-service-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_ID"
aws vpc-lattice list-listeners --service-identifier "$SERVICE_ID"
aws vpc-lattice list-rules --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID"
aws vpc-lattice get-target-group --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
```

| Síntoma | Comprobación |
|---|---|
| Fallo de DNS/conectividad | DNS asignado real, asociación de VPC del cliente o ruta del endpoint, estado de la asociación, grupos de seguridad, NACL, conectividad con los Pods |
| Error 403/de autenticación | Rol del llamador, caducidad de credenciales y región/servicio de firma, `UNSIGNED-PAYLOAD`, ambas capas de autenticación, propagación, campos de motivo de denegación en los registros |
| Ruta o versión incorrecta | Condiciones de la Route, prioridad y coincidencias del listener/regla, pertenencia al grupo de destino, ponderaciones, dominios de Route distintos |
| Destinos en mal estado | Puerto de escucha real, `/health`, HTTP frente a HTTPS, disponibilidad, grupos de seguridad, tipo de destino y umbrales de comprobación de estado |
| Ausencia de registros/métricas | Permisos y estado de entrega del destino, dimensiones de métricas correctas, tráfico inicial, retención, estado de la consulta |
| Fallo de reconciliación del controlador | Registros de `manager`, rol de IAM, EndpointSlice, compatibilidad de versiones de CRD, estado del webhook y de la elección del líder |

Use un intervalo de métricas acotado sin depender de `date -d`, que solo está disponible en GNU:

```bash
export METRIC_END="$(python3 -c 'from datetime import datetime,timezone; print(datetime.now(timezone.utc).isoformat())')"
export METRIC_START="$(python3 -c 'from datetime import datetime,timedelta,timezone; print((datetime.now(timezone.utc)-timedelta(hours=1)).isoformat())')"
aws cloudwatch get-metric-statistics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions file://service-dimensions.json \
  --start-time "$METRIC_START" --end-time "$METRIC_END" \
  --period 60 --statistics Sum
```

Si se produce un incidente de un servicio de AWS, consulte AWS Health y los eventos pertinentes de la cuenta. El acceso a las API y las operaciones de soporte específicas de la cuenta dependen del plan y los endpoints aplicables. Un caso de soporte debe incluir ID de recursos revisados, intervalo de tiempo, síntomas del fallo y registros con datos sensibles enmascarados. Seleccione las opciones actuales de servicio/categoría/gravedad para la cuenta; no pegue un comando de creación de caso codificado con prioridad `urgent`.

## Referencias

- [Descripción general de VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/latest/ug/what-is-vpc-lattice.html)
- [Asociaciones de redes de servicios](https://docs.aws.amazon.com/vpc-lattice/latest/ug/service-network-associations.html)
- [Instalación del controlador v2.4.0](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/deploy.md)
- [Requisitos de actualización del controlador v2.1](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/upgrading-v2-0-x-to-v2-1-y.md)
- [Referencia de API del controlador](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs/api-types)
- [HTTPS y TLS del backend del controlador](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/https.md)
- [Políticas de autenticación de VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/latest/ug/auth-policies.html)
- [Firma de solicitudes](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sigv4-authenticated-requests.html)
- [Uso compartido de entidades](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sharing.html)
- [Métricas de CloudWatch](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-cloudwatch.html)
- [Registros de acceso](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-access-logs.html)
- [Permisos de entrega de CloudWatch Logs](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-CWL.html)
- [Permisos de entrega de S3](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-S3.html)
- Notas de las versiones del controlador: [v2.1.4](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.1.4), [v2.2.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.2.0), [v2.3.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0), [v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0) (consultadas el 19-12-2026)
- [`go.mod` del controlador v2.4.0 (dependencia de Gateway API)](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/go.mod) (consultado el 19-12-2026)
- [Guía de ReferenceGrant y actualización del controlador](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/reference-grant.md) (consultada el 19-12-2026)
- [Estado de IAMAuthPolicy del controlador](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/iam-auth-policy.md) (consultado el 19-12-2026)
- [Anotaciones HTTPRoute del controlador](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/http-route.md) (consultadas el 19-12-2026)
- [VpcAssociationPolicy del controlador](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md) (consultada el 19-12-2026)
- [Versiones de Gateway API](https://github.com/kubernetes-sigs/gateway-api/releases) (consultadas el 19-12-2026)
- [Anuncio de métricas de CloudWatch de VPC Lattice para recursos de VPC](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/) (consultado el 19-12-2026)
- [Historial de cambios de la Guía del usuario de VPC Lattice](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html) (consultado el 19-12-2026)
- [Puertas de enlace de recursos y consideraciones sobre subredes compartidas](https://docs.aws.amazon.com/vpc-lattice/latest/ug/resource-gateway.html) y la [versión de la Guía de PrivateLink](https://docs.aws.amazon.com/vpc/latest/privatelink/resource-gateway.html) (consultadas el 19-12-2026)

## Cuestionario

Compruebe lo que sabe con el [cuestionario de VPC Lattice](../quizzes/networking/02-vpc-lattice-quiz.md).
