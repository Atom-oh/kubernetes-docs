# 08. Elastic Load Balancing for Envoy: un plano de datos de Envoy administrado

> **Última actualización**: 15 de diciembre de 2026
> **Límites del laboratorio**: solo ejercicio de escritorio. Escribirás en papel un registro de decisión de migración; este capítulo no crea ningún proxy, balanceador de carga, distribución de CloudFront, grupo de seguridad, rol de IAM ni objeto de Kubernetes, y no envía tráfico a ningún sistema. El YAML que aparece a continuación es para leerlo, no para aplicarlo.
> **Estado de verificación**: el 15 de diciembre de 2026 se consultaron la publicación AWS What's New del 25 de noviembre de 2026; la *ELB for Envoy User Guide* (qué es, cómo funcionan los proxies, cómo el proxy ejecuta Envoy, límites de configuración, AWS WAF, métricas, registros, cifrado, cuotas, consulta de métricas del proxy, TLS con un certificado ACM, uso de ELB for Envoy con Kubernetes, descripción general de Kubernetes y primeros pasos); las páginas de preguntas frecuentes y precios de Elastic Load Balancing; la página de orígenes de VPC de CloudFront; la documentación y la referencia de CRD de `elb-envoy-remote-infra-provider` v1.0.0, propiedad de AWS; los tipos de API de Envoy Gateway v1.10.0; la página de métricas de CloudWatch de Network Load Balancer; y las páginas del protocolo xDS de Envoy, comprobación del estado, línea de comandos, Wasm, estadísticas de clúster y estadísticas del administrador de conexiones HTTP. **No verificado**: si un proxy de ELB for Envoy puede ser un origen de VPC de CloudFront (la página de CloudFront solo enumera ALB, NLB e instancias EC2, por lo que este capítulo lo considera no compatible); cuánto tiempo se drena cada nodo durante una aplicación de parches por parte de AWS (solo está documentado el drenaje de 60 segundos para tus propias actualizaciones de configuración); cómo se mueve un proxy existente a una versión menor más reciente de Envoy; cómo se usa un grupo de destino como destino de un proxy; y cualquier relación con el fin de soporte de AWS App Mesh. No se implementó ni midió nada.

Al terminar este capítulo, deberías poder explicar qué opera AWS y qué sigue siendo responsabilidad tuya cuando Envoy se ejecuta como un proxy de Elastic Load Balancing (ELB) for Envoy; cómo llega la configuración al proxy; dónde encaja junto a ALB, NLB, GWLB, VPC Lattice, Envoy Gateway autoadministrado y una puerta de enlace de entrada de Istio; cómo una instalación de Envoy Gateway traslada su plano de datos a este servicio; y qué hechos hacen que una migración sea **inviable por ahora**.

