# Identidad de cargas de trabajo de EKS: emisión, control de acceso y autenticación de API externas

> **Serie re:Invent 2026 · Partes 6 y 7**\
> **Estado**: IAM agent y la identidad de cargas de trabajo (IAM for agents en la documentación de EKS) están en **vista previa** a diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Cuando muchos Pods comparten un rol de IAM, el rol por sí solo no identifica quién realiza la llamada. Una identidad de carga de trabajo añade un nombre con formato [SPIFFE](https://spiffe.io/) a la sesión del rol, y ese mismo nombre autentica ante API fuera de AWS. Esta página resume la emisión, las políticas, el registro, la verificación de tokens y la revocación a partir de la documentación pública de AWS. No contiene mediciones de la vista previa; consulta los documentos enlazados antes de aplicar nada.

## 1. División entre rol e identidad

| Pregunta | La responde |
|---|---|
| **Qué** puede hacer la carga de trabajo en AWS | Rol de IAM ([EKS Pod Identity](../eks/05-eks-security-pod-identity.md) o [IRSA](../eks/05-eks-security-irsa-oidc.md)) |
| **Quién** realiza esa acción como carga de trabajo | Identidad de carga de trabajo (SPIFFE ID) |

Habilitar una identidad deja intacta la asociación de Pod Identity existente, que sigue proporcionando credenciales de AWS como antes. Dentro de AWS, las [etiquetas de sesión](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html), como `kubernetes-namespace` y `kubernetes-pod-name`, ya funcionan mediante `aws:PrincipalTag/…`. Lo que añade la identidad es un único nombre que se usa tanto dentro como fuera de AWS.

| Recurso | Función |
|---|---|
| proveedor | Emisor y límite de confianza; determina el dominio de confianza al inicio del nombre |
| plantilla | Regla que crea un nombre a partir de hechos verificados |
| política de atestación | Define qué servicio de AWS puede dar fe de qué hechos. Sin ella, no se emite nada |

## 2. Secuencia de emisión

```mermaid
sequenceDiagram
    participant Pod
    participant EKS
    participant STS
    participant Agent as Pod Identity Agent
    participant S as AWS service / external API
    EKS->>EKS: verify ServiceAccount token, collect Pod facts
    EKS->>STS: facts + template
    STS->>STS: evaluate attestation policy, build name
    STS-->>EKS: role session carrying the name
    EKS-->>Agent: credentials
    Agent-->>Pod: used by the SDK unchanged
    Pod->>S: call (SigV4 or JWT-SVID / X.509-SVID)
```

EKS verifica el nombre y el ARN del clúster, el espacio de nombres, la ServiceAccount, el nombre y el UID del Pod, y el nombre del nodo. La imagen del contenedor no se incluye, así que no se puede emitir una identidad solo para una imagen específica.

### Granularidad del nombre

La ruta de plantilla predeterminada en la consola de EKS es por ServiceAccount.

```text
{aws:RequestedRegion}/eks/{ClusterName}/ns/{Namespace}/sa/{ServiceAccount}
```

Los Pods de una ServiceAccount reciben la misma identidad, así que asigna a cada carga de trabajo su propia ServiceAccount. Para distinguirlos por nombre de Pod, UID o nodo, crea una plantilla personalizada con claves como `{aws:WorkloadAttestation/aws/eks/PodName}` mediante la consola de IAM, la CLI o CloudFormation. El nombre de un Pod de un Deployment cambia al reemplazarlo, al igual que su UID, lo que invalida las políticas que enumeran un Pod específico; por eso, las plantillas basadas en el **nombre** del Pod son adecuadas para StatefulSets cuyos nombres persisten (el UID sí cambia al recrearlos). Para un proveedor compartido por una organización, la cuenta se [añade al principio de la ruta](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-templates.html). Si falta en el nombre la cuenta, la Región o el clúster, distintas cargas de trabajo comparten un mismo nombre y sus permisos. La ruta de una plantilla no se puede cambiar después de crearla.

El dominio de confianza se define al crear el proveedor (de forma predeterminada o introduciéndolo) y [no se puede cambiar](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-manage-providers.html#wi-mp-scheme-domain). El ejemplo de EKS y el ejemplo de introducción de IAM muestran valores distintos, así que usa el valor `WorkloadIdentityDomain` de tu proveedor en las políticas.

```bash
aws iam get-workload-identity-provider \
  --workload-identity-provider-arn arn:aws:iam::111122223333:workload-identity-provider/payments-prod
```

## 3. Selección de cargas de trabajo en una política de recursos

| Clave de condición | Valor |
|---|---|
| `aws:OriginIdentity/Subject` | El SPIFFE ID de la carga de trabajo |
| `aws:OriginIdentity/Issuer` | ARN del proveedor emisor |

Los nombres solo son únicos dentro de un proveedor, así que [comprueba ambas claves](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html). Una identidad de carga de trabajo no es un principal de IAM; inclúyela en `Condition`, no en `Principal`.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCheckoutWorkload",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*",
    "Condition": {
      "StringEquals": {
        "aws:PrincipalAccount": "111122223333",
        "aws:OriginIdentity/Subject": "spiffe://payments-prod.111122223333.aws.internal/us-west-2/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
        "aws:OriginIdentity/Issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
      }
    }
  }]
}
```

- Sin `aws:PrincipalAccount`, S3 Block Public Access considera pública una política con `"Principal": "*"` y la rechaza.
- Este `Allow` por sí solo no restringe a quienes pueden leer. Dentro de una misma cuenta, basta con que lo permita [una política de identidad o una política de recursos](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html). Para limitar las lecturas a esta ServiceAccount, elimina las demás concesiones o añade un `Deny` explícito.
- El [ejemplo documentado de Deny basado en una ruta](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html#wi-ca-rb-deny) utiliza condiciones `Null`, por lo que no se aplica a sesiones sin identidad, y su alcance es una ruta, no una ServiceAccount.

## 4. Registros de CloudTrail

El nombre [aparece](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html) en `userIdentity.onBehalfOf` del evento `AssumeRole` y de los eventos que esa sesión realiza contra servicios de AWS.

El ejemplo de CloudTrail que aparece a continuación utiliza un dominio de proveedor y una Región distintos de los de la política de la sección 3. Los valores de tu política deben coincidir exactamente con `subject` e `issuer` de tus propios eventos.

```json
"onBehalfOf": {
  "workloadIdentityTemplateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
  "subject": "spiffe://111122223333.aws.internal/us-east-1/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
  "subjectType": "workload",
  "issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
}
```

- Los eventos de datos, como `GetObject` de S3, no aparecen en Event history; necesitas un trail.
- Event history no tiene filtro `onBehalfOf`; envía el trail a CloudWatch Logs y consulta los datos con Logs Insights.
- Cuando varios Pods comparten una identidad, consulta también el ARN de sesión del rol (en EKS incluye el nombre del Pod).
- Relaciona los eventos sin `onBehalfOf` con el evento `AssumeRole` mediante el ID de clave de acceso.

## 5. Autenticación en API fuera de AWS: JWT-SVID

| | Clave de API en un Secret | JWT-SVID |
|---|---|---|
| Lo que recibe el Pod | La propia clave | Un token firmado que se emite a petición |
| Almacenado en el clúster | Secret (legible para cualquiera que pueda crear Pods en el [espacio de nombres](https://kubernetes.io/docs/concepts/configuration/secret/)) | No hay ninguna clave estática |
| Vigencia | La establece el servicio emisor | 60–3.600 segundos |
| Lo que comprueba la contraparte | Coincidencia de la clave | `sub` (carga de trabajo) y `aud` (audiencia) |

Un JWT-SVID es un [token de portador](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/) que cualquiera que lo tenga puede reutilizar. Mantén su vigencia corta, usa un solo `aud` y envíalo mediante TLS.

### Dos formas de obtener un token

| | AWS SDK (`GetWebIdentityToken` de STS) | Pod Identity Agent (SPIFFE Workload API) |
|---|---|---|
| Solicitudes repetidas | Un nuevo `jti` cada vez | Token en caché por `aud` |
| Vigencia | 60–3.600 s, [300 s de forma predeterminada](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetWebIdentityToken.html) | 1 hora fija |
| Firma | RS256 o ES384 | RS256 |
| Adecuado para | Servicios que aceptan un token una sola vez (la documentación de EKS menciona Okta) | Destinos compatibles con SPIFFE |

La caché del Agent no se puede deshabilitar, así que un servicio que exija un `iat` reciente puede rechazar un token almacenado en caché.

```bash
aws sts get-web-identity-token \
  --token-type JWT_SVID \
  --signing-algorithm RS256 \
  --audience https://api.example.com \
  --duration-seconds 900
