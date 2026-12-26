# Cuestionario sobre VPC Lattice

Repasa la guía y explica los requisitos previos, no solo el YAML.

## 1. ¿Cuál es el propósito principal de Amazon VPC Lattice?

- A) Balanceo de carga global basado en DNS de Internet
- B) Conectividad privada entre aplicaciones y recursos en distintas VPC y cuentas
- C) Replicación de bases de datos entre regiones
- D) Sustituir todo el enrutamiento IP

<details>
<summary>Mostrar respuesta</summary>

B. Lattice conecta servicios y configuraciones de recursos. El enrutamiento de servicios HTTP y el modelo de acceso a recursos son distintos; siguen aplicándose las asociaciones, los controles de red y la autorización.

</details>

## 2. ¿Qué representa una red de servicios?

- A) Un dispositivo de red físico
- B) Una agrupación lógica con asociaciones de servicios/recursos y redes de clientes
- C) Una tabla de rutas de subred
- D) Un único listener HTTP compartido por todos los servicios

<details>
<summary>Mostrar respuesta</summary>

B. Los listeners y las reglas pertenecen a servicios individuales. Una asociación habilita una ruta sujeta a los grupos de seguridad y las políticas aplicables; no autoriza incondicionalmente todas las solicitudes.

</details>

## 3. ¿Qué afirmación sobre App Mesh y Lattice es correcta?

- A) Lattice requiere un sidecar de Envoy por Pod
- B) App Mesh usa proxies de Envoy, mientras que Lattice proporciona un plano de datos administrado sin exigir sidecars de aplicación
- C) Todas las demás mallas requieren sidecars
- D) App Mesh sigue disponible para nuevas implementaciones

<details>
<summary>Mostrar respuesta</summary>

B. App Mesh usaba proxies sidecar de Envoy, mientras que Lattice proporciona un plano de datos administrado sin sidecars de aplicación. D es falsa: la compatibilidad con AWS App Mesh finalizó el 2026-09-30 y ya no se puede acceder a su consola ni a sus recursos, así que migra las implementaciones existentes en lugar de crear una nueva. Los requisitos de sidecar varían entre los demás modos de malla.

</details>

## 4. ¿Cómo asigna recursos AWS Gateway API Controller?

- A) Cada Kubernetes Service crea una red de servicios
- B) Gateway selecciona una red por nombre; cada HTTPRoute crea su propio servicio/dominio de Lattice
- C) Gateway siempre crea una IP de entrada compartida por todas las Routes
- D) El controller usa únicamente la API Ingress

<details>
<summary>Mostrar respuesta</summary>

B. GatewayClass selecciona el controller. Un Gateway hace referencia a una red de servicios existente por su nombre, sin el namespace; los Services/endpoints de backend proporcionan los grupos de destino. Un Gateway por sí solo no crea la red.

</details>

## 5. ¿Cómo debe obtener un cliente el nombre DNS asignado al servicio de Lattice?

- A) Añadir la región al nombre del Kubernetes Service
- B) Poner el ID de la red de servicios en un nombre de host supuesto
- C) Leer get-service dnsEntry o la anotación lattice-assigned-domain-name de la Route
- D) Reutilizar Gateway.status.addresses como dirección de todas las Routes

<details>
<summary>Mostrar respuesta</summary>

C. Cada Route tiene su propio servicio/dominio. Usa el valor devuelto real; si se vuelve a crear un servicio, puede cambiar el nombre que se le asigna. Los dominios personalizados requieren su propia configuración de DNS y certificados.

</details>

## 6. ¿Qué afirmación sobre la autenticación es correcta?

- A) NONE en el servicio desactiva todas las políticas de red
- B) AWS_IAM acepta una solicitud curl sin firma si el cliente tiene un rol de IAM
- C) AWS_IAM usa solicitudes firmadas compatibles; todas las capas de autorización de IAM aplicables deben permitir el acceso
- D) Compartir mediante RAM concede Invoke automáticamente

<details>
<summary>Mostrar respuesta</summary>

C. VPC Lattice admite SigV4 y SigV4A. Al firmar, usa vpc-lattice-svcs y UNSIGNED-PAYLOAD. Los permisos de identidad del llamador y las políticas de autenticación de red/servicio aplicables deben permitir el acceso; un Deny explícito tiene prioridad. NONE solo afecta a su propia capa.

</details>

## 7. ¿Cuál no es un tipo de grupo de destino con nombre de Lattice?

