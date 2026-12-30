# 08. Elastic Load Balancing para Envoy: un plano de datos de Envoy administrado

> **Última actualización**: 28 de diciembre de 2026
> **Límites del laboratorio**: solo ejercicio de escritorio. Escribes en papel un registro de decisión de migración; este capítulo no crea ningún proxy, balanceador de carga, distribución de CloudFront, grupo de seguridad, rol de IAM ni objeto de Kubernetes, y no envía tráfico a ningún sistema. El YAML de abajo es para leer, no para aplicar.
> **Estado de verificación**: El 15 de diciembre de 2026 se leyeron la publicación de AWS What's New del 25 de noviembre de 2026; la *Guía del usuario de ELB para Envoy* (qué es, cómo funcionan los proxies, cómo el proxy ejecuta Envoy, límites de configuración, AWS WAF, métricas, registros, cifrado, cuotas, ver métricas del proxy, TLS con un certificado de ACM, usar ELB para Envoy con Kubernetes, descripción general de Kubernetes y primeros pasos); las páginas de preguntas frecuentes y precios de Elastic Load Balancing; la página de orígenes de VPC de CloudFront; la documentación y referencia de CRD de `elb-envoy-remote-infra-provider` v1.0.0, propiedad de AWS; los tipos de API de Envoy Gateway v1.10.0; la página de métricas de CloudWatch de Network Load Balancer; y las páginas del protocolo xDS de Envoy, comprobaciones de estado, línea de comandos, Wasm, estadísticas de clúster y estadísticas del administrador de conexiones HTTP. **No verificado**: que un proxy de ELB para Envoy pueda ser un origen de VPC de CloudFront (la página de CloudFront solo enumera ALB, NLB e instancias EC2, por lo que este capítulo lo considera no compatible); cuánto tiempo drena cada nodo durante un parche aplicado por AWS (solo está documentado el drenaje de 60 segundos para las actualizaciones de configuración que haces tú); cómo se mueve un proxy existente a una versión secundaria más reciente de Envoy; cómo se usa un grupo de destino como destino de proxy; y cualquier relación con el fin de soporte de AWS App Mesh. No se implementó ni midió nada. El [apéndice de Tokio](#measured-tokyo) al final, añadido el 28 de diciembre de 2026, informa las mediciones publicadas en una serie de publicaciones y queda fuera de esta declaración.

Al terminar este capítulo, deberías poder explicar qué opera AWS y de qué sigues siendo responsable cuando Envoy se ejecuta como proxy de Elastic Load Balancing (ELB) para Envoy; cómo llega la configuración al proxy; dónde encaja en comparación con ALB, NLB, GWLB, VPC Lattice, Envoy Gateway autoadministrado y una puerta de enlace de entrada de Istio; cómo una instalación de Envoy Gateway traslada su plano de datos a este servicio; y qué hechos hacen que una migración sea un **no-go** hoy.

