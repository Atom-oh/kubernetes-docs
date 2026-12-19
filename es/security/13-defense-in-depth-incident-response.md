# Defensa en profundidad y respuesta a incidentes reales

> **Base de la revisión**: Documentación oficial de AWS, Kubernetes, Palo Alto Networks y Fortinet, alertas de CISA y NIST SP 800-61r3. Las fechas de publicación son distintas de la fecha de investigación.
> **Última actualización**: 15 de diciembre de 2026

Un diseño de seguridad debe cubrir el acceso inicial, el movimiento lateral, la exfiltración y la recuperación. Este capítulo conecta los controles perimetrales y la gestión de incidentes con las guías existentes sobre [seguridad de EKS](./06-eks-security-best-practices.md), [NetworkPolicy](./04-network-policies.md) y [seguridad en tiempo de ejecución](./08-runtime-security.md). Los criterios operativos y la secuencia que se describen a continuación son **propuestas de diseño** para esta guía, no una garantía que se obtenga al instalar un producto.

## 1. Incidentes verificados y lecciones de diseño

| Caso y fecha de publicación/retiro | Alcance establecido por las fuentes primarias | Consecuencia para el diseño |
|---|---|---|
| ingress-nginx CVE-2025-1974, 2025-03-24 | Ataque a través del controlador de admisión de validación, accesible desde la red del Pod; las correcciones históricas fueron 1.11.5 y 1.12.1 | Revisar la accesibilidad del webhook y los permisos del controlador sobre Secret, junto con la protección WAF externa |
| Retiro de ingress-nginx, 2026-03 | Kubernetes Steering/SRC advirtió el 2026-01-29 que las actualizaciones de seguridad cesarían tras el retiro | Migrar a una implementación mantenida; las correcciones históricas de CVE no son una nueva recomendación de versión para 2026 |
| PAN-OS CVE-2025-0108, 2025-02-12 | Elusión de autenticación en la interfaz web de administración, con intentos observados de encadenar ataques | Separar el acceso de administración de las rutas de las aplicaciones públicas |
| PAN-OS CVE-2026-0322, 2026-10-14 | RCE autenticada como root en la interfaz de administración; se observó explotación limitada; afectados PA-Series, VM-Series y Panorama | Proteger las credenciales de administrador, las sesiones y la accesibilidad de administración; distinguir las familias de productos |
| FortiCloud SSO CVE-2026-24858, incorporación a CISA KEV el 2026-01-27 | Acceso entre cuentas con FortiCloud SSO habilitado, cambios en cuentas/VPN y una nueva vía que afecta a dispositivos con correcciones para CVE anteriores de SSO | Auditar los cambios administrativos; adoptar SSO no es suficiente por sí solo |
| Acceso persistente a FortiGate, 2025-04-10 | Un enlace simbólico relacionado con SSL-VPN podía mantener el acceso de lectura de archivos después de aplicar correcciones a vulnerabilidades anteriores | Hacer un seguimiento de la aplicación de parches y la eliminación del compromiso como condiciones de finalización distintas |

Evidencia: [alerta de Kubernetes sobre la CVE][S01], [declaración de retiro][S02], [aviso de PAN-OS de 2025][S04], [aviso de 2026][S03], [datos de CISA KEV][S06] y [análisis de persistencia de Fortinet][S07]. Fortinet corrigió su análisis de SSO de 2026 el 28 de enero: **los IdP SAML de terceros y FortiAuthenticator no están afectados por ese problema**. No repita la formulación inicial más amplia de «todos los SAML». [S05]

CISA añadió CVE-2026-0322 el 2026-10-14 y CVE-2026-24858 el 2026-01-27. Al establecer prioridades, revise la inclusión en KEV junto con la información del proveedor sobre los productos afectados. No generalice los plazos de corrección del gobierno federal estadounidense como obligaciones legales universales. [S06]

La divulgación no demuestra que todas las instalaciones hayan sido comprometidas. Compruebe el producto, la rama, la revisión urgente, las funciones habilitadas, la exposición y la evidencia. Cloud NGFW y Prisma Access están excluidos del aviso de PAN-OS de 2026; esta exclusión no se extiende a todas las CVE. Una fecha estimada para aplicar una corrección no es lo mismo que la disponibilidad confirmada de esa corrección. [S03]