- A) INSTANCE
- B) IP
- C) LAMBDA
- D) RDS

<details>
<summary>Mostrar respuesta</summary>

D. Los tipos de grupo de destino de servicio incluyen INSTANCE, IP, LAMBDA y ALB. Esto no significa que Lattice no pueda conectarse a una base de datos RDS: las configuraciones de recursos y las puertas de enlace de recursos ofrecen un modelo de acceso a recursos TCP independiente. Las políticas de autenticación de servicio no rigen ese tráfico de recursos.

</details>

## 8. ¿Qué significa una proporción de peso de 90:10 en backendRefs?

- A) Exactamente una de cada diez solicitudes consecutivas llega a canary
- B) Distribución relativa del tráfico entre los dos backends
- C) Requisito sobre la cantidad de réplicas de Pods
- D) Una anotación no compatible con Gateway API

<details>
<summary>Mostrar respuesta</summary>

B. backendRefs.weight nativo configura la distribución relativa; una muestra pequeña de solicitudes no tiene por qué coincidir exactamente. Ambos backends deben existir y estar en buen estado. Observa los errores y la latencia antes de aumentar la proporción de canary.

</details>

## 9. Explica cómo se comparte una red de servicios entre cuentas.

<details>
<summary>Mostrar respuesta</summary>

El propietario crea un recurso compartido de RAM para el ARN de la red y una cuenta, organización o OU prevista. Los consumidores dentro de una organización con el uso compartido habilitado no necesitan invitaciones; en otros casos aplicables, se requiere aceptación. El consumidor asocia su propia VPC o crea un endpoint de red de servicios apropiado. Compartir no concede Invoke: las políticas del llamador, las políticas de autenticación, las rutas de red y los grupos de seguridad también deben permitir el acceso. Al detener el uso compartido, las asociaciones existentes permanecen.

</details>

## 10. Escribe una política de comprobación de estado de Kubernetes para el backend de demostración.

<details>
<summary>Mostrar respuesta</summary>

Usa TargetGroupPolicy en el mismo namespace que su Service de destino. El CRD del controller usa intervalSeconds/timeoutSeconds/statusMatch, mientras que la API de AWS usa healthCheckIntervalSeconds/healthCheckTimeoutSeconds/matcher.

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

El backend debe escuchar realmente en el puerto 8080 y devolver 200 en /health. Los umbrales ayudan a determinar la disponibilidad; no garantizan la disponibilidad del servicio ni la ausencia de interrupciones. Revisa el comportamiento específico del tipo de destino y del protocolo.

</details>

## 11. ¿En qué se diferencian Transit Gateway y VPC Lattice?

<details>
<summary>Mostrar respuesta</summary>

Transit Gateway enruta tráfico IP entre redes. Lattice expone servicios y configuraciones de recursos: las rutas de servicio HTTP pueden usar enrutamiento L7, mientras que las capacidades de TLS/TCP/recursos tienen características distintas. Se pueden usar juntos. Un endpoint de VPC de red de servicios admite los clientes aplicables que llegan a través de tránsito/peering; una asociación directa de VPC por sí sola no concede ese acceso de tránsito.

</details>

## 12. ¿En qué niveles puede aplicarse una política de autenticación y cómo restringes la ruta de la API de demostración?

<details>
<summary>Mostrar respuesta</summary>

Las políticas de autenticación se aplican a redes de servicios y servicios individuales configurados con AWS_IAM. Ambas capas aplicables y la política de identidad del llamador deben permitir la solicitud. Usa StringLike para la coincidencia con comodines e incluye explícitamente la ruta raíz:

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

