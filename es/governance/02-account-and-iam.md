# Estructura de cuentas y límites de IAM

> **Última actualización**: 19 de diciembre de 2026

## 1. Segmentación de cuentas: ¿cuál debería ser el criterio?

Los criterios más habituales para dividir las cuentas son el equipo, la marca, el dominio y el entorno (producción/no producción). Sin embargo, **una cuenta debe evaluarse según los requisitos de seguridad, las cuotas de servicio, los costos/la titularidad y el ciclo de vida que comparten las cargas de trabajo relacionadas, no según el nombre del equipo.** Los equipos cambian con frecuencia debido a reorganizaciones, mientras que los dominios (capacidades de negocio) son candidatos relativamente estables para constituir cuentas.

| Opción | Configuración | Ventajas | Desventajas |
|---|---|---|---|
| Dominio × entorno | Una cuenta de producción/no producción separada por dominio | Es fácil asociar los costos, las cuotas, los permisos y la titularidad a un dominio | Incluso los dominios pequeños tienen costos fijos, y la reorganización de un dominio se convierte directamente en una migración |
| Marca × entorno | Cuentas por marca y entorno, con varios dominios dentro de cada una | Permite gestionar los costos, las cuotas, los permisos, la separación y las transferencias a nivel de marca mediante los límites de las cuentas | La titularidad de las funciones compartidas que usan varias marcas se vuelve ambigua. Los cambios en el ciclo de vida de una marca desencadenan directamente una reorganización de las cuentas |
| Un número reducido de cuentas centrales de cargas de trabajo | Cargas de trabajo de varios dominios/equipos ubicadas juntas en unas pocas cuentas compartidas | Operaciones iniciales sencillas y facilidad para incorporar cargas de trabajo pequeñas | Aumentan las cuotas, los permisos y el radio de impacto, y luego resulta difícil dividirlas |
| **Cartera híbrida** | Las cargas de trabajo pequeñas se ubican en cuentas compartidas; las que tienen límites estrictos de dominio, regulación o cuota reciben cuentas dedicadas | Combina cuentas compartidas, por dominio y dedicadas según los requisitos | Si los criterios de evaluación son poco sólidos, las excepciones aumentan rápidamente |

En la práctica, el patrón habitual es empezar con una cartera híbrida y decidir cada vez, mediante una matriz de decisión reproducible, entre una cuenta compartida o una dedicada (consulta [Marco de decisión](./06-decision-framework-and-poc.md) para ver cómo diseñar esa matriz).

Trata la marca como metadato si solo se necesita separar los costos, y conviértela en un eje para las cuentas únicamente cuando haya un límite sólido: requisitos regulatorios, cuotas independientes, permisos o la posibilidad de una escisión. Una carga de trabajo que agrega datos de varios dominios y los ofrece mediante una API puede ser candidata a tener su propia cuenta de cargas de trabajo si cuenta con un SLO, una cuota, acceso a los datos y un ciclo de vida independientes. **Una cuenta separada no implica necesariamente un clúster de EKS separado.**

> **Planificación de escisiones**: Se admite compartir subredes dentro de una misma organización. Prepara una migración de red independiente antes de salir. Los recursos existentes pueden seguir funcionando después de dejar de compartir las subredes, pero la creación de recursos nuevos y el reemplazo o escalado de servicios administrados pueden verse afectados. Dejar de compartirlas no elimina ni detiene de inmediato todos los recursos.

## 2. Relación entre las cuentas y el entorno de ejecución de EKS

Una vez decidida la segmentación de cuentas, debes decidir en qué cuenta se ejecutará el clúster de EKS que alojará tus cargas de trabajo de Kubernetes.

