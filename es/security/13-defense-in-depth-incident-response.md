# Defensa en profundidad y respuesta a incidentes reales

> **Base de la revisión**: documentación oficial de AWS, Kubernetes, Palo Alto Networks y Fortinet, alertas de CISA y NIST SP 800-61r3. Las fechas de publicación son distintas de la fecha de investigación.
> **Última actualización**: 15 de diciembre de 2026

Un diseño de seguridad debe abarcar el acceso inicial, el movimiento lateral, la exfiltración y la recuperación. Este capítulo conecta los controles perimetrales y la gestión de incidentes con las guías existentes sobre [seguridad de EKS](./06-eks-security-best-practices.md), [NetworkPolicy](./04-network-policies.md) y [seguridad en tiempo de ejecución](./08-runtime-security.md). Los criterios operativos y la secuencia que se presentan a continuación son **propuestas de diseño** para esta guía, no garantías que se obtengan por instalar un producto.

## 1. Incidentes verificados y lecciones de diseño

| Caso y fecha de publicación/retiro | Alcance establecido por fuentes primarias | Consecuencia para el diseño |
|---|---|---|
| ingress-nginx CVE-2025-1974, 2025-03-24 | Ataque a través del controlador de admisión de validación, accesible desde la red de Pod; las correcciones históricas fueron 1.11.5 y 1.12.1 | Revisar la accesibilidad del webhook y los permisos del controlador sobre los Secret, junto con la protección de un WAF externo |
| Retiro de ingress-nginx, 2026-03 | Kubernetes Steering/SRC advirtió el 2026-01-29 que las actualizaciones de seguridad cesarían después del retiro | Migrar a una implementación con mantenimiento; las correcciones históricas de CVE no constituyen una nueva recomendación de versión para 2026 |
| PAN-OS CVE-2025-0108, 2025-02-12 | Omisión de la autenticación web de administración, con intentos observados de encadenamiento | Separar el acceso de administración de las rutas públicas de aplicaciones |
| PAN-OS CVE-2026-0322, 2026-10-14 | RCE autenticada como root a través de la interfaz de administración; explotación limitada observada; afectados PA-Series, VM-Series y Panorama | Proteger las credenciales de administrador, las sesiones y la accesibilidad de administración; distinguir las familias de productos |
| FortiCloud SSO CVE-2026-24858, incorporación a CISA KEV el 2026-01-27 | Acceso entre cuentas con FortiCloud SSO habilitado, cambios en cuentas/VPN y una nueva vía que afecta a dispositivos corregidos para CVE anteriores de SSO | Auditar los cambios administrativos; adoptar SSO no basta |
| Acceso persistente a FortiGate, 2025-04-10 | Un enlace simbólico relacionado con SSL-VPN podía conservar el acceso de lectura de archivos después de corregir vulnerabilidades anteriores | Hacer un seguimiento de las correcciones y la eliminación del acceso no autorizado como condiciones de finalización separadas |

Evidencia: [alerta de Kubernetes sobre CVE][S01], [declaración de retiro][S02], [aviso de PAN-OS de 2025][S04], [aviso de 2026][S03], [datos de CISA KEV][S06] y [análisis de persistencia de Fortinet][S07]. Fortinet corrigió su análisis de SSO de 2026 el 28 de enero: **los IdP SAML de terceros y FortiAuthenticator no se ven afectados por ese problema**. No repita la formulación inicial más amplia de «todos los SAML». [S05]

CISA añadió CVE-2026-0322 el 2026-10-14 y CVE-2026-24858 el 2026-01-27. Al establecer prioridades, revise la inclusión en KEV junto con la determinación del proveedor sobre los productos afectados. No generalice los plazos de corrección del gobierno federal de EE. UU. como obligaciones legales universales. [S06]

La divulgación no demuestra que todas las instalaciones se hayan visto comprometidas. Compruebe el producto, la rama, la revisión urgente, las funciones habilitadas, la exposición y la evidencia. Cloud NGFW y Prisma Access quedan excluidos del aviso de PAN-OS de 2026; esta exclusión no se extiende a todas las CVE. Una fecha estimada para una corrección no equivale a la disponibilidad confirmada de la versión. [S03]