StringEquals coincidiría literalmente con /api/*. Esta política se refiere a rutas canónicas; la normalización de la aplicación y el enrutamiento de rutas del controller son comportamientos distintos. PutAuthPolicy, no PutResourcePolicy, administra la autorización de invocación.

</details>

## 13. Describe una instalación de AWS Gateway API Controller v2.4.0 con IRSA.

<details>
<summary>Mostrar respuesta</summary>

Verifica la versión de Kubernetes compatible con el clúster, la compatibilidad con Gateway API, el proveedor OIDC de IAM y la conectividad de red/webhook. Revisa la política recomendada de la versión para la cuenta y las características previstas; sus permisos amplios de upstream no garantizan el mínimo privilegio. Usa una cuenta de servicio dedicada para el controller y el chart OCI publicado:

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

El rol del controller administra recursos; no es el rol del llamador de la aplicación. Las cuentas de servicio/versiones ya existentes requieren una actualización que tenga en cuenta la propiedad de los recursos. Helm no actualiza automáticamente sus CRD. Consulta la guía para la configuración independiente de la red de servicios y la política de autenticación.

</details>

## 14. Escribe una HTTPRoute para una división 90:10 entre stable y canary.

<details>
<summary>Mostrar respuesta</summary>

Requisitos previos: el Gateway HTTPS my-network de la guía en lattice-demo, su red de servicios existente y su política de autenticación activa, ambos Deployments/Services de backend en el puerto 8080 y las políticas de comprobación de estado de los grupos de destino. Luego, aplica:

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

Aplica también a esta Route la IAMAuthPolicy de la guía y comprueba la reconciliación. No se necesita ninguna anotación de peso. Usa el dominio asignado a la Route y solicitudes HTTPS firmadas; que la aplicación se haya realizado correctamente no demuestra que los backends estén en buen estado.

</details>

## 15. Permite que solo AdminRole y DevOpsRole invoquen un servicio administrativo dedicado en /admin y sus subrutas.

<details>
<summary>Mostrar respuesta</summary>

Usa lo siguiente como política de autenticación completa del servicio, con ARN reales de cuenta/rol. Configura ese servicio dedicado con AWS_IAM y asegúrate de que la política de identidad del llamador y la política de autenticación de red también permitan estos roles y rutas. La política de red de la guía, que solo permite la API, necesitaría un cambio revisado para este servicio administrativo independiente.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": [
          "arn:aws:iam::123456789012:role/AdminRole",
          "arn:aws:iam::123456789012:role/DevOpsRole"
        ]
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/admin",
            "/admin/*"
          ]
        }
      }
    }
  ]
}
```

Para una HTTPRoute admin propiedad del controller en lattice-demo, adjúntala con el CRD real:

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: admin-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: admin
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["arn:aws:iam::123456789012:role/AdminRole","arn:aws:iam::123456789012:role/DevOpsRole"]},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/admin","/admin/*"]}}}]}'
```

No hay ninguna instrucción AllowGeneralAccess amplia. En esta política, los demás roles y rutas no tienen Allow, y /admin se incluye explícitamente, en lugar de incluir solo /admin/*. Considera la normalización/codificación de rutas un requisito de seguridad de la aplicación; un servicio dedicado restringido a esos roles y la autorización de la aplicación reducen la dependencia de alias de ruta. También se debe proteger el acceso directo al backend. Eliminar IAMAuthPolicy cambia el tipo de autenticación del destino a NONE, y no constituye una denegación ni un mecanismo seguro de reversión.

</details>

## 16. Con controller v2.4.0, una HTTPRoute del namespace `frontend` tiene un `backendRef` a un Service del namespace `backend`, y no existe ReferenceGrant. ¿Qué ocurre?

- A) La referencia funciona y el controller solo registra una advertencia, como en todas las versiones v2
- B) La Route obtiene `ResolvedRefs=False` (`RefNotPermitted`); ese backend no recibe tráfico
- C) La Route se rechaza con `Accepted=False` y se elimina su servicio de Lattice
- D) El tráfico fluye con normalidad, porque ReferenceGrant solo se aplica a listeners de Gateway que hacen referencia a Secrets TLS de otros namespaces

<details>
<summary>Mostrar respuesta</summary>

B. Desde v2.3.0, el controller aplica ReferenceGrant a `backendRefs` entre namespaces en HTTPRoute, GRPCRoute y TLSRoute. La Route sigue como `Accepted`, pero `ResolvedRefs` pasa a `False` con el motivo `RefNotPermitted`, y una regla cuyos backends estén todos bloqueados devuelve HTTP 500. A describe v2.2.0, que solo emitía un evento de advertencia `CrossNamespaceRefNotPermitted`. Para permitir la referencia, crea un ReferenceGrant en el namespace **de destino** (`backend`) cuyo `from` indique HTTPRoute en `frontend`, o cambia el `backendRef`. Las referencias dentro del mismo namespace nunca necesitan una concesión.

</details>

Una puntuación de 14–16 indica un buen dominio de este capítulo; 11–13 sugiere repasar los temas que no se acertaron, y 0–10 sugiere volver a leer la guía. La puntuación de un cuestionario no demuestra experiencia operativa en producción.

[Volver a la guía](../../networking/02-vpc-lattice.md)