| Opción | Configuración | Ventajas | Desventajas |
|---|---|---|---|
| EKS dedicado por cuenta de cargas de trabajo | Cada cuenta de cargas de trabajo tiene su propio clúster de EKS | La titularidad de la cuenta y del entorno de ejecución, así como el radio de impacto, están alineados | Incluso las cargas de trabajo pequeñas necesitan un clúster, lo que aumenta la cantidad de clústeres que hay que gestionar y la capacidad inactiva |
| **Cuenta de cargas de trabajo + cuenta de clúster compartido** | Los recursos como Lambda/SQS/DB residen en cada cuenta de cargas de trabajo, mientras que las cargas de trabajo de Kubernetes se ejecutan en EKS compartido en una cuenta de clúster separada | Los límites entre cuentas y la cantidad de clústeres de EKS que hay que gestionar pueden decidirse de forma independiente | La identidad entre cuentas, la red y la titularidad del clúster se vuelven más complejas |

En el segundo patrón, distingue los roles de IAM de la cuenta de clúster del acceso a los datos de otra cuenta. Con una VPC compartida, el participante que crea EKS es la **cuenta de clúster**, que puede ser distinta de la cuenta de cargas de trabajo que solo tiene una base de datos o una cola. Elige según corresponda el encadenamiento de roles de destino de Pod Identity, las políticas de recursos de servicio o IRSA.

### Cuotas relacionadas con EKS: dónde hay margen y dónde realmente se alcanza el límite

| Cuota | Valor predeterminado | Ajustable |
|---|---|---|
| Clústeres / región | 100 | Sí |
| Grupos de nodos administrados / clúster | 30 | Sí |
| Nodos / grupo de nodos | 450 | Sí |
| Grupos de seguridad del plano de control / clúster | 4 | No |
| CIDR permitidos para acceder al endpoint público / clúster | 40 | No |
| **Entradas de acceso / clúster** | **3,000** | **No** |

La mayoría de las cuotas de EKS tienen margen, pero el **límite de 3,000 entradas de acceso por clúster (no ajustable)** es un techo real que se alcanza rápidamente si se crean roles individuales de CI/CD para cada carga de trabajo × entorno en decenas de equipos. Recomendamos consolidar las rutas de acceso en Permission Sets o roles a nivel de equipo, y agrupar las entradas de acceso por tipo de principal.

Treinta grupos de nodos administrados es un valor predeterminado ajustable, no un límite fijo de 30 inquilinos. Karpenter NodePools y las taints/tolerations controlan la ubicación y, por sí solos, no constituyen límites de seguridad sólidos. Evalúa conjuntamente las cuotas aplicadas, los permisos, los kernels compartidos y los privilegios de los agentes de nodo.

## 3. Acceso humano a AWS (IAM para la fuerza laboral)

| Opción | Configuración | Ventajas | Desventajas |
|---|---|---|---|
| **Identity Center + RBAC** | Los usuarios inician sesión mediante Identity Center y acceden a las cuentas mediante Permission Sets basados en roles | Credenciales temporales, revocación/auditoría centralizadas | Los Permission Sets pueden multiplicarse al combinar equipo × dominio × entorno |
| RBAC + ABAC limitado | Restringe aún más el alcance de los recursos mediante etiquetas, dentro del techo de permisos por rol de RBAC | Combina un techo de permisos con escalabilidad | Requiere probar tanto RBAC como ABAC, y controlar quién puede asignar etiquetas |
| Enfoque centrado en ABAC | Concede permisos principalmente cuando coinciden las etiquetas del usuario y del recurso | Reduce la duplicación de políticas a medida que crecen las cuentas/cargas de trabajo | Si la autoridad para asignar etiquetas es débil, aumentan la expansión de permisos y la dificultad de depuración |

Recomendamos excluir por completo a los usuarios de IAM por cuenta del conjunto general de opciones. Resérvalos únicamente como excepción para el acceso de emergencia cuando Identity Center no esté disponible, documentando el propósito, el titular, las condiciones de uso, el almacenamiento de credenciales, las revisiones periódicas y las condiciones de eliminación.

### Los límites reales de IAM Identity Center