## 2. Responsabilidades de los controles y cobertura restante

| Control | Alcance principal | Controles complementarios |
|---|---|---|
| WAF | Solicitudes HTTP(S) a recursos asociados y coincidencias configuradas | Autenticación/autorización de la aplicación, validación, inspección de cargas y restricciones al origen |
| NGFW/IPS | Sesiones de red en tránsito y perfiles de seguridad configurados | Visibilidad de TLS, protección de la administración, aplicación de parches y enrutamiento bidireccional |
| GWLB/GWLBE | Inserción de dispositivos compatibles con GENEVE y distribución de flujos | Políticas de inspección de los dispositivos, gestión de sesiones, capacidad y recuperación |
| Kubernetes NetworkPolicy | Conexiones de Pod aplicadas por un CNI compatible | Comprobaciones de hostNetwork/nodo/rutas locales y autenticación de servicios |
| mTLS/SPIFFE | Identidad de pares y protección del transporte | Autorización de servicios, validación de solicitudes y registros de acceso |
| Políticas de imágenes/admisión | Imágenes implementadas y configuración de cargas de trabajo | Detección en tiempo de ejecución, aplicación de parches y gestión de secretos |

La [lista de recursos de WAF][S09] y la [documentación de GWLB][S24] establecen su alcance. NetworkPolicy necesita un complemento que aplique las políticas; su API no proporciona TLS ni obliga a que todas las conexiones pasen por una puerta de enlace común. [S34]

**La existencia de un dispositivo instalado y la inspección de una solicitud requieren evidencias distintas.** Los criterios de aceptación propuestos establecen lo siguiente:

1. **Ruta**: ¿Esta solicitud pasó realmente por el WAF o firewall designado?
2. **Política**: ¿Qué regla, firma, política de descifrado y excepción se aplicaron?
3. **Resultado**: ¿Coinciden las decisiones de permitir/denegar y el comportamiento de la aplicación con lo esperado?

## 3. Primero, inventariar el tráfico {#traffic-inventory}

Use esta plantilla de modelo de amenazas, complétela con los principales, CIDR e ID de recursos reales y marque como no verificadas las rutas no observadas.

| Flujo | Rutas de entrada o salida que se deben investigar | Control y evidencia |
|---|---|---|
| Usuario → web/API | CloudFront, ALB, balanceadores de carga/dominios/NodePorts adicionales | Asociación de Web ACL, solicitudes legítimas, prueba canaria inocua de bloqueo y resultado del acceso directo al origen |
| Operador → administración | PAN-OS/FortiGate, Panorama/FortiManager, API de EKS, GitOps | Ruta de administración de confianza, autenticación, registros de cambios administrativos/de políticas |
| Servidor de API → webhook | Plano de control y Service de admisión | Acceso al servidor de API, restricciones habituales de cargas de trabajo, certificados y RBAC |
| Pod → externo | SNAT del nodo, NAT Gateway, TGW, IPv4/IPv6, proxies | Destinos permitidos/denegados, direcciones antes/después de la traducción y sesiones del firewall |
| Pod → Pod/base de datos | Mismo nodo, misma VPC, VPC distinta | Políticas de CNI, grupos de seguridad de la base de datos, autorización del servicio y pruebas bidireccionales |
| Pod → servicio de AWS | PrivateLink, puntos de enlace de puerta de enlace de S3/DynamoDB, puntos de enlace públicos | Políticas de IAM/recursos/puntos de enlace y ruta de conexión observada |
| CI/CD → clúster | Roles OIDC, registro, controlador de GitOps | Firmas/resúmenes, privilegios mínimos y cambios auditados |

La inspección centralizada con TGW cubre **el tráfico enrutado a través de TGW**. No dé por hecho que incluye el tráfico de Pod en el mismo nodo, las rutas locales de VPC, el emparejamiento o rutas separadas de puntos de enlace. Compruebe conjuntamente el enrutamiento y el CNI. [S29] [S30] [S34]