## 2. Responsabilidades de los controles y cobertura restante

| Control | Alcance principal | Controles complementarios |
|---|---|---|
| WAF | Solicitudes HTTP(S) a los recursos asociados y coincidencias configuradas | Autenticación/autorización de aplicaciones, validación, inspección de cargas y restricciones del origen |
| NGFW/IPS | Sesiones de red en tránsito y perfiles de seguridad configurados | Visibilidad de TLS, protección de la administración, aplicación de parches y enrutamiento bidireccional |
| GWLB/GWLBE | Inserción de dispositivos compatibles con GENEVE y distribución de flujos | Políticas de inspección de los dispositivos, gestión de sesiones, capacidad y recuperación |
| Kubernetes NetworkPolicy | Conexiones de Pod aplicadas por un CNI compatible | Comprobaciones de hostNetwork/nodo/rutas locales y autenticación de servicios |
| mTLS/SPIFFE | Identidad del par y protección del transporte | Autorización de servicios, validación de solicitudes y registros de acceso |
| Políticas de imágenes/admisión | Imágenes implementadas y configuración de cargas de trabajo | Detección en tiempo de ejecución, aplicación de parches y gestión de Secret |

La [lista de recursos de WAF][S09] y la [documentación de GWLB][S24] establecen su alcance. NetworkPolicy requiere un complemento que aplique las políticas; su API no proporciona TLS ni obliga a que todas las conexiones pasen por una puerta de enlace común. [S34]

**La instalación de un dispositivo y la inspección de una solicitud requieren evidencias distintas.** Los criterios de aceptación propuestos permiten establecer:

1. **Ruta**: ¿Esta solicitud pasó realmente por el WAF o firewall designado?
2. **Política**: ¿Qué regla, firma, política de descifrado y excepción se aplicaron?
3. **Resultado**: ¿Las decisiones de permitir/denegar y el comportamiento de la aplicación coinciden con lo esperado?

## 3. Inventariar primero el tráfico {#traffic-inventory}

Use esta plantilla de modelado de amenazas, complétela con los principales, CIDR e ID de recursos reales y marque como no verificadas las rutas que no se hayan observado.

| Flujo | Rutas de entrada o salida que investigar | Control y evidencia |
|---|---|---|
| Usuario → web/API | CloudFront, ALB, balanceadores de carga/dominios/NodePorts adicionales | Asociación de Web ACL, solicitudes legítimas, prueba inocua de bloqueo y resultado de acceso directo al origen |
| Operador → administración | PAN-OS/FortiGate, Panorama/FortiManager, API de EKS, GitOps | Ruta de administración de confianza, autenticación, registros de cambios de administrador/política |
| Servidor de API → webhook | Plano de control y Service de admisión | Acceso al servidor de API, restricciones habituales de cargas de trabajo, certificados y RBAC |
| Pod → externo | SNAT del nodo, NAT Gateway, TGW, IPv4/IPv6, proxies | Destinos permitidos/denegados, direcciones antes/después de la traducción y sesiones de firewall |
| Pod → Pod/base de datos | Mismo nodo, misma VPC, VPC diferente | Políticas de CNI, grupos de seguridad de bases de datos, autorización de servicios y pruebas bidireccionales |
| Pod → servicio de AWS | PrivateLink, puntos de enlace de puerta de enlace de S3/DynamoDB, puntos de enlace públicos | Políticas de IAM/recursos/puntos de enlace y ruta de conexión observada |
| CI/CD → clúster | Roles OIDC, registro, controlador de GitOps | Firmas/digests, privilegio mínimo y cambios auditados |

La inspección centralizada de TGW cubre el **tráfico enrutado a través de TGW**. No suponga que incluye el tráfico de Pod en el mismo nodo, las rutas locales de VPC, el emparejamiento ni las rutas de puntos de enlace separados. Compruebe conjuntamente el enrutamiento y el CNI. [S29] [S30] [S34]

