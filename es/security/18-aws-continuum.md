# AWS Continuum: gestión validada de exposiciones para equipos de EKS

> **Base de la revisión**: Guía del usuario de AWS Continuum, referencias de AWS Continuum API y AWS CLI, Guía del usuario de AWS Security Agent, páginas del producto, preguntas frecuentes y precios de AWS Continuum, publicación de lanzamiento de AWS News Blog sobre vulnerabilidades de código y publicaciones de AWS What's New del 17 de junio al 1 de diciembre de 2026. No se utilizaron artículos de prensa.
> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: Solo ejercicio de escritorio. Este capítulo no crea ningún entorno de Continuum, recolector, integración, prueba de penetración, rol de IAM, entrada de acceso de EKS, balanceador de carga ni grupo de seguridad, y no envía tráfico a ningún sistema. Los comandos y manifiestos citados a continuación son solo para lectura.
> **Estado de verificación**: Las páginas enumeradas en Referencias se leyeron por completo o en las secciones citadas el 15 de diciembre de 2026 (las páginas extensas, como la guía de canalización de CI/CD y la página de incorporación a EKS, se leyeron parcialmente), y la disponibilidad por Región se comprobó en el catálogo de servicios regionales de la API de AWS (las API de código de Continuum aparecen en `us-east-1`; las API de AWS Security Agent, incluida `ResumePentestJob`, aparecen en `ap-northeast-2`). **No verificado**: si existe un ajuste de configuración para el modo Enforce en vulnerabilidades de código (la referencia de la API no tiene ninguno; consulta la [sección 1](#what-is-continuum)); si un recolector puede proporcionar contexto de AWS para cargas de trabajo en una Región donde no se ofrece la funcionalidad de vulnerabilidades de código; cómo Continuum for agents detecta agentes en EKS; las Regiones de las imágenes de contenedor de ejecución y de la integración OpenAI Daybreak; cuántas unidades de inferencia consume la evaluación de un paquete. No se implementó ni midió nada.

AWS Continuum es un servicio de seguridad que detecta, prioriza, valida y corrige exposiciones. No sustituye a los detectores que ya ejecutas. Toma sus hallazgos y los resultados de sus propios análisis, comprueba cuáles son explotables en tu entorno, los clasifica según su impacto empresarial y propone una corrección. Este capítulo explica el modelo del servicio, registra qué está disponible de forma general y dónde al 15 de diciembre de 2026, y muestra cómo encajan las partes que interactúan con una plataforma de EKS con el resto de este curso: [seguridad de imágenes](./07-image-security.md), [seguridad en tiempo de ejecución](./08-runtime-security.md), [defensa en profundidad y respuesta a incidentes](./13-defense-in-depth-incident-response.md) e [identidad de cargas de trabajo](./17-eks-workload-identity-migration.md).

## 1. Qué es Continuum y cómo está organizado {#what-is-continuum}

AWS anunció Continuum el [17 de junio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/), con vulnerabilidades de código en versión preliminar de acceso restringido. En el mismo anuncio, las pruebas de penetración de AWS Security Agent y el análisis de código pasaron a llamarse Continuum penetration testing y Continuum code scanning (versión preliminar), y el modelado de amenazas comenzó en versión preliminar. La [guía del usuario](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html) describe ahora tres funcionalidades documentadas (vulnerabilidades de código, cadena de suministro de software en versión preliminar y pruebas de penetración), y la [página del producto](https://aws.amazon.com/continuum/) añade agentes, amenazas y una aplicación web, todo en versión preliminar.

Para las vulnerabilidades de código, la [referencia de API y CLI](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html) define seis recursos:

| Término | Significado en Continuum | Concepto más parecido en este curso |
| --- | --- | --- |
| Environment | Unidad de análisis: las fuentes de código que seleccionas, una política operativa que rige el análisis y la creación de parches, y el estado del trabajo de Continuum | Un límite de aplicación con ámbito definido, como un espacio de nombres junto con sus repositorios |
| Integration | Conexión a un proveedor de origen. La guía del usuario enumera GitHub, GitLab y Amazon S3 | Una credencial de lectura para un repositorio |
| Collector | Registra AWS Config en tu cuenta y reenvía el estado de la infraestructura a los entornos asociados | Un flujo de inventario, comparable a lo que lee Security Hub |
| Scan | Compila el origen seleccionado y lo analiza | Un análisis de seguridad de CI |
| Finding | Una vulnerabilidad notificada que Continuum valida para determinar si es explotable | Un resultado de un analizador |
| Issue | Un hallazgo confirmado que se convierte en un elemento de trabajo con gravedad, evidencia de validación y parches | Un ticket con pruebas adjuntas |

Las pruebas de penetración utilizan sus propios recursos. En la consola de AWS Security Agent, una prueba pertenece a un espacio de agente; en la consola de Continuum, pertenece a un entorno. Cada consola mantiene sus propios datos, así que [gestiona las pruebas de una aplicación en una sola consola](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html).

La palabra «modo» aparece en cuatro contextos no relacionados. Mantenlos separados al redactar un procedimiento operativo:

| Dónde | Modos | Qué dice la fuente |
| --- | --- | --- |
| Vulnerabilidades de código | Learn y luego Enforce | El [anuncio del 22 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) dice que Continuum empieza en modo Learn, proponiendo correcciones que tú apruebas, y que cambias al modo Enforce cuando confías en su precisión. La [publicación de lanzamiento](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) publicada el mismo día dice que toda corrección requiere aprobación humana y que la posibilidad de elegir acciones autónomas llegará «en el futuro». La [referencia de `update-environment`](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html) expone `patchCreationPolicy` (`ENABLED` o `DISABLED`), `focusMode`, `issueBudget` y una lista de redes permitidas, pero no un ajuste de Enforce. Considera Enforce como anunciado, no como configurable |
| Amenazas (versión preliminar de acceso restringido) | Modo de aprendizaje y modo Enforce para cada tipo de respuesta | Cada tipo de respuesta empieza en modo de aprendizaje, con aprobación humana para cada acción ([anuncio del 1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)) |
| Cadena de suministro de software (versión preliminar) | `AUDIT` o `ENFORCE` para cada regla | `AUDIT` informa lo que se bloquearía sin bloquearlo. La línea base de paquetes maliciosos siempre se ejecuta en `ENFORCE` ([conceptos](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)) |
| Reglas opcionales de detección de amenazas de GuardDuty para Runtime Monitoring (Custom Detection Rules; no Continuum) | Simulación o en vivo | Se trata en el [capítulo 13](./13-defense-in-depth-incident-response.md#detection-evidence) |

## 2. Estado de las funcionalidades y Regiones {#capability-status}

Estado al 15 de diciembre de 2026. «No se menciona» significa que el anuncio o la guía del usuario enumera Regiones y Asia Pacific (Seoul) no está entre ellas.

| Funcionalidad | Estado y fechas | Regiones | Asia Pacific (Seoul) |
| --- | --- | --- | --- |
| Pruebas de penetración bajo demanda (antes AWS Security Agent) | Disponibilidad general. Seis Regiones más el [30 de septiembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/). Nueva experiencia de consola de Continuum el [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/) | 15 Regiones a través de la consola y la API de AWS Security Agent ([lista](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). La experiencia de la consola de Continuum: US East (N. Virginia) y US West (Oregon) | **Disponible** solo a través de la consola y la API de AWS Security Agent |
| Pruebas de penetración continuas desde CI/CD | Versión preliminar pública el [5 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/); disponibilidad general el 1 de diciembre de 2026 | Las 15 Regiones de pruebas de penetración | **Disponible** en la consola de AWS Security Agent. La [página comparativa](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html) indica que no está disponible en la consola de Continuum |
| Modelado de amenazas (STRIDE) | Versión preliminar el 17 de junio de 2026; disponibilidad general el 1 de diciembre de 2026 | Las 15 Regiones de pruebas de penetración | **Disponible** a través de la consola y la API de AWS Security Agent |
| Pausar y reanudar una ejecución de prueba | [19 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/) | Todas las Regiones de pruebas de penetración | **Disponible** en la aplicación web de AWS Security Agent y mediante las API `StopPentestJob` y `ResumePentestJob`; no en la consola de Continuum. La guía del usuario distingue **Pause run**, que se puede reanudar, de **Stop run**, que no se puede reanudar |
| Estimación de horas de tarea antes de una ejecución | [20 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/) | Todas las Regiones de pruebas de penetración | **Disponible** solo en la consola de AWS Security Agent |
| Vulnerabilidades de código | Versión preliminar de acceso restringido el 17 de junio de 2026; [disponibilidad general el 22 de octubre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | US East (N. Virginia) y US West (Oregon), según la [publicación de lanzamiento](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | **No disponible** (las API de código de Continuum no aparecen en `ap-northeast-2`) |
| Análisis de código (antes AWS Security Agent code scanning) | Versión preliminar, 17 de junio de 2026 | La página comparativa indica que la revisión de código está en versión preliminar en la consola de AWS Security Agent y que no está disponible en la consola de Continuum | No se indica en el anuncio; las API de revisión de código de AWS Security Agent aparecen en `ap-northeast-2` |
| Vulnerabilidades de código con OpenAI Daybreak | [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/) | El anuncio remite a la tabla de Regiones de AWS | No se indica |
| Cadena de suministro de software: bloqueo de paquetes | Versión preliminar pública el [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt) | No se menciona |
| Cadena de suministro de software: imágenes de contenedor de ejecución con diseño seguro | Versión preliminar de acceso restringido el 1 de diciembre de 2026 | No se indica en el anuncio | No se indica |
| Agentes | Versión preliminar de acceso restringido el [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt), Europe (Ireland) | No se menciona |
| Amenazas | Versión preliminar de acceso restringido el [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt) | No se menciona |
| Aplicación web | Versión preliminar de acceso restringido el [1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt), Europe (Ireland) | No se menciona |

La publicación del 30 de septiembre nombra las nuevas Regiones de forma incoherente (por ejemplo, en un párrafo dice «US East (Columbus)» y en el siguiente «US East (Ohio)»). Usa la lista de Regiones de la [página de resiliencia de AWS Security Agent](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html), que incluye `ap-northeast-2`.

Una versión preliminar de acceso restringido significa que hay que solicitar acceso en la [página de versiones preliminares de Continuum](https://pages.awscloud.com/continuum-Preview.html); AWS decide quién obtiene acceso. No planifiques controles de producción basándote en una funcionalidad en versión preliminar de acceso restringido.

Precios, según la [página de precios](https://aws.amazon.com/continuum/pricing/) consultada el 15 de diciembre de 2026 (USD): las pruebas de penetración cuestan $50 por hora de tarea, con medición por segundo, y la misma tarifa se aplica a las pruebas continuas y al modelado de amenazas. Las horas de tarea se suman en las tareas paralelas, por lo que suelen superar la duración de reloj. Las vulnerabilidades de código tienen un cargo mensual por contexto según las líneas de código protegidas ($200 por millón para los primeros 10 millones), más una tarifa de inferencia de $10 por unidad de inferencia de Continuum. El bloqueo de la cadena de suministro se factura por evaluación de paquete, en las mismas unidades de inferencia. La página también indica una prueba gratuita de 2 meses para nuevos clientes de pruebas de penetración (hasta 400 horas de tarea por mes de prueba) y una prueba gratuita de 30 días por cuenta para la cadena de suministro. Consulta la página antes de preparar el presupuesto.

## 3. Dónde interactúa Continuum con una plataforma de EKS {#eks-integration}

### 3.1 Contexto de AWS: el recolector y la conexión de solo lectura a EKS

Continuum clasifica un hallazgo según aquello a lo que podría llegar un atacante a partir de este, por lo que necesita información de tu infraestructura. Habilitas un [recolector](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html) en la cuenta y la Región donde se ejecuta el código (la [cuota](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html) es de un recolector por cuenta y por Región). Recopila recursos de AWS Config, incluidos clústeres de EKS, perfiles de Fargate y grupos de nodos, roles de IAM y proveedores de OIDC, listeners de Elastic Load Balancing y grupos de destino, distribuciones de CloudFront, ACL web de AWS WAF y detectores de GuardDuty. También recopila datos de Lambda, objetos de Kubernetes de EKS e imágenes de contenedor de ECR. Un entorno utiliza el inventario solo después de asociar el recolector y proporcionar un rol administrado por el cliente que confíe en `continuum.amazonaws.com`, con condiciones sobre `aws:SourceAccount` y `aws:SourceArn`. La recopilación entre cuentas también requiere una concesión en la política de recursos del recolector.

La guía del usuario es precisa sobre el significado del resultado de alcanzabilidad: Continuum razona a partir de los grupos de seguridad, las rutas y la configuración del balanceador de carga, y «no realiza una prueba formal de alcanzabilidad de la red». Considéralo una señal de priorización. Para demostrar que una ruta está o no expuesta, conserva las pruebas del [capítulo 13](./13-defense-in-depth-incident-response.md#traffic-inventory).

Para inspeccionar el interior del clúster, [conecta el clúster de EKS](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html). El diseño coincide con el patrón de privilegios mínimos que se enseña en el [capítulo 02](./02-kubernetes-auth-authz.md):

| Elemento | Qué es | Qué comprobar |
| --- | --- | --- |
| Rol de IAM de lectura | `ContinuumKubernetesReader-<collector-id>`, creado por la consola, solo con relación de confianza y sin política de permisos | Uno por cuenta. Eliminarlo revoca el acceso |
| Entrada de acceso de EKS | Asigna el rol al grupo de Kubernetes `continuum:readers`. El clúster debe usar el modo de autenticación `API` o `API_AND_CONFIG_MAP` | El cambio desde `CONFIG_MAP` es unidireccional |
| ClusterRole `continuum-reader` | `get`, `list`, `watch` en Pods, cargas de trabajo, Services, EndpointSlices, Ingress, Gateway API, NetworkPolicies, RBAC, webhooks de admisión y los CRD de Cilium, Calico, Istio, Envoy Gateway, kgateway, NGINX Gateway Fabric y Kyverno ClusterPolicies | Sin verbos de escritura y sin Secrets |
| ConfigMaps con nombre específico | `get` en `amazon-vpc-cni` en `kube-system` siempre, y en el ConfigMap de Cilium, Istio, ingress-nginx o Envoy Gateway si los utilizas | El recolector solo puede leer estos ConfigMaps, por nombre, y conserva únicamente los ajustes que controlan el enrutamiento del tráfico, excepto el archivo de ajustes de Envoy Gateway, que conserva íntegramente. Haz referencia a Secrets con `valueFrom`; nunca incluyas credenciales como valores literales |

Continuum llega al clúster a través del servicio de comunicación del clúster de Amazon EKS: «sin endpoint público, sin emparejamiento de VPC y sin agente que instalar». Un clúster solo privado permanece privado; solo necesitas un host con una ruta al endpoint privado para aplicar RBAC una vez. Este es el paso de asignación de la guía del usuario:

```bash
# From the user guide. Read only; this chapter does not run it.
aws eks create-access-entry \
    --region region \
    --cluster-name cluster \
    --principal-arn arn:aws:iam::account-id:role/ContinuumKubernetesReader-collector-id \
    --kubernetes-groups continuum:readers \
    --type STANDARD
```

Como el lector ve NetworkPolicies, AuthorizationPolicies de la malla y Kyverno ClusterPolicies, Continuum puede tener en cuenta los controles del [capítulo 04](./04-network-policies.md), los [capítulos sobre service mesh](../service-mesh/istio/README.md) y el [capítulo 01](./01-kyverno-policy-management.md) al evaluar la alcanzabilidad. Una NetworkPolicy que tu CNI no aplica sigue apareciendo como política en este inventario, así que verifica su aplicación tal como se describe en el capítulo 04.

Esto es importante para los usuarios de Seúl: el recolector se instala en la Región donde se ejecuta el código, y las vulnerabilidades de código solo se ofrecen en N. Virginia y Oregon. La guía del usuario no dice si un recolector puede proporcionar contexto para cargas de trabajo que se ejecutan únicamente en Seúl.

### 3.2 Agentes que se ejecutan en EKS (versión preliminar de acceso restringido)

Según el [anuncio del 1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/), Continuum for agents encuentra agentes de IA en AWS, Microsoft Azure y Google Cloud, «incluidos los agentes ocultos que nadie registró», sin etiquetado, registro ni cambios en el código. Para cada agente muestra la identidad, los permisos, los modelos y las herramientas, junto con las pruebas correspondientes. Los agentes que se ejecutan en Amazon EKS se publican en AWS Agent Registry, una funcionalidad de Amazon Bedrock AgentCore, donde sus propietarios pueden reclamarlos.

Para un equipo de EKS, la pregunta útil se refiere a la columna de permisos: los permisos efectivos de AWS de un Pod de agente que aún depende del rol de IAM del nodo son los del rol del nodo. Pasar los agentes a una identidad por carga de trabajo, como se explica en el [capítulo 17](./17-eks-workload-identity-migration.md), es lo que hace que este inventario tenga sentido. El método de detección no está documentado en lo que leímos.

### 3.3 Paquetes y servidores MCP en canalizaciones de compilación y agentes de programación con IA (versión preliminar)

Continuum for software supply chain devuelve una decisión de permitir o denegar un paquete antes de que se instale ([guía del usuario](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)). El [anuncio](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/) dice que comprueba paquetes de código abierto **y servidores MCP**, y que se puede conectar a estaciones de trabajo de desarrolladores, canalizaciones de compilación y agentes de programación con IA. Los ecosistemas documentados son cargo, gem, Go, Maven, npm, NuGet (en Linux) y pip; los servidores MCP solo se mencionan en el anuncio.

Qué bloquea de manera predeterminada y qué no, según la [página de conceptos](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html):

- La **línea base de paquetes maliciosos** la administra el servicio, siempre está activa, siempre usa `ENFORCE` y no se puede desactivar. Un motor de detección de comportamiento de Amazon identifica los paquetes que bloquea; el anuncio añade que Amazon Inspector ha aportado más de 195 000 informes a la base de datos OpenSSF Malicious Packages.
- Las vulnerabilidades explotadas conocidas (`KEV`) y la gravedad de Inspector (`INSPECTOR_SEVERITY`) bloquean **solo si añades una regla** que las utilice. Una política administrada por el cliente por cuenta y por Región; cinco reglas por política.
- Una excepción requiere una justificación y caduca en un plazo máximo de 365 días. Una excepción a la línea base permite instalar un paquete que se sabe que es malicioso.
- La protección solo cubre las instalaciones que pasan por Continuum. La CLI de Continuum «no es un entorno aislado», y no se comprueba una instalación realizada por otra vía.
- Cuando la única coincidencia no suprimida corresponde a una regla `AUDIT`, la decisión registra el motivo `POLICY_RULE_MATCHED`, la acción evaluada `DENY` y la acción de aplicación `ALLOW`. Los clientes actúan únicamente según la acción de aplicación ([conceptos](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)).
- Cada decisión registra la URL del paquete, la entidad principal que realiza la llamada, la decisión y sus pruebas; estos datos se conservan durante 45 días.

Esto es una barrera previa a la instalación. Complementa, pero no sustituye, los controles de análisis de imágenes, firma y admisión del [capítulo 07](./07-image-security.md). Las imágenes de contenedor de ejecución (Python, Node.js, Java y Go, basadas en Amazon Linux 2027) están en versión preliminar de acceso restringido y son gratuitas durante la versión preliminar.

El [complemento para agentes de programación](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html) para Claude Code y Codex permite a un agente conectar un repositorio, explicar resultados y preparar correcciones mediante comandos `aws continuum` con tus propias credenciales; tú apruebas cada cambio de AWS y cada solicitud de cambios. La integración de OpenAI Daybreak lleva un hallazgo y sus pruebas a Codex.

### 3.4 Pruebas de penetración de una aplicación de EKS sin exponerla

El agente de pruebas de penetración puede acceder a aplicaciones en AWS, en instalaciones locales o en otras nubes, así como a aplicaciones privadas en una VPC ([preguntas frecuentes](https://aws.amazon.com/continuum/faqs/)). Hay dos formas compatibles con las políticas de dirigirlo a un Service de EKS:

1. **A través del punto de entrada público que ya tienes.** En este curso se trata de CloudFront con un origen de VPC hacia un ALB interno. Probar el dominio de CloudFront ejercita la misma ruta que ve un atacante, incluido AWS WAF. No añadas el grupo de seguridad del agente de pruebas al ALB interno que sirve de origen de VPC; ese ALB solo admite el origen de VPC de CloudFront.
2. **Dentro de la VPC para servicios solo internos.** Para un [destino privado](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html), eliges la VPC, las subredes y un grupo de seguridad, y la prueba se ejecuta desde recursos de esas subredes. El grupo de seguridad necesita acceso de salida al destino. En un diseño que solo admite grupos de seguridad con nombre, la regla de entrada del destino debe admitir entonces ese grupo: regístralo como una excepción de duración limitada con un responsable, tal como recomienda el capítulo 13, y elimínalo después de la ejecución. Nunca abras el destino a `0.0.0.0/0` para una prueba.

En ambos casos, primero demuestras que eres propietario del dominio de destino mediante un registro DNS TXT o un archivo de verificación ([AWS Security Blog](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)). Para la barrera de CI/CD, la [integración con la canalización](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html) se ejecuta después del despliegue y puede bloquear la promoción si encuentra un hallazgo de gravedad igual o superior al umbral. Se autentica mediante federación OIDC con un rol de IAM; nunca uses un comodín para la parte del repositorio de la reclamación `sub` en la política de confianza de ese rol. Se aplica el mismo principio que en la condición `sub` de una política de confianza de IRSA del capítulo 17. Las ejecuciones de CI/CD no se pueden pausar ni reanudar, porque la canalización inicia una nueva ejecución para cada cambio, y una ejecución manual se puede [reanudar en un plazo de 7 días desde su creación](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html).

### 3.5 Security Hub, GuardDuty e Inspector

Los anuncios del 17 de junio y del 22 de octubre dicen que Continuum «funciona junto con» GuardDuty y Security Hub. Esto es lo que describen realmente las fuentes:

| Servicio | Su función | Relación con Continuum |
| --- | --- | --- |
| AWS Security Hub | Agrega hallazgos, correlaciona exposiciones y los clasifica según la criticidad de los recursos | La aplicación web de Continuum (versión preliminar de acceso restringido) combina los hallazgos de Continuum con los de Security Hub. Los cambios de Security Hub hasta diciembre de 2026 se tratan en el [capítulo 13](./13-defense-in-depth-incident-response.md#detection-evidence) |
| Amazon GuardDuty | Detección de amenazas, incluido EKS Runtime Monitoring ([capítulo 08](./08-runtime-security.md)) | Continuum for threats (versión preliminar de acceso restringido) integra señales de GuardDuty, CloudTrail y AWS Config; en la versión preliminar puede poner en cuarentena credenciales de IAM comprometidas y aislar instancias EC2. El recolector inventaría los detectores de GuardDuty |
| Amazon Inspector | Gestión de vulnerabilidades para EC2, ECR y Lambda | Las reglas de la cadena de suministro pueden coincidir con la señal `INSPECTOR_SEVERITY`, que es la clasificación de vulnerabilidad más alta de un paquete. Inspector también aportó los informes sobre paquetes maliciosos citados en el anuncio de la cadena de suministro |

Las vulnerabilidades de código también incorporan hallazgos de las herramientas que ya utilizas, por lo que Continuum se sitúa después de los analizadores, no junto a ellos.

## 4. Qué sale de tu cuenta {#data-flows}

Antes de conectar nada, enumera los datos que recibe cada funcionalidad. Los datos siguientes proceden de la [página de protección de datos](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html), las preguntas frecuentes y las páginas enlazadas anteriormente.

| Datos | Adónde van | Detalles de la fuente |
| --- | --- | --- |
| Código fuente | Continuum lo lee de GitHub, GitLab o un bucket de S3 en la misma cuenta y Región, mediante un rol de IAM, y lo compila para el análisis | GitLab solo funciona con grupos y proyectos privados; la [página de seguridad de la integración de GitLab](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html) explica el motivo: un parche revela la vulnerabilidad a cualquier persona que pueda leer el repositorio |
| Inventario de AWS y del clúster | El recolector envía recursos de AWS Config, datos de Lambda, imágenes de contenedor de ECR y los objetos de Kubernetes que permite el rol de solo lectura (sin Secrets; solo los ConfigMaps con nombre específico, y el archivo de ajustes de Envoy Gateway se conserva íntegramente) a los entornos para los que está autorizado | Páginas de incorporación a EKS y de adición de contexto de AWS |
| Acceso a la red durante la compilación | La lista `allowedDomains` del entorno (hasta 50) controla los dominios accesibles para resolver dependencias | Referencia de `update-environment` |
| Validación de explotación | Continuum ejecuta exploits reproducibles en un entorno aislado y adjunta código de prueba de concepto y pasos al issue y a la solicitud de cambios | Cualquiera que pueda leer la solicitud de cambios ve las pruebas |
| Inferencia del modelo (vulnerabilidades de código, pruebas de penetración) | Inferencia entre Regiones dentro de tu área geográfica; las solicitudes de Estados Unidos permanecen en Estados Unidos. Para las pruebas de penetración siempre está activada y las SCP no cambian el enrutamiento | En Asia Pacific (Mumbai), Asia Pacific (Seoul), Asia Pacific (Singapore) y South America (São Paulo), AWS Security Agent utiliza inferencia **global** entre Regiones, que puede enrutar a cualquier Región comercial ([página de resiliencia](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). Sopesa esto frente al enfoque de residencia de datos de la publicación del 30 de septiembre |
| Registros de pruebas de penetración | CloudWatch en tu cuenta | Preguntas frecuentes |
| Decisiones sobre paquetes | URL del paquete, entidad principal que realiza la llamada, decisión y pruebas; se conservan durante 45 días | La cadena de suministro no utiliza el contenido para entrenar modelos |
| Mejora del servicio | Actualmente, Continuum no recopila contenido para mejorar el servicio; para las vulnerabilidades de código, puedes excluirte de antemano mediante una política de exclusión de servicios de IA de AWS Organizations | Página de protección de datos |

## 5. Ejercicio de escritorio: seguir un hallazgo en modo Learn {#desk-exercise}

El escenario es ficticio. No se crea ningún recurso ni se envía tráfico.

**Situación.** `orders-api` se ejecuta en un clúster de EKS en US West (Oregon), detrás de CloudFront, un origen de VPC y un ALB interno. Sus Pods usan un rol de EKS Pod Identity que puede leer un bucket de S3 con exportaciones de pedidos. El límite de saltos de IMDS del nodo es 1. El repositorio es privado en GitHub y el clúster está conectado con el acceso de solo lectura descrito en la sección 3.1.

**Paso 1: el hallazgo.** Un analizador existente notificó una falsificación de solicitud del lado del servidor en el controlador de proxy de imágenes de `orders-api`. Continuum la incorpora como hallazgo. Anota lo siguiente: archivo y línea, CWE, gravedad asignada por el analizador y si se puede acceder al controlador sin autenticación.

**Paso 2: contexto.** A partir del inventario, recorre la ruta: CloudFront -> origen de VPC -> ALB interno -> vinculación del grupo de destino -> Pods. A continuación, determina el radio de impacto: el rol del Pod llega al bucket de exportación; no se puede acceder a IMDS desde el Pod; una NetworkPolicy limita el tráfico saliente al servicio de pagos y al endpoint de S3. ¿Cuáles de estos hechos aumentarían o reducirían la prioridad? ¿Cuáles son afirmaciones de configuración sobre las que Continuum razona, pero no una ruta demostrada?

**Paso 3: validación.** Continuum asigna un nivel de evidencia y, cuando puede reproducir el problema, ejecuta el exploit en su entorno aislado. Decide qué evidencia exige tu equipo antes de revisar una corrección: una prueba estática, un exploit reproducido o una prueba de penetración de la ruta desplegada a través de CloudFront.

**Paso 4: el issue y el parche.** El hallazgo se convierte en un issue con gravedad, pruebas y un parche entregado como solicitud de cambios. En modo Learn, una persona lo revisa y lo integra; Continuum hace seguimiento de la solicitud de cambios y, una vez que se hayan integrado en sus ramas de destino todas las solicitudes de la última ejecución de corrección, cierra el issue a nuevos hallazgos. Tu lista de comprobación para la revisión: ¿el parche añade una lista de hosts permitidos en lugar de una lista de denegación?, ¿supera las pruebas existentes?, ¿cambia algún manifiesto de Kubernetes, grupo de seguridad o ajuste del balanceador de carga? Un parche no debe introducir un balanceador de carga expuesto a Internet, una dirección IP pública ni una regla `0.0.0.0/0`.

**Paso 5: barreras de protección antes de cualquier avance hacia Enforce.** Completa la tabla. Las dos primeras columnas proceden de la referencia de la API; las demás corresponden a tu política.

| Barrera de protección | Control disponible actualmente | Tu decisión |
| --- | --- | --- |
| No aplicar ningún parche a este entorno | `patchCreationPolicy: DISABLED` | |
| Atender solo los hallazgos de mayor gravedad | `focusMode: FOCUSED` (valor predeterminado `COMPREHENSIVE`) | |
| Limitar el trabajo por análisis | `issueBudget.maxIssuesPerScan` (de 1 a 1000; 0 elimina el límite) | |
| Limitar el tráfico saliente durante la compilación | `network.allowedDomains` | |
| Aprobación humana de cada integración | Protección de ramas en tu proveedor de Git (no es un ajuste de Continuum) | |
| Qué clases de correcciones podrían ejecutarse sin supervisión | No se puede configurar en la API actual; la publicación de lanzamiento menciona la cobertura de pruebas, los límites del ámbito y la tasa histórica de éxito como criterios de confianza futuros | |
| Responsable de la reversión y límite de tiempo | Control de procesos | |

**Paso 6: qué sale de la cuenta.** Para este escenario, enumera los elementos aplicables de la sección 4: código fuente, exploit en el entorno aislado, ubicación de la inferencia, registros. Decide si alguno entra en conflicto con tus reglas de gestión de datos antes de conectar el repositorio.

**Paso 7: cerrar el ciclo.** Después de integrar el cambio, ¿cómo demuestras que la exposición ya no existe? Señala un nuevo análisis y una ejecución de prueba de penetración a través de CloudFront. Por separado, Network Scanning de Security Hub debería seguir sin mostrar hallazgos de puertos accesibles; eso demuestra que el parche no abrió ninguna ruta pública nueva, pero no prueba la ruta de CloudFront en sí ([capítulo 13](./13-defense-in-depth-incident-response.md#traffic-inventory)).

Puntos para el debate. Paso 2: el ALB interno y la NetworkPolicy reducen la exposición, pero la ruta de CloudFront sigue haciendo que se pueda acceder al controlador desde Internet, y el acceso al bucket es el impacto real. Paso 5: una respuesta razonable en este curso mantiene habilitado `patchCreationPolicy`, conserva la protección de ramas y no permite ninguna clase de corrección sin supervisión hasta que haya un historial medido de parches de Continuum integrados y no revertidos.

## 6. Límites que conviene tener en cuenta {#limits}

- Las vulnerabilidades de código, la cadena de suministro, los agentes, las amenazas y la aplicación web no se ofrecen en Asia Pacific (Seoul). Las pruebas de penetración sí están disponibles a través de la consola y la API de AWS Security Agent.
- El modo Enforce para las vulnerabilidades de código está anunciado, pero al 15 de diciembre de 2026 no tiene ningún ajuste en la referencia de la API.
- La alcanzabilidad se deduce de la configuración; no se demuestra.
- El bloqueo de la cadena de suministro solo se aplica a las instalaciones que se enrutan a través de ella; el bloqueo por KEV y gravedad requiere tus propias reglas.
- Los agentes, las amenazas y la aplicación web son versiones preliminares de acceso restringido: el acceso se solicita y el comportamiento puede cambiar.

## Sigue aprendiendo

- [Seguridad de imágenes](./07-image-security.md)
- [Seguridad en tiempo de ejecución](./08-runtime-security.md)
- [Defensa en profundidad y respuesta a incidentes](./13-defense-in-depth-incident-response.md)
- [Migrar los permisos de IAM de los nodos de EKS a IRSA y Pod Identity](./17-eks-workload-identity-migration.md)
- [Cuestionario del capítulo](../quizzes/security/18-aws-continuum-quiz.md)

## Referencias

Todas las páginas se leyeron el 15 de diciembre de 2026.

- [¿Qué es AWS Continuum?](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)
- [Vulnerabilidades de código](https://docs.aws.amazon.com/continuum/latest/userguide/code-vulnerabilities.html)
- [Añadir contexto de AWS](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)
- [Conectar un clúster de Amazon EKS a AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)
- [Usar AWS Continuum con agentes de programación](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)
- [Cadena de suministro de software](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html) y [conceptos](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)
- [Seguridad de las integraciones de GitLab en AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)
- [Comparación de Continuum para pruebas de penetración y AWS Security Agent](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)
- [Protección de datos en AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)
- [Cuotas de AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)
- [AWS CLI: continuum](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html) y [update-environment](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)
- [AWS Security Agent: resiliencia (lista de Regiones)](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html), [crear una prueba de penetración](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html), [canalización de CI/CD](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html), [pausar y reanudar](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)
- [Página del producto AWS Continuum](https://aws.amazon.com/continuum/), [preguntas frecuentes](https://aws.amazon.com/continuum/faqs/), [precios](https://aws.amazon.com/continuum/pricing/)
- [AWS Security Blog: las pruebas de penetración bajo demanda de AWS Security Agent ya están disponibles de forma general](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)
- [AWS News Blog: AWS Continuum para vulnerabilidades de código ya está disponible de forma general](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)
- What's New: [17 de junio](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/), [30 de septiembre](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/), [5 de octubre](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/), [22 de octubre](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/), [19 de noviembre](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/), [20 de noviembre](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/), 1 de diciembre: [pruebas de penetración continuas y modelado de amenazas, disponibilidad general](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/), [OpenAI Daybreak](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/), [cadena de suministro de software](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/), [agentes](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/), [amenazas](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/), [aplicación web](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)