### Actualización de diciembre de 2026: Network Scanning de Security Hub prueba la accesibilidad real desde Internet

Security Hub Network Scanning, [presentado el 8 de julio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-security-hub-network-scanning/), sondea los recursos desde direcciones IP propiedad de AWS situadas fuera de sus cuentas e informa de cada puerto accesible como un hallazgo OCSF con evidencia: banner TCP, metadatos HTTP, certificado TLS y servicio detectado. La [guía del usuario](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-network-scanning.html) enumera instancias EC2 con una IP pública, direcciones IP elásticas, NLB, ALB, CLB y, desde el [anuncio del 16 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-rds/), instancias de base de datos de RDS cuyo acceso público esté activado. Estuvo disponible en AWS GovCloud (EE. UU.) el [5 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-govcloud/). Los anuncios indican que viene habilitado de forma predeterminada para los nuevos clientes de Security Hub y que está incluido en Security Hub Essentials sin costo adicional; la guía del usuario lo describe como una función opcional que las cuentas existentes habilitan individualmente o mediante una política de configuración, y las cuentas miembro no pueden desactivarlo cuando una política lo ha habilitado.

Úselo como evidencia para la tabla anterior:

- Según la convención de esta guía (CloudFront es la única entrada pública, los balanceadores de carga son internos y el cómputo no tiene IP pública), el resultado esperado es **ningún hallazgo de puerto accesible** en sus cuentas. Un puerto accesible en una instancia EC2, una dirección IP elástica, un balanceador de carga o una instancia de RDS indica que hay una ruta que falta en el inventario.
- No sustituye la prueba de acceso directo al origen. Las distribuciones de CloudFront no son un tipo de recurso compatible y solo se analizan direcciones IPv4, por lo que la exposición IPv6 requiere una comprobación propia.
- Los recursos existentes se analizan aproximadamente dentro de las 24 horas posteriores a la habilitación y se vuelven a analizar aproximadamente cada 12 horas; los recursos de corta duración podrían no detectarse. Si no hay hallazgos para un recurso compatible, significa que todavía no se ha analizado, no que esté cerrado.
- La etiqueta `SecurityHubNetworkScanExclusion` detiene el análisis y cierra los hallazgos activos de ese recurso. Trate su incorporación como una excepción de inspección con un responsable y una fecha de vencimiento (sección 4).

## 4. Responsabilidad de la arquitectura

Para las aplicaciones públicas, use [WAF y protección del origen](./14-waf-edge-api-security.md). Para la inspección de tráfico saliente y entre VPC, use [diseño de NGFW](./15-ngfw-paloalto-fortinet.md) y [GWLB/GENEVE](./16-gwlb-geneve-inspection.md). Dentro de la VPC, conecte estos controles con NetworkPolicy, los grupos de seguridad y mTLS.

Un ejemplo de división de responsabilidades:

| Responsable | Responsabilidad propuesta | Revisión de cambios |
|---|---|---|
| Equipo de aplicaciones | Autenticación, autorización, esquema y cargas | Protección de la aplicación tras las excepciones del WAF |
| Equipo de plataforma | EKS, controladores, CNI, admisión y GitOps | Límites de permisos de webhook, Pod y AWS |
| Equipo de red | TGW, rutas de VPC, GWLBE, NAT y capacidad de los dispositivos | Rutas de solicitud/respuesta, fallos de AZ y rutas de elusión |
| Equipo de seguridad | Políticas de inspección, firmas, investigaciones y vencimiento de excepciones | Eficacia del bloqueo, evidencia de detección y recuperación |
| Comandante de incidentes | Decisiones de contención, evidencia y recuperación | Impacto empresarial, reemplazo de credenciales y nuevas pruebas |

Separe la autoridad para cambiar las rutas predeterminadas de la autoridad para conceder excepciones de inspección. Registre el alcance de las elusiones de emergencia, el motivo, el vencimiento y el responsable de la recuperación. Esta es una propuesta organizativa, no un hallazgo de una cuenta de AWS inspeccionada.

## 5. Evidencia de detección {#detection-evidence}

