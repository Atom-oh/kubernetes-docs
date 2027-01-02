# Bloqueo del acceso de los Pod a las credenciales del nodo y revocación de sesiones

> **Serie re:Invent 2026 · Parte 28**\
> **Entorno de prueba**: Región de Seúl, EKS 1.37, AMI `1.37.4-20261220` (arm64), VPC CNI 1.23.3, complemento EKS Pod Identity Agent 1.4.1\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Un Pod que puede llegar a IMDS (`169.254.169.254`) recibe las credenciales temporales del rol IAM del nodo. Darle a la aplicación su propio rol mediante Pod Identity o IRSA solo significa que el SDK usa primero ese rol; la vía de acceso debe cerrarse por separado. Este documento explica cómo comprobar, bloquear, revocar y recuperar el acceso en tu propio clúster.

```mermaid
flowchart LR
  P[Regular Pod] -->|2 hops| N[Node network]
  H[hostNetwork Pod] -->|1 hop| N
  N --> I[IMDS 169.254.169.254]
  I --> R[Node role temporary credentials]
```

## 1. Comprobación

El siguiente comando crea un Pod temporal para la comprobación y no cambia ninguna configuración. Si aparece un ARN de rol del nodo, la vía de acceso está abierta; `Unable to locate credentials` significa que está bloqueada en ese nodo. El resultado puede variar según el nodo en el que se ejecute el Pod.

```bash
kubectl run imds-check --rm -i --restart=Never --image=public.ecr.aws/aws-cli/aws-cli:2.35.11 \
  -- sts get-caller-identity --query Arn --output text
```

Comprueba `MetadataOptions` de los nodos en ejecución **y de los futuros**: la plantilla de lanzamiento y `EC2NodeClass.spec.metadataOptions` de Karpenter. El [script de comprobación](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials) de la publicación considera que un nodo está bloqueado solo si `HttpTokens=required` y `HttpPutResponseHopLimit=1` (o si el endpoint de metadatos está desactivado). Un valor ausente se considera «desconocido», excepto en el caso de un grupo de nodos administrado de AL2023 creado sin una plantilla de lanzamiento, que se considera bloqueado según el valor predeterminado documentado.

| Cómo se creó el nodo (AL2023) | Límite de saltos predeterminado | Evidencia |
|---|---|---|
| Grupo de nodos administrado mediante la API de EKS (sin plantilla de lanzamiento o con el valor omitido) | 1 | Medido (un nodo por método) |
| Grupo de nodos administrado mediante eksctl | 2 | Medido, código fuente de eksctl |
| Plantilla de lanzamiento con una AMI personalizada | 2 | Documentación de AWS |
| Karpenter | 1 | Documentación de Karpenter |
| EKS Auto Mode | 1 (no se puede cambiar) | Documentación de AWS |

Los valores predeterminados varían según el método de creación y la AMI, así que no dependas de ellos: establece ambos valores explícitamente en la plantilla de lanzamiento.

## 2. Bloqueo

### Límite de saltos 1

```bash
aws ec2 modify-instance-metadata-options --instance-id <instance-id> \
  --http-tokens required --http-put-response-hop-limit 1
```

Para los nodos futuros, establece los mismos valores en una nueva versión de la plantilla de lanzamiento y reemplaza los nodos con `aws eks update-nodegroup-version`. Si un grupo se creó sin una plantilla de lanzamiento, tendrás que migrarlo a un grupo nuevo. Para los grupos nuevos de eksctl, establece `disablePodIMDS: true`. Establece ambos valores **a la vez**. El límite de saltos restringe la respuesta del token de IMDSv2; en la prueba, la respuesta a una solicitud GET sin token (401) llegó al Pod incluso con el límite de saltos en 1. No se midió el comportamiento en un nodo que permita IMDSv1. El límite de saltos no bloquea los Pod con `hostNetwork`.

| Configuración (se requiere IMDSv2) | Pod normal | Pod con hostNetwork |
|---|---|---|
| Límite de saltos 2 | Obtuvo credenciales en 30/30 casos | Obtuvo credenciales en 30/30 casos |
| Límite de saltos 1 | No pudo obtenerlas en 15/15 casos | **Obtuvo credenciales en 15/15 casos (no está bloqueado)** |

Antes de cambiarlo, identifica las cargas de trabajo que leen la Región o el ID de VPC desde los metadatos. AWS Load Balancer Controller, por ejemplo, requiere un límite de saltos de 2 o más, o los parámetros explícitos `--aws-region` y `--aws-vpc-id`.

### NetworkPolicy como control secundario

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata: {name: block-imds}
spec:
  tier: Admin
  priority: 10
  subject: {namespaces: {}}
  egress:
    - name: deny-imds
      action: Deny
      to:
        - networks: [169.254.169.254/32]