| Cuota | Valor predeterminado | Ajustable |
|---|---|---|
| Total de Permission Sets | 3,500 | Sí |
| Permission Sets aprovisionados por cuenta | 500 | Sí |
| Políticas administradas por Permission Set | 25; el valor predeterminado independiente de 10 para los roles de IAM debe aumentarse según sea necesario | Límite de Permission Sets: no |
| Política en línea por Permission Set | 32,768 bytes; 10,240 bytes sin espacios en blanco | No |
| **Grupos asignados a un Permission Set en una cuenta** | **100** | **No** |
| Cuentas configurables | 7,000 | Sí |
| Límite de solicitudes de la API de Identity Center | 20 TPS en total; los aumentos para operaciones de lectura se solicitan mediante el soporte | Consulta otros límites específicos de la API |

El límite de 100 grupos se aplica a una **combinación específica de Permission Set/cuenta**, no a todos los grupos de una cuenta. No sumes los grupos de distintos Permission Sets y consideres 100 como el techo de RBAC para toda la cuenta.

> **Propuesta de diseño**: Mide las asignaciones por Permission Set y la duplicación de políticas antes de comparar la simplificación de RBAC, ABAC y la separación de cuentas. Un umbral de advertencia de 50 es un umbral local opcional, no un requisito de AWS ni un detonante obligatorio para adoptar ABAC.

## 4. Acceso de cargas de trabajo (aplicaciones/automatización) a AWS

Los elementos siguientes no son opciones mutuamente excluyentes; son patrones que se combinan según el entorno de ejecución y si se necesita acceso entre cuentas.

| Método | Configuración | Adecuado para |
|---|---|---|
| Rol de entorno de ejecución | Asociar un rol de IAM a un entorno de ejecución (EC2/Lambda/ECS, etc.) | Cargas de trabajo que no son de EKS |
| **Pod Identity de EKS** | Vincular un Pod a un rol de IAM mediante una asociación de Pod Identity | Cargas de trabajo de EKS compatibles (enfoque recomendado) |
| IRSA | Tokens de cuenta de servicio de Kubernetes + un proveedor OIDC de IAM | Clústeres/cadenas de herramientas existentes que requieren compatibilidad |
| **Rol de destino entre cuentas** | El rol de origen asume un rol de la cuenta de destino | Rutas que deben ejecutarse con los permisos del rol de destino |

Permite claves de acceso estáticas solo como excepción para integraciones heredadas que no admitan roles ni federación, y documenta explícitamente el propósito, el titular, la fecha de vencimiento y la rotación.

El rol principal de la asociación de Pod Identity está en la cuenta de clúster. Al establecer `targetRoleArn` se encadenan dos roles, mientras que las políticas de recursos compatibles pueden autorizar directamente ese rol de origen. IRSA también puede federarse directamente con un proveedor OIDC/rol de la cuenta de destino. La reutilización de roles y el diseño de etiquetas de sesión/políticas determinan la cantidad de roles; «exactamente dos por carga de trabajo» no es una regla universal. Los roles de cargas de trabajo para las API de AWS se cuentan por separado de las entradas de acceso para acceder a la API de Kubernetes.

### Línea base de seguridad de las cuentas: contactos, IMDS y claves de acceso

Hay cuatro deficiencias comunes en la línea base; compruébalas en todas las cuentas (y, para IMDS, en todas las regiones utilizadas), no solo al crear una cuenta.