### Actualización de diciembre de 2026: Network Scanning de Security Hub comprueba la accesibilidad real desde Internet

Network Scanning de Security Hub, [presentado el 8 de julio de 2026](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-security-hub-network-scanning/), sondea recursos desde direcciones IP propiedad de AWS y fuera de sus cuentas, e informa cada puerto accesible como un hallazgo OCSF con evidencia: banner TCP, metadatos HTTP, certificado TLS y servicio detectado. La [guía del usuario](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-network-scanning.html) enumera instancias EC2 con una IP pública, Elastic IP, NLB, ALB, CLB y, desde el [anuncio del 16 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-rds/), instancias de base de datos RDS que tienen habilitado el acceso público. Estuvo disponible en AWS GovCloud (US) el [5 de noviembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-govcloud/). Los anuncios indican que está habilitado de forma predeterminada para los nuevos clientes de Security Hub y que está incluido en Security Hub Essentials sin costo adicional; la guía del usuario lo describe como una función opcional que las cuentas existentes habilitan individualmente o mediante una política de configuración, y las cuentas miembro no pueden deshabilitarlo si una política lo habilitó.

Úselo como evidencia para la tabla anterior:

- Según la convención de esta guía (CloudFront es la única entrada pública, los balanceadores de carga son internos y el cómputo no tiene IP pública), el resultado esperado es **ningún hallazgo de puertos accesibles** en sus cuentas. Un puerto accesible en una instancia EC2, una EIP, un balanceador de carga o una instancia RDS indica una ruta que falta en el inventario.
- No reemplaza la prueba de acceso directo al origen. Las distribuciones de CloudFront no son un tipo de recurso compatible y solo se analizan direcciones IPv4, por lo que la exposición IPv6 requiere su propia comprobación.
- Los recursos existentes se analizan en unas 24 horas desde la habilitación y se vuelven a analizar aproximadamente cada 12 horas; es posible que no se detecten los recursos de corta duración. Que no haya hallazgos para un recurso compatible significa que aún no se ha analizado, no que esté cerrado.
- La etiqueta `SecurityHubNetworkScanExclusion` detiene el análisis y cierra los hallazgos activos de ese recurso. Trate su incorporación como una excepción de inspección con una persona responsable y una fecha de vencimiento (sección 4).

## 4. Responsabilidad de la arquitectura

Para aplicaciones públicas, consulte [protección de WAF y del origen](./14-waf-edge-api-security.md). Para la inspección de tráfico saliente y entre VPC, consulte el [diseño de NGFW](./15-ngfw-paloalto-fortinet.md) y [GWLB/GENEVE](./16-gwlb-geneve-inspection.md). Dentro de la VPC, conecte estos controles con NetworkPolicy, los grupos de seguridad y mTLS.

Ejemplo de división de responsabilidades:

| Responsable | Responsabilidad propuesta | Revisión de cambios |
|---|---|---|
| Equipo de aplicaciones | Autenticación, autorización, Schema y cargas | Protección de aplicaciones tras las excepciones del WAF |
| Equipo de plataforma | EKS, controladores, CNI, admisión y GitOps | Límites de permisos de webhook, Pod y AWS |
| Equipo de redes | TGW, rutas de VPC, GWLBE, NAT y capacidad de los dispositivos | Rutas de solicitud/respuesta, fallo de AZ y vías de omisión |
| Equipo de seguridad | Políticas de inspección, firmas, investigaciones y vencimiento de excepciones | Eficacia del bloqueo, evidencia de detección y recuperación |
| Comandante del incidente | Decisiones de contención, evidencia y recuperación | Impacto empresarial, reemplazo de credenciales y nuevas pruebas |

Separe la autoridad para cambiar las rutas predeterminadas de la autoridad para conceder excepciones de inspección. Registre el alcance de las vías de omisión de emergencia, el motivo, la fecha de vencimiento y la persona responsable de la recuperación. Esta es una propuesta organizativa, no una conclusión basada en la inspección de una cuenta de AWS.

## 5. Evidencia de detección {#detection-evidence}