| Comportamiento | Correlacionar | Limitación de una sola fuente |
|---|---|---|
| Inicio de sesión de administrador seguido de creación de cuenta/política | Auditorías de autenticación/configuración del dispositivo, administrador central y registros de rutas de administración | Un dispositivo comprometido puede proporcionar registros locales menos fiables |
| Eliminación/excepción de WAF o elusión de la inspección | Cambios de AWS, asociaciones de Web ACL, cambios en rutas/grupos de seguridad y acceso a la aplicación | Cero bloqueos no demuestra que la aplicación de políticas funcione correctamente |
| Compromiso de un controlador seguido del acceso a Secret | Auditoría de Kubernetes, RBAC del controlador y comportamiento en tiempo de ejecución | Los registros de acceso web no cubren todos los ataques contra webhooks |
| Sospecha de exfiltración | Observaciones de CNI, sesiones del firewall, direcciones anteriores a NAT y auditoría de la aplicación/API de AWS | Los VPC Flow Logs no contienen cargas de aplicaciones ni resultados de autorización |
| Reingreso tras aplicar parches | Cuentas de administrador/VPN, diferencias de configuración y uso de credenciales | Los números de versión no demuestran que se haya eliminado el acceso persistente |

Fortinet documenta la creación de administradores y los cambios de configuración. EKS documenta la naturaleza de metadatos de Flow Logs y las dificultades para atribuir tráfico cuando cambian las direcciones de Pod. [S05] [S33]

La detección de amenazas de GuardDuty, la gestión de vulnerabilidades de Inspector, la exposición/correlación de Security Hub y las comprobaciones de configuración de CSPM tienen propósitos distintos. Verifique la cobertura de los servicios que ya se utilizan y, a continuación, correlacione los registros de red, dispositivos y aplicaciones por hora e identidad del recurso. Consulte [prácticas de seguridad de EKS](./06-eks-security-best-practices.md) para obtener detalles de los servicios.

### Actualización de diciembre de 2026: contexto de tiempo de ejecución para priorizar hallazgos

Estos cambios de Security Hub, Inspector y GuardDuty ayudan a decidir qué detección o vulnerabilidad abordar primero. Son señales para establecer prioridades, no pruebas de compromiso ni de seguridad.