| Deficiencia | Cómo detectarla | Corrección y protección |
|---|---|---|
| No hay contacto alternativo de seguridad | Control `Account.1` de Security Hub CSPM (regla de AWS Config `security-account-information-provided`), o `aws account get-alternate-contact --account-id <member> --alternate-contact-type SECURITY` | Con todas las funciones y el acceso de confianza para AWS Account Management habilitados, la cuenta de administración o de administrador delegado configura los contactos de las cuentas miembro: `aws account put-alternate-contact --account-id <member> --alternate-contact-type SECURITY ...`. La cuenta de administración no puede indicar su propio ID; configúralo en esa cuenta sin `--account-id`. Usa una lista de distribución supervisada |
| Eventos de seguridad sin titular | Enumera quién lee el correo electrónico raíz, el contacto de seguridad, los eventos de abuso de AWS Health y los casos de Security Incident Response | Dirige los eventos `aws.health` con el tipo de detalle `AWS Health Abuse Event` mediante EventBridge a una cola o canal con un titular; la vista organizativa de Health proporciona a la cuenta de administración o de administrador delegado un único flujo para todas las cuentas. Security Incident Response envía por correo electrónico notificaciones de casos a los miembros de su equipo de respuesta a incidentes y emite eventos `aws.security-ir` |
| Instancias que todavía permiten IMDSv1 | Métrica `ImdsV1Enabled` o `describe-instances --filters Name=metadata-options.http-tokens,Values=optional`; `MetadataNoToken` cuenta las llamadas reales a IMDSv1 | Actualiza el software hasta que `MetadataNoToken` se mantenga en cero y, luego, ejecuta `modify-instance-metadata-options --http-tokens required`. Para los nuevos lanzamientos, configura `aws ec2 modify-instance-metadata-defaults --http-tokens required` en cada región, añade `--http-tokens-enforced enabled`, registra las AMI con `--imds-support v2.0` y aplica la configuración en toda la organización mediante una política declarativa de EC2 (`instance_metadata_defaults`) o una SCP sobre `ec2:MetadataHttpTokens` |
| Claves de acceso de usuarios de IAM sin usar o sin rotar | Informe de credenciales de IAM, `aws iam get-access-key-last-used`, hallazgos de acceso sin usar de IAM Access Analyzer | Desactiva y elimina las claves sin usar. Migra a las personas a Identity Center (sección 3) y las cargas de trabajo a roles (tabla anterior); conserva solo las excepciones documentadas y rótalas |

- **Contactos**: los contactos alternativos se añaden al correo electrónico raíz, que sigue recibiendo todas las comunicaciones. El contacto de seguridad recibe avisos relacionados con la seguridad de AWS Support y de otros equipos de servicio.
- **Valores predeterminados de IMDS**: el valor predeterminado de la cuenta se aplica solo a las instancias nuevas y se puede anular durante el lanzamiento; `--http-tokens-enforced enabled` hace que fallen los lanzamientos que no cumplan los requisitos. Ninguna de estas opciones modifica las instancias existentes. No se puede revertir `imds-support v2.0` en una AMI. Una política declarativa bloquea la configuración para que los administradores de la cuenta no puedan cambiarla, y una SCP o una instrucción de política de IAM con `"Effect": "Deny"` y `"NumericLessThan": {"ec2:RoleDelivery": "2.0"}` rechaza las llamadas a la API firmadas con credenciales de rol de EC2 obtenidas mediante IMDSv1. Los ejemplos de AWS usan un límite de saltos de 2 para los hosts de contenedores; decidir si los Pods ordinarios deben acceder a las credenciales del nodo es una decisión de EKS que se aborda en el [laboratorio de identidad de cargas de trabajo, paso 6](../labs/security/17-eks-workload-identity-migration-lab.md) y [Auto Mode NodeClass](../eks-auto-mode/02-nodepool-configuration.md).
- **Claves de acceso**: el informe de credenciales es por cuenta, se vuelve a generar como máximo cada cuatro horas, cubre las dos primeras claves de acceso de cada usuario y excluye las credenciales específicas de servicio. Los hallazgos de acceso sin usar pueden ejecutarse en toda la organización desde una cuenta de administrador delegado. Well-Architected SEC02-BP05 recomienda rotar periódicamente las claves de larga duración inevitables, como máximo cada 90 días.
- **Respuesta**: asigna los roles de incidente y el runbook descritos en [Defensa en profundidad y respuesta a incidentes](../security/13-defense-in-depth-incident-response.md) antes de dirigirles eventos.

## 5. Acceso a la API de Kubernetes

| Método | Configuración | Estado |
|---|---|---|
| **Entradas de acceso de EKS** | Gestionar el acceso al clúster por principal de IAM mediante entradas de acceso, usando una política de acceso o una asignación de grupos de Kubernetes para RBAC | Enfoque recomendado |
| ConfigMap aws-auth | Gestionar la asignación de principales de IAM a identidades de Kubernetes mediante el ConfigMap `aws-auth` del clúster | Conservar solo como excepción durante la migración de clústeres heredados |