| Comportamiento | Correlacionar | Limitación de una sola fuente |
|---|---|---|
| Inicio de sesión de administrador seguido de la creación de una cuenta/política | Registros de autenticación/configuración del dispositivo, administrador central y rutas de administración | Un dispositivo comprometido puede proporcionar registros locales menos fiables |
| Eliminación/excepción de WAF o bypass de inspección | Cambios de AWS, asociaciones de Web ACL, cambios de rutas/grupos de seguridad y acceso a la aplicación | Cero bloqueos no demuestra que la aplicación de controles funcione correctamente |
| Compromiso de un controlador seguido de acceso a Secret | Auditoría de Kubernetes, RBAC del controlador y comportamiento en tiempo de ejecución | Los registros de acceso web no cubren todos los ataques a webhooks |
| Sospecha de exfiltración | Observaciones de CNI, sesiones de firewall, direcciones antes de NAT y auditoría de aplicaciones/API de AWS | VPC Flow Logs no contienen las cargas de la aplicación ni los resultados de autorización |
| Reingreso después de aplicar parches | Cuentas de administrador/VPN, diferencias de configuración y uso de credenciales | Los números de versión no demuestran que se haya eliminado el acceso persistente |

Fortinet documenta la creación de administradores y los cambios de configuración. EKS documenta la naturaleza de metadatos de Flow Logs y las dificultades para atribuir actividad cuando cambian las direcciones de Pod. [S05] [S33]

La detección de amenazas de GuardDuty, la gestión de vulnerabilidades de Inspector, la exposición/correlación de Security Hub y las comprobaciones de configuración de CSPM tienen distintos propósitos. Verifique la cobertura de los servicios que ya utiliza y luego correlacione los registros de red, dispositivos y aplicaciones por hora e identidad de recurso. Consulte [prácticas de seguridad de EKS](./06-eks-security-best-practices.md) para obtener detalles de los servicios.

### Actualización de diciembre de 2026: contexto de tiempo de ejecución para priorizar hallazgos

Estos cambios de Security Hub, Inspector y GuardDuty ayudan a decidir qué detección o vulnerabilidad atender primero. Son señales de priorización, no pruebas de compromiso ni de seguridad.