Este capítulo no vuelve a enseñar los objetos de Gateway API (consulta [Kubernetes Gateway API](./04-gateway-api.md)) ni el AWS Load Balancer Controller (consulta [AWS Load Balancer Controller](./03-aws-lb-controller.md)). La ruta perimetral del curso (CloudFront → origen de VPC → ALB o NLB interno) se encuentra en el [cuaderno avanzado 08](./expert/08-cdn-edge-delivery.md#edge-origin-path); el diseño de WAF perimetral, en el [cuaderno avanzado 09](./expert/09-edge-security-waf-ddos.md) y en [WAF, Edge and API Security](../security/14-waf-edge-api-security.md). En [Fundamentos de redes, parte 4](../basics/06-network-fundamentals-part4.md) se resume dónde se sitúa el balanceo de carga L4 y L7 en la nube. Los capítulos relacionados sobre aspectos internos de los balanceadores L4 ([cuaderno avanzado 10](./expert/10-l3-l4-switching-load-balancing.md)) y la creación de reglas de WAF ([cuaderno avanzado 11](./expert/11-waf-rule-engineering.md)) profundizan en esas capas.

**Preparación:** un editor de texto y la documentación de AWS y Envoy Gateway. No hace falta una cuenta de AWS. Si lo construyes por tu cuenta, incurrirás en cargos por hora de ELB for Envoy y por Load Balancer Capacity Unit (LCU), cargos de EC2 o EKS para los destinos y el plano de control, transferencia de datos y cargos de CloudWatch; **esos costos y la limpieza corren por cuenta del alumno**. El producto no se ofrece en Asia Pacífico (Seúl) en la disponibilidad general (sección 11).

## 1. Lee con una pregunta que responder

Los números y el comportamiento descritos en este capítulo se basan en las páginas de la primera columna. Lee cada una con la pregunta de la última columna en mente.

| Lectura | Por qué importa | Pregunta que debes responder con tus propias palabras |
|---|---|---|
| [¿Qué es ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [What's New: disponibilidad general](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | Alcance y reparto de responsabilidades | ¿Qué tres elementos enumera la guía del usuario como responsabilidad tuya y cuáles cuatro como responsabilidad del servicio? |
| [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | Entrega de la configuración | ¿Qué campos de bootstrap se aceptan y qué ocurre con una configuración que supera la validación de la API, pero no la de `envoy --mode validate`? |
| [Límites de configuración y funciones no compatibles](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | Compatibilidad de extensiones | ¿Qué funciones de Envoy debes eliminar antes de migrar y cuál es el único entorno de ejecución de Wasm aceptado? |
| [Cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [Restringir el acceso con orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | Ubicación en la red | ¿Puede el proxy ser `internal` y aparece en la lista de recursos a los que puede apuntar un origen de VPC de CloudFront? |
| [Descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [guía de migración del controlador](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | Ruta de EKS | ¿Por qué la migración se realiza en paralelo en lugar de cambiar la instalación existente de Envoy Gateway? |
| [Métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | Evidencia | ¿Qué métrica de ALB no tiene un nombre equivalente y en qué unidad se informa `UpstreamResponseTime`? |
| [Precios de ELB: ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/), [Cuotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | Costos y límites | ¿Qué dimensión de LCU aumenta cuando añades Wasm o autorización externa? |

Después de leer, dibuja la ruta de solicitud de una Gateway y marca quién es responsable de cada recuadro: AWS, tu equipo de plataforma o tu equipo de aplicaciones. La sección 4 ofrece la respuesta para que la compares.

## 2. Por qué usar un Envoy administrado

Los equipos que ejecutan Envoy por su cuenta como entrada de Kubernetes (Envoy Gateway, Contour, una puerta de enlace de entrada de Istio o Envoy sin más) se hacen cargo de cuatro tipos de trabajo que no tienen nada que ver con el enrutamiento:

| Trabajo | Qué implica para una flota autoadministrada |
|---|---|
| **Frecuencia de aplicación de parches** | Cada versión de seguridad de Envoy debe propagarse por todos los proxies, así como por el sistema operativo o la imagen del nodo subyacente. El [resumen de Istio](../service-mesh/istio/README.md) del repositorio muestra el patrón: un solo boletín de seguridad de Istio abarcó un lote de vulnerabilidades de Envoy, y la solución consiste en programar una actualización |
| **Ventana de exposición a CVE** | Entre la divulgación y tu implementación, el proxy perimetral ejecuta un binario que se sabe vulnerable |
| **Escalado** | Cantidad de réplicas, HPA, PodDisruptionBudgets, capacidad de los nodos en todas las zonas de disponibilidad y el NLB que está delante |
| **Radio de impacto** | Un proxy que comparte nodos con cargas de trabajo comparte su kernel; una vulnerabilidad de día cero en el proxy se convierte en un problema a nivel de nodo |

La solución habitual es ALB, que AWS opera y mantiene actualizado. El costo es perder la programabilidad de Envoy: ALB evalúa sus propias reglas y acciones, pero no puedes cargarle un script de Lua, un filtro Wasm ni un servicio de procesamiento externo.

ELB for Envoy apunta al espacio intermedio. AWS lo describe como la ejecución de Envoy de código abierto en **instancias EC2 dedicadas con aislamiento de hardware Nitro** por cada balanceador de carga, de modo que «una vulnerabilidad de día cero en Envoy queda confinada a tu balanceador de carga», mientras tú **aportas tus configuraciones, extensiones y planos de control de Envoy existentes** ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). La página del producto añade que usa «la misma arquitectura de inquilino único que Application Load Balancer» y que el cifrado de VPC está habilitado de forma predeterminada ([página del producto](https://aws.amazon.com/elasticloadbalancing/elbproxy/)). La formulación de la propia guía del usuario es más acotada y conviene tenerla presente: ALB y NLB «son la opción correcta para la mayoría de las necesidades estándar de balanceo de carga»; ELB for Envoy está dirigido a los clientes que necesitan el conjunto completo de funciones de Envoy como servicio administrado ([qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)).

## 3. Qué entregas al servicio

Un **proxy** es el recurso que creas. Es el único punto de contacto para los clientes y ejecuta Envoy con tu configuración. Al crearlo, proporcionas lo siguiente ([qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)):

| Entrada | Notas de la guía del usuario |
|---|---|
| Archivo de configuración | Tu **YAML de bootstrap** de Envoy (`configurationFile`) |
| Archivo comprimido de configuración (opcional) | Un ZIP con los archivos a los que hace referencia el bootstrap, extraídos al directorio que Envoy ve como raíz de su sistema de archivos. Se ignora cualquier `envoy.yaml` en la raíz del archivo |
| Versión del proxy | Versión mayor.menor de Envoy (`proxyVersion`). En el lanzamiento solo se acepta `1.40`; AWS aplica versiones de parche y actualizaciones del sistema operativo dentro de esa versión |
| Rol del proxy | Rol de IAM que usa el proxy para publicar registros y llamar a servicios de AWS (por ejemplo, Lambda a través del filtro `aws_lambda`) |
| Subredes | Al menos dos, en distintas zonas de disponibilidad de una VPC |
| Grupos de seguridad | Al menos uno |
| Direccionamiento IP | Configuración separada para IPv4 e IPv6 (sección 5) |

Después, la configuración llega a Envoy de una de estas tres maneras, todas en la misma flota ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)):

1. **Bootstrap estático** a través de la consola, AWS CLI (`aws elb-proxy`) o CloudFormation (`AWS::ElasticLoadBalancingProxy::Proxy`). Para cambiarlo, actualiza el proxy.
2. **Tu propio plano de control xDS.** El bootstrap declara el clúster del plano de control en `static_resources` y apunta `dynamic_resources` (LDS, CDS o ADS) a él. «Tú ejecutas tu propio plano de control xDS; ELB for Envoy no proporciona uno» ([Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)).
3. **Envoy Gateway en Amazon EKS**, donde el proveedor de infraestructura remota crea el proxy y Envoy Gateway proporciona xDS (sección 8).

El bootstrap tiene restricciones. Solo se aceptan estos campos de nivel superior; cualquier otro campo hace que la llamada falle: `static_resources`, `dynamic_resources`, `hds_config`, `stats_sinks`, `stats_config`, `admin`, `application_log_config`, `cluster_manager` y `node.cluster` (ningún otro campo de `node`). El servicio controla la línea de comandos de Envoy: establece `--service-node` con el ID de la instancia, `--service-cluster` con el nombre del proxy (salvo que se establezca `node.cluster`), `--service-zone` con la zona de disponibilidad, los temporizadores de drenaje y el nivel de registro; **no puedes definir marcas de la CLI de Envoy** ([Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)).

La validación tiene **dos etapas**. `CreateProxy` y `UpdateProxyConfiguration` comprueban sincrónicamente el YAML con el esquema de la versión elegida (campos desconocidos, tipos de `typed_config`, restricciones de proto) y fallan con una `ValidationException` que identifica el campo. Antes de iniciar o reiniciar Envoy, el servicio también ejecuta `envoy --mode validate` en la configuración completa; una configuración que no supera esta etapa no se aplica y, durante una actualización, **la configuración anterior sigue atendiendo el tráfico**. Esta segunda etapa también abarca las comprobaciones que Envoy realiza al iniciarse, por ejemplo, que exista un archivo al que se hace referencia: un bootstrap que apunta a un archivo ausente del archivo de configuración supera la llamada a la API, pero falla en esta etapa ([Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)). Que el esquema acepte la configuración no demuestra que haya una extensión compilada en la versión de Envoy del servicio; si falta una extensión, la configuración falla en la segunda etapa ([límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)).

**TLS con ACM.** Asocias un certificado ACM (de la misma cuenta y Región) al proxy desde la consola o con `aws elb-proxy associate-certificate`, no mediante CloudFormation, y esperas hasta que `aws elb-proxy list-certificate-associations` lo muestre como `active`. Luego, el `DownstreamTlsContext` del listener identifica el certificado por su ARN en `common_tls_context.tls_certificate_sds_secret_configs`, sin `sds_config`; el proxy proporciona el certificado en tiempo de ejecución, de modo que no hay ninguna clave privada en tu configuración ([Finalizar TLS con un certificado ACM](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)).

### Ejemplo práctico: clasificar un bootstrap antes de migrar

Un bootstrap autoadministrado para un Envoy perimetral contiene los cinco elementos siguientes. Clasifica cada uno según las páginas anteriores.

| Elemento del bootstrap existente | Veredicto | Motivo |
|---|---|---|
| `static_resources` con un `xds_cluster` y `dynamic_resources.ads_config` | Conservar | Se aceptan ambos campos; xDS es compatible sin restringir los tipos de actualización |
| `node.id: edge-1` | Eliminar | Solo se acepta `node.cluster`; el servicio establece el ID del nodo con el ID de la instancia |
| `envoy.access_loggers.file` en el administrador de conexiones HTTP | Sustituir | Se rechazan los registradores de archivos, stderr y stdout, incluso si se entregan mediante xDS; usa registradores de OpenTelemetry, HTTP o TCP gRPC, o Fluentd |
| `--concurrency 4` en los argumentos del contenedor | Eliminar | La CLI está bajo el control del servicio |
| Un filtro Wasm con `vm_config.runtime: envoy.wasm.runtime.wamr` | Cambiar | Solo se acepta V8 (`envoy.wasm.runtime.v8`); si el entorno de ejecución está vacío, se usa V8 de forma predeterminada |

## 4. Reparto de responsabilidades y ruta de solicitud

<a id="responsibility-split"></a>

| Aspecto | AWS | Tú | Fuente |
|---|---|---|---|
| Cómputo del proxy y flota | Ejecuta y opera la flota «en la cuenta de ELB for Envoy», con instancias EC2 dedicadas y aislamiento Nitro | No tienes que dimensionar nada; no hay réplicas ni HPA | [Usar ELB for Envoy con Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| Escalado y disponibilidad | Mide la carga, escala y opera en al menos dos zonas de disponibilidad | Eliges las subredes y mantienes direcciones IP libres en ellas | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| Parches del sistema operativo | Aplica parches periódicos al sistema operativo | Nada | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Parches de Envoy y CVE | Supervisa las CVE y aplica versiones de parche de Envoy dentro de la versión menor que elegiste; cualifica nuevas versiones de Envoy de código abierto; actualizaciones graduales en todas las zonas de disponibilidad con reversión automática si se degrada el tráfico (preguntas frecuentes) | Eliges la versión menor; planificas las actualizaciones cuando AWS Health Dashboard advierte que finalizará el soporte | [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/), [página del producto](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| Ciclo de vida de la versión | Admite cada versión de Envoy en el servicio durante dos años (las preguntas frecuentes lo comparan con un año de soporte upstream) | Migras antes de que finalice el soporte | [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Configuración de Envoy | La valida en dos etapas; inyecta un inspector TLS con JA3/JA4, extensiones de estado y administración y, si hay una web ACL asociada, el filtro de AWS WAF | Corrección, ajuste del rendimiento, depuración y herramientas de visibilidad | [qué es](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Plano de control | No proporciona ninguno | Tu servidor xDS (por ejemplo, Envoy Gateway): su disponibilidad, certificados y actualizaciones | [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| Extensiones y sus servicios | Ejecuta la versión de Envoy | Scripts de Lua, módulos Wasm, servicios `ext_proc` y `ext_authz`, y su capacidad | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Red | Coloca ENI del plano de datos en tus subredes | Subredes, grupos de seguridad, enrutamiento a los destinos, rol del proxy, certificados ACM, web ACL y clave KMS opcional | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [cifrado](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

Ten en cuenta a quién se atribuye cada responsabilidad. La lista de responsabilidades de la guía del usuario menciona «aplicar parches periódicos al sistema operativo» y «cualificar nuevas versiones de Envoy de código abierto»; la aplicación automática de parches a las CVE de **Envoy** se menciona en la publicación What's New, las preguntas frecuentes y la declaración de que las versiones de parche se aplican dentro de una versión. Considera la promesa de reversión de las preguntas frecuentes como un comportamiento del servicio que debes verificar en tus propios registros de cambios, no como sustituto de tu propio canario.

<a id="request-path"></a>

El diagrama compara la ruta perimetral verificada del curso para un Envoy Gateway autoadministrado con la ruta que ELB for Envoy admite hoy. La línea discontinua representa la brecha que se analiza en la sección 5.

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

Lee la ruta administrada de izquierda a derecha: los clientes resuelven el nombre DNS del proxy, el tráfico entra en las ENI del plano de datos de tus subredes, sujeto a tus grupos de seguridad y a la web ACL opcional; Envoy ejecuta tu configuración y se conecta a los destinos ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). Con Envoy Gateway, el proxy obtiene la configuración de las direcciones IP de los Pods de Envoy Gateway a través de TCP 18000 con TLS mutua, descarga módulos Wasm por TCP 18002 y envía tráfico **directamente a las direcciones IP de los Pods**, lo que requiere que estas sean enrutables en la VPC, por ejemplo, mediante Amazon VPC CNI ([controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)).

## 5. Ubicación en la red: esquema, grupos de seguridad y la brecha de CloudFront

<a id="edge-gap"></a>

**Esquema.** Cada proxy tiene una configuración IPv4 y otra IPv6, cada una con el valor `off`, `internal` o `internet-facing`. Ambas no pueden ser `off` y se rechaza la combinación de `internal` con `internet-facing` entre las dos familias. La configuración es **inmutable**: para cambiarla, hay que crear un proxy nuevo con un nombre DNS nuevo. El nombre principal de un proxy interno es `internal-<dnsName>`; las direcciones IPv4 internas proceden del CIDR principal de la subred ([cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). Por tanto, existe un esquema interno, limitado a la VPC, como requiere este curso.

**Grupos de seguridad.** Se necesita al menos uno en la VPC del proxy, que controle qué tráfico llega al proxy y qué tráfico puede enviar. El ejemplo de IPv6 de la guía del usuario menciona un origen `::/0` para un proxy con acceso a Internet; este curso no usa proxies con acceso a Internet, por lo que tus orígenes de entrada solo serán CIDR privados, listas de prefijos o referencias a grupos de seguridad. El controlador de Envoy Gateway añade una trampa propia: cuando administra el grupo de seguridad del frontend, **si no se establece `ingressCidrs`, el valor predeterminado es `0.0.0.0/0` (además de `::/0` con IPv6), lo que, en el caso de un proxy interno, significa cualquiera en la VPC o en redes conectadas** ([controlador: grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)). Establece siempre `ingressCidrs` con los rangos de los clientes o aporta tus propios grupos de seguridad. `ingressPrefixLists` añade listas de prefijos administradas como orígenes, además de los CIDR; no sustituye el valor predeterminado `0.0.0.0/0` cuando no se establece `ingressCidrs`. El controlador mantiene las reglas de entrada del grupo del frontend sincronizadas exactamente con los listeners y estos orígenes, y **elimina cualquier regla añadida manualmente en la siguiente reconciliación**; por ello, un puerto adicional (como `19001` para Prometheus) requiere tus propios grupos de seguridad.

**Seguimiento de conexiones.** Los flujos que necesitan seguimiento de conexiones del grupo de seguridad están sujetos a tiempos de espera fijos que no pueden ampliarse con la configuración de Envoy: 4.000 segundos de inactividad para TCP establecido, 30 segundos para un flujo de solicitud-respuesta UDP único y 60 segundos para un flujo UDP.

**Dirección del cliente.** La guía de migración del controlador indica que los backends ven una **dirección propiedad de AWS**, no la del cliente, en `X-Forwarded-For` y `X-Envoy-External-Address`. Antes de migrar, hay que rediseñar cualquier lógica de autorización, limitación de velocidad o auditoría basada en la IP del cliente.

**Direcciones e integraciones aún no disponibles.** La misma guía indica que **no se ofrecen direcciones IP estáticas (como Elastic IP), servicio de punto de conexión de AWS PrivateLink ni punto de conexión de AWS Global Accelerator**, y recomienda a los usuarios de NLB que dependan de esas funciones que todavía no migren ([guía de migración](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)).

**La brecha de CloudFront.** La única entrada pública del curso es CloudFront, a través de un origen de VPC, hacia un balanceador de carga interno. La página de CloudFront enumera **Application Load Balancers, Network Load Balancers e instancias EC2** como orígenes de VPC, y excluye Gateway Load Balancers ([orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)). ELB for Envoy no aparece en esa lista, y ninguna página de ELB for Envoy consultada para este capítulo menciona CloudFront. Por lo tanto:

- **No** expongas un proxy de ELB for Envoy como `internet-facing` para poner CloudFront delante. Eso infringe la regla del curso de que solo CloudFront tenga acceso público y deja un origen al que se puede acceder directamente desde Internet ([cuaderno avanzado 09, ocultamiento del origen](./expert/09-edge-security-waf-ddos.md)).
- No está **documentado** encadenar delante del proxy un ALB o NLB interno (por ejemplo, con destinos IP que apunten a las ENI del proxy). El servicio escala el proxy y administra sus direcciones, así que esos destinos podrían quedar obsoletos. Considéralo no verificado y fuera del alcance.
- Para el tráfico perimetral, el diseño admitido hoy sigue siendo CloudFront → origen de VPC → ALB o NLB interno, con el plano de datos de Envoy autoadministrado detrás o sin usar. ELB for Envoy encaja con el tráfico **interno de la VPC**: API internas, puntos de entrada este-oeste entre redes conectadas a la VPC y entrada de plataforma a la que los clientes acceden de forma privada.

Vuelve a consultar la página de orígenes de VPC antes de cada revisión de diseño; la respuesta solo cambia cuando AWS lo documenta.

## 6. Extensibilidad: qué se conserva y qué no

| Capacidad | Estado en ELB for Envoy | Fuente |
|---|---|---|
| Lua (`envoy.filters.http.lua`, especificador de clúster Lua, comparador de cadenas Lua) | Compatible con una biblioteca estándar restringida: `io`, `debug`, `package`, `ffi` y `jit` no están disponibles; `load`, `require`, `collectgarbage` y funciones similares tampoco; `os` se limita a `clock`, `date`, `difftime` y `time`; solo texto fuente, sin bytecode | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | Solo el entorno de ejecución V8, para filtros, registradores de acceso, extensiones de bootstrap y receptores de estadísticas | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Procesamiento externo (`ext_proc`) | Se menciona como personalización compatible | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/), [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Autorización externa (`ext_authz`) | No aparece en la lista de funciones no compatibles; la página de precios menciona la «autorización externa» como una configuración que consume muchos recursos de cómputo, y el controlador de Envoy Gateway abre reglas de grupo de seguridad de nodo para los servicios `ext_authz` de una `SecurityPolicy`. Verifícala para cada configuración en la etapa `envoy --mode validate` | [precios](https://aws.amazon.com/elasticloadbalancing/pricing/), [controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Invocación de Lambda (`envoy.filters.http.aws_lambda`) | Documentada, firmada con el rol del proxy | [invocar Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| Módulos dinámicos (`envoy.*.dynamic_modules`) | **No compatible** | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Registradores de acceso de archivo, stderr y stdout, y `admin.access_log_path` | **Se rechazan**, incluso mediante xDS; no se aplica la actualización que los incluye | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Campos de espacio de nombres de red y marcas de la CLI de Envoy | **No compatibles** | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Interfaz de administración | No se expone; si está habilitada, solo se aplican los controles de acceso, rutas y métodos que documenta el servicio | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Limitación global de velocidad (Envoy Gateway) | **No compatible** con el proveedor remoto; usa `type: Local` (el recuento se realiza por instancia del proxy) | [controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**Orígenes y destinos.** No hay grupos de destino ni tipos de destino al estilo de ALB: los upstreams son clústeres de Envoy en tu configuración o procedentes de xDS. La sección de arquitectura enumera los Pods de EKS, las instancias EC2 «o los grupos de destino» como ejemplos de destinos; las páginas consultadas no describen cómo se referencia un grupo de destino, así que aquí se omite. Por tanto, la comprobación del estado de los destinos es responsabilidad del propio Envoy (comprobaciones activas en clústeres, detección de valores atípicos o un servicio de detección del estado a través del campo aceptado `hds_config`), que tú configuras ([comprobación del estado de Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)).

**AWS WAF.** Es opcional y requiere tu propia web ACL regional. El servicio inserta el filtro de WAF inmediatamente antes del filtro de enrutador de cada `HttpConnectionManager`, por lo que inspecciona las solicitudes **después de que se ejecuten tus propios filtros HTTP**; envía los encabezados y hasta los primeros 64 KB del cuerpo (la cantidad que inspecciona AWS WAF sigue limitada por el límite de inspección de cuerpos del paquete de protección, de 16 KB de forma predeterminada y configurable hasta 64 KB, según la [Guía para desarrolladores de AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)); no se inspecciona el tráfico que pasa por otros filtros de red como `tcp_proxy` sin más; HTTP/3 no puede usar huellas JA3/JA4; y **de forma predeterminada, las solicitudes se bloquean cuando AWS WAF no está disponible** (`waf.fail_open.enabled` es `false`) ([AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)). El orden de los filtros es importante para un `ext_authz` personalizado: tu filtro de autorización ve la solicitud antes que WAF.

## 7. Matriz de decisiones

<a id="decision-matrix"></a>

Las celdas de ALB, NLB, GWLB, VPC Lattice e Istio se mantienen cualitativas y remiten a las páginas del curso que las describen; la columna de ELB for Envoy se basa en las secciones 3 a 6 y 11.

| Opción | Capa | Extensibilidad | Plano de control | Quién aplica parches al plano de datos | Modelo de costos | Integración con Kubernetes | Detrás de un origen de VPC de CloudFront |
|---|---|---|---|---|---|---|---|
| **ALB** | HTTP/HTTPS L7 | Reglas y acciones de listener, autenticación integrada; sin filtros personalizados | AWS (API de ELB) | AWS | Cargo por hora más LCU ([precios](https://aws.amazon.com/elasticloadbalancing/pricing/)) | Ingress y Gateway API mediante [AWS Load Balancer Controller](./03-aws-lb-controller.md) | Sí |
| **NLB** | TCP/UDP/TLS L4 | Ninguna en L7 | AWS | AWS | Cargo por hora más NLCU (Network Load Balancer Capacity Unit) | `Service` de tipo `LoadBalancer` mediante el controlador ([NLB interno](./03-aws-lb-controller.md)) | Sí, con un grupo de seguridad asociado |
| **GWLB** | Dirige el tráfico a través de dispositivos virtuales de terceros ([preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/)) | Lo que permita el dispositivo | AWS y el proveedor del dispositivo | AWS (balanceador), tú o el proveedor (dispositivos) | Cargo por hora más GLCU (Gateway Load Balancer Capacity Unit); los puntos de conexión se facturan por separado | No es un destino de controlador de entrada | No (excluido) |
| **ELB for Envoy** | L4 y L7, según definan tus listeners de Envoy | Lua (restringido), Wasm (V8), `ext_proc`, `ext_authz` (validar para cada versión); sin módulos dinámicos, registradores de archivo ni marcas de CLI | **Tuyo**: bootstrap estático o tu servidor xDS | AWS: parches del sistema operativo y de Envoy dentro de tu versión menor | Cargo por hora más LCU según bytes procesados, flujos, cómputo y memoria | Proveedor de infraestructura remota de Envoy Gateway (`v1alpha1`) | **No documentado** (sección 5) |
| **Envoy Gateway autoadministrado** | L4 y L7 | Conjunto completo de funciones de Envoy Gateway, incluida la limitación global de velocidad y los registros de acceso a archivos | Envoy Gateway en tu clúster | **Tú** (versiones de Envoy Gateway y Envoy, sistema operativo del nodo) | Cómputo de nodos más el NLB o ALB que está delante | Gateway API nativa ([Gateway API](./04-gateway-api.md)) | Sí, mediante el NLB de delante |
| **Puerta de enlace de entrada de Istio** | L4 y L7 | `EnvoyFilter`, `WasmPlugin` y políticas de Istio ([EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)) | istiod | **Tú**, mediante las versiones de Istio ([resumen de Istio](../service-mesh/istio/README.md)) | Cómputo de nodos más el balanceador de carga de delante | API de Istio y Gateway API | Sí, mediante un NLB o ALB de delante |
| **VPC Lattice** | Redes de aplicaciones entre servicios; servicios HTTP/HTTPS/gRPC y acceso a recursos TCP por separado | Reglas de enrutamiento y políticas de autenticación de IAM, sin filtros personalizados | AWS | AWS | Cargos por solicitudes, datos y recursos (consulta [VPC Lattice](./02-vpc-lattice.md)) | AWS Gateway API Controller | No aparece en la lista de orígenes de VPC; no es una puerta de entrada pública |

Cómo interpretarla: si **no** necesitas código Envoy personalizado, ALB o NLB siguen siendo las opciones predeterminadas, tal como indica la propia guía del usuario. Si necesitas extensiones de Envoy **y** un perímetro público, el patrón del curso mantiene hoy CloudFront → origen de VPC → NLB interno → plano de datos de Envoy autoadministrado, y tú sigues aplicando los parches. ELB for Envoy encaja mejor con los puntos de entrada de Envoy **privados**, donde la carga de aplicar parches y escalar es el costo principal y todas las extensiones superan la validación.

## 8. Ruta de EKS: migrar un plano de datos de Envoy Gateway

<a id="eks-migration"></a>

**Qué se conserva y qué cambia.** Un controlador de código abierto, `elb-envoy-remote-infra-provider`, implementa la API de proveedor de infraestructura remota de Envoy Gateway. Se ejecuta como sidecar en el Pod de Envoy Gateway y se comunica con Envoy Gateway mediante un socket de dominio Unix. Para cada Gateway con una `ELBProxyConfiguration` asociada, crea un proxy (uno por GatewayClass en modo de Gateway combinado), genera un bootstrap que dirige el proxy de vuelta al servidor xDS de Envoy Gateway, administra las subredes y los grupos de seguridad, y publica el nombre DNS del proxy como dirección de Gateway. Envoy Gateway sigue traduciendo tus recursos de Gateway API y enviando rutas a través de xDS ([Descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)). **La integración está en una fase inicial de desarrollo; la versión de API es `v1alpha1`.**

La frase «sin reescribir tus recursos de Gateway API» requiere tener en cuenta los detalles de la guía de migración:

| Lo que da a entender el anuncio | Lo que indica la guía de migración del controlador |
|---|---|
| Instalar el proveedor «junto a Envoy Gateway» | `infrastructure.type: Remote` se aplica a **toda una instalación de Envoy Gateway**. Desde ese momento, todas las Gateway que administra pasan por el proveedor, y una Gateway sin `ELBProxyConfiguration` **no tiene ningún plano de datos** |
| No reescribir | HTTPRoutes y las políticas se mantienen, pero debes crear una **copia de cada Gateway** (nombre nuevo y GatewayClass nueva) y **añadir un segundo `parentRef`** a cada ruta durante la migración |
| Mover los proxies | El proxy tiene un **nombre DNS nuevo**; haces la migración y la reversión con ponderaciones de DNS, no en el mismo proxy |
| (no indicado) | **No cambies una instalación existente en el mismo sitio**: los Services de Envoy antiguos siguen enviando tráfico al puerto del clúster (por ejemplo, `10080` para el listener 80), mientras que Envoy remoto escucha en el propio puerto del listener, así que las Gateway antiguas dejan de atender tráfico aunque sigan mostrando `Programmed` |

La frase de las preguntas frecuentes que dice que los usuarios de Envoy Gateway «instalan ELB for Envoy Extension Server... sin necesidad de migrar» no coincide con el nombre del controlador de la guía del usuario ni con el procedimiento paralelo; planifica la migración según la guía del usuario y la documentación del controlador.

**Bloqueo de versiones.** El controlador v1.0.0 se ha probado con Envoy Gateway **v1.10**, Envoy **1.40**, Gateway API **v1.6.1** y Kubernetes **v1.34 a v1.37**; crea cada proxy con la versión de Envoy de la versión de Envoy Gateway con la que se compiló y nunca cambia la versión de un proxy existente. Actualiza Envoy Gateway y el controlador al mismo tiempo ([controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)). El [capítulo Gateway API](./04-gateway-api.md) del curso fija Envoy Gateway 1.9.2 para sus propios ejemplos; por tanto, la migración incluye primero una actualización de Envoy Gateway a la versión indicada en la tabla del controlador.

**Otros requisitos previos** indicados en las mismas páginas: nodos de EKS en la VPC del proxy; direcciones IP de Pods enrutables en la VPC (las superposiciones como VXLAN no sirven); la **desactivación de la elección de líder propia** de Envoy Gateway en la instalación remota (los sidecars eligen a su propio líder); permisos de IAM del controlador mediante IRSA o EKS Pod Identity; CRD de Gateway API del canal estándar instaladas; para un proxy interno, subredes con la etiqueta `kubernetes.io/role/internal-elb`; y un registro de acceso que no sea un destino de archivo. El registro de acceso predeterminado de Envoy Gateway escribe en `/dev/stdout`, un destino de archivo que el controlador rechaza (la Gateway recibe un evento `FailedDeployModel` y no se crea ningún proxy), por lo que `EnvoyProxy` de la nueva GatewayClass debe usar un destino de OpenTelemetry o ALS, o establecer `telemetry.accessLog.disable: true`, como se hace en la guía de primeros pasos ([controlador: compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [observabilidad: destinos de archivo](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks), [primeros pasos, paso 3](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)).

**Configuración de Envoy Gateway de la instalación remota** (la sección `config.envoyGateway` de sus valores de Helm, del paso 1 de la guía de migración; nombres de campo verificados con los tipos de API de Envoy Gateway v1.10.0, donde `infrastructure.type` acepta `Host` o `Remote` y `remote.service` es un servicio de extensión):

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

Instala esta segunda instancia de Envoy Gateway en un **espacio de nombres nuevo** (`envoy-gateway-elb` en la guía) con `--skip-crds`, porque la instalación existente ya es propietaria de las CRD, y concede la política de IAM del controlador a la cuenta de servicio `envoy-gateway` de ese espacio de nombres. A continuación, crea la nueva GatewayClass (`elb-proxy-aws` en la guía) con `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`. La instalación existente conserva su propio nombre de controlador (el valor predeterminado de Envoy Gateway es `gateway.envoyproxy.io/gatewayclass-controller`), por lo que cada instalación administra solo su propia GatewayClass ([guía de migración, pasos 1 y 2](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)).

**Una `ELBProxyConfiguration` interna que cumple las reglas del curso.** Los ejemplos oficiales establecen `internet-facing` para que se pueda acceder desde un portátil; este ejemplo es interno y sustituye la entrada abierta predeterminada del controlador por un rango privado, en este caso el CIDR de la VPC dentro del espacio de [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html). Todos los campos siguientes aparecen en la referencia de CRD ([controlador: especificación](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)).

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

Las subredes se descubren mediante `kubernetes.io/role/internal-elb`, a menos que enumeres al menos dos en `networkConfiguration.vpcConfiguration.subnets`. Si enumeras tus propios `securityGroups`, el controlador ignora `ingressCidrs` y no añade reglas para los nodos; en ese caso, tú debes permitir que el proxy llegue a Envoy Gateway por TCP 18000 (y 18002 para Wasm), a los Pods de backend, a los destinos de duplicación y a los servicios `ext_authz` y `ext_proc`. Incluso con grupos administrados por el controlador, las reglas de los nodos solo se aplican a los grupos de seguridad de los nodos: los Pods que tengan sus propios grupos de seguridad (grupos de seguridad para Pods o redes personalizadas de VPC CNI) necesitan TCP 18000 (y 18002) en el grupo de los Pods de Envoy Gateway y los puertos de backend en el grupo de los Pods de backend, con el grupo de seguridad del backend como origen. Sin estas reglas, el proxy no recibe configuración o fallan las solicitudes a los backends, y **el clúster no informa de ningún error** ([controlador: grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)).

**Cambiar la web ACL más adelante.** El servicio no modifica `waf.web_acl_arn` mediante una actualización de atributo. Para cambiar a otra web ACL, ejecuta `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>` (o `disassociate-web-acl` para quitarla) con tus propias credenciales; luego establece el atributo con el nuevo ARN o elimina la entrada para que la especificación coincida con el proxy ([controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)). En cambio, `waf.fail_open.enabled` se puede cambiar en cualquier momento.

**Rutas durante la migración.** Cada HTTPRoute conserva sus reglas y añade la Gateway nueva como segundo padre, exactamente como se muestra en la guía de migración:

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**Relación con AWS Load Balancer Controller.** El proveedor remoto crea el proxy directamente mediante las API de ELB for Envoy y EC2, no mediante [AWS Load Balancer Controller](./03-aws-lb-controller.md). También crea «un Service de Kubernetes que transporta la dirección del proxy» y escribe el nombre DNS del proxy en el estado del balanceador de carga de ese Service, que es la forma en que Envoy Gateway obtiene la dirección de Gateway ([controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)). Las páginas consultadas no indican el tipo de ese Service ni cómo lo gestiona AWS Load Balancer Controller; comprueba si hay conflictos en un clúster que no sea de producción donde se ejecuten ambos controladores (no verificado). AWS Load Balancer Controller sigue siendo relevante para la ruta antigua: el NLB delante de Envoy dentro del clúster, normalmente creado mediante anotaciones del Service, es el que debes relacionar con los campos de `ELBProxyConfiguration` (esquema con `ipAddressingConfiguration`, subredes con `vpcConfiguration.subnets`, `loadBalancerSourceRanges` con `ingressCidrs`) y eliminar tras el cambio.

## 9. Observabilidad: qué demuestra cada señal

| Señal | Dónde | Qué demuestra | Qué no demuestra |
|---|---|---|---|
| Métricas de CloudWatch, espacio de nombres `AWS/ProxyELB`, dimensión `LoadBalancer` = ARN del proxy ([consultar las métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)) | Tu cuenta | Volumen de solicitudes, clases HTTP de downstream y upstream, errores de conexión y TLS de upstream, `UpstreamResponseTime` | Nada durante períodos de inactividad: las métricas solo se notifican cuando hay solicitudes |
| `HTTPCode_Downstream_*` frente a `HTTPCode_Upstream_*` | CloudWatch | Aproximadamente, si el estado procede del proxy o del destino | Atribución exacta; las clases no suman `RequestCount` y no hay recuentos de 1XX |
| Registros de proceso de Envoy (aplicación), grupo de registros `/aws/elb-proxy/<proxy-name>`, un flujo por ENI | CloudWatch Logs, publicados mediante el rol del proxy | Errores de inicio, configuración y conexión por interfaz del proxy | Registros de acceso por solicitud |
| Registros de acceso | Tu recopilador, mediante un registrador de OpenTelemetry, HTTP/TCP gRPC (ALS) o Fluentd | Registros por solicitud | Nada si el proxy no puede llegar al recopilador; la falta de una regla de grupo de seguridad falla sin aviso |
| Estadísticas de Envoy | `stats_sinks` que configuras (por ejemplo, OpenTelemetry), o una consulta de Prometheus en el puerto 19001 con tus propios grupos de seguridad (documentación del controlador) | Contadores propios de Envoy | Nada, a menos que construyas la ruta |

Dos trampas de migración de [métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html): no existen `HTTPCode_ELB_4XX_Count` ni `HTTPCode_ELB_5XX_Count`, y `UpstreamResponseTime` se expresa en **milisegundos**, mientras que `TargetResponseTime` de ALB se expresa en segundos. Una alarma copiada de ALB con el mismo umbral estará desviada por un factor de 1.000. El nivel predeterminado de los registros de aplicación es `warn`; auméntalo con los atributos del proxy `envoy.log_level` o `envoy.component_log_level`, no con marcas de CLI ([registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)). La VPC necesita una ruta a CloudWatch Logs (un punto de conexión de VPC, en el diseño de subred privada de este curso).

## 10. Modos de fallo y operaciones

<a id="failure-modes"></a>

| Evento | Comportamiento documentado | Evidencia que debes recopilar | Fuente |
|---|---|---|---|
| Actualizas el archivo de configuración | Reinicio en caliente de Envoy: el proceso nuevo recibe los listeners y el antiguo se drena durante **60 segundos fijos**; HTTP/1.1 recibe `Connection: close` y HTTP/2, `GOAWAY`. Las conexiones TCP y WebSocket **no** se cierran activamente; el drenaje depende de que los clientes las reciclen | Registro de cambios, `HTTPCode_Downstream_5XX_Count`, errores de reconexión de clientes | [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Dos actualizaciones en menos de 60 segundos | El proceso de Envoy más antiguo se termina de inmediato, lo que puede cerrar sus conexiones por la fuerza; separa las actualizaciones al menos por el período de drenaje | Marcas de tiempo de las actualizaciones | [límites](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Solo actualizas el archivo comprimido | Los archivos se colocan sin reiniciar; las fuentes de datos `watched_directory` los detectan (rotación de certificados, xDS basado en archivos) | No hay reinicio; se sirven archivos nuevos | [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Una configuración no supera `envoy --mode validate` | No se aplica; la configuración anterior sigue atendiendo; el estado puede pasar a `action-required` con `InvalidCustomerConfigurationContents` | `status.reasons` de `aws elb-proxy get-proxy`, registros de aplicación | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS aplica parches a Envoy o al sistema operativo | Actualización gradual en todas las zonas de disponibilidad con reversión automática si se degrada el tráfico (preguntas frecuentes). **No está documentado el tiempo de drenaje por nodo durante la aplicación de parches**; no des por hecho que se aplica el valor de 60 segundos | Avisos de AWS Health y gráficos de tasas de error en torno al evento | [Preguntas frecuentes](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| No se puede acceder al plano de control xDS | Envoy estándar: «la última configuración conocida que recibió Envoy persiste hasta que se restablezca la conexión» | Disponibilidad de Envoy Gateway y errores de conexión xDS en los registros de aplicación | [Protocolo xDS de Envoy](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| El plano de control está caído mientras el proxy escala o se reinicia | **Inferencia, no documentada por AWS**: un proceso nuevo de Envoy se inicia solo desde su bootstrap, así que no tiene rutas hasta que alcanza xDS; ejecuta el plano de control con más de una réplica y considera su disponibilidad parte del plano de datos | Pruébalo en un entorno que no sea de producción antes de depender de ello | Inferencia a partir del modelo de bootstrap y xDS de Envoy |
| No se puede acceder a AWS WAF | Las solicitudes se bloquean de forma predeterminada; `waf.fail_open.enabled: true` permite que pasen sin inspección | Aumento de errores downstream que coincide con una interrupción de WAF (no está documentado el código de estado de un bloqueo con cierre por fallo; una solicitud bloqueada por una regla obtiene `403 Forbidden`) | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html), [controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| La subred se queda sin direcciones, se elimina un grupo de seguridad o se deshabilita una clave KMS | Estado `action-required` con un motivo como `InsufficientFreeAddressesInSubnet`, `InvalidSecurityGroupID.NotFound` o `CustomerKmsKeyInaccessible`; se borra al corregir la causa | `status.reasons` | [cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| Se deja la limitación global de velocidad en un `BackendTrafficPolicy` | Envoy Gateway sigue apuntando el proxy a su servicio de limitación de velocidad dentro del clúster, que no se resuelve desde el proxy. Con `failClosed: false` (valor predeterminado), las solicitudes pasan y **el límite no se aplica, sin aviso**; con `true`, todas las solicitudes de las rutas afectadas reciben **HTTP 500**, mientras las demás rutas siguen funcionando. El controlador no informa de ninguno de estos casos | Con `false`, ninguna (prueba el límite); con `true`, solo errores 500 en las rutas afectadas | [controlador: solución de problemas](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work), [compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| Se cambia `name`, `roleArn` o la configuración IP en la CRD | La documentación y la referencia de CRD del controlador v1.0.0 indican que elimina y vuelve a crear el proxy, y que la Gateway obtiene una **dirección nueva**. Las fuentes discrepan respecto a `roleArn`: la descripción general de Kubernetes de la guía del usuario indica que la CRD rechaza los cambios del rol del proxy una vez creado. Trata cualquier cambio como una sustitución con una dirección nueva y planifícalo como un cambio de tráfico | Cambia la dirección en el estado de la Gateway o se rechaza `kubectl apply` | [controlador: cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [referencia de API](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [descripción general de Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| Solo se cambia `waf.web_acl_arn` en la especificación | El controlador se detiene con `attribute "waf.web_acl_arn" is read-only` y, hasta que la especificación vuelve a coincidir con la web ACL del proxy, no aplica **ninguno de los demás cambios del proxy** (red o configuración de Envoy); vuelve a intentarlo aproximadamente dos veces por segundo y cada reintento llama a la API de ELB for Envoy | Evento de advertencia `FailedDeployModel` en la Gateway | [controlador: integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

Las **comprobaciones de estado** son dos cosas distintas. El servicio comprueba el estado de sus propios nodos mediante extensiones de administración inyectadas que no puedes configurar. El estado de los destinos depende de lo que defina tu configuración de Envoy (o la política de Envoy Gateway); si no se configuran comprobaciones activas, Envoy solo detecta los endpoints fallidos a través de las actualizaciones de xDS y de la detección de valores atípicos, si está habilitada.

## 11. Regiones, precios y cuotas

<a id="regions-pricing-quotas"></a>

**Regiones disponibles en la disponibilidad general (14):** Este de EE. UU. (Norte de Virginia), Este de EE. UU. (Ohio), Oeste de EE. UU. (Oregón), Europa (Irlanda), Europa (Fráncfort), Europa (Estocolmo), Europa (España), Asia Pacífico (Sídney), Asia Pacífico (Hong Kong), Asia Pacífico (Tokio), Asia Pacífico (Singapur), Asia Pacífico (Bombay), Asia Pacífico (Malasia) y Asia Pacífico (Tailandia) ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). **Asia Pacífico (Seúl), `ap-northeast-2`, no aparece en la lista**; el 15 de diciembre de 2026, los datos de disponibilidad regional de AWS para el recurso de CloudFormation `AWS::ElasticLoadBalancingProxy::Proxy` también indicaban que no estaba disponible en `ap-northeast-2`. Hoy, un clúster de EKS con sede en Seúl no puede usarlo en la misma Región.

**Modelo de precios** ([precios de ELB](https://aws.amazon.com/elasticloadbalancing/pricing/)): un cargo por hora por proxy (las fracciones de hora se cobran como horas completas, desde que pasa a `active` hasta que solicitas su eliminación), más LCU medidas **cada minuto** y facturadas según la más alta de cuatro dimensiones:

| Dimensión | 1 LCU |
|---|---|
| Bytes procesados | 1 GB por hora |
| Flujos | 3.000 flujos por minuto (una conexión TCP establecida o una sesión distinta usada en los últimos 60 segundos) |
| Cómputo | 0,05 vCPU, normalizada a una vCPU estándar |
| Memoria | 0,1 GiB |

La página de precios indica que los filtros personalizados, la autorización externa y Wasm usan más vCPU por solicitud y pueden hacer que el cómputo sea la dimensión más alta. Sus ejemplos usan las tarifas de Este de EE. UU. (Ohio): **$0.0275 por hora** y **$0.01 por LCU**; consulta la página para conocer las tarifas de tu Región.

### Ejemplo práctico: cómo afecta un filtro `ext_authz` a la factura

Supongamos un proxy en Este de EE. UU. (Ohio), con 1,5 GB procesados por hora, 2.400 flujos por minuto, 0,08 vCPU y 0,09 GiB antes de añadir autorización, y 0,16 vCPU después de añadir una llamada `ext_authz` por solicitud (un escenario práctico, no una medición):

| | Bytes | Flujos | Cómputo | Memoria | LCU facturadas | Total por hora |
|---|---|---|---|---|---|---|
| Antes | 1.5 | 0.8 | 1.6 | 0.9 | 1.6 (cómputo) | $0.0275 + 1.6 × $0.01 = $0.0435 |
| Después | 1.5 | 0.8 | 3.2 | 0.9 | 3.2 (cómputo) | $0.0275 + 3.2 × $0.01 = $0.0595 |

En 30 días (720 horas), eso equivale aproximadamente a $31.32 frente a $42.84 para este proxy. La lección se refiere a la dimensión, no al importe: cuando las extensiones predominan, el costo lo determina la CPU por solicitud, no el volumen de tráfico, y el cómputo propio del servicio `ext_authz` se factura por separado.

**Cuotas** ([cuotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)):

| Cuota | Valor predeterminado | Ajustable |
|---|---|---|
| Proxies por Región y cuenta | 25 | Sí |
| Zonas de disponibilidad por proxy | Al menos 2 | No |
| Tamaño del archivo de configuración | 128 KB | No |
| Tamaño del archivo comprimido de configuración | 10 MB comprimido, 50 MB sin comprimir | No |
| Entradas del archivo comprimido de configuración | 50 | No |
| Certificados ACM por proxy | 25 | Sí |
| Proxies por certificado ACM | 100 | No |
| Proxies por web ACL de AWS WAF | 100 | Sí |

Con el proveedor de Envoy Gateway, cada Gateway que no esté combinada es un proxy, así que 25 proxies por Región es una cifra que conviene tener en cuenta para un clúster con varios equipos; el modo de Gateway combinada sustituye esa cifra por un proxy compartido por GatewayClass.

## 12. Ejercicio de escritorio: registro de decisión de migración

<a id="desk-exercise"></a>

**Escenario.** Un equipo de EKS en `us-east-1` ejecuta Envoy Gateway autoadministrado como entrada de una API de pedidos. Un servicio personalizado `ext_authz` de gRPC valida tokens de socios y también comprueba que la IP de origen del usuario esté en una lista de permitidos de socios. La exposición es exclusivamente interna, detrás de CloudFront: CloudFront → origen de VPC → NLB interno (creado por AWS Load Balancer Controller) → Pods de Envoy. Los registros de acceso se envían a stdout y los recoge el agente del nodo. Una `BackendTrafficPolicy` usa limitación global de velocidad. El equipo de plataforma quiere dejar de aplicar parches a Envoy y te pide una decisión de viabilidad sobre ELB for Envoy.

**Escribe un registro de decisión** que incluya estas partes:

1. **Contexto**: la ruta actual y las tareas que el equipo quiere dejar de hacer.
2. **Criterios de viabilidad**: cada uno como pregunta de sí o no, con la página que permite responderla.
3. **Evidencia de verificación**: qué recopilarías, y de dónde, antes de mover tráfico de producción.
4. **Condición de reversión**: una condición medible y la acción correspondiente.
5. **Decisión y fecha de nueva revisión**.

### Respuesta práctica (un registro aceptable)

| # | Criterio | Hallazgo | ¿Es un bloqueo? |
|---|---|---|---|
| 1 | ¿Puede el proxy estar detrás de CloudFront mediante un origen de VPC y seguir siendo interno? | No está documentado: los orígenes de VPC enumeran solo ALB, NLB y EC2 (sección 5) | **Sí**, para la ruta perimetral |
| 2 | ¿Se ofrece en la Región? | `us-east-1` está entre las 14 Regiones de disponibilidad general | No |
| 3 | ¿Superan todas las extensiones ambas etapas de validación? | `ext_authz` no aparece en la lista de funciones no compatibles, pero puede que falten extensiones en la versión; hay que probarlo con `envoy --mode validate` en un proxy que no sea de producción | Pendiente hasta que se pruebe |
| 4 | ¿La lógica de autorización depende de la IP del cliente? | Sí (lista de permitidos de socios); los backends reciben una dirección propiedad de AWS en `X-Forwarded-For` | **Sí**, hasta que la lista de permitidos se traslade a una declaración del token o al perímetro |
| 5 | ¿Se usan registros de acceso a archivos o stdout? | Sí; hay que cambiarlos por un destino de OpenTelemetry o ALS con una ruta de grupo de seguridad al recopilador | No, una vez hecho el cambio |
| 6 | ¿Se usa limitación global de velocidad? | Sí; hay que cambiarla a `type: Local` y aceptar el recuento por instancia | No, una vez hecho el cambio |
| 7 | ¿Son enrutables en la VPC las direcciones IP de los Pods y se ha deshabilitado la elección de líder de EG en la nueva instalación? | Sí, con VPC CNI; hay que deshabilitar la elección de líder en la segunda instalación | No |
| 8 | ¿Está la versión de Envoy Gateway en la tabla del controlador? | Los ejemplos del curso usan 1.9.2; el controlador v1.0.0 necesita 1.10 | No, una vez hecha la actualización |
| 9 | ¿Se usan direcciones IP estáticas, PrivateLink o Global Accelerator en el NLB? | No | No |

**Decisión:** **no viable para la ruta perimetral** (criterios 1 y 4). **Viable con condiciones para un piloto** en una Gateway separada e interna a la VPC, utilizada por clientes internos, con el fin de recopilar la evidencia indicada a continuación. Vuelve a consultar la página de orígenes de VPC de CloudFront y la guía del usuario de ELB for Envoy cada trimestre, o cuando AWS anuncie compatibilidad con orígenes de VPC.

**Evidencia de verificación para el piloto** (recopilar, no dar por sentada):

- Resultado de `CreateProxy` o `UpdateProxyConfiguration` y estado del proxy `active`, sin motivo `InvalidCustomerConfigurationContents`, para el bootstrap exacto que genera Envoy Gateway, incluido el filtro `ext_authz`.
- Líneas de los registros de aplicación que muestren el establecimiento del flujo xDS hacia Envoy Gateway a través de TCP 18000 desde cada ENI del proxy.
- Valores de referencia de `HTTPCode_Downstream_*` y `HTTPCode_Upstream_*` durante 7 días, además de `UpstreamResponseTime` en milisegundos, comparados con las estadísticas de Envoy de la ruta anterior: `downstream_rq_5xx` y `downstream_rq_total` del administrador de conexiones HTTP, y `upstream_rq_time` del clúster, también en milisegundos, usando la misma estadística (por ejemplo, el promedio) en ambos lados. El NLB interno informa de métricas de flujo, bytes, conexiones y estado de los destinos, no de clases de estado HTTP ni del tiempo de respuesta, por lo que no ofrece un valor de referencia HTTP; no hace falta convertir unidades (esto solo se aplica cuando la ruta anterior es un ALB con `TargetResponseTime` en segundos).
- Decisiones de autorización en los registros propios del servicio `ext_authz` que coincidan con las expectativas para un conjunto fijo de tokens permitidos y denegados.
- Revisión de grupos de seguridad: los orígenes del frontend son solo los CIDR de clientes internos (sin `0.0.0.0/0`), sin direccionamiento con acceso a Internet y sin IP públicas.
- Una actualización de configuración planificada, observada de principio a fin (drenaje de 60 segundos), y una comprobación del comportamiento de reconexión de los flujos gRPC de larga duración.

**Condición de reversión:** durante cualquier paso de ponderación de DNS, si la tasa de errores 5XX del proxy (`HTTPCode_Downstream_5XX_Count` / `RequestCount`) supera la tasa de errores 5XX de la ruta anterior según las estadísticas de Envoy (`downstream_rq_5xx` / `downstream_rq_total`) por más del margen acordado (por ejemplo, 0,5 puntos porcentuales) durante 10 minutos, o si cualquier decisión de autorización difiere del conjunto de pruebas esperado, establece en 0 el peso del nuevo registro y deja intacta la Gateway anterior. Antes de cambiar por primera vez el peso, registra el comando y quién es responsable de ejecutarlo.

## 13. Entregables y criterios de finalización

| Entregable | Criterios de finalización |
|---|---|
| Mapa de responsabilidades | Cada recuadro de tu ruta de solicitud está asignado a AWS, plataforma o aplicaciones, con la página que lo indica; los parches de CVE de Envoy se atribuyen a la publicación What's New y las preguntas frecuentes, y los parches del sistema operativo, a la guía del usuario |
| Auditoría de configuración | Cada elemento de un bootstrap existente o de una configuración de Envoy Gateway está marcado como conservar, cambiar o eliminar según las secciones 3 y 6 |
| Revisión de red | Direccionamiento interno, `ingressCidrs` explícito o grupos de seguridad propios con solo orígenes privados, ninguna IP pública y explicación de la brecha de origen de VPC de CloudFront |
| Registro de decisión | Tabla de viabilidad con fuentes, lista de evidencias, condición de reversión con responsable, decisión y fecha de nueva revisión |
| Nota de costos | Dimensión que se espera que predomine en las LCU y por qué, según las dimensiones de la página de precios |

Has terminado cuando puedes explicar, con fuentes, qué mantiene AWS actualizado y de qué sigues siendo responsable; cómo llega la configuración al proxy y qué sucede cuando no es válida o cuando desaparece el plano de control; por qué la migración de Envoy Gateway se realiza en paralelo; por qué el perímetro CloudFront del curso no puede estar delante de este producto hoy; y en qué Regiones se ofrece. Después, responde el [cuestionario](../quizzes/networking/08-elb-for-envoy-quiz.md).

## Referencias

AWS: ELB for Envoy

- [What's New: Elastic Load Balancing for Envoy ya está disponible de forma general](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) (25 de noviembre de 2026; aislamiento Nitro, aplicación de parches a CVE, 14 Regiones)
- [Página del producto ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/elbproxy/) (arquitectura de inquilino único, cifrado de VPC de forma predeterminada, avisos de versión en Health Dashboard)
- [¿Qué es ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) (entradas, responsabilidades, funciones)
- [Cómo funcionan los proxies](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) (arquitectura, subredes, grupos de seguridad, estados, motivos de `action-required`, tipos de direcciones IP, nombres DNS, tiempos de espera del seguimiento de conexiones)
- [Configuración de Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html), [Cómo ejecuta Envoy el proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) (versiones, campos de bootstrap, validación, archivo comprimido, reinicio en caliente y drenaje, xDS, elementos inyectados)
- [Límites de configuración de Envoy y funciones no compatibles](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [Invocar funciones Lambda desde un proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [Proteger un proxy con AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [Cifrar la configuración de un proxy con una clave administrada por el cliente](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [Finalizar TLS con un certificado ACM](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [Métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Consultar las métricas del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html) (espacio de nombres `AWS/ProxyELB`, dimensión `LoadBalancer`), [Registros del proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html), [Solución de problemas de ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [Cuotas de ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Usar ELB for Envoy con Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [Descripción general](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [Primeros pasos](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Preguntas frecuentes de Elastic Load Balancing](https://aws.amazon.com/elasticloadbalancing/faqs/) (sección de ELB for Envoy: dos años de soporte de versiones, actualizaciones graduales con reversión)
- [Precios de Elastic Load Balancing](https://aws.amazon.com/elasticloadbalancing/pricing/) (dimensiones de LCU de ELB for Envoy y ejemplos)

AWS: controlador para Envoy Gateway (documentación v1.0.0 de aws/elb-envoy-remote-infra-provider)

- [Repositorio](https://github.com/aws/elb-envoy-remote-infra-provider), [documentación actual](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [Cómo funciona](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [Compatibilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [Migrar desde Envoy dentro del clúster](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md), [Grupos de seguridad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md), [Referencia de API](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Observabilidad](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md), [Integraciones de AWS](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md), [Solución de problemas](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS: servicios relacionados

- [Guía para desarrolladores de Amazon CloudFront: restringir el acceso con orígenes de VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) (recursos de origen compatibles, exclusión de GWLB, requisito de grupo de seguridad para NLB)
- [Métricas de CloudWatch de Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html) (métricas de flujos, rendimiento, conexiones, TLS y estado de destinos; no hay clases de estado HTTP)

Envoy y Envoy Gateway

- [Envoy: protocolo xDS REST y gRPC](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) (la última configuración conocida persiste mientras el servidor de administración no está disponible)
- [Envoy: comprobación del estado](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking) (comprobaciones activas por clúster upstream, comprobaciones pasivas mediante detección de valores atípicos), [opciones de línea de comandos](https://www.envoyproxy.io/docs/envoy/latest/operations/cli) (`--concurrency`), [configuración de Wasm](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto) (nombres de entornos de ejecución), [estadísticas de clúster](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats) (`upstream_rq_time` en milisegundos), [estadísticas del administrador de conexiones HTTP](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats) (`downstream_rq_5xx`, `downstream_rq_total`)
- Lecturas adicionales, no utilizadas como fuente de afirmaciones concretas en este capítulo: [reinicio en caliente de Envoy](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart), [drenaje](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining), [filtro de autorización externa](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Tipos de la API de Envoy Gateway v1.10.0](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1) (`infrastructure.type: Remote`, `SecurityPolicy.extAuth`), [Tarea de autorización externa](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/), [matriz de compatibilidad](https://gateway.envoyproxy.io/news/releases/matrix/)

Estándares

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (espacio de direcciones privadas usado en los ejemplos)