```

La función de políticas de red de VPC CNI debe estar habilitada, y `ClusterNetworkPolicy` requiere VPC CNI 1.21.1 o posterior. Limitaciones:

- En el modo predeterminado `standard`, 17 de 20 Pod nuevos (18 con `ClusterNetworkPolicy`) llegaron a IMDS durante aproximadamente 0,9 segundos después de iniciarse. No se midió el modo `strict`.
- Las credenciales que ya se habían obtenido siguieron funcionando después de aplicar la política (135 de 135 lecturas de S3).
- Bloquear todo `169.254.0.0/16` interrumpe Pod Identity, que usa `169.254.170.23` (9 de 9 fallos).
- Una `NetworkPolicy` estándar se limita a un espacio de nombres, y las reglas de permiso son aditivas.

## 3. Revocación: denegación según la hora de emisión del token

Bloquear la vía de acceso no invalida las credenciales ya emitidas. **Primero bloquea y luego revoca.** Si no bloqueas la vía, IMDS seguirá entregando credenciales nuevas (con el límite de saltos en 2, cinco de seis nodos las obtuvieron de nuevo en menos de cinco minutos).

> **Impacto**: Esta política corta la sesión actual de **todos los nodos** que comparten el rol. Revisa primero la sección 4 y ejecuta este procedimiento como parte de un proceso aprobado de respuesta a incidentes.

```bash
cutoff=$(date -u +%Y-%m-%dT%H:%M:%SZ)
aws iam put-role-policy --role-name <node-role> --policy-name RevokeOlderSessions \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*",
    "Condition":{"DateLessThan":{"aws:TokenIssueTime":"'$cutoff'"}}}]}'
```

IAM tiene consistencia eventual, por lo que el corte no es inmediato. Última llamada exitosa durante cuatro observaciones de 12 minutos en dos nodos:

| Llamada | Mediana | Máximo |
|---|---:|---:|
| EC2 describe | 34 s | 1 min 27 s |
| Inicio de sesión en ECR | 35 s | 4 min 37 s |
| Lectura de S3 | 9 min 41 s | 9 min 46 s |

S3 devolvió tanto denegaciones como éxitos, sin ningún éxito después de 10 minutos. No des por terminado el proceso tras un solo `AccessDenied`; sigue supervisando CloudTrail durante unos 20 minutos. Las lecturas de objetos de S3 solo aparecen si los eventos de datos están habilitados. Gestiona estos casos por separado:

- Una política de denegación no puede bloquear `sts:GetCallerIdentity`, y EKS autentica los nodos mediante esa llamada. El acceso a la API del clúster podría mantenerse hasta que caduquen las credenciales (deducido de la documentación, no medido), así que comprueba los registros de auditoría del plano de control. Están desactivados de forma predeterminada y solo existen si se habilitaron de antemano.
- Revoca las sesiones del rol de IRSA o Pod Identity que usó el Pod afectado. Las sesiones de otros roles asumidos con las credenciales robadas del nodo o con esos roles de Pod deben revocarse por separado en cada rol.
- Elimina la política solo después de que hayan caducado las credenciales antiguas y los inicios de sesión en ECR obtenidos con ellas (12 horas).

## 4. Fallos en nodos en buen estado tras la revocación y recuperación

Los nodos siguen en estado `Ready`; el fallo se manifiesta cuando se inicia un Pod nuevo (una observación en uno o dos nodos por condición).

| Función | Síntoma | Recuperación en un nodo no intervenido |
|---|---|---|
| Nueva IP del Pod | `failed to assign an IP address to container` | Unos 22 minutos |
| Pod Identity | Fallos de credenciales | Unos 60 minutos |
| Descarga de imagen | `403` | 4 h 18 min (con la misma imagen; una imagen de otro repositorio que no se había descargado antes de la revocación también devolvió `403` al finalizar la observación, a las 4 h 22 min) |
| Aplicación que usa el rol del nodo | Acceso denegado | No se recuperó antes de que terminara la observación (4 h 22 min) |

El kubelet y los agentes siguen usando credenciales almacenadas en caché. **Reiniciar un nodo (dos nodos, entre 1 y 3 minutos) o añadir un nodo nuevo permitió recuperarse de inmediato.** Volver a asociar el mismo perfil de instancia no tuvo ningún efecto, y reiniciar los Pod del sistema empeoró la situación: el agente con `imagePullPolicy: Always` entró en estado `ImagePullBackOff`.

## 5. Orden de respuesta

```mermaid
flowchart TD
  A[1. Hop limit 1 on all nodes + isolate the Pod] --> B[2. Deny by issue time, watch CloudTrail and audit logs]
  B --> C[3. Preserve nodes under investigation, replace with the new template]
  C --> D[4. Move app permissions from the node role to IRSA or Pod Identity]
```

Un rol independiente por grupo de nodos reduce el alcance de la revocación. Para migrar permisos, consulta [Migración de identidad de cargas de trabajo de EKS](./17-eks-workload-identity-migration.md). Los hallazgos de GuardDuty relacionados con la exfiltración de credenciales de instancia están dirigidos al uso desde fuera de AWS o desde otra cuenta, no al uso por parte de un Pod en el mismo nodo.

## 6. Limitaciones

No se verificaron: los nodos que permiten IMDSv1, el inicio de sesión en la API del clúster después de la revocación, los cambios en un grupo de nodos existente de eksctl, otras regiones y versiones, ni los clústeres grandes. La detección de GuardDuty, el modo `strict` y los valores predeterminados de las AMI personalizadas, Karpenter y Auto Mode se basan en la documentación. La prueba se realizó en un clúster propio con datos ficticios, y las credenciales nunca se trasladaron fuera de los nodos.

## Referencias

- [Bloqueo y revocación de los permisos del nodo obtenidos por un Pod (en coreano)](https://blog.atomai.click/pod-node-credentials/) · [scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)
- [Opciones de metadatos de instancias de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [Prácticas recomendadas de identidad y acceso de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [Políticas de red de VPC CNI](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Revocación de credenciales temporales de roles de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

[Cuestionario](../quizzes/security/30-node-credential-exposure-response-quiz.md)
