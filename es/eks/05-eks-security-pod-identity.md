# Identidad de Pod de EKS

> **Última actualización**: 7 de diciembre de 2026

Esta página es la versión detallada y separada de la sección «Identidad de Pod de EKS» de [Seguridad de Amazon EKS](./05-eks-security.md). Es una referencia de configuración para el agente de Identidad de Pod y el flujo de credenciales, la preparación de la relación de confianza y la asociación del rol, así como las consideraciones sobre varias cuentas y la caché. El cuaderno de trabajo [Migrar los permisos de IAM de los nodos de EKS a IRSA e Identidad de Pod](../security/17-eks-workload-identity-migration.md) es la referencia para la comparación con IRSA, el orden de migración en producción y la demostración en vivo; por eso, esta página solo ofrece un resumen y enlaces.

## Índice

1. [Qué ofrece Identidad de Pod](#what-pod-identity-provides)
2. [Comparación con IRSA](#comparison-with-irsa)
3. [Flujo del agente y las credenciales](#agent-and-credential-flow)
4. [Rol y asociación preparados](#prepared-role-and-association)
5. [Consideraciones sobre varias cuentas y la caché](#cross-account-and-cache-considerations)
6. [Procedimiento para migrar de IRSA a Identidad de Pod](#irsa-to-pod-identity-migration-procedure)

## Qué ofrece Identidad de Pod

Identidad de Pod de EKS proporciona credenciales temporales de AWS mediante el proveedor de credenciales de contenedor del SDK y EKS Auth. Una asociación de Identidad de Pod vincula un clúster, un espacio de nombres y una ServiceAccount con un rol de IAM; no crea la ServiceAccount ni concede permisos de RBAC de Kubernetes.

### Actualización de diciembre de 2026: identidad de agente y carga de trabajo (versión preliminar)

El 1 de diciembre de 2026, [Amazon EKS anunció la compatibilidad preliminar con la identidad de agentes y cargas de trabajo de AWS IAM](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/): sobre la base de Identidad de Pod de EKS, cada agente o carga de trabajo obtiene su propia identidad verificable, que permanece asociada a la carga de trabajo independientemente del rol de IAM que utilice. Esto permite conceder permisos con alcance limitado a la carga de trabajo y auditar una única identidad tanto dentro como fuera de AWS. El modelo basado en roles de esta página no cambia; la versión preliminar añade una capa de identidad sobre él. Consulta la [actualización de diciembre de 2026 del cuaderno de trabajo](../security/17-eks-workload-identity-migration.md) y verifica el alcance y la compatibilidad con la Región en la documentación de EKS antes de adoptar una función preliminar. La emisión, las políticas y la revocación se describen en [Identidad de carga de trabajo de EKS](../security/22-eks-workload-identity-for-agents.md).

## Comparación con IRSA

La tabla del cuaderno de trabajo [Comparación entre IRSA e Identidad de Pod](../security/17-eks-workload-identity-migration.md#irsa-and-pod-identity-compared) es la referencia para conocer las diferencias entre ambos mecanismos (configuración por clúster, política de confianza, límites de escala, uso entre cuentas y separación de funciones). Ten presentes estas diferencias al leer los ejemplos de configuración de esta página:

- **Confianza y vinculación**: IRSA utiliza un proveedor OIDC de IAM con condiciones de confianza para el emisor, el sujeto y la audiencia; Identidad de Pod utiliza la confianza del rol para `pods.eks.amazonaws.com` y una asociación de la API de EKS.
- **Ruta de las credenciales**: con IRSA, el SDK intercambia un token de identidad web con STS ([Cómo funciona IRSA](../security/17-eks-workload-identity-migration.md#irsa-flow)); con Identidad de Pod, el SDK llama al punto de conexión de credenciales de contenedor del agente del nodo, que obtiene las credenciales de EKS Auth ([Cómo funciona Identidad de Pod de EKS](../security/17-eks-workload-identity-migration.md#pod-identity-flow)).
- **Etiquetas de sesión**: las etiquetas de sesión de Kubernetes de Identidad de Pod están habilitadas de forma predeterminada y se pueden deshabilitar deliberadamente. Las etiquetas de sesión identifican la sesión del rol asumido; no etiquetan automáticamente todos los recursos de AWS que crea una aplicación.

Una configuración más sencilla no elimina la necesidad de validar IAM, la red, el SDK ni la aplicación.

## Flujo del agente y las credenciales

<!-- Diagram repair pending: SDK calls container credential endpoint; agent calls EKS Auth AssumeRoleForPodIdentity, not STS directly or arbitrary request interception.
![Architecture diagram of the six-step EKS Pod Identity flow in which a pod's credential request is intercepted by the node's Pod Identity Agent DaemonSet, the agent checks the Pod Identity Association that maps the service account to an IAM role, calls AssumeRoleForPodIdentity to obtain temporary credentials from AWS STS, and delivers them back to the pod.](../.gitbook/assets/en-eks-05-eks-security-4.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-4.html)
-->

Para un Pod recién creado que tenga una asociación, EKS inyecta un token con la audiencia `pods.eks.amazonaws.com`, una variable de entorno que señala al archivo del token y un URI de credenciales de contenedor. El SDK llama al punto de conexión del agente, que suele ser `169.254.170.23/v1/credentials`. El agente llama a **AssumeRoleForPodIdentity en EKS Auth** y pone las credenciales devueltas a disposición del SDK. No actúa como interceptor transparente de todas las solicitudes de la aplicación, que sigue llamando directamente a los servicios de AWS con sus credenciales. En [Cómo funciona Identidad de Pod de EKS](../security/17-eks-workload-identity-migration.md#pod-identity-flow) se incluye un diagrama detallado del flujo.

Los nodos EC2 estándar compatibles utilizan el complemento/DaemonSet Pod Identity Agent. Auto Mode proporciona esta capacidad como parte de sus nodos administrados. Los Nodos híbridos admiten esta función con la configuración documentada del sistema operativo, el agente y las credenciales del nodo (`spec.hybrid.enableCredentialsFile: true` en la configuración `nodeadm` del nodo y `daemonsets.hybrid.create` en el complemento del agente, con ajustes independientes para Bottlerocket; consulta [Ubicación de los complementos de Nodos híbridos e Identidad de Pod](../eks-hybrid-nodes/04-node-bootstrap.md#add-on-placement-and-pod-identity)); no reutilices a ciegas una configuración estándar del agente de EC2. EKS Fargate no admite esta ruta del agente de Identidad de Pod; tampoco la admiten los nodos de Windows, Outposts ni EKS Anywhere. Verifica la compatibilidad del entorno de computación real y los permisos/accesos de red del nodo para EKS Auth.

## Rol y asociación preparados

Para una instalación estándar con agente administrado, consulta con el responsable la versión real del clúster y el catálogo de complementos compatibles. No fijes de forma rígida la versión antigua v1.0.0 ni instales un agente duplicado sobre Auto Mode o sobre otro agente administrado:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
EKS_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.version --output text)
aws eks describe-addon-versions --addon-name eks-pod-identity-agent \
  --kubernetes-version "$EKS_VERSION" --region "$AWS_REGION" --output json
```

Prepara un rol de IAM de la misma cuenta con la [política de lectura de S3 de alcance limitado del ejemplo de IRSA](./05-eks-security-irsa-oidc.md#a-scoped-irsa-example) y esta relación de confianza. Sustituye juntos los valores de cuenta y clúster. Este ejemplo se basa en las etiquetas de sesión predeterminadas; si se deshabilitan, es necesario revisar estas condiciones. Quien realice la llamada necesita los permisos adecuados para crear asociaciones y `iam:PassRole` para el rol previsto:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pods.eks.amazonaws.com"
      },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ],
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/eks-cluster-arn": "arn:aws:eks:us-west-2:111122223333:cluster/my-cluster",
          "aws:RequestTag/kubernetes-namespace": "security-demo",
          "aws:RequestTag/kubernetes-service-account": "podid-reader"
        }
      }
    }
  ]
}
```

El siguiente ejemplo para crear una asociación nueva se niega a sobrescribir una asociación existente. No crea el rol de IAM, no instala el agente ni crea una cuenta de Kubernetes:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the verified cluster}"
: "${AWS_REGION:?Set its Region}"
: "${POD_ID_ROLE_ARN:?Set the prepared same-account role matching the trust example}"
aws eks list-pod-identity-associations --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --output json > podid-associations-before.json
python3 - <<'PY'
import json
with open("podid-associations-before.json") as stream:
    existing = json.load(stream)["associations"]
if existing:
    raise SystemExit("Association exists; review its owner/configuration before changing it")
PY
aws eks create-pod-identity-association --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --role-arn "$POD_ID_ROLE_ARN"
```

Una vez propagada la asociación, crea la ServiceAccount y un Job de prueba nuevo y acotado. La relación de confianza del rol de IAM, el espacio de nombres, el nombre de la cuenta y el prefijo del bucket deben coincidir. Puede ser necesario recrear un Pod creado antes de la asociación para que reciba la configuración inyectada. Comprueba cuál es el proveedor seleccionado y valida permisos representativos; no muestres archivos de credenciales ni de tokens.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: podid-reader
  namespace: security-demo
---
apiVersion: batch/v1
kind: Job
metadata:
  name: podid-read-check
  namespace: security-demo
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      serviceAccountName: podid-reader
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        runAsGroup: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: reader
        image: public.ecr.aws/aws-cli/aws-cli:2.36.43
        command:
        - aws
        args:
        - s3api
        - list-objects-v2
        - --bucket
        - replace-with-owned-security-bucket
        - --prefix
        - security-demo/
        - --max-items
        - '5'
        env:
        - name: AWS_REGION
          value: us-west-2
        - name: AWS_EC2_METADATA_DISABLED
          value: 'true'
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
        volumeMounts:
        - name: private-home
          mountPath: /root
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: private-home
        emptyDir: {}
      - name: tmp
        emptyDir: {}
      nodeSelector:
        kubernetes.io/os: linux
```

![Diagrama de arquitectura que muestra dos espacios de nombres, cada uno con una ServiceAccount asociada a su propio rol de IAM, mientras los Pods de ambos espacios solicitan credenciales a un Pod Identity Agent y un servicio de Identidad de Pod compartidos antes de acceder a los servicios de AWS.](../.gitbook/assets/en-eks-05-eks-security-5.png)

[🔍 Ver diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-5.html)

## Consideraciones sobre varias cuentas y la caché

El rol de la asociación debe pertenecer a la cuenta del clúster de EKS. Si se desea, el rol de IAM de destino puede pertenecer a otra cuenta; Identidad de Pod encadena el rol de la misma cuenta con ese rol de destino, con la confianza y los permisos para asumir roles configurados en ambos. Esto no permite asociar directamente cualquier rol externo como rol de la asociación.

La guía actual sobre el rol de destino documenta que las credenciales almacenadas en caché duran 6 horas sin un rol de destino y 59 minutos con uno. Los cambios en la asociación no reinician esa caché; recrear los Pods puede hacer que reciban la nueva configuración antes. Comprueba el comportamiento real de actualización/revocación en la aplicación. La opción más reciente de política de sesión de la asociación requiere que las etiquetas de sesión estén deshabilitadas y restringe el rol de destino cuando se configura uno; no la combines sin revisar con condiciones de confianza que exijan esas etiquetas.

## Procedimiento para migrar de IRSA a Identidad de Pod

Sigue el [Orden de migración para clústeres de producción](../security/17-eks-workload-identity-migration.md#migration-order-for-production-clusters) del cuaderno de trabajo para conocer los pasos y los comandos de canary, y consulta su [demostración en vivo](../security/17-eks-workload-identity-migration.md#live-demo) para ver una migración medida de tres réplicas de una aplicación. Esta página solo incluye los puntos que hay que observar antes de migrar.

Antes de preparar la migración, conserva la configuración existente de confianza de IRSA y de la ServiceAccount. Sustituir la confianza del rol únicamente por el principal de servicio de Identidad de Pod puede interrumpir a los consumidores existentes cuando se actualicen sus credenciales. Lo siguiente solo registra la configuración:

```bash
set -euo pipefail
: "${IRSA_ROLE_NAME:?Set the existing role whose trust must be preserved}"
: "${WORKLOAD_NAMESPACE:?Set the workload namespace}"
: "${SERVICE_ACCOUNT:?Set the existing application ServiceAccount}"
aws iam get-role --role-name "$IRSA_ROLE_NAME" \
  --query Role.AssumeRolePolicyDocument --output json > irsa-trust-before.json
kubectl -n "$WORKLOAD_NAMESPACE" get serviceaccount "$SERVICE_ACCOUNT" \
  -o yaml > irsa-serviceaccount-before.yaml
```

- Primero, verifica la compatibilidad del entorno de computación real, que el SDK/proveedor de credenciales de contenedor sea compatible, que esté disponible el agente de Identidad de Pod o la capacidad integrada, y que los permisos del rol de IAM preparado sean correctos.
- Mediante el responsable de la política, combina la declaración de confianza de Identidad de Pod revisada con la política de confianza existente; conserva las condiciones de emisor, sujeto y audiencia de IRSA, además de las declaraciones válidas no relacionadas, hasta que se hayan migrado todos los consumidores.
- Cuando una ServiceAccount tenga tanto una anotación de IRSA como una asociación, EKS inyecta solo las variables de Identidad de Pod en los **Pods nuevos**, no las de IRSA. Los Pods en ejecución conservan sus variables de IRSA hasta que se recrean, así que realiza el cambio con un despliegue controlado y elimina después la anotación que ya no se use. Como una asociación en la ServiceAccount de producción cambia todos los Pods nuevos que la utilicen, valida primero con un canary en una ServiceAccount aparte y no elimines la anotación de IRSA de producción ni reinicies el Deployment de producción antes de hacerlo.
- Una llamada correcta a `get-caller-identity` que muestre el mismo rol de IAM no permite por sí sola distinguir entre IRSA e Identidad de Pod. Sin mostrar tokens ni valores secretos, comprueba los nombres de las variables de entorno inyectadas en el Pod nuevo y el acceso previsto a AWS, y asegúrate de que no siga utilizándose ningún proveedor anterior en la cadena del SDK, como las credenciales explícitas.
- Mantén una ruta de reversión probada para la configuración de la carga de trabajo. Elimina la confianza antigua de IRSA solo después de inventariar a todos los consumidores restantes y verificar que la migración se haya completado.

## Referencias

- [Identidad de Pod de EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Cómo funciona Identidad de Pod](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [Complementos para nodos híbridos e Identidad de Pod](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)
- [Migrar los permisos de IAM de los nodos de EKS a IRSA e Identidad de Pod](../security/17-eks-workload-identity-migration.md)

## Próximos pasos

- Anterior: [IRSA y el proveedor OIDC](./05-eks-security-irsa-oidc.md)
- Siguiente: [Seguridad de Amazon EKS: control de acceso al punto de conexión del clúster](./05-eks-security.md#cluster-endpoint-access-control)
- Relacionado: [Autenticación del acceso al clúster de EKS: IAM y entradas de acceso](./05-eks-security-cluster-access.md)
- Volver a la descripción general: [Seguridad de Amazon EKS](./05-eks-security.md)

## Cuestionario

Para comprobar lo que has aprendido en este capítulo, prueba el [cuestionario del tema](../quizzes/eks/05-eks-security-pod-identity-quiz.md).