| Cambio | Qué añade | Uso en este capítulo | Limitación |
|---|---|---|---|
| [Reglas opcionales de detección de GuardDuty para Runtime Monitoring](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-runtime-optional-detection-rules/) (2026-10-19) | Más de 50 reglas para actividades de procesos, archivos y red que son habituales en un entorno y sospechosas en otro, como modificar archivos de sudoers o deshabilitar el registro de auditoría. Abarca instancias EC2, Amazon EKS y Amazon ECS (tanto en EC2 como en Fargate); 13 tipos de hallazgo asignados a MITRE ATT&CK, incluidos los nuevos `CredentialAccess:Runtime/SensitiveFileRead` y `Exfiltration:Runtime/SuspiciousCommand` | La fila «Compromiso de un controlador seguido del acceso a Secret»: evalúe las reglas de lectura de archivos sensibles y comandos sospechosos en los nodos que ejecutan controladores de ingreso y admisión | La [ejecución de prueba](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html) emite métricas de CloudWatch, pero no hallazgos, y vence después de 14 días. El nodo necesita cobertura de Runtime Monitoring ([seguridad en tiempo de ejecución](./08-runtime-security.md)) |
| [Security Hub detecta software vulnerable en ejecución en EC2](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-detects-vulnerable-software/) (2026-11-16) | El atributo de exposición «La instancia EC2 ejecuta software con una vulnerabilidad conocida» recibe una clasificación más alta que la misma vulnerabilidad en software que no se está ejecutando. Correlaciona GuardDuty Runtime Monitoring con Inspector VM Scanner | Orden de aplicación de parches para los nodos de trabajo de EKS en EC2 | Solo instancias EC2 y únicamente cuando existen ambas fuentes de datos |
| [Accesibilidad en tiempo de ejecución de Inspector para ECR y EC2](https://aws.amazon.com/about-aws/whats-new/2026/11/inspector-runtime-reachability/) (2026-11-23) | Imágenes de contenedor: si el paquete vulnerable está dentro de las rutas definidas por `WORKDIR`, `ENTRYPOINT` o `CMD`. EC2: si se observó el paquete en ejecución como proceso en el análisis más reciente (Inspector VM Scanner basado en agente) | Ordene las correcciones de imágenes para las cargas de trabajo de EKS; consulte [seguridad de imágenes](./07-image-security.md) | «Potencialmente accesible» para las imágenes es una heurística basada en la disposición. Se aplica primero a los nuevos hallazgos; los hallazgos existentes se actualizan gradualmente |
| [Security Hub infiere la criticidad de los recursos a partir del software instalado y su uso](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-resource-criticality/) (2026-11-17) | El software instalado y el uso del recurso se suman a las etiquetas y los nombres como señales de criticidad usadas para clasificar las exposiciones | Reduce la cantidad de recursos con criticidad desconocida en la lista de exposiciones | La criticidad se infiere; confírmela para los recursos de los que depende su negocio |
| [Inventario de SBOM de Security Hub](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-sbom-inventory/) (2026-11-06) | Inventario de paquetes de toda la organización, creado a partir de las SBOM que Inspector genera para instancias EC2, imágenes de ECR y funciones de Lambda; se puede filtrar por cuenta y región y consultar mediante la API | El paso de clasificación de la sección 6: responda «¿Dónde está instalado el paquete afectado?» | Solo se completa donde está habilitado Inspector; los recursos que Inspector no analiza no aparecen |

## 6. Respuesta ante un posible compromiso

NIST SP 800-61r3 conecta la detección, la respuesta y la recuperación con una gestión de riesgos más amplia. El siguiente procedimiento para dispositivos/EKS es la propuesta operativa de esta guía. [S08]

1. **Clasificar**: Determine el producto afectado, la rama, la función, la exposición y el alcance de la investigación. Distinga los activos vulnerables de los activos con evidencia de compromiso.
2. **Preservar la evidencia**: Registre las horas UTC, las revisiones de configuración, las cuentas de administrador/VPN, los registros de autenticación/sistema/amenazas y los cambios en la nube. Contenga el incidente al mismo tiempo si retrasar la contención aumentaría el daño; documente la decisión.
3. **Contener**: Restrinja las rutas de administración y las cargas de trabajo afectadas mientras identifica las dependencias de plano de control, DNS, registro y recuperación aprobada.
4. **Eliminar el acceso**: Siga los procedimientos del proveedor para cuentas no autorizadas, ajustes y cambios en el sistema de archivos. Cuando sea necesario, vuelva a crear el sistema a partir de imágenes verificadas y una configuración conocida como limpia; no restaure a ciegas ajustes sospechosos.
5. **Reemplazar los secretos**: Según la exposición, revise las credenciales, certificados y sesiones de administrador/VPN/LDAP/AD/API/nube. Cambiar la contraseña de un firewall no es suficiente.
6. **Demostrar la recuperación**: Vuelva a probar el acceso denegado a la administración, las funciones empresariales legítimas, las pruebas canarias inocuas de bloqueo, el tráfico saliente, los fallos de AZ y la recopilación de registros.
7. **Mejorar**: Analice las causas, la duración de la exposición, las excepciones, los retrasos de detección y los permisos de cambio; actualice los controles y los manuales de respuesta.

Fortinet recomienda tratar el sistema/la configuración como comprometido cuando se confirman indicadores, restaurar o auditar la configuración y rotar las credenciales conectadas. Su análisis de persistencia también requiere revisar la configuración. [S05] [S07]

### Actualización de diciembre de 2026: planes de corrección y AWS Continuum

Los [planes de corrección](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-security-hub-remediation-plans/) de Security Hub (2026-10-01) agrupan hallazgos de exposición que comparten una causa raíz, de modo que corregir un recurso subyacente, como una política demasiado permisiva, resuelve o reduce varias exposiciones. Cada plan tiene una prioridad Crítica, Alta, Media o Baja, una evaluación del impacto e instrucciones paso a paso con ejemplos de AWS CLI, Terraform, CloudFormation, Python y CDK; además, los agentes de IA pueden leer los planes mediante la API. Úselos en el paso 7 para agrupar las correcciones. Revise cualquier cambio generado conforme a las convenciones de esta guía antes de aplicarlo: ningún balanceador de carga expuesto a Internet, ninguna IP pública en los recursos de cómputo y ninguna regla de ingreso `0.0.0.0/0` o `::/0`.

AWS Continuum valida qué hallazgos son explotables y propone parches a través de su proceso de revisión. Continuum for threats, en vista previa restringida en EE. UU. Este (Norte de Virginia), EE. UU. Oeste (Oregón) y Europa (Fráncfort) (Asia-Pacífico (Seúl) no aparece en la lista), investiga señales de GuardDuty, CloudTrail y AWS Config y, según el [anuncio del 1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/), puede poner en cuarentena credenciales de IAM comprometidas y aislar instancias EC2; cada tipo de respuesta comienza en modo de aprendizaje, en el que una persona aprueba todas las acciones. La contención automatizada no sustituye la preservación de evidencia (paso 2) ni el reemplazo de secretos (paso 5). Consulte [AWS Continuum](./18-aws-continuum.md).

## 7. Secuencia de adopción y criterios de finalización

Lo siguiente es un plan de ejecución adaptable, no un SLA del proveedor ni un plazo para corregir incidentes.

| Etapa | Trabajo | Evidencia de finalización |
|---|---|---|
| Inicial | Inventariar la administración pública, el ingreso retirado, las CVE explotadas activamente y las elusiones del origen | Registros de activos/exposición/rama afectada/responsable y acciones correctivas |
| Etapa 1 | Validar el registro/reglas de WAF, la detección de cambios de administrador y los límites de webhook/Pod | Resultados de permitir/denegar e ID de políticas efectivas |
| Etapa 2 | Inspección saliente/entre VPC, PoC de Palo Alto/Fortinet y rutas simétricas de GWLB | Capturas de solicitud/respuesta, ubicación de NAT y pruebas de fallos |
| Etapa 3 | Capacidad, actualizaciones, recuperación y ciclo de vida de las excepciones | Mediciones de SLO, ejercicios de recuperación y procedimientos de cambio revisados |

No utilice solo el porcentaje de bloqueos. Realice un seguimiento conjunto de **la cobertura de rutas de inspección, las pruebas de elusión del origen, los cambios de administrador no autorizados, los registros ausentes, el tiempo de recuperación y los errores de tráfico legítimo**. No afirme cifras de rendimiento ni disponibilidad hasta que se hayan medido.

## Siga aprendiendo

- [Seguridad de WAF, Edge y API](./14-waf-edge-api-security.md)
- [NGFW de Palo Alto y Fortinet](./15-ngfw-paloalto-fortinet.md)
- [Inspección con GWLB y GENEVE](./16-gwlb-geneve-inspection.md)
- [AWS Continuum](./18-aws-continuum.md)
- [Cuestionario del capítulo](../quizzes/security/13-defense-in-depth-incident-response-quiz.md)

## Referencias y base de investigación

Fuentes primarias S01 a S34 consultadas el 2026-10-15; las actualizaciones de diciembre de 2026 citan sus fuentes en línea, consultadas el 2026-12-15. Vuelva a comprobar los avisos y las restricciones para el producto/la rama seleccionados antes de realizar cambios.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S02: Kubernetes: declaración sobre el retiro de ingress-nginx][S02]
- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: análisis del abuso de SSO en FortiOS][S05]
- [S06: CISA: catálogo de vulnerabilidades explotadas conocidas][S06]
- [S07: Fortinet: análisis de la actividad de actores de amenazas][S07]
- [S08: NIST SP 800-61r3][S08]
- [S09: AWS WAF: asociación de una ACL web][S09]
- [S24: AWS: Gateway Load Balancers][S24]
- [S29: AWS: inspección centralizada con GWLB y TGW][S29]
- [S30: AWS: escenarios de NAT Gateway][S30]
- [S33: EKS: seguridad de red][S33]
- [S34: Kubernetes: políticas de red][S34]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S02]: https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S08]: https://csrc.nist.gov/pubs/sp/800/61/r3/final
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