```

Requisitos: un solo `aud`; `sts:GetTrustBundles` en el rol del Pod y el rol del nodo; `sts:GetWebIdentityToken` en el rol del Pod; un endpoint regional de STS; una vigencia solicitada que no supere el tiempo restante de la sesión del rol. Ejemplo de token:

```json
{
  "iss": "https://<provider-id>.workloads.tokens.sts.global.api.aws",
  "sub": "spiffe://acme.prod/111122223333/us-west-2/eks/cluster-1/ns/inference/sa/agent-worker",
  "aud": "https://api.example.com",
  "iat": 1790000000,
  "exp": 1790003600,
  "jti": "<unique id>"
}
```

El clúster y el espacio de nombres no son claims separados; están dentro de `sub`.

### Lista de verificación del verificador

El proveedor publica un [documento de descubrimiento OIDC y un JWKS](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-signing-trust-bundle.html#wi-sign-trust-bundle); la verificación no requiere credenciales de AWS. Comprueba la firma (`kid`), `iss`, `aud`, `exp` y `sub`. Una firma solo demuestra que el token se emitió; **la autorización depende de la decisión sobre `sub` y `aud`**. Durante la rotación de claves, el JWKS contiene dos claves de un mismo algoritmo. La parte que confía debe registrar previamente la URL del emisor, los valores permitidos de `sub`/`aud` y la cuenta o el rol al que se asignarán. Todavía no se admite la federación directa con los sistemas de identidad de otras nubes.

Si la contraparte solo acepta secretos de cliente OAuth o claves de API, considera usar [IAM Credential Broker](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html), que también está en vista previa. En el modo de clave de API, el Pod recibe la clave, así que no se elimina la necesidad de secretos. Si la contraparte puede aceptar JWT de AWS, la documentación recomienda la [federación de identidades saliente](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_outbound_getting_started.html) en lugar de Credential Broker. Es una función independiente y no se necesita para los JWT-SVID anteriores.

Los X.509-SVID requieren una AWS Private CA asociada y `sts:GetCertificate`. La [guía de Private CA](https://docs.aws.amazon.com/privateca/latest/userguide/PcaWorkloadIdentity.html) indica que se debe crear la CA de IAM for agents en us-east-1 y replicarla a las Regiones de las cargas de trabajo. STS ignora cualquier otro nombre de la CSR e inserta el SPIFFE ID de la sesión.

## 6. Detener la emisión y denegar el acceso

| Método | Pods nuevos | Pods en ejecución |
|---|---|---|
| Excluir en la política de atestación | Sin identidad, credenciales de AWS, JWT ni X.509 | Conservan las credenciales hasta que se renueva la sesión y siguen obteniendo JWT |
| Aplicar `Deny` a todas las acciones para esta identidad en el rol | Fallan las llamadas a AWS; sin JWT ni X.509 | Igual (no se emite nada nuevo) |
| Aplicar `Deny` solo a `sts:GetWebIdentityToken` | No se emiten JWT nuevos | Solo se bloquean los JWT nuevos; las llamadas a AWS y los certificados continúan |
| Eliminar la plantilla | Se detiene la emisión de todas sus identidades | Las sesiones no se pueden renovar; no se emiten JWT ni X.509 nuevos |
| Deshabilitar la identidad en la asociación | Sí a las credenciales de AWS, no a la identidad | Sin cambios hasta que se vuelva a crear |

- Después de un cambio en la atestación, los Pods en ejecución conservan la identidad hasta 6 horas (59 minutos cuando la asociación tiene un rol de destino). Reiniciar un Pod aplica el cambio de inmediato, pero **el Pod reiniciado tampoco obtiene credenciales de AWS**. La renovación también vuelve a evaluar la política, así que no des por sentado que los Pods que no reiniciaste conservarán el acceso a AWS después de renovarse la sesión. Para bloquear solo los JWT y conservar las llamadas a AWS, aplica `Deny` a `sts:GetWebIdentityToken`.
- **Las credenciales emitidas no se pueden revocar.** Los JWT-SVID son válidos hasta 1 hora y los X.509-SVID de EKS, 12 horas; por lo tanto, la vigencia determina el tiempo de exposición. Limítala con la condición `sts:DurationSeconds`.
- Eliminar el proveedor no es una medida de emergencia: las claves públicas permanecen durante 12 horas, no se puede restaurar y la eliminación falla mientras existan plantillas.
- La documentación indica que los tres primeros métodos suelen surtir efecto en un minuto (para cambios de atestación, en el caso de los Pods nuevos).
- En un rol compartido, condiciona el `Deny` a `aws:OriginIdentity/Subject` y `aws:OriginIdentity/Issuer`. Un `Deny` sin condiciones bloquea todas las cargas de trabajo que usan ese rol.

## 7. Habilitación y permisos

Requisitos previos ([guía de EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-wi-enabling.html)):

- Complemento Pod Identity Agent `v1.5.0-eksbuild.3` o posterior (en Auto Mode: AMI del 18 de noviembre de 2026)
- AMI optimizada para EKS basada en AL2023 o Bottlerocket (no Amazon Linux 2), `sts:GetTrustBundles` en el rol del nodo
- Límite de saltos de IMDS de 1; reinicia los Pods después de cambiar las asociaciones
- No admitidos: Istio ambient, Nitro Sandbox, rol entre cuentas mediante esta ruta
- Regiones admitidas: regiones comerciales, excepto Baréin y EAU
- Sin costo adicional durante la vista previa (X.509 genera cargos de Private CA)

```bash
aws eks update-pod-identity-association \
  --cluster-name prod-cluster-1 \
  --association-id <association-id> \
  --workload-identity-config '{
    "enabled": true,
    "templateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
    "providerArn": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
  }'
