# Identidad de Pods de EKS

> **Última actualización**: 7 de diciembre de 2026

Esta página es la sección «Identidad de Pods de EKS» de [Seguridad de Amazon EKS](./05-eks-security.md), desglosada en detalle. Es una referencia de configuración para el agente de Pod Identity y el flujo de credenciales, la preparación de la relación de confianza y la asociación de roles, y las consideraciones sobre el uso entre cuentas y la caché. El cuaderno de trabajo [Migrar los permisos IAM de los nodos de EKS a IRSA y Pod Identity](../security/17-eks-workload-identity-migration.md) es la referencia para comparar IRSA, establecer el orden de migración en producción y realizar la demostración en vivo, por lo que esta página solo ofrece un resumen y enlaces.

## Tabla de contenido

1. [Qué ofrece Pod Identity](#what-pod-identity-provides)
2. [Comparación con IRSA](#comparison-with-irsa)
3. [Flujo del agente y las credenciales](#agent-and-credential-flow)
4. [Rol y asociación preparados](#prepared-role-and-association)
5. [Consideraciones sobre el uso entre cuentas y la caché](#cross-account-and-cache-considerations)
6. [Procedimiento de migración de IRSA a Pod Identity](#irsa-to-pod-identity-migration-procedure)

## Qué ofrece Pod Identity

EKS Pod Identity proporciona credenciales temporales de AWS a través del proveedor de credenciales de contenedor del SDK y EKS Auth. Una asociación de Pod Identity es una asignación de clúster/espacio de nombres/ServiceAccount a un rol de IAM; no crea el ServiceAccount ni concede permisos de RBAC de Kubernetes.

### Actualización de diciembre de 2026: identidad de agentes y cargas de trabajo (versión preliminar)

El 1 de diciembre de 2026, [Amazon EKS anunció la compatibilidad en versión preliminar con la identidad de agentes y cargas de trabajo de AWS IAM](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/): a partir de EKS Pod Identity, cada agente o carga de trabajo obtiene su propia identidad verificable, que permanece asociada a la carga de trabajo independientemente del rol de IAM que utilice. Esto permite conceder permisos con ámbito de carga de trabajo y auditar una identidad única tanto dentro como fuera de AWS. El modelo basado en roles de esta página no cambia; la versión preliminar agrega una capa de identidad sobre este modelo. Consulta la [actualización de diciembre de 2026 del cuaderno de trabajo](../security/17-eks-workload-identity-migration.md) y verifica el alcance y la compatibilidad con la Región en la documentación de EKS antes de adoptar una función en versión preliminar.

## Comparación con IRSA

La tabla del cuaderno de trabajo sobre [IRSA y Pod Identity](../security/17-eks-workload-identity-migration.md#irsa-and-pod-identity-compared) es la referencia para conocer las diferencias entre ambos mecanismos (configuración por clúster, política de confianza, límites de escala, uso entre cuentas y separación de funciones). Ten presentes estas diferencias al consultar los ejemplos de configuración de esta página:

- **Confianza y vinculación**: IRSA usa un proveedor OIDC de IAM con condiciones de confianza para emisor/sujeto/audiencia; Pod Identity usa una relación de confianza de rol con `pods.eks.amazonaws.com` y una asociación mediante la API de EKS.
- **Ruta de las credenciales**: con IRSA, el SDK intercambia un token de identidad web con STS ([Cómo funciona IRSA](../security/17-eks-workload-identity-migration.md#irsa-flow)); con Pod Identity, el SDK llama al endpoint de credenciales de contenedor del agente del nodo, que obtiene las credenciales de EKS Auth ([Cómo funciona EKS Pod Identity](../security/17-eks-workload-identity-migration.md#pod-identity-flow)).
- **Etiquetas de sesión**: las etiquetas de sesión de Kubernetes de Pod Identity están habilitadas de forma predeterminada y pueden deshabilitarse intencionalmente. Las etiquetas de sesión identifican la sesión del rol asumido; no etiquetan automáticamente todos los recursos de AWS que crea una aplicación.

Una configuración más sencilla no elimina los requisitos de validación de IAM, la red, el SDK ni la aplicación.

## Flujo del agente y las credenciales

<!-- Diagram repair pending: SDK calls container credential endpoint; agent calls EKS Auth AssumeRoleForPodIdentity, not STS directly or arbitrary request interception.
![Architecture diagram of the six-step EKS Pod Identity flow in which a pod's credential request is intercepted by the node's Pod Identity Agent DaemonSet, the agent checks the Pod Identity Association that maps the service account to an IAM role, calls AssumeRoleForPodIdentity to obtain temporary credentials from AWS STS, and delivers them back to the pod.](../.gitbook/assets/en-eks-05-eks-security-4.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-4.html)
-->

Para un Pod asociado que se acaba de crear, EKS inyecta un token con la audiencia `pods.eks.amazonaws.com`, una variable de entorno con la ruta del archivo del token y un URI para las credenciales de contenedor. El SDK llama al endpoint del agente, normalmente `169.254.170.23/v1/credentials`. El agente llama a **AssumeRoleForPodIdentity en EKS Auth** y pone las credenciales devueltas a disposición del SDK. No es un interceptor transparente para todas las solicitudes de la aplicación; esta sigue llamando directamente a los servicios de AWS con sus credenciales. En [Cómo funciona EKS Pod Identity](../security/17-eks-workload-identity-migration.md#pod-identity-flow) hay un diagrama paso a paso del flujo.

Los nodos EC2 estándar compatibles usan el complemento/DaemonSet Pod Identity Agent. Auto Mode proporciona esta capacidad como parte de sus nodos administrados. Hybrid Nodes lo admite con la configuración documentada del sistema operativo, el agente y las credenciales del nodo (`spec.hybrid.enableCredentialsFile: true` en la configuración `nodeadm` del nodo y `daemonsets.hybrid.create` en el complemento del agente, con ajustes independientes para Bottlerocket; consulta [Ubicación de complementos de Hybrid Nodes y Pod Identity](../eks-hybrid-nodes/04-node-bootstrap.md#add-on-placement-and-pod-identity)); no reutilices sin más una configuración del agente para EC2 estándar. EKS Fargate no admite esta ruta del agente de Pod Identity, como tampoco la admiten los nodos Windows, Outposts ni EKS Anywhere. Verifica la compatibilidad real del entorno de cómputo y los permisos de EKS Auth y el acceso a la red del nodo.

## Rol y asociación preparados

Para una instalación estándar con agente administrado, consulta con el responsable la versión real del clúster y el catálogo de complementos compatibles. No fijes en el código la versión antigua v1.0.0 ni instales un agente duplicado sobre Auto Mode u otro agente administrado por otro responsable:

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
EKS_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.version --output text)
aws eks describe-addon-versions --addon-name eks-pod-identity-agent \
  --kubernetes-version "$EKS_VERSION" --region "$AWS_REGION" --output json
```

Prepara un rol de IAM de la misma cuenta con la [política de lectura de S3 con alcance limitado del ejemplo de IRSA](./05-eks-security-irsa-oidc.md#a-scoped-irsa-example) y la siguiente relación de confianza. Sustituye juntos los valores de cuenta y clúster. Este ejemplo depende de las etiquetas de sesión predeterminadas; si las deshabilitas, tendrás que revisar estas condiciones. Quien realiza la llamada necesita los permisos adecuados para las asociaciones y `iam:PassRole` para el rol previsto:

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

El siguiente ejemplo de asociación nueva se niega a sobrescribir una asociación existente. No crea el rol de IAM, instala el agente ni crea una cuenta de Kubernetes:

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

Una vez propagada la asociación, crea el ServiceAccount y un Job de prueba nuevo con límites. La relación de confianza del rol de IAM, el espacio de nombres, el nombre de la cuenta y el prefijo del bucket deben coincidir. Es posible que haya que recrear un Pod creado antes de la asociación para que reciba la configuración inyectada. Comprueba qué proveedor se seleccionó realmente y verifica permisos representativos; no muestres archivos de credenciales ni tokens.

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

![Diagrama de arquitectura que muestra dos espacios de nombres, cada uno con un ServiceAccount asociado a su propio rol de IAM, mientras los Pods de ambos espacios de nombres solicitan credenciales a un Pod Identity Agent y un servicio de Pod Identity compartidos antes de acceder a los servicios de AWS.](../.gitbook/assets/en-eks-05-eks-security-5.png)

[🔍 Ver el diagrama interactivo](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-5.html)

## Consideraciones sobre el uso entre cuentas y la caché

El rol de la asociación debe pertenecer a la cuenta del clúster de EKS. Se puede usar un rol de IAM de destino opcional de otra cuenta; Pod Identity encadena el rol de la misma cuenta con ese rol de destino, con la confianza y los permisos para asumir el rol configurados en ambos. Esto no permite asociar directamente cualquier rol externo como rol de la asociación.

La guía actual sobre los roles de destino documenta que las credenciales almacenadas en caché duran 6 horas si no se usa un rol de destino y 59 minutos si se usa uno. Los cambios en la asociación no reinician esa caché; recrear los Pods puede hacer que obtengan antes la nueva configuración. Comprueba en la aplicación el comportamiento real de renovación y revocación. La opción más reciente de política de sesión de la asociación requiere que las etiquetas de sesión estén deshabilitadas y restringe el rol de destino cuando se configura uno; no la combines sin revisar con condiciones de confianza que requieran esas etiquetas.

## Procedimiento de migración de IRSA a Pod Identity

Sigue el [Orden de migración para clústeres de producción](../security/17-eks-workload-identity-migration.md#migration-order-for-production-clusters) del cuaderno de trabajo para conocer el orden paso a paso y los comandos de canary, y consulta su [demostración en vivo](../security/17-eks-workload-identity-migration.md#live-demo) para ver una migración medida de tres copias de una aplicación. Esta página conserva solo los aspectos que hay que observar antes de migrar.

Antes de preparar una migración, conserva la configuración existente de confianza de IRSA y del ServiceAccount. Si sustituyes la relación de confianza del rol por otra que solo incluya la entidad de servicio de Pod Identity, podrías interrumpir a los consumidores existentes cuando se renueven sus credenciales. El siguiente procedimiento solo registra la configuración:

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

- Primero verifica la compatibilidad real del entorno de cómputo, que haya un SDK/proveedor de credenciales de contenedor compatible, que esté disponible el agente de Pod Identity o una capacidad integrada, y que los permisos del rol de IAM estén preparados.
- Mediante su responsable, incorpora la declaración de confianza de Pod Identity revisada a la política de confianza existente; conserva las condiciones de emisor, sujeto y audiencia de IRSA, así como las declaraciones válidas que no estén relacionadas, hasta que se hayan migrado todos los consumidores.
- Si un ServiceAccount tiene tanto una anotación de IRSA como una asociación, EKS inyecta solo las variables de Pod Identity en los **Pods nuevos**, no las de IRSA. Los Pods en ejecución conservan sus variables de IRSA hasta que se recrean; por ello, realiza el cambio con un despliegue controlado y elimina la anotación que ya no se use después. Como una asociación en el ServiceAccount de producción cambia todos los Pods nuevos que lo usan, valida primero con un canary en un ServiceAccount aparte y no elimines la anotación de IRSA de producción ni reinicies el Deployment de producción antes de hacerlo.
- Un resultado correcto de `get-caller-identity` que muestre el mismo rol de IAM no basta para distinguir IRSA de Pod Identity. Sin mostrar tokens ni valores secretos, comprueba los nombres de las variables de entorno inyectadas en el Pod nuevo y el acceso previsto a AWS; además, asegúrate de que no se siga usando un proveedor anterior en la cadena del SDK, como las credenciales explícitas.
- Mantén una ruta de reversión probada para la configuración de la carga de trabajo. Elimina la confianza de IRSA antigua solo después de inventariar a todos los consumidores que queden y verificar que la migración se completó.

## Referencias

- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Cómo funciona Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [Complementos de Hybrid Nodes y Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)
- [Migrar los permisos IAM de los nodos de EKS a IRSA y Pod Identity](../security/17-eks-workload-identity-migration.md)

## Pasos siguientes

- Anterior: [IRSA y el proveedor OIDC](./05-eks-security-irsa-oidc.md)
- Siguiente: [Seguridad de Amazon EKS: control de acceso al endpoint del clúster](./05-eks-security.md#cluster-endpoint-access-control)
- Relacionado: [Autenticación de acceso al clúster de EKS: IAM y entradas de acceso](./05-eks-security-cluster-access.md)
- Volver a la descripción general: [Seguridad de Amazon EKS](./05-eks-security.md)

## Cuestionario

Para poner a prueba lo aprendido en este capítulo, prueba el [cuestionario del tema](../quizzes/eks/05-eks-security-pod-identity-quiz.md).