Este capítulo no vuelve a enseñar los objetos de Gateway API (consulta [Kubernetes Gateway API](./04-gateway-api.md)) ni AWS Load Balancer Controller (consulta [AWS Load Balancer Controller](./03-aws-lb-controller.md)). La ruta perimetral del curso (CloudFront → origen de VPC → ALB o NLB interno) se encuentra en el [cuaderno experto 08](./expert/08-cdn-edge-delivery.md#edge-origin-path); el diseño de WAF perimetral, en el [cuaderno experto 09](./expert/09-edge-security-waf-ddos.md) y [WAF, Edge y seguridad de API](../security/14-waf-edge-api-security.md). La ubicación del balanceo de carga L4 y L7 en la nube se resume en [Fundamentos de redes, parte 4](../basics/06-network-fundamentals-part4.md). Los capítulos relacionados sobre el funcionamiento interno de los balanceadores L4 ([cuaderno experto 10](./expert/10-l3-l4-switching-load-balancing.md)) y la creación de reglas de WAF ([cuaderno experto 11](./expert/11-waf-rule-engineering.md)) profundizan en esas capas.

**Preparación:** un editor de texto y la documentación de AWS y Envoy Gateway. No se necesita una cuenta de AWS. Si lo construyes por tu cuenta, incurrirás en cargos por hora de ELB para Envoy y por Load Balancer Capacity Unit (LCU), cargos de EC2 o EKS por los destinos y el plano de control, transferencia de datos y cargos de CloudWatch; **es responsabilidad del alumno asumir esos costos y limpiar los recursos**. En GA, el producto no se ofrece en Asia Pacífico (Seúl) (sección 11).

## 1. Lee con una pregunta que responder

Los números y el comportamiento de este capítulo proceden de las páginas de la primera columna. Lee cada una con la pregunta de la última columna en mente.

| Leer | Por qué importa | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [¿Qué es ELB para Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [What's New: GA](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | Alcance y reparto de responsabilidades | ¿Qué tres elementos enumera la guía del usuario como responsabilidad tuya, y cuáles cuatro como responsabilidad del servicio? |
| [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | Entrega de la configuración | ¿Qué campos de bootstrap se aceptan y qué ocurre con una configuración que pasa la API pero falla `envoy --mode validate`? |
| [Límites de configuración y características no compatibles](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | Compatibilidad de extensiones | ¿Qué características de Envoy debes eliminar antes de una migración y qué runtime de Wasm es el único que se acepta? |
| [Cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [Restringir el acceso con orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | Ubicación de red | ¿Puede el proxy ser `internal` y figura en la lista de recursos a los que puede apuntar un origen de VPC de CloudFront? |
| [Descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [Guía de migración del controlador](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | Ruta de EKS | ¿Por qué la migración se hace en paralelo en lugar de cambiar la instalación existente de Envoy Gateway? |
| [Métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | Evidencia | ¿Qué métrica de ALB no tiene un nombre equivalente y en qué unidad se informa `UpstreamResponseTime`? |
| [Precios de ELB: ELB para Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/), [Cuotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | Costos y límites | ¿Qué dimensión de LCU aumenta al añadir Wasm o autorización externa? |

Después de leer, dibuja la ruta de solicitud de un Gateway y señala quién es responsable de cada bloque: AWS, tu equipo de plataforma o tu equipo de aplicación. La sección 4 incluye la respuesta para que puedas compararla.

## 2. Por qué usar un Envoy administrado

Los equipos que ejecutan Envoy por su cuenta como entrada de Kubernetes (Envoy Gateway, Contour, una puerta de enlace de entrada de Istio o Envoy sin más) son responsables de cuatro tipos de trabajo que no tienen nada que ver con el enrutamiento:

| Trabajo | Qué significa para una flota autoadministrada |
|---|---|
| **Ritmo de aplicación de parches** | Cada versión de seguridad de Envoy debe propagarse a todos los proxies, al igual que al sistema operativo o la imagen del nodo subyacentes. El [resumen de Istio](../service-mesh/istio/README.md) del repositorio muestra el patrón: un único boletín de seguridad de Istio abarcó varias vulnerabilidades de Envoy, y la solución es una actualización que programas tú |
| **Ventana de exposición a CVE** | Entre la divulgación y el despliegue de la actualización, el proxy perimetral ejecuta un binario que se sabe vulnerable |
| **Escalado** | Cantidad de réplicas, HPA, PodDisruptionBudgets, capacidad de nodos en las zonas de disponibilidad y el NLB que se encuentra delante |
| **Radio de impacto** | Un proxy que comparte nodos con cargas de trabajo comparte su kernel; una vulnerabilidad de día cero en el proxy se convierte en un problema a nivel de nodo |

La solución habitual es ALB, que AWS opera y mantiene actualizado. El precio es renunciar a la programabilidad de Envoy: ALB evalúa sus propias reglas y acciones, pero no puedes cargarle un script Lua, un filtro Wasm ni un servicio de procesamiento externo.

ELB para Envoy apunta al espacio intermedio. AWS explica que ejecuta Envoy de código abierto en **instancias EC2 dedicadas con aislamiento de hardware Nitro** para cada balanceador de carga, de modo que «una vulnerabilidad de día cero en Envoy queda contenida en tu balanceador de carga», mientras tú **aportas tus configuraciones, extensiones y planos de control existentes de Envoy** ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). La página del producto añade que usa «la misma arquitectura de inquilino único que Application Load Balancer» y que el cifrado de VPC está habilitado de forma predeterminada ([página del producto](https://aws.amazon.com/elasticloadbalancing/elbproxy/)). La descripción de la propia guía del usuario es más acotada y conviene tenerla presente: ALB y NLB «son la opción correcta para la mayoría de las necesidades de balanceo de carga estándar»; ELB para Envoy está pensado para los clientes que necesitan el conjunto completo de funciones de Envoy como servicio administrado ([qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)).

## 3. Qué entregas al servicio

Un **proxy** es el recurso que creas. Es el único punto de contacto para los clientes y ejecuta Envoy con tu configuración. Al crearlo, proporcionas ([qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)):

| Entrada | Notas de la guía del usuario |
|---|---|
| Archivo de configuración | Tu **YAML de bootstrap** de Envoy (`configurationFile`) |
| Archivo de configuración (opcional) | Un ZIP de archivos a los que hace referencia el bootstrap, que se extraen en el directorio que Envoy ve como raíz de su sistema de archivos. Se ignora un `envoy.yaml` ubicado en la raíz del archivo |
| Versión del proxy | Versión mayor.secundaria de Envoy (`proxyVersion`). Al lanzamiento solo se acepta `1.40`; AWS aplica versiones de parche y actualizaciones del sistema operativo dentro de esa versión |
| Rol del proxy | Rol de IAM que usa el proxy para publicar registros y llamar a servicios de AWS (por ejemplo, Lambda mediante el filtro `aws_lambda`) |
| Subredes | Al menos dos, en distintas zonas de disponibilidad de una misma VPC |
| Grupos de seguridad | Al menos uno |
| Direccionamiento IP | Configuración independiente para IPv4 e IPv6 (sección 5) |

La configuración llega a Envoy de una de estas tres maneras, todas en la misma flota ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)):

1. **Bootstrap estático**, a través de la consola, AWS CLI (`aws elb-proxy`) o CloudFormation (`AWS::ElasticLoadBalancingProxy::Proxy`). Para cambiarlo, actualizas el proxy.
2. **Tu propio plano de control xDS.** El bootstrap declara el clúster del plano de control en `static_resources` y apunta `dynamic_resources` (LDS, CDS o ADS) a él. «Tú ejecutas tu propio plano de control xDS; ELB para Envoy no proporciona uno» ([Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)).
3. **Envoy Gateway en Amazon EKS**, donde el proveedor de infraestructura remota crea el proxy y Envoy Gateway sirve xDS (sección 8).

El bootstrap está restringido. Solo se aceptan estos campos de nivel superior; cualquier otro campo hace que falle la llamada: `static_resources`, `dynamic_resources`, `hds_config`, `stats_sinks`, `stats_config`, `admin`, `application_log_config`, `cluster_manager` y `node.cluster` (ningún otro campo de `node`). El servicio administra la línea de comandos de Envoy: establece `--service-node` con el ID de instancia, `--service-cluster` con el nombre del proxy (a menos que se haya establecido `node.cluster`), `--service-zone` con la zona de disponibilidad, los temporizadores de drenaje y el nivel de registro; **no puedes establecer indicadores de la CLI de Envoy** ([Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)).

La validación tiene **dos etapas**. `CreateProxy` y `UpdateProxyConfiguration` comprueban sincrónicamente el YAML frente al esquema de la versión elegida (campos desconocidos, tipos de `typed_config` y restricciones de proto) y fallan con una `ValidationException` que identifica el campo. Antes de iniciar o reiniciar Envoy, el servicio también ejecuta `envoy --mode validate` en la configuración completa; si la configuración falla esta etapa, no se aplica y, durante una actualización, **la configuración anterior sigue atendiendo el tráfico**. Esta segunda etapa también incluye las comprobaciones que Envoy realiza al iniciarse, por ejemplo, que exista un archivo al que se hace referencia: un bootstrap que apunta a un archivo ausente del archivo de configuración pasa la llamada a la API, pero falla aquí ([Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)). La aceptación del esquema no demuestra que una extensión esté compilada en la compilación de Envoy del servicio; si falta una extensión, la segunda etapa falla ([límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)).

**TLS con ACM.** Asocias un certificado de ACM (de la misma cuenta y región) al proxy desde la consola o con `aws elb-proxy associate-certificate`, no a través de CloudFormation, y esperas hasta que `aws elb-proxy list-certificate-associations` lo muestre como `active`. El `DownstreamTlsContext` del listener indica entonces el certificado mediante su ARN en `common_tls_context.tls_certificate_sds_secret_configs`, sin `sds_config`; el proxy proporciona el certificado en tiempo de ejecución, por lo que no hay ninguna clave privada en tu configuración ([Terminar TLS con un certificado de ACM](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)).

### Ejemplo práctico: clasificar un bootstrap antes de la migración

Un bootstrap autoadministrado para un Envoy perimetral contiene los cinco elementos siguientes. Clasifica cada uno usando las páginas anteriores.

| Elemento del bootstrap existente | Veredicto | Motivo |
|---|---|---|
| `static_resources` con un `xds_cluster` y `dynamic_resources.ads_config` | Conservar | Se aceptan ambos campos; xDS es compatible sin restringir los tipos de actualización |
| `node.id: edge-1` | Eliminar | Solo se acepta `node.cluster`; el servicio establece el ID del nodo con el ID de instancia |
| `envoy.access_loggers.file` en el administrador de conexiones HTTP | Sustituir | Se rechazan los registradores de archivo, stderr y stdout, incluso si se entregan por xDS; usa registradores de OpenTelemetry, gRPC HTTP o TCP, o Fluentd |
| `--concurrency 4` en los argumentos del contenedor | Quitar | El servicio administra los indicadores de la CLI |
| Un filtro Wasm con `vm_config.runtime: envoy.wasm.runtime.wamr` | Cambiar | Solo se acepta V8 (`envoy.wasm.runtime.v8`); si el runtime está vacío, se usa V8 de forma predeterminada |

## 4. Reparto de responsabilidades y ruta de solicitud

<a id="responsibility-split"></a>

| Aspecto | AWS | Tú | Fuente |
|---|---|---|---|
| Cómputo del proxy y flota | Ejecuta y opera la flota «en la cuenta de ELB para Envoy», con instancias EC2 dedicadas aisladas mediante Nitro | No tienes que dimensionarla; no hay réplicas ni HPA | [Usar ELB para Envoy con Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| Escalado y disponibilidad | Mide la carga, escala y se ejecuta en al menos dos zonas de disponibilidad | Eliges las subredes y mantienes direcciones IP libres en ellas | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| Parches del sistema operativo | Aplica parches periódicos al sistema operativo | Nada | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Parches y CVE de Envoy | Supervisa los CVE y aplica versiones de parche de Envoy dentro de la versión secundaria que elegiste; cualifica las nuevas versiones de código abierto; realiza actualizaciones graduales en todas las zonas de disponibilidad con reversión automática si se degrada el tráfico (preguntas frecuentes) | Eliges la versión secundaria; planificas las actualizaciones cuando AWS Health Dashboard avisa de que se acerca el fin de soporte | [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/), [página del producto](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| Ciclo de vida de versiones | Admite cada versión de Envoy en el servicio durante dos años (las preguntas frecuentes lo comparan con un año en el proyecto upstream) | Migra antes del fin de soporte | [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Configuración de Envoy | La valida en dos etapas; inyecta un inspector TLS con JA3/JA4, extensiones de administración y de estado y, si se asocia una ACL web, el filtro AWS WAF | Corrección, ajuste del rendimiento, depuración y herramientas de visibilidad | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Plano de control | No proporciona ninguno | Tu servidor xDS (por ejemplo, Envoy Gateway): su disponibilidad, certificados y actualizaciones | [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| Extensiones y sus servicios | Ejecuta la compilación de Envoy | Scripts Lua, módulos Wasm, servicios `ext_proc` y `ext_authz`, y su capacidad | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Red | Coloca ENI del plano de datos en tus subredes | Subredes, grupos de seguridad, enrutamiento a los destinos, rol del proxy, certificados de ACM, ACL web y clave de KMS opcional | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [cifrado](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

Presta atención a la atribución. La lista de responsabilidades de la guía del usuario dice «aplicar parches periódicos al sistema operativo» y «cualificar nuevas versiones de Envoy de código abierto»; la aplicación automática de parches de **Envoy** para CVE se menciona en la publicación de What's New, las preguntas frecuentes y la declaración de que se aplican versiones de parche dentro de una versión. Considera la promesa de reversión de las preguntas frecuentes como un comportamiento del servicio que debes verificar en tus propios registros de cambios, no como un sustituto de tus propias pruebas canary.

<a id="request-path"></a>

El diagrama contrasta la ruta perimetral del curso, verificada para Envoy Gateway autoadministrado, con la ruta que admite hoy ELB para Envoy. La línea discontinua señala la brecha que se explica en la sección 5.

```mermaid
flowchart LR
  subgraph today["Today: self-managed Envoy Gateway (course edge pattern)"]
    CF1["CloudFront"] --> VO1["VPC origin"] --> NLB1["internal NLB<br/>security group attached"] --> EP1["Envoy proxy pods<br/>you patch and scale"] --> BP1["Backend pods"]
  end
  subgraph managed["ELB for Envoy: VPC-internal clients"]
    CL2["Clients in the VPC<br/>or connected networks"] --> PX2["internal proxy ENIs<br/>your subnets, your SGs"]
    PX2 -->|"pod IPs from EDS"| BP2["Backend pods"]
    PX2 -->|"xDS, mTLS, TCP 18000"| EG2["Envoy Gateway pod<br/>plus provider sidecar"]
    EG2 -->|"ELB for Envoy and EC2 APIs"| API2["ELB for Envoy API"]
  end
  CF2["CloudFront"] -.->|"not a documented VPC origin type"| PX2
```

Lee la ruta administrada de izquierda a derecha: los clientes resuelven el nombre DNS del proxy, el tráfico entra por las ENI del plano de datos en tus subredes, sujeto a tus grupos de seguridad y a la ACL web opcional, Envoy ejecuta tu configuración y se conecta a los destinos ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). Con Envoy Gateway, el proxy obtiene la configuración de las direcciones IP de los Pods de Envoy Gateway a través de TCP 18000 con TLS mutuo, descarga módulos Wasm por TCP 18002 y envía el tráfico **directamente a las direcciones IP de los Pods**, lo que requiere que estas sean enrutables en la VPC, por ejemplo, con Amazon VPC CNI ([controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)).

## 5. Ubicación de red: esquema, grupos de seguridad y la brecha de CloudFront

<a id="edge-gap"></a>

**Esquema.** Cada proxy tiene una configuración de IPv4 y otra de IPv6; cada una puede ser `off`, `internal` o `internet-facing`. Ambas no pueden ser `off`, y se rechaza mezclar `internal` con `internet-facing` entre las dos familias. La configuración es **inmutable**: cambiarla requiere un proxy nuevo con un nombre DNS nuevo. El nombre principal de un proxy interno es `internal-<dnsName>`; las direcciones IPv4 internas proceden del CIDR principal de la subred ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). Por tanto, existe un esquema interno, solo para VPC, que es el que exige este curso.

**Grupos de seguridad.** Se necesita al menos uno, en la VPC del proxy, para controlar qué tráfico llega al proxy y qué tráfico puede enviar. El ejemplo de IPv6 de la guía del usuario menciona una fuente `::/0` para un proxy orientado a Internet; este curso no utiliza proxies orientados a Internet, por lo que tus fuentes entrantes se limitan a CIDR privados, listas de prefijos o referencias a grupos de seguridad. El controlador de Envoy Gateway añade su propia trampa: cuando administra el grupo de seguridad frontal, **si no se establece `ingressCidrs`, el valor predeterminado es `0.0.0.0/0` (más `::/0` con IPv6), lo que en un proxy interno significa cualquier persona de la VPC o de las redes conectadas** ([controlador: grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)). Establece siempre `ingressCidrs` con los rangos de los clientes o aporta tus propios grupos de seguridad. `ingressPrefixLists` añade listas de prefijos administradas como fuentes además de los CIDR; no sustituye el valor predeterminado `0.0.0.0/0` cuando no se establece `ingressCidrs`. El controlador mantiene las reglas entrantes del grupo frontal exactamente sincronizadas con los listeners y estas fuentes, y **elimina en la siguiente reconciliación cualquier regla que se añada manualmente**; por eso, un puerto adicional (como `19001` para Prometheus) requiere grupos de seguridad propios.

**Seguimiento de conexiones.** Los flujos que necesitan seguimiento de conexiones del grupo de seguridad están limitados por tiempos de espera fijos que no pueden ampliarse mediante la configuración de Envoy: 4.000 segundos de inactividad para TCP establecido, 30 segundos para un flujo único de solicitud-respuesta UDP y 60 segundos para un flujo UDP.

**Dirección del cliente.** La guía de migración del controlador indica que los backends ven **una dirección propiedad de AWS**, no la del cliente, en `X-Forwarded-For` y `X-Envoy-External-Address`. Antes de migrar, hay que rediseñar cualquier lógica de autorización, limitación de velocidad o auditoría que se base en la IP del cliente.

**Direcciones e integraciones que todavía no se ofrecen.** La misma guía indica que no hay **direcciones IP estáticas (como Elastic IP), servicio de endpoint de AWS PrivateLink ni endpoint de AWS Global Accelerator**, y recomienda a los usuarios de NLB que dependan de ellos no migrar todavía ([guía de migración](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)).

**La brecha de CloudFront.** La única entrada pública del curso es CloudFront mediante un origen de VPC a un balanceador de carga interno. La página de CloudFront enumera **Application Load Balancers, Network Load Balancers e instancias EC2** como orígenes de VPC, y excluye Gateway Load Balancers ([orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)). ELB para Envoy no aparece en esa lista, y ninguna página de ELB para Envoy consultada para este capítulo menciona CloudFront. Por tanto:

- **No** expongas un proxy de ELB para Envoy como `internet-facing` para colocar CloudFront delante. Eso incumple la regla del curso de que solo CloudFront sea público y deja un origen directamente accesible desde Internet ([cuaderno experto 09, ocultación del origen](./expert/09-edge-security-waf-ddos.md)).
- No está **documentado** encadenar un ALB o NLB interno delante del proxy (por ejemplo, con destinos IP que apunten a las ENI del proxy). El servicio escala el proxy y administra sus direcciones, por lo que esos destinos podrían quedar obsoletos. Considéralo no verificado y fuera del alcance.
- Para el tráfico perimetral, el diseño compatible actual sigue siendo CloudFront → origen de VPC → ALB o NLB interno, con el plano de datos de Envoy autoadministrado detrás o sin utilizarlo. ELB para Envoy encaja con el tráfico **interno a la VPC**: API internas, puntos de entrada de este a oeste entre redes conectadas a la VPC y entrada de plataforma a la que los clientes acceden de forma privada.

Vuelve a comprobar la página de orígenes de VPC antes de cada revisión del diseño; la respuesta solo cambia cuando AWS lo documenta.

## 6. Extensibilidad: qué se conserva y qué no

| Capacidad | Estado en ELB para Envoy | Fuente |
|---|---|---|
| Lua (`envoy.filters.http.lua`, especificador de clúster Lua, comparador de cadenas Lua) | Compatible con una biblioteca estándar restringida: `io`, `debug`, `package`, `ffi`, `jit` no están disponibles; `load`, `require`, `collectgarbage` y similares no están disponibles; `os` se limita a `clock`, `date`, `difftime`, `time`; solo texto fuente, no bytecode | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | Solo runtime V8, para filtros, registradores de acceso, extensiones de bootstrap y receptores de estadísticas | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Procesamiento externo (`ext_proc`) | Se indica como personalización compatible | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/), [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Autorización externa (`ext_authz`) | No figura en la lista de elementos no compatibles; la página de precios menciona la «autorización externa» como una configuración que requiere mucho cómputo, y el controlador de Envoy Gateway abre reglas de grupos de seguridad de nodos para servicios `ext_authz` de una `SecurityPolicy`. Demuéstralo para cada configuración en la etapa `envoy --mode validate` | [precios](https://aws.amazon.com/elasticloadbalancing/pricing/), [controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Invocación de Lambda (`envoy.filters.http.aws_lambda`) | Documentada; firma con el rol del proxy | [invocar Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| Módulos dinámicos (`envoy.*.dynamic_modules`) | **No compatibles** | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Registradores de acceso de archivo, stderr y stdout, y `admin.access_log_path` | **Rechazados**, incluso por xDS; no se aplica la actualización que los contiene | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Campos de espacio de nombres de red e indicadores de la CLI de Envoy | **No compatibles** | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Interfaz de administración | No se expone; si está habilitada, solo se aplican los controles de acceso, las rutas y los métodos que documenta el servicio | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Limitación de velocidad global (Envoy Gateway) | **No compatible** con el proveedor remoto; usa `type: Local` (se cuenta por instancia de proxy) | [controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**Upstreams y destinos.** No hay grupos de destino ni tipos de destino al estilo de ALB que debas elegir: los upstreams son clústeres de Envoy definidos en tu configuración o recibidos por xDS. La sección de arquitectura enumera Pods de EKS, instancias EC2 «o grupos de destino» como ejemplos de destinos; las páginas consultadas no describen cómo se hace referencia a un grupo de destino, por lo que aquí se omite. Por tanto, la comprobación del estado de los destinos corresponde a Envoy (comprobaciones activas en los clústeres, detección de valores atípicos o un servicio de descubrimiento de estado mediante el campo `hds_config` admitido), según lo configures tú ([comprobación del estado de Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)).

**AWS WAF.** Es opcional y requiere tu propia ACL web regional. El servicio inserta el filtro WAF inmediatamente antes del filtro de enrutador de cada `HttpConnectionManager`, por lo que inspecciona las solicitudes **después de que se ejecuten tus propios filtros HTTP**; envía encabezados y hasta los primeros 64 KB del cuerpo (la cantidad que inspecciona AWS WAF sigue sujeta al límite de inspección de cuerpos del paquete de protección: 16 KB de forma predeterminada, configurable hasta 64 KB, según la [Guía para desarrolladores de AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)); el tráfico que atraviesa otros filtros de red, como `tcp_proxy` sin más, no se inspecciona; HTTP/3 no puede usar huellas JA3/JA4; y **de forma predeterminada, las solicitudes se bloquean cuando AWS WAF no está disponible** (`waf.fail_open.enabled` es `false`) ([AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)). El orden de los filtros importa si usas un `ext_authz` personalizado: el filtro de autorización ve la solicitud antes que WAF.

## 7. Matriz de decisión

<a id="decision-matrix"></a>

Las celdas de ALB, NLB, GWLB, VPC Lattice e Istio se mantienen cualitativas y enlazan a las páginas del curso donde se tratan; la columna de ELB para Envoy se basa en las secciones 3 a 6 y 11.

| Opción | Capa | Extensibilidad | Plano de control | Quién aplica parches al plano de datos | Modelo de costos | Integración con Kubernetes | Detrás de un origen de VPC de CloudFront |
|---|---|---|---|---|---|---|---|
| **ALB** | HTTP/HTTPS L7 | Reglas y acciones de listener, autenticación integrada; sin filtros personalizados | AWS (API de ELB) | AWS | Por hora más LCU ([precios](https://aws.amazon.com/elasticloadbalancing/pricing/)) | Ingress y Gateway API mediante [AWS Load Balancer Controller](./03-aws-lb-controller.md) | Sí |
| **NLB** | TCP/UDP/TLS L4 | Ninguna en L7 | AWS | AWS | Por hora más NLCU (Network Load Balancer Capacity Unit) | `Service` de tipo `LoadBalancer` mediante el controlador ([NLB interno](./03-aws-lb-controller.md)) | Sí, con un grupo de seguridad asociado |
| **GWLB** | Dirige el tráfico a través de dispositivos virtuales de terceros ([preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/)) | Lo que haga el dispositivo | AWS y el proveedor del dispositivo | AWS (LB), tú o el proveedor (dispositivos) | Por hora más GLCU (Gateway Load Balancer Capacity Unit); los endpoints se cobran aparte | No es un destino para un controlador de entrada | No (excluido) |
| **ELB para Envoy** | L4 y L7, según lo definan tus listeners de Envoy | Lua (restringido), Wasm (V8), `ext_proc`, `ext_authz` (validar según la compilación); sin módulos dinámicos, registradores de archivo ni indicadores de CLI | **Tuyo**: bootstrap estático o tu servidor xDS | AWS: actualizaciones del SO y versiones de parche de Envoy dentro de tu versión secundaria | Por hora más LCU según bytes procesados, flujos, cómputo y memoria | Proveedor de infraestructura remota de Envoy Gateway (`v1alpha1`) | **No documentado** (sección 5) |
| **Envoy Gateway autoadministrado** | L4 y L7 | Conjunto completo de funciones de Envoy Gateway, incluida la limitación de velocidad global y los registros de acceso a archivos | Envoy Gateway en tu clúster | **Tú** (versiones de Envoy Gateway y Envoy, SO de los nodos) | Cómputo de nodos más el NLB o ALB frontal | Gateway API nativa ([Gateway API](./04-gateway-api.md)) | Sí, a través del NLB frontal |
| **Puerta de enlace de entrada de Istio** | L4 y L7 | `EnvoyFilter`, `WasmPlugin` y política de Istio ([EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)) | istiod | **Tú**, mediante las versiones de Istio ([resumen de Istio](../service-mesh/istio/README.md)) | Cómputo de nodos más el balanceador de carga frontal | API de Istio y Gateway API | Sí, a través de un NLB o ALB frontal |
| **VPC Lattice** | Redes de aplicaciones entre servicios; servicios HTTP/HTTPS/gRPC y acceso independiente a recursos TCP | Reglas de enrutamiento y políticas de autenticación de IAM; sin filtros personalizados | AWS | AWS | Cargos por solicitud, datos y recursos (consulta [VPC Lattice](./02-vpc-lattice.md)) | AWS Gateway API Controller | No está en la lista de orígenes de VPC; no es una puerta de entrada desde Internet |

Cómo leerla: si **no** necesitas código Envoy personalizado, ALB o NLB siguen siendo la opción predeterminada, tal como indica la propia guía del usuario. Si necesitas extensiones de Envoy **y** un perímetro público, el patrón del curso mantiene hoy CloudFront → origen de VPC → NLB interno → plano de datos de Envoy autoadministrado, y sigues encargándote de sus parches. ELB para Envoy encaja mejor con los puntos de entrada **privados** de Envoy, donde la carga de aplicar parches y escalar representa el costo principal y todas las extensiones superan la validación.

## 8. Ruta de EKS: trasladar un plano de datos de Envoy Gateway

<a id="eks-migration"></a>

**Qué se mantiene y qué cambia.** Un controlador de código abierto, `elb-envoy-remote-infra-provider`, implementa la API del proveedor de infraestructura remota de Envoy Gateway. Se ejecuta como sidecar en el Pod de Envoy Gateway y se comunica con Envoy Gateway a través de un socket de dominio Unix. Para cada Gateway con una `ELBProxyConfiguration` adjunta, crea un proxy (uno por GatewayClass en el modo de gateways combinados), genera un bootstrap que apunta el proxy de nuevo al servidor xDS de Envoy Gateway, administra subredes y grupos de seguridad, y publica el nombre DNS del proxy como dirección del Gateway. Envoy Gateway sigue traduciendo tus recursos de Gateway API y enviando rutas por xDS ([descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)). **La integración se encuentra en una etapa inicial de desarrollo; la versión de la API es `v1alpha1`.**

La frase «sin reescribir tus recursos de Gateway API» necesita el detalle de la guía de migración:

| Lo que da a entender el anuncio | Lo que indica la guía de migración del controlador |
|---|---|
| Instalar el proveedor «junto a Envoy Gateway» | `infrastructure.type: Remote` se aplica a **toda una instalación de Envoy Gateway**. Después, todos los Gateways que administra pasan por el proveedor y un Gateway sin `ELBProxyConfiguration` **no tiene ningún plano de datos** |
| Sin reescritura | HTTPRoutes y las políticas siguen igual, pero debes crear una **copia de cada Gateway** (nombre nuevo, GatewayClass nueva) y **añadir un segundo `parentRef`** a cada ruta durante la migración |
| Trasladar proxies | El proxy tiene un **nombre DNS nuevo**; se cambia de ruta y se revierte mediante ponderaciones DNS, no en el mismo sitio |
| (no se indica) | **No cambies una instalación existente en el mismo sitio**: los Services antiguos de Envoy siguen enviando tráfico al puerto del clúster (por ejemplo, `10080` para el listener 80), mientras que Envoy remoto escucha en el puerto propio del listener; por eso, los Gateways antiguos dejan de atender tráfico aunque sigan mostrando `Programmed` |

La frase de las preguntas frecuentes según la cual los usuarios de Envoy Gateway «instalan ELB para Envoy Extension Server... sin necesidad de migrar» no coincide con el nombre del controlador de la guía del usuario ni con el procedimiento en paralelo; planifica la migración usando la guía del usuario y la documentación del controlador.

**Bloqueo de versiones.** Se ha probado el controlador v1.0.0 con Envoy Gateway **v1.10**, Envoy **1.40**, Gateway API **v1.6.1** y Kubernetes **v1.34 a v1.37**; crea cada proxy con la versión de Envoy de la versión de Envoy Gateway con la que se compiló y nunca cambia la versión de un proxy existente. Actualiza Envoy Gateway y el controlador juntos ([controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)). El [capítulo de Gateway API](./04-gateway-api.md) del curso fija Envoy Gateway 1.9.2 para sus ejemplos; por tanto, la migración incluye primero una actualización de Envoy Gateway a la versión indicada en la tabla del controlador.

**Otros requisitos previos** indicados en las mismas páginas: nodos de EKS en la VPC del proxy; direcciones IP de Pods enrutables en la VPC (las superposiciones como VXLAN no cumplen este requisito); **desactivar la propia elección de líder de Envoy Gateway** en la instalación remota (los sidecars eligen a su propio líder); permisos de IAM para el controlador mediante IRSA o EKS Pod Identity; todas las CRD de Gateway API del canal estándar instaladas; para un proxy interno, subredes con la etiqueta `kubernetes.io/role/internal-elb`; y un registro de acceso que no sea un destino de archivo. El registro de acceso predeterminado de Envoy Gateway escribe en `/dev/stdout`, un destino de archivo que el controlador rechaza (el Gateway recibe un evento `FailedDeployModel` y no se crea ningún proxy). Por tanto, `EnvoyProxy` de la nueva GatewayClass debe usar un destino de OpenTelemetry o ALS, o establecer `telemetry.accessLog.disable: true`, como hace el tutorial de primeros pasos ([controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [observabilidad: destinos de archivo](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks), [primeros pasos, paso 3](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)).

**La configuración de Envoy Gateway de la instalación remota** (la sección `config.envoyGateway` de los valores de Helm, tomada del paso 1 de la guía de migración; los nombres de campo se comprobaron con los tipos de API de Envoy Gateway v1.10.0, donde `infrastructure.type` acepta `Host` o `Remote` y `remote.service` es un servicio de extensión):

```yaml
# Envoy Gateway configuration for the SECOND, remote install (side by side)
gateway:
  controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller   # must differ from the existing install
provider:
  type: Custom
  custom:
    resource:
      type: Kubernetes
      kubernetes:
        leaderElection:
          disable: true          # required: the provider sidecars elect the writer
    infrastructure:
      type: Remote
      remote:
        service:
          unix:
            path: /var/run/elb-envoy-remote-infra-provider/server.sock
```

Instala esta segunda instancia de Envoy Gateway en un **espacio de nombres nuevo** (`envoy-gateway-elb` en la guía) con `--skip-crds`, porque la instalación existente ya es propietaria de las CRD, y concede la política de IAM del controlador a la cuenta de servicio `envoy-gateway` de ese espacio de nombres. Luego crea la nueva GatewayClass (`elb-proxy-aws` en la guía) con `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`. La instalación existente conserva su propio nombre de controlador (el valor predeterminado de Envoy Gateway es `gateway.envoyproxy.io/gatewayclass-controller`), de modo que cada instalación administra únicamente su propia GatewayClass ([guía de migración, pasos 1 y 2](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)).

**Una `ELBProxyConfiguration` interna que cumple las reglas del curso.** Los ejemplos oficiales establecen `internet-facing` para que se pueda acceder a ellos desde una laptop; este ejemplo usa una configuración interna y sustituye la entrada abierta predeterminada del controlador por un rango privado, aquí el CIDR de la VPC dentro del espacio de [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html). Cada campo que aparece abajo figura en la referencia de CRD ([controlador: especificación](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)).

```yaml
apiVersion: gateway.elbproxy.aws/v1alpha1
kind: ELBProxyConfiguration
metadata:
  name: orders-gateway-elb
  namespace: orders                  # same namespace as the Gateway it targets
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: orders-gateway-elb       # the NEW copy of the Gateway
  roleArn: arn:aws:iam::111122223333:role/orders-proxy-role   # treat any change as a replacement with a new address (sources differ, section 10)
  networkConfiguration:
    ipConfiguration:                 # immutable: changing it replaces the proxy and its DNS name
      ipAddressingConfiguration:
        ipv4Addressability: internal
        ipv6Addressability: "off"    # quote "off" so YAML does not read it as false
  ingressCidrs:
    - 10.0.0.0/16                    # VPC CIDR is the widest acceptable source; prefer the client subnets. Never leave unset: the default is 0.0.0.0/0
  attributes:
    # set at creation only: to change it, run aws wafv2 associate-web-acl on the proxy ARN first, then update this value
    - key: waf.web_acl_arn           # optional, regional web ACL in the same Region
      value: arn:aws:wafv2:us-east-1:111122223333:regional/webacl/orders-acl/EXAMPLE
```

Las subredes se obtienen mediante el descubrimiento de `kubernetes.io/role/internal-elb`, salvo que se enumeren al menos dos en `networkConfiguration.vpcConfiguration.subnets`. Si enumeras tus propios `securityGroups`, el controlador ignora `ingressCidrs` y no añade reglas de nodo; entonces te corresponde permitir que el proxy llegue a Envoy Gateway por TCP 18000 (y 18002 para Wasm), a los Pods de backend, a los destinos de duplicación y a los servicios `ext_authz` y `ext_proc`. Incluso con grupos administrados por el controlador, las reglas de nodo solo se aplican a los grupos de seguridad de los nodos: los Pods que tienen sus propios grupos de seguridad (grupos de seguridad para Pods o redes personalizadas de VPC CNI) necesitan TCP 18000 (y 18002) en el grupo de los Pods de Envoy Gateway y los puertos de backend en el grupo de los Pods de backend, con el grupo de seguridad del backend como origen. Sin esas reglas, el proxy no recibe configuración o fallan las solicitudes a los backends, y **nada en el clúster informa de un error** ([controlador: grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)).

**Cambiar la ACL web más adelante.** El servicio no cambia `waf.web_acl_arn` mediante una actualización de atributo. Para cambiar a otra ACL web, ejecuta `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>` (o `disassociate-web-acl` para quitarla) con tus propias credenciales y, después, establece el atributo con el ARN nuevo o elimina la entrada para que la especificación coincida con el proxy ([controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)). En cambio, `waf.fail_open.enabled` puede modificarse en cualquier momento.

**Rutas durante la migración.** Cada HTTPRoute conserva sus reglas y añade el nuevo Gateway como segundo padre, tal como muestra la guía de migración:

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**Relación con AWS Load Balancer Controller.** El proveedor remoto crea el proxy directamente mediante las API de ELB para Envoy y EC2, no mediante [AWS Load Balancer Controller](./03-aws-lb-controller.md). También crea «un Service de Kubernetes que contiene la dirección del proxy» y escribe el nombre DNS del proxy en el estado del balanceador de carga de ese Service, que es la forma en que Envoy Gateway aprende la dirección del Gateway ([controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)). Las páginas consultadas no indican el tipo de ese Service ni cómo lo trata AWS Load Balancer Controller; comprueba si hay conflictos en un clúster no productivo donde se ejecuten ambos controladores (sin verificar). AWS Load Balancer Controller sigue siendo pertinente para la ruta antigua: el NLB frontal de Envoy dentro del clúster, que normalmente se crea a partir de anotaciones del Service, es lo que se asigna a los campos de `ELBProxyConfiguration` (`scheme` a `ipAddressingConfiguration`, las subredes a `vpcConfiguration.subnets` y `loadBalancerSourceRanges` a `ingressCidrs`) y se elimina después del cambio.

## 9. Observabilidad: qué demuestra cada señal

| Señal | Ubicación | Qué demuestra | Qué no demuestra |
|---|---|---|---|
| Métricas de CloudWatch, espacio de nombres `AWS/ProxyELB`, dimensión `LoadBalancer` = ARN del proxy ([ver métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)) | Tu cuenta | Volumen de solicitudes, clases HTTP entrantes y salientes, errores de conexión y TLS del upstream, `UpstreamResponseTime` | Nada durante los periodos de inactividad: las métricas solo se notifican mientras hay solicitudes |
| `HTTPCode_Downstream_*` frente a `HTTPCode_Upstream_*` | CloudWatch | Aproximadamente, si un estado provino del proxy o del destino | Atribución exacta; las clases no suman `RequestCount` y no hay recuentos 1XX |
| Registros del proceso Envoy (aplicación), grupo de registros `/aws/elb-proxy/<proxy-name>`, un flujo por ENI | CloudWatch Logs, publicados con el rol del proxy | Errores de inicio, configuración y conexión por interfaz del proxy | Registros de acceso por solicitud |
| Registros de acceso | Tu recopilador, mediante un registrador de OpenTelemetry, gRPC HTTP/TCP (ALS) o Fluentd | Registros por solicitud | Nada si el proxy no puede llegar al recopilador; la falta de una regla de grupo de seguridad falla sin notificarse |
| Estadísticas de Envoy | Los `stats_sinks` que configures (por ejemplo, OpenTelemetry) o una consulta Prometheus en el puerto 19001 con tus propios grupos de seguridad (documentación del controlador) | Contadores propios de Envoy | Nada, a menos que construyas la ruta |

Hay dos trampas de migración indicadas en [métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html): no existen `HTTPCode_ELB_4XX_Count` ni `HTTPCode_ELB_5XX_Count`, y `UpstreamResponseTime` se expresa en **milisegundos**, mientras que `TargetResponseTime` de ALB se expresa en segundos. Una alarma copiada de ALB con el mismo umbral se desvía por un factor de 1.000. De forma predeterminada, los registros de aplicación usan el nivel `warn`; auméntalo con los atributos del proxy `envoy.log_level` o `envoy.component_log_level`, no con indicadores de la CLI ([registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)). La VPC necesita una ruta a CloudWatch Logs (un endpoint de VPC en el diseño de subredes privadas de este curso).

## 10. Modos de fallo y operaciones

<a id="failure-modes"></a>

| Evento | Comportamiento documentado | Evidencia que te corresponde recopilar | Fuente |
|---|---|---|---|
| Actualizas el archivo de configuración | Reinicio en caliente de Envoy: el proceso nuevo toma los listeners y el anterior drena durante **60 segundos fijos**; HTTP/1.1 recibe `Connection: close` y HTTP/2 recibe `GOAWAY`. Las conexiones TCP y WebSocket **no** se cierran activamente; el drenaje depende de que los clientes las renueven | Registro del cambio, `HTTPCode_Downstream_5XX_Count`, errores de reconexión de los clientes | [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Dos actualizaciones en menos de 60 segundos | El proceso de Envoy más antiguo termina de inmediato, lo que puede cerrar a la fuerza sus conexiones; deja entre las actualizaciones al menos el tiempo de drenaje | Marcas de tiempo de las actualizaciones | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Solo actualizas el archivo comprimido | Los archivos se colocan sin reiniciar; las fuentes de datos `watched_directory` los detectan (rotación de certificados, xDS basado en archivos) | No hay reinicio; se sirven archivos nuevos | [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Una configuración falla `envoy --mode validate` | No se aplica; la configuración anterior sigue atendiendo; el estado puede pasar a `action-required` con `InvalidCustomerConfigurationContents` | `status.reasons` de `aws elb-proxy get-proxy`, registros de aplicación | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS aplica parches a Envoy o al SO | Actualización gradual en las zonas de disponibilidad con reversión automática si se degrada el tráfico (preguntas frecuentes). **No está documentado el tiempo de drenaje por nodo durante un parche**; no des por sentado que se aplica el valor de 60 segundos | Avisos de AWS Health y gráficos de tasa de errores alrededor del evento | [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| No se puede alcanzar el plano de control xDS | En Envoy estándar: «la última configuración conocida que recibió Envoy se conserva hasta que se restablezca la conexión» | Disponibilidad de Envoy Gateway y errores de conexión xDS en los registros de aplicación | [Protocolo xDS de Envoy](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| El plano de control está caído mientras el proxy escala o se reinicia | **Inferencia, no documentada por AWS**: un proceso nuevo de Envoy se inicia solo con el bootstrap, por lo que no tiene rutas hasta que alcanza xDS; ejecuta el plano de control con más de una réplica y considera su disponibilidad parte de la del plano de datos | Haz una prueba en un entorno no productivo antes de depender de ello | Inferencia a partir del modelo de bootstrap y xDS de Envoy |
| AWS WAF es inaccesible | Las solicitudes se bloquean de forma predeterminada; `waf.fail_open.enabled: true` permite que pasen sin inspección | Un aumento repentino de errores entrantes que coincide con una interrupción de WAF (no está documentado el código de estado de un bloqueo cerrado; una solicitud bloqueada por una regla recibe `403 Forbidden`) | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html), [controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| La subred se queda sin direcciones, se elimina un grupo de seguridad o se deshabilita una clave de KMS | Estado `action-required` con un motivo como `InsufficientFreeAddressesInSubnet`, `InvalidSecurityGroupID.NotFound` o `CustomerKmsKeyInaccessible`; se borra al resolver la causa | `status.reasons` | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| Se deja la limitación de velocidad global en un `BackendTrafficPolicy` | Envoy Gateway sigue apuntando el proxy a su servicio de limitación de velocidad dentro del clúster, que no se puede resolver desde el proxy. Con `failClosed: false` (el valor predeterminado), pasan las solicitudes y **el límite no se aplica sin que se informe**; con `true`, todas las solicitudes de las rutas afectadas reciben **HTTP 500**, mientras que las demás rutas siguen funcionando. El controlador no informa de ninguna de estas situaciones | Con `false`, ninguna (prueba el límite); con `true`, solo errores 500 en las rutas afectadas | [controlador: solución de problemas](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work), [compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| Se cambian `name`, `roleArn` o la configuración IP en la CRD | La documentación del controlador v1.0.0 y la referencia de CRD indican que elimina y vuelve a crear el proxy, y que el Gateway recibe una **dirección nueva**. Respecto a `roleArn`, las fuentes discrepan: la descripción general de Kubernetes de la guía del usuario dice que la CRD rechaza los cambios del rol del proxy después de su creación. Trata cualquier cambio como una sustitución con dirección nueva y planifícalo como un cambio de ruta | Cambia la dirección del Gateway o se rechaza `kubectl apply` | [controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [referencia de API](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| Solo se cambia `waf.web_acl_arn` en la especificación | El controlador se detiene con `attribute "waf.web_acl_arn" is read-only` y, hasta que la especificación vuelva a coincidir con la ACL web del proxy, no aplica **ningún otro cambio del proxy** (red o configuración de Envoy); lo reintenta unas dos veces por segundo, y cada reintento llama a la API de ELB para Envoy | Evento de advertencia `FailedDeployModel` en el Gateway | [controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

Las **comprobaciones de estado** son dos cosas distintas. El servicio comprueba el estado de sus propios nodos mediante extensiones de administración inyectadas que no puedes configurar. El estado de los destinos depende de lo que defina tu configuración de Envoy (o la política de Envoy Gateway); si no se configuran comprobaciones activas, Envoy solo detecta los endpoints fallidos a través de las actualizaciones de xDS y la detección de valores atípicos, si está habilitada.

## 11. Regiones, precios y cuotas

<a id="regions-pricing-quotas"></a>

**Regiones en GA (14):** EE. UU. Este (Norte de Virginia), EE. UU. Este (Ohio), EE. UU. Oeste (Oregón), Europa (Irlanda), Europa (Fráncfort), Europa (Estocolmo), Europa (España), Asia Pacífico (Sídney), Asia Pacífico (Hong Kong), Asia Pacífico (Tokio), Asia Pacífico (Singapur), Asia Pacífico (Bombay), Asia Pacífico (Malasia) y Asia Pacífico (Tailandia) ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). **Asia Pacífico (Seúl), `ap-northeast-2`, no está en la lista**; los datos de disponibilidad regional de AWS para el recurso de CloudFormation `AWS::ElasticLoadBalancingProxy::Proxy` también indicaban que no estaba disponible en `ap-northeast-2` el 15 de diciembre de 2026. Hoy, un clúster de EKS con sede en Seúl no puede usarlo en esa región.

**Modelo de precios** ([precios de ELB](https://aws.amazon.com/elasticloadbalancing/pricing/)): cargo por hora por proxy (las horas parciales se facturan como horas completas, desde que el estado pasa a `active` hasta que solicitas su eliminación), más LCU medidas **cada minuto** y facturadas según la mayor de cuatro dimensiones:

| Dimensión | 1 LCU |
|---|---|
| Bytes procesados | 1 GB por hora |
| Flujos | 3.000 flujos por minuto (una conexión TCP establecida o una sesión distinta utilizada en los últimos 60 segundos) |
| Cómputo | 0,05 vCPU, normalizados a una vCPU estándar |
| Memoria | 0,1 GiB |

La página de precios señala que los filtros personalizados, la autorización externa y Wasm usan más vCPU por solicitud y pueden hacer que el cómputo sea la dimensión más alta. Sus ejemplos usan tarifas de EE. UU. Este (Ohio) de **0,0275 USD por hora** y **0,01 USD por LCU**; consulta la página para ver los valores de tu región.

### Ejemplo práctico: efecto de un filtro ext_authz en la factura

Supongamos que hay un proxy en EE. UU. Este (Ohio), con 1,5 GB procesados por hora, 2.400 flujos por minuto, 0,08 vCPU y 0,09 GiB antes de añadir la autorización, y 0,16 vCPU después de añadir una llamada `ext_authz` por solicitud (un escenario práctico, no una medición):

| | Bytes | Flujos | Cómputo | Memoria | LCU facturadas | Total por hora |
|---|---|---|---|---|---|---|
| Antes | 1.5 | 0.8 | 1.6 | 0.9 | 1.6 (cómputo) | $0.0275 + 1.6 × $0.01 = $0.0435 |
| Después | 1.5 | 0.8 | 3.2 | 0.9 | 3.2 (cómputo) | $0.0275 + 3.2 × $0.01 = $0.0595 |

Durante 30 días (720 horas), eso equivale a unos 31,32 USD frente a 42,84 USD para este proxy. La lección se refiere a la dimensión, no al importe: cuando dominan las extensiones, el costo lo determina el uso de CPU por solicitud, no el volumen de tráfico; el cómputo propio del servicio `ext_authz` se factura por separado.

**Cuotas** ([cuotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)):

| Cuota | Valor predeterminado | Ajustable |
|---|---|---|
| Proxies por región y cuenta | 25 | Sí |
| Zonas de disponibilidad por proxy | Al menos 2 | No |
| Tamaño del archivo de configuración | 128 KB | No |
| Tamaño del archivo de configuración comprimido | 10 MB comprimido, 50 MB sin comprimir | No |
| Entradas del archivo de configuración comprimido | 50 | No |
| Certificados de ACM por proxy | 25 | Sí |
| Proxies por certificado de ACM | 100 | No |
| Proxies por ACL web de AWS WAF | 100 | Sí |

Con el proveedor de Envoy Gateway, cada Gateway que no esté combinado es un proxy, por lo que 25 proxies por región es un número que debes tener en cuenta al planificar un clúster con varios equipos; el modo de gateways combinados reduce esa cantidad a un proxy compartido por GatewayClass.

## 12. Ejercicio de escritorio: registro de decisión de migración

<a id="desk-exercise"></a>

**Escenario.** Un equipo de EKS en `us-east-1` ejecuta Envoy Gateway autoadministrado como entrada para una API de pedidos. Un servicio personalizado `ext_authz` de gRPC valida tokens de socios y también comprueba que la IP de origen de quien llama esté en una lista de IP permitidas de socios. La exposición es solo interna y está detrás de CloudFront: CloudFront → origen de VPC → NLB interno (creado por AWS Load Balancer Controller) → Pods de Envoy. Los registros de acceso van a stdout y los recopila el agente del nodo. Un `BackendTrafficPolicy` usa limitación de velocidad global. El equipo de plataforma quiere dejar de aplicar parches a Envoy y te pide que decidas si ELB para Envoy es go o no-go.

**Escribe un registro de decisión** con estas partes:

1. **Contexto**: la ruta actual y las tareas que el equipo quiere dejar de hacer.
2. **Criterios de go/no-go**: cada uno como pregunta de sí o no, con la página que permite responderla.
3. **Evidencia de verificación**: qué recopilarías y de dónde, antes de trasladar tráfico de producción.
4. **Criterio de reversión**: una condición medible y la acción correspondiente.
5. **Decisión y fecha de revisión**.

### Respuesta de ejemplo (un registro aceptable)

| # | Criterio | Hallazgo | ¿Bloquea? |
|---|---|---|---|
| 1 | ¿Puede el proxy ubicarse detrás de CloudFront mediante un origen de VPC y seguir siendo interno? | No está documentado: los orígenes de VPC enumerados son ALB, NLB y EC2 (sección 5) | **Sí**, para la ruta perimetral |
| 2 | ¿Se ofrece en la región? | `us-east-1` está entre las 14 regiones GA | No |
| 3 | ¿Todas las extensiones superan las dos etapas de validación? | `ext_authz` no figura en la lista de elementos no compatibles, pero la compilación podría omitir extensiones; hay que demostrarlo con `envoy --mode validate` en un proxy no productivo | Pendiente de demostrar |
| 4 | ¿La lógica de autorización depende de la IP del cliente? | Sí (lista de IP permitidas de socios); los backends ven una dirección propiedad de AWS en `X-Forwarded-For` | **Sí**, hasta que la lista de IP permitidas se traslade a una afirmación del token o al perímetro |
| 5 | ¿Se usan registros de acceso de archivo o stdout? | Sí; hay que migrar a un destino de OpenTelemetry o ALS y habilitar una ruta de grupo de seguridad al recopilador | No, después del cambio |
| 6 | ¿Se usa limitación de velocidad global? | Sí; hay que migrar a `type: Local` y aceptar el recuento por instancia | No, después del cambio |
| 7 | ¿Se pueden enrutar las IP de los Pods en la VPC y está deshabilitada la elección de líder de EG en la nueva instalación? | Sí con VPC CNI; hay que deshabilitar la elección de líder en la segunda instalación | No |
| 8 | ¿La versión de Envoy Gateway aparece en la tabla del controlador? | Los ejemplos del curso usan 1.9.2; el controlador v1.0.0 necesita 1.10 | No, después de la actualización |
| 9 | ¿Se usan IP estáticas, PrivateLink o Global Accelerator en el NLB? | No | No |

**Decisión:** **No-go para la ruta perimetral** (criterios 1 y 4). Go **condicional para una prueba piloto** en un Gateway distinto, interno a la VPC, que usen clientes internos, a fin de recopilar la evidencia que se indica a continuación. Vuelve a comprobar cada trimestre la página de orígenes de VPC de CloudFront y la guía del usuario de ELB para Envoy, o cuando AWS anuncie que admite orígenes de VPC.

**Evidencia de verificación para la prueba piloto** (recopilar, no dar por sentado):

- Resultado de `CreateProxy` o `UpdateProxyConfiguration` y estado `active` del proxy, sin motivo `InvalidCustomerConfigurationContents`, para el bootstrap exacto que genera Envoy Gateway, incluido el filtro `ext_authz`.
- Líneas de los registros de aplicación que muestren que el flujo xDS a Envoy Gateway por TCP 18000 se ha establecido desde todas las ENI del proxy.
- Valores de referencia de 7 días de `HTTPCode_Downstream_*` y `HTTPCode_Upstream_*`, además de `UpstreamResponseTime` en milisegundos, comparados con las estadísticas de Envoy de la ruta antigua: `downstream_rq_5xx` y `downstream_rq_total` del administrador de conexiones HTTP, y `upstream_rq_time` del clúster, también en milisegundos; usa la misma estadística (por ejemplo, el promedio) en ambos lados. El NLB interno informa de métricas de flujo, bytes, conexiones y estado de los destinos, pero no de clases de estado HTTP ni tiempo de respuesta, por lo que no sirve como referencia HTTP; no hace falta convertir unidades (eso solo se aplica si la ruta antigua usa un ALB con `TargetResponseTime` en segundos).
- Decisiones de autorización de los registros del propio servicio `ext_authz` que coincidan con lo esperado para un conjunto de prueba fijo de tokens permitidos y denegados.
- Revisión de grupos de seguridad: las fuentes del frontal son únicamente los CIDR internos de los clientes (no `0.0.0.0/0`), no hay direccionamiento orientado a Internet ni direcciones IP públicas.
- Observar de principio a fin una actualización de configuración planificada (drenaje de 60 segundos) y comprobar el comportamiento de reconexión de los flujos gRPC de larga duración.

**Criterio de reversión:** durante cualquier etapa de ponderación DNS, si la tasa de errores 5XX del proxy (`HTTPCode_Downstream_5XX_Count` / `RequestCount`) supera la tasa de errores 5XX de la ruta antigua, obtenida de las estadísticas de Envoy (`downstream_rq_5xx` / `downstream_rq_total`), en más del margen acordado (por ejemplo, 0,5 puntos porcentuales) durante 10 minutos, o si alguna decisión de autorización difiere del conjunto de prueba esperado, establece en 0 la ponderación del registro nuevo y no modifiques el Gateway antiguo. Antes del primer cambio de ponderación, anota en el registro el comando y quién es responsable de ejecutarlo.

## 13. Entregables y criterios de finalización

| Entregable | Criterios de finalización |
|---|---|
| Mapa de responsabilidades | Cada bloque de la ruta de solicitud asignado a AWS, plataforma o aplicación, junto con la página que lo documenta; los parches de Envoy para CVE se atribuyen a la publicación de What's New y las preguntas frecuentes, y los parches del SO a la guía del usuario |
| Auditoría de configuración | Cada elemento de un bootstrap existente o de la configuración de Envoy Gateway marcado como conservar, cambiar o eliminar según las secciones 3 y 6 |
| Revisión de red | Direccionamiento interno, `ingressCidrs` explícitos o grupos de seguridad propios con solo fuentes privadas, ninguna IP pública y la brecha del origen de VPC de CloudFront documentada |
| Registro de decisión | Tabla de go/no-go con fuentes, lista de evidencias, criterio de reversión con responsable, decisión y fecha de revisión |
| Nota de costos | La dimensión que se espera que predomine en las LCU y el motivo, según las dimensiones de la página de precios |

Terminas cuando puedes explicar, con fuentes, qué actualiza AWS y de qué sigues siendo responsable, cómo llega la configuración al proxy y qué ocurre si no es válida o si desaparece el plano de control, por qué el traslado de Envoy Gateway se hace en paralelo, por qué hoy CloudFront no puede estar delante del producto en el perímetro del curso y en qué regiones se ofrece. Después, responde el [cuestionario](../quizzes/networking/08-elb-for-envoy-quiz.md).

<a id="measured-tokyo"></a>

## Apéndice: mediciones publicadas en la región de Tokio: hasta qué punto sustituye a una puerta de enlace de entrada de Istio

> **Serie re:Invent 2026 · Parte 26**\
> **Fuente**: [ELB para Envoy y la puerta de enlace de entrada de Istio](https://blog.atomai.click/elb-envoy-istio-gateway/) (26 de noviembre de 2026, actualizado el 27 de diciembre de 2026) y sus [datos sin procesar públicos](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/elb-envoy-tokyo)\
> **Alcance**: Estas cifras son las mediciones, traducciones y reproducciones locales de esa publicación. Este capítulo no volvió a medirlas, y los resultados de Tokio no se generalizan a otras regiones, versiones ni cargas.

La ruta de entrada medida fue `CloudFront → NLB interno → ELB para Envoy interno`, con Envoy 1.40 enviando tráfico a un servidor HTTP en EC2, una tarea de ECS Fargate y un Pod en EKS 1.37 (sidecar de Istio 1.30.2). Como concluye la [sección 5](#edge-gap), la documentación de AWS consultada para este capítulo el 15 de diciembre de 2026 no describe cómo poner un NLB delante del proxy. Considéralo un comportamiento observado, no un diseño compatible.

### Resultados y tipo de evidencia

| Elemento | Configuración | Resultado | Evidencia |
|---|---|---|---|
| Reescritura de prefijo, encabezado `add`/`set` | Ruta | Los tres backends recibieron los mismos valores de ruta y encabezado | Medido |
| Límite local de entrada (16 solicitudes por destino) | `local_ratelimit` | 200 × 4 y 429 × 12 en los tres | Medido |
| Pesos 60:30:10, 120 solicitudes | `weighted_clusters` | 70 / 35 / 15 | Medido |
| Pesos 10:30:60, 120 solicitudes | `weighted_clusters` | 10 / 33 / 77 | Medido |
| Actualización de ruta | Sustituir solo el archivo de configuración (ZIP) | La respuesta cambió de `v1` a `v2`; la única propiedad que cambió fue `Proxy.ConfigurationArchive`. No se midió el tiempo de aplicación | Medido |
| Límite compartido de 2 mediante un RLS externo | Filtro HTTP ratelimit | 24 solicitudes en dos instancias de proxy: 200 × 2, 429 × 22 | Medido |
| Traducción de Gateway API a xDS | `egctl x translate` de Envoy Gateway 1.10 | Pesos 90:10, reescritura, tiempo de espera de 3 s, respuesta directa y un grupo de 100 tokens/s | Traducción sin conexión |
| mTLS al backend | `BackendTLSPolicy` + `clientCertificateRef` | Con una proporción 95:5 y solo la CA de Green incorrecta, 10 de las 200 solicitudes de Green devolvieron 503 y la aplicación Green no recibió ninguna | **Envoy 1.40.0 local** |

Un peso es una proporción de selección por solicitud, por lo que 120 solicitudes no se dividen exactamente en 72:36:12. No se midieron la entrega ni la rotación de certificados para mTLS en el proxy administrado.

### Repartir según la cantidad de Pods Ready con `STRICT_DNS`

Si el objetivo es asignar una proporción igual por Pod en lugar de una proporción fija por sitio, incluye dos nombres de Service sin encabezado en un solo clúster. La proporción esperada es `Ready Pods in the site / all Ready Pods`.

```yaml
name: hybrid-demo
type: STRICT_DNS
lb_policy: ROUND_ROBIN
dns_lookup_family: V4_ONLY
dns_refresh_rate: 2s
connect_timeout: 2s
load_assignment:
  cluster_name: hybrid-demo
  endpoints:
    - lb_endpoints:
        - endpoint:
            address:
              socket_address: {address: fixed-site.order.svc.cluster.local, port_value: 8080}
        - endpoint:
            address:
              socket_address: {address: elastic-site.order.svc.cluster.local, port_value: 8080}
```

Con un sitio fijo (una tarea de ECS) y un Pod de EKS, el reparto fue 60:60; al escalar EKS a tres, la tarea recibió 30 solicitudes y cada Pod recibió 30. Se requiere que el proxy pueda llegar a las direcciones IP de los Pods de ambos lados, que tenga un solucionador para los nombres DNS de los clústeres y que reciba todas las direcciones Ready. No se midieron el tamaño de las respuestas DNS con cientos de Pods ni la latencia entre sitios. Para controlar la proporción entre sitios, mantén upstreams separados y usa `weighted_clusters`.

### Políticas que no terminan en la entrada

| Requisito | Por qué el proxy de entrada por sí solo no puede cumplirlo | Opciones |
|---|---|---|
| Aplicar las CRD de Istio sin cambios | No lee CRD ni proporciona un plano de control | Gateway API + Envoy Gateway, o escribir xDS por tu cuenta |
| Un límite por Pod de destino | Los tokens de entrada se consumen antes de elegir un Pod | `local_ratelimit` del sidecar en `SIDECAR_INBOUND` |
| Backends mTLS de malla `STRICT` | No hay emisión automática de certificados de cargas de trabajo | Proporcionar un certificado de confianza para la malla o pasar por una puerta de enlace de Istio dentro del clúster |
| Límite global con la integración de EKS | El proveedor remoto no lo admite | Configurar el proxy por tu cuenta y llamar a un RLS externo |

En una prueba con un `EnvoyFilter` de 100 TPS por Pod (`max_tokens: 100`, repuesto cada segundo), 140 solicitudes a cada uno de dos Pods produjeron 107 y 102 respuestas con estado 200 en la primera ráfaga. Un grupo de tokens no es una ventana deslizante que limite cada intervalo de 1 segundo, así que configura el valor con margen si el límite es absoluto.

### Autenticación y autorización para tu propio servidor xDS

Estas son las reglas de diseño de la publicación y su [guía de autenticación xDS](https://blog.atomai.click/elb-envoy-xds-auth-guide/). Se reprodujeron con Envoy 1.40.0 local y go-control-plane v0.14.0, no en el proxy administrado.

- Emite un certificado de cliente distinto para cada proxy, inclúyelo en el archivo de configuración y cárgalo con `watched_directory`. El archivo comprimido contiene una clave privada, así que separa `elasticloadbalancing:GetProxyConfigurationContents` (`includeConfigArchive`) de las lecturas de metadatos. La acción `Get*` de `ElasticLoadBalancingReadOnly` (v3, según se comprobó en la publicación el 27 de noviembre de 2026) incluye esta acción; considera usar una clave de KMS administrada por el cliente junto con un `Deny` explícito.
- En **cada solicitud que incluya `node`**, compara el SAN del certificado con `node.cluster`. El propio proxy declara los valores de `node`.
- Aplica la misma autorización a SotW y Delta xDS, y rechaza el que no utilices.
- En la canalización de despliegue, rechaza las rutas que hagan referencia a un clúster del plano de control (`xds_cluster`). Un grupo de seguridad se aplica a todo el proxy y no puede distinguir la conexión xDS de las conexiones normales con upstreams.
- Un flujo ADS abierto conserva el certificado antiguo después de la rotación. Establece tanto `MaxConnectionAge` como `MaxConnectionAgeGrace` en el servidor gRPC, y acepta ambos certificados durante el periodo de solapamiento.

## Referencias

AWS: ELB para Envoy

- [What's New: Elastic Load Balancing para Envoy ya está disponible de forma general](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) (25 de noviembre de 2026; aislamiento de Nitro, aplicación de parches para CVE, 14 regiones)
- [Página del producto ELB para Envoy](https://aws.amazon.com/elasticloadbalancing/elbproxy/) (arquitectura de inquilino único, cifrado de VPC de forma predeterminada, avisos de versión en Health Dashboard)
- [¿Qué es ELB para Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) (entradas, responsabilidades, funciones)
- [Cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) (arquitectura, subredes, grupos de seguridad, estados, motivos de `action-required`, tipos de dirección IP, nombres DNS, tiempos de espera del seguimiento de conexiones)
- [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html), [Cómo el proxy ejecuta Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) (versiones, campos de bootstrap, validación, archivo comprimido, reinicio en caliente y drenaje, xDS, elementos inyectados)
- [Límites de configuración de Envoy y características no compatibles](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [Invocar funciones de Lambda desde un proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [Proteger un proxy con AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [Cifrar la configuración de un proxy con una clave administrada por el cliente](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [Terminar TLS con un certificado de ACM](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [Métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Ver métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html) (espacio de nombres `AWS/ProxyELB`, dimensión `LoadBalancer`), [Registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html), [Solucionar problemas de ELB para Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [Cuotas de ELB para Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Usar ELB para Envoy con Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [Descripción general](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [Primeros pasos](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Preguntas frecuentes de Elastic Load Balancing](https://aws.amazon.com/elasticloadbalancing/faqs/) (sección de ELB para Envoy: dos años de compatibilidad con versiones, actualizaciones graduales con reversión)
- [Precios de Elastic Load Balancing](https://aws.amazon.com/elasticloadbalancing/pricing/) (dimensiones y ejemplos de LCU de ELB para Envoy)

AWS: controlador para Envoy Gateway (documentación v1.0.0 de aws/elb-envoy-remote-infra-provider)

- [Repositorio](https://github.com/aws/elb-envoy-remote-infra-provider), [documentación actualizada](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [Cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [Compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [Migrar desde Envoy dentro del clúster](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md), [Grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md), [Referencia de API](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Observabilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md), [Integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md), [Solución de problemas](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS: servicios relacionados

- [Guía para desarrolladores de Amazon CloudFront: Restringir el acceso con orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) (recursos de origen compatibles, exclusión de GWLB, requisito de grupo de seguridad para NLB)
- [Métricas de CloudWatch para tu Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html) (métricas de flujos, rendimiento, conexiones, TLS y estado de los destinos; no hay clases de estado HTTP)

Envoy y Envoy Gateway

- [Envoy: protocolo xDS REST y gRPC](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) (la última configuración conocida se conserva mientras el servidor de administración no está disponible)
- [Envoy: comprobación del estado](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking) (comprobaciones activas por clúster upstream y comprobaciones pasivas mediante detección de valores atípicos), [opciones de línea de comandos](https://www.envoyproxy.io/docs/envoy/latest/operations/cli) (`--concurrency`), [configuración de Wasm](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto) (nombres de runtime), [estadísticas de clúster](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats) (`upstream_rq_time` en milisegundos), [estadísticas del administrador de conexiones HTTP](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats) (`downstream_rq_5xx`, `downstream_rq_total`)
- Para ampliar información, no se usan como fuentes de afirmaciones concretas aquí: [reinicio en caliente de Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart), [drenaje](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining), [filtro de autorización externa](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Tipos de API de Envoy Gateway v1.10.0](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1) (`infrastructure.type: Remote`, `SecurityPolicy.extAuth`), [Tarea de autorización externa](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/), [matriz de compatibilidad](https://gateway.envoyproxy.io/news/releases/matrix/)

Estándares

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (espacio de direcciones privadas utilizado en los ejemplos)