```

| Cuándo | Permisos necesarios |
|---|---|
| Crear o actualizar la asociación | `eks:CreatePodIdentityAssociation`, `eks:UpdatePodIdentityAssociation`, `iam:PassRole`, `iam:GetRole` |
| Especificar una plantilla | `iam:PassWorkloadIdentityTemplate` (`iam:PassedToService`=`pods.eks.amazonaws.com`), acceso de lectura a la plantilla, su política de atestación y el proveedor |
| Emisión | La política de atestación permite `sts:IssueWorkloadIdentityContext` a `pods.eks.amazonaws.com` |

Los documentos discrepan sobre la política de confianza del rol: la [guía de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html) dice que no se necesita ningún cambio, mientras que la [referencia de la API de EKS](https://docs.aws.amazon.com/eks/latest/APIReference/API_UpdatePodIdentityAssociation.html) dice que se debe permitir `sts:SetContext`. Verifícalo primero en un clúster de prueba.

## 8. Límites de la protección

La atestación **demuestra el origen solo en el momento de la emisión**, no que nadie más tenga las credenciales emitidas. Cualquiera que obtenga el token de ServiceAccount del Pod también puede obtener su identidad. Restringe conjuntamente la creación de `serviceaccounts/token`, el acceso a los nodos y los Pods `hostNetwork`. No registres tokens sin procesar, que siguen siendo válidos hasta que caducan; usa `jti` para el seguimiento.

## Referencias

- Artículos de origen (en coreano): [Identidad de carga de trabajo por Pod](https://blog.atomai.click/eks-pod-workload-identity/), [Llamar a API externas sin secretos](https://blog.atomai.click/eks-secretless-external-api/)
- [IAM: identidad de agentes y cargas de trabajo (vista previa)](https://docs.aws.amazon.com/IAM/latest/UserGuide/agent-workload-identity.html) · [Guía de EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-identity-workload-identity.html) · [SPIFFE JWT-SVID](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)
- [SPIFFE/SPIRE](./12-spiffe-spire.md) · [Migración de IRSA y Pod Identity](./17-eks-workload-identity-migration.md) · [Cuestionario](../quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