**Unión de permisos**: las concesiones de las políticas de acceso y de RBAC de Kubernetes se combinan; ninguna restringe a la otra. Registra la ruta principal de cada principal y las concesiones adicionales intencionadas, y revisa los solapamientos. Las comprobaciones automatizadas son opciones de implementación útiles, no requisitos previos para usar la API.

## Siguiente paso

Una vez definidos los límites de las cuentas y de IAM, la siguiente decisión es cuántos clústeres de EKS ejecutar y cómo lograr la disponibilidad → [Arquitectura de EKS con varias cuentas y varios clústeres](./03-eks-multi-account-multi-cluster.md)

## Referencias

- [Cuotas de IAM Identity Center](https://docs.aws.amazon.com/singlesignon/latest/userguide/limits.html)
- [ABAC de IAM Identity Center](https://docs.aws.amazon.com/singlesignon/latest/userguide/abac.html)
- [Entradas de acceso de EKS](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html)
- [Prácticas recomendadas de IAM para EKS](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [Pod Identity de EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Rol de destino de Pod Identity de EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-assign-target-role.html)
- [Roles de IAM para cuentas de servicio (IRSA)](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [Estrategia de varias cuentas de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/multi-account-strategy.html)
- [Cuotas de EKS](https://docs.aws.amazon.com/general/latest/gr/eks.html#limits_eks)
- [Requisitos de subredes compartidas de EKS](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)
- [Dejar de compartir subredes](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-sharing-share-subnet-working-with.html)
- [Patrones de políticas de recursos de EKS](https://docs.aws.amazon.com/eks/latest/best-practices/subnets.html)
- [Actualizar los contactos alternativos de tu cuenta de AWS](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-update-contact-alternate.html) (consultado el 19-12-2026)
- [API PutAlternateContact: regla `AccountId` para la cuenta de administración](https://docs.aws.amazon.com/accounts/latest/APIReference/API_PutAlternateContact.html) (consultado el 19-12-2026)
- [Controles de Security Hub CSPM para cuentas de AWS (Account.1)](https://docs.aws.amazon.com/securityhub/latest/userguide/account-controls.html) (consultado el 19-12-2026)
- [Eventos de AWS Health en EventBridge](https://docs.aws.amazon.com/eventbridge/latest/ref/events-ref-health.html) (consultado el 19-12-2026)
- [Agregación de eventos de AWS Health entre cuentas](https://docs.aws.amazon.com/health/latest/ug/aggregate-events.html) (consultado el 19-12-2026)
- [Validar la configuración de AWS Security Incident Response](https://docs.aws.amazon.com/security-ir/latest/userguide/config-validation.html) (consultado el 19-12-2026)
- [Usar eventos de AWS Security Incident Response](https://docs.aws.amazon.com/security-ir/latest/userguide/using-events.html) (consultado el 19-12-2026)
- [Transición a IMDSv2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-transition-to-version-2.html) (consultado el 19-12-2026)
- [Políticas de ejemplo de EC2: exigir credenciales de rol de IMDSv2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html) (consultado el 19-12-2026)
- [Configurar las opciones de metadatos de instancia para instancias nuevas](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html) (consultado el 19-12-2026)
- [Políticas de EC2 de AWS Organizations: metadatos de instancia](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_ec2_syntax.html) (consultado el 19-12-2026)
- [Informes de credenciales de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_getting-report.html) (consultado el 19-12-2026)
- [get-access-key-last-used](https://docs.aws.amazon.com/cli/latest/reference/iam/get-access-key-last-used.html) (consultado el 19-12-2026)
- [Hallazgos de acceso sin usar de IAM Access Analyzer](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-concepts.html) (consultado el 19-12-2026)
- [Prácticas recomendadas de seguridad de IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html) (consultado el 19-12-2026)
- [Well-Architected SEC02-BP05: auditar y rotar credenciales periódicamente](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/sec_identities_audit.html) (consultado el 19-12-2026)