| Cambio | Qué incorpora | Uso en este capítulo | Limitación |
|---|---|---|---|
| [Reglas de detección opcionales de GuardDuty para Runtime Monitoring](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-runtime-optional-detection-rules/) (2026-10-19) | Más de 50 reglas para actividad de procesos, archivos y red que es habitual en un entorno y sospechosa en otro, como modificar archivos sudoers o deshabilitar el registro de auditoría. Abarca instancias EC2, Amazon EKS y Amazon ECS (tanto en EC2 como en Fargate); 13 tipos de hallazgo asignados a MITRE ATT&CK, incluidos los nuevos `CredentialAccess:Runtime/SensitiveFileRead` y `Exfiltration:Runtime/SuspiciousCommand` | La fila «compromiso de un controlador seguido de acceso a Secret»: evalúe las reglas de lectura de archivos sensibles y comandos sospechosos en los nodos donde se ejecutan controladores de ingreso y admisión | La [ejecución de prueba](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html) emite métricas de CloudWatch, pero no hallazgos, y caduca tras 14 días. El nodo necesita cobertura de Runtime Monitoring ([seguridad en tiempo de ejecución](./08-runtime-security.md)) |
| [Security Hub detecta software vulnerable en ejecución en EC2](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-detects-vulnerable-software/) (2026-11-16) | Atributo de exposición «La instancia EC2 ejecuta software con una vulnerabilidad conocida», con una calificación más alta que la misma vulnerabilidad en software que no está en ejecución. Correlaciona GuardDuty Runtime Monitoring con Inspector VM Scanner | Orden de aplicación de parches para nodos de trabajo de EKS en EC2 | Solo instancias EC2 y únicamente cuando existen ambas fuentes de datos |
| [Alcance en tiempo de ejecución de Inspector para ECR y EC2](https://aws.amazon.com/about-aws/whats-new/2026/11/inspector-runtime-reachability/) (2026-11-23) | Imágenes de contenedor: indica si el paquete vulnerable está dentro de las rutas definidas por `WORKDIR`, `ENTRYPOINT` o `CMD`. EC2: indica si se observó el paquete en ejecución como proceso durante el análisis más reciente (Inspector VM Scanner basado en agente) | Ordene las correcciones de imágenes para las cargas de trabajo de EKS; consulte [seguridad de imágenes](./07-image-security.md) | «Potencialmente accesible» para las imágenes es una heurística basada en la disposición. Se aplica primero a los nuevos hallazgos; los hallazgos existentes se completan con estos datos progresivamente |
| [Security Hub infiere la criticidad de recursos a partir del software instalado y el uso](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-resource-criticality/) (2026-11-17) | El software instalado y el uso de recursos se suman a las etiquetas y los nombres como señales de criticidad que se utilizan para clasificar las exposiciones | Reduce la cantidad de recursos con criticidad desconocida en la lista de exposición | La criticidad se infiere; confírmela para los recursos de los que depende su negocio |
| [Inventario de SBOM de Security Hub](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-sbom-inventory/) (2026-11-06) | Inventario de paquetes de toda la organización, creado a partir de los SBOM que Inspector genera para instancias EC2, imágenes ECR y funciones Lambda, filtrable por cuenta y región y consultable mediante la API | El paso de clasificación de la sección 6: responda «¿Dónde está instalado el paquete afectado?» | Solo se completa donde Inspector está habilitado; los recursos que Inspector no analiza no aparecen |

## 6. Respuesta ante un posible compromiso

NIST SP 800-61r3 conecta la detección, la respuesta y la recuperación con una gestión de riesgos más amplia. El siguiente procedimiento para dispositivos/EKS es una propuesta operativa de esta guía. [S08]

1. **Clasificar**: Establezca el producto, la rama, la función, la exposición y el alcance de la investigación afectados. Distinga los activos vulnerables de aquellos que muestran evidencias de compromiso. Para encontrar los Pod que contienen un paquete determinado, [busque por el digest en imageID](./19-image-package-records.md).
2. **Preservar la evidencia**: Registre las horas UTC, las revisiones de configuración, las cuentas de administrador/VPN, los registros de autenticación/sistema/amenazas y los cambios en la nube. Contenga al mismo tiempo si retrasar la contención aumentara el daño; documente la decisión.
3. **Contener**: Restrinja las rutas de administración y las cargas de trabajo afectadas mientras identifica las dependencias de recuperación aprobadas, incluidas las del plano de control, DNS y registro.
4. **Eliminar el acceso**: Siga los procedimientos del proveedor para eliminar cuentas, configuraciones y cambios del sistema de archivos no autorizados. Cuando sea necesario, reconstruya a partir de imágenes verificadas y configuraciones de confianza; no restaure a ciegas configuraciones sospechosas.
5. **Reemplazar los secretos**: Según la exposición, revise las credenciales de administrador/VPN/LDAP/AD/API/nube, los certificados y las sesiones. Cambiar una sola contraseña de firewall no es suficiente.
6. **Demostrar la recuperación**: Vuelva a probar el acceso denegado a la administración, las funciones empresariales legítimas, las pruebas inocuas de bloqueo, el tráfico saliente, el fallo de AZ y la recopilación de registros.
7. **Mejorar**: Analice las causas, la duración de la exposición, las excepciones, los retrasos de detección y los permisos de cambio; actualice los controles y los procedimientos operativos.

Fortinet recomienda tratar el sistema/configuración como comprometido cuando se confirmen indicadores, restaurar o auditar la configuración y rotar las credenciales conectadas. Su análisis de persistencia también exige revisar la configuración. [S05] [S07]

### Actualización de diciembre de 2026: planes de corrección y AWS Continuum

Los [planes de corrección](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-security-hub-remediation-plans/) de Security Hub (2026-10-01) agrupan los hallazgos de exposición que comparten una causa raíz, de modo que corregir un recurso subyacente, como una política con permisos excesivos, resuelve o reduce varias exposiciones. Cada plan incluye una prioridad Crítica, Alta, Media o Baja, una evaluación del impacto e instrucciones paso a paso con ejemplos de AWS CLI, Terraform, CloudFormation, Python y CDK; además, los agentes de IA pueden leer los planes mediante la API. Úselos en el paso 7 para agrupar las correcciones. Antes de aplicar cualquier cambio generado, revíselo según las convenciones de esta guía: ningún balanceador de carga expuesto a Internet, ninguna IP pública en el cómputo y ningún ingreso `0.0.0.0/0` ni `::/0`.

AWS Continuum valida qué hallazgos son explotables y propone parches a través de su proceso de revisión. Continuum for threats, en vista previa controlada en US East (N. Virginia), US West (Oregon) y Europe (Frankfurt) (Asia Pacific (Seoul) no figura), investiga señales de GuardDuty, CloudTrail y AWS Config y, según el [anuncio del 1 de diciembre de 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/), puede poner en cuarentena credenciales de IAM comprometidas y aislar instancias EC2. Cada tipo de respuesta comienza en modo de aprendizaje, donde una persona aprueba todas las acciones. La contención automatizada no reemplaza la preservación de evidencia (paso 2) ni el reemplazo de secretos (paso 5). Consulte [AWS Continuum](./18-aws-continuum.md).

## 7. Secuencia de adopción y criterios de finalización

Lo siguiente es un plan de ejecución adaptable, no un SLA del proveedor ni un plazo para corregir incidentes.

| Etapa | Trabajo | Evidencia de finalización |
|---|---|---|
| Inicial | Inventariar la administración pública, el ingreso retirado, las CVE explotadas activamente y las vías de omisión del origen | Registros de activos/exposición/rama afectada/responsable y acciones correctivas |
| Etapa 1 | Validar el registro/reglas de WAF, la detección de cambios de administrador y los límites de webhook/Pod | Resultados de permitir/denegar e ID de las políticas efectivas |
| Etapa 2 | Inspección de tráfico saliente/entre VPC, prueba de concepto de Palo Alto/Fortinet y rutas simétricas de GWLB | Capturas de solicitud/respuesta, ubicación de NAT y pruebas de fallos |
| Etapa 3 | Capacidad, actualizaciones, recuperación y ciclo de vida de excepciones | Mediciones de SLO, ejercicios de recuperación y procedimientos de cambio revisados |

No se base únicamente en el porcentaje de bloqueos. Haga un seguimiento conjunto de la **cobertura de las rutas de inspección, las pruebas de omisión del origen, los cambios no autorizados de administrador, los registros faltantes, el tiempo de recuperación y los errores de tráfico legítimo**. No declare cifras de rendimiento ni disponibilidad hasta haberlas medido.

## Continúe aprendiendo

- [Seguridad de WAF, Edge y API](./14-waf-edge-api-security.md)
- [NGFW de Palo Alto y Fortinet](./15-ngfw-paloalto-fortinet.md)
- [Inspección de GWLB y GENEVE](./16-gwlb-geneve-inspection.md)
- [AWS Continuum](./18-aws-continuum.md)
- [Cuestionario del capítulo](../quizzes/security/13-defense-in-depth-incident-response-quiz.md)

## Referencias y base de investigación

Fuentes primarias S01 a S34 consultadas el 2026-10-15; las actualizaciones de diciembre de 2026 citan sus fuentes en el texto, consultadas el 2026-12-15. Antes de hacer cambios, vuelva a comprobar los avisos y las restricciones correspondientes al producto/rama seleccionados.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S02: Kubernetes: declaración sobre el retiro de ingress-nginx][S02]
- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: análisis del abuso de SSO en FortiOS][S05]
- [S06: CISA: catálogo de vulnerabilidades explotadas conocidas][S06]
- [S07: Fortinet: análisis de la actividad de actores de amenazas][S07]
- [S08: NIST SP 800-61r3][S08]
- [S09: AWS WAF: asociar una Web ACL][S09]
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
