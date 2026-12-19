# GWLB y GENEVE: rutas de inspección simétricas y validación de fallos

> **Base de la revisión**: Documentación oficial de AWS Gateway Load Balancer, PrivateLink, TGW y NAT, RFC 8926 y guías de integración de proveedores.
> **Última actualización**: 15 de diciembre de 2026

GWLB distribuye los flujos IP originales a los dispositivos de seguridad compatibles con GENEVE. GWLBE es un destino de ruta en la VPC del consumidor; las políticas de inspección residen en los dispositivos. Esta guía complementa [la selección de Palo Alto/Fortinet](./15-ngfw-paloalto-fortinet.md) con la verificación de rutas, sesiones y fallos. Las tablas de rutas y los criterios de aceptación son ejemplos de diseño, no IaC completa ni resultados de una implementación. [S24] [S27]

## 1. Componentes y responsabilidades

| Componente | Función | Verificación |
|---|---|---|
| GWLB | Entregar flujos IP a los destinos | AZ, grupos de destinos, persistencia y conmutación por error |
| Grupo de destinos GENEVE | Registro de dispositivos, estado de salud y atributos | Puerto GENEVE 6081 y destinos IP/de instancia compatibles |
| Dispositivo | Desencapsular, inspeccionar y volver a encapsular | Políticas, sesiones, licencias, metadatos y MTU |
| Servicio de endpoint | Exponer el GWLB del proveedor a las VPC de los consumidores | Principales permitidos, aceptación y propiedad |
| GWLBE | Destino de ruta zonal en la VPC del consumidor | Subred, AZ, estado y rutas |
| Modo de dispositivo de TGW | Una ENI del attachment de inspección por AZ y flujo, utilizada en ambas direcciones | Configuración efectiva en el attachment de la VPC de inspección |

Los permisos y la aceptación del servicio de endpoint rigen el establecimiento de la conexión, no la autorización de aplicaciones ni las políticas de los dispositivos. Compare las zonas físicas entre cuentas usando **ID de AZ**, no nombres de AZ específicos de cada cuenta. Consulte [los requisitos de PrivateLink][S27].

GWLB no recibe un grupo de seguridad como ALB. **GWLBE tampoco admite SG.** Los parámetros de grupos de seguridad de la API de ELB se aplican a ALB/NLB, y los parámetros de SG de endpoint se aplican a los endpoints de interfaz. Revise las ENI de los dispositivos y las cargas de trabajo, las NACL, las rutas y las políticas. [S39] [S40]

## 2. GENEVE es transporte de inspección, no cifrado

```text
Outer IP
  └─ UDP destination port 6081
      └─ GENEVE header + options / AWS metadata
          └─ Original encapsulated traffic
```

RFC 8926 define los encabezados GENEVE, el VNI, las opciones variables y el transporte UDP. AWS GWLB utiliza metadatos TLV con la clase de opción `0x0108`; los dispositivos deben procesar los pares TLV, y GWLB utiliza esos metadatos para seleccionar el GWLBE de retorno. Conserve los metadatos requeridos mediante la integración compatible. La compatibilidad general con GENEVE, por sí sola, no demuestra compatibilidad con GWLB. [S31] [S42] [S29]

GENEVE no cifra las cargas útiles como TLS/IPsec. La superposición de Cilium y la encapsulación de GWLB tienen propósitos y rutas diferentes, aunque utilicen el mismo puerto. La inspección de cargas útiles TLS requiere descifrado en el dispositivo o controles en el punto de terminación. [S31] [S24]

## 3. Flujo lógico de salida por zona

Esta secuencia muestra **una dirección** de la salida centralizada. Las rutas reales de TGW, GWLBE, dispositivo y NAT se seleccionan según la AZ; las respuestas deben recorrer una ruta de inspección coherente con la sesión.

```mermaid
sequenceDiagram
    participant P as Pod / Workload VPC
    participant T as TGW
    participant E as Inspection VPC GWLBE
    participant G as GWLB
    participant F as NGFW target
    participant N as NAT Gateway
    participant I as Internet
    P->>T: Selected outbound flow
    T->>E: Inspection attachment route
    E->>G: Endpoint service data path
    G->>F: GENEVE / UDP 6081
    F->>G: Inspected traffic + metadata
    G->>E: Return from appliance
    E->>N: Post-inspection route
    N->>I: Translated outbound flow
    I-->>N: Response
    Note over N,P: Return routes must traverse inspection consistently
```

Las tablas de rutas de las subredes del attachment de TGW, del endpoint y de NAT tienen propósitos distintos. Dirigir la ruta predeterminada de cada subred a GWLBE puede hacer que el tráfico ya inspeccionado vuelva a entrar en el circuito de inspección. Revise conjuntamente la integración de inspección y NAT de AWS TGW. [S29] [S30]

## 4. Revisión de rutas para la inspección centralizada

Este es un patrón para la salida centralizada IPv4 y la inspección entre VPC. Revise los CIDR, las AZ, los ID de endpoint/attachment, la precedencia de prefijos y las rutas existentes reales. La conectividad del consumidor no implica que se inspeccione el tráfico en todas las direcciones.

| Ubicación | Destino seleccionado | Siguiente salto/propósito de ejemplo |
|---|---|---|
| Subred de cargas de trabajo del spoke | CIDR de otros spokes/ruta predeterminada externa | TGW |
| Tabla de TGW asociada a los spokes | Tráfico inspeccionado de spokes/externo | Attachment de la VPC de inspección |
| Subred del attachment de TGW en la VPC de inspección | Destinos inspeccionados | GWLBE en la AZ seleccionada |
| Subred de GWLBE | CIDR de spokes | TGW |
| Subred de GWLBE | `0.0.0.0/0` externo | NAT Gateway en esa AZ |
| Subred de NAT | `0.0.0.0/0` externo | Internet Gateway |
| Subred de NAT | CIDR de retorno de spokes | GWLBE de inspección |
| Tabla de TGW asociada al attachment de inspección | CIDR de spokes | Attachment del spoke correcto, no de nuevo el attachment de inspección |

Las solicitudes se inspeccionan antes de NAT; las respuestas atraviesan la inspección después de la traducción inversa y regresan por TGW. Omitir la ruta de retorno de la subred de NAT puede hacer que solo se inspeccione una dirección o interrumpir las sesiones con estado. Si se mueve NAT, hay que volver a revisar las tuplas y las rutas. [S29] [S30]

Verifique el modo de dispositivo de TGW en el attachment central de inspección. Este selecciona de manera coherente una ENI/AZ del attachment de inspección para ambas direcciones de un flujo, reemplazando la preferencia predeterminada de TGW por la AZ de origen y permitiendo el enrutamiento entre AZ. No replica las sesiones del firewall. Valídelo por separado de la selección de destinos de GWLB. [S29] [S25] [S32]

<a id="tgw-network-function-attachment"></a>

### Actualización de diciembre de 2026: attachments de funciones de red de Transit Gateway y uso compartido del contexto

Desde el [17 de noviembre de 2026][S70], un Transit Gateway puede conectarse directamente al servicio de endpoint de GWLB que da acceso a la flota de dispositivos. Transit Gateway crea y administra un GWLBE en cada zona de disponibilidad que seleccione, por lo que la VPC de inspección ya no necesita las subredes de GWLBE ni sus tablas de rutas indicadas en la tabla anterior. El servicio de endpoint puede estar en otra cuenta. La publicación enumera todas las regiones comerciales donde funcionan ambos servicios, excepto Oriente Medio (Baréin) y Oriente Medio (EAU), además de las regiones GovCloud (EE. UU.). [S70] [S71]

Las dos filas de NAT de esa tabla presuponen que hay un GWLBE dentro de la VPC de inspección, junto a un NAT Gateway. Las páginas consultadas para esta actualización no ofrecen un diseño de referencia de salida para un attachment de función de red; por tanto, no traslade ese diseño de forma idéntica. Diseñe por separado la ubicación de NAT y su ruta de retorno.

| Elemento de revisión | Lo que indica la guía de Transit Gateway |
|---|---|
| Tipo de attachment | **Función de red**. El tipo Network Firewall se crea desde Network Firewall; el tipo Gateway Load Balancer se crea en Transit Gateway por el propietario de Transit Gateway. [S71] [S72] |
| Requisitos previos | Un GWLB con destinos en buen estado y un servicio de endpoint. Encryption Support en Transit Gateway debe estar **deshabilitado** (la solicitud de creación se rechaza mientras esté habilitado, en proceso de habilitarse o de deshabilitarse). El invocador necesita `ec2:DescribeVpcEndpointServices`. [S72] |
| Entre cuentas | El propietario del servicio de endpoint ejecuta `aws ec2 modify-vpc-endpoint-service-permissions --permission-type transit-gateway-attachment`, que solo acepta un principal ARN de la cuenta raíz. Si el servicio requiere aceptación, el attachment permanece en estado `pendingAcceptance` hasta que el propietario lo acepte. [S72] |
| Zonas de disponibilidad | Hasta 16 por attachment, cada una compatible con Transit Gateway y el servicio de endpoint; `use1-az3` no es compatible. Al agregar o quitar una AZ, se agrega o se quita el GWLBE administrado; una AZ no compatible revierte el cambio. [S72] |
| Enrutamiento | Asociación con una tabla de rutas y **solo rutas estáticas**; no se admite la propagación de rutas desde el attachment. [S71] [S73] |
| Eliminación | Primero quite o reemplace las rutas que tengan el attachment como destino; de lo contrario, pasarán a `blackhole` y se descartará el tráfico coincidente. Para un attachment de Network Firewall, elimine el firewall desde Network Firewall en vez de eliminar el attachment. [S72] |
| Cuota | No hay una cuota independiente; el attachment cuenta para el límite de attachments de Transit Gateway. [S72] |

```bash
# Read-only checks for an existing design (no changes).
# Network function attachments appear in the list; the resource-type filter
# documented for this API does not list a network function value.
aws ec2 describe-transit-gateway-attachments \
  --filters Name=transit-gateway-id,Values=<tgw-id>
aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id <tgw-rtb-id> \
  --filters Name=type,Values=static
```

El comando de creación de la guía es `aws ec2 create-transit-gateway-network-function-attachment` con `--service-name` y `--availability-zone-ids` (o `--availability-zones`). El attachment cambia la ubicación del GWLBE, no lo que este capítulo pide demostrar: la persistencia, el estado de salud, el comportamiento de apertura ante fallos y las rutas de retorno de las secciones 6 a 8 siguen requiriendo pruebas propias. Las páginas de la guía consultadas para esta actualización no describen el modo de dispositivo ni la simetría de flujo para los attachments de función de red; por tanto, no dé por hecho que se aplica el comportamiento del modo de dispositivo descrito arriba. Verifíquelo en un entorno de pruebas. [S72] [S73]

**Uso compartido del contexto.** Transit Gateway puede añadir contexto de recursos (el attachment de Transit Gateway, la VPC, la subred y los grupos de seguridad) al tráfico que envía al firewall, de modo que las políticas puedan utilizar la identidad de recursos de AWS junto a las direcciones IP. Se crea un almacén de contexto en AWS Network Manager y se asocian Transit Gateways a él; la publicación menciona AWS Network Firewall y los firewalls de software de Palo Alto Networks como consumidores. Límites indicados en la guía de Network Manager: [S74] [S75]

- Un almacén de contexto por red global y un almacén de contexto por Transit Gateway. Primero hay que registrar los Transit Gateways en la red global.
- El contexto se comparte solo para el tráfico enrutado a través de un attachment de función de red del tipo Network Firewall o Gateway Load Balancer.
- El contexto puede incluir como máximo cinco grupos de seguridad. Un recurso con más de cinco grupos de seguridad no obtiene **ningún** contexto de grupo de seguridad, por lo que una regla asociada a uno de sus grupos de seguridad deja de coincidir con su tráfico.
- En el emparejamiento dentro de una región, el contexto se conserva solo cuando ambos Transit Gateways usan el mismo almacén de contexto. En el emparejamiento entre regiones nunca se comparte; el tráfico lleva, en su lugar, el contexto del attachment de emparejamiento.

En AWS Network Firewall, las [reglas con reconocimiento de contexto][S76] hacen referencia a los ID de VPC, subred, grupo de seguridad y attachment de Transit Gateway (ID de contexto) en el origen de la regla para cualquier protocolo, y en el destino solo para las reglas basadas en TCP, porque el firewall aprende el destino del tráfico de retorno. Funcionan únicamente en firewalls conectados a Transit Gateway con un almacén de contexto, y los registros de flujo y de alertas incluyen los ID de contexto. Una regla asociada a una VPC o subred también cubre los recursos que se creen posteriormente: ese es el propósito, y también el motivo para revisar esas reglas con tanto cuidado como los CIDR amplios. [S76] [S77]

Dos cambios relacionados con Transit Gateway afectan a este diseño. No se puede habilitar NAT 1:1 de TGW en un attachment de VPC con el modo de dispositivo habilitado; por lo tanto, no se puede colocar una asignación de NAT en el attachment central de inspección que esta sección recomienda ejecutar en modo de dispositivo. El enrutamiento basado en políticas solo puede enviar tuplas de 5 elementos seleccionadas al attachment de inspección. Ambos temas se describen en [Conectividad WAN e híbrida](../networking/expert/07-wan-hybrid-connectivity.md#tgw-2026-updates). [S78]

### La entrada desde Internet requiere un diseño independiente

Para insertar la inspección en el tráfico entrante, revise conjuntamente las rutas asociadas al borde del IGW, las rutas de las subredes protegidas, las rutas de las subredes de GWLBE y las rutas de retorno. Un diagrama sin orden de ALB/IGW/GWLBE no es suficiente. AWS documenta restricciones de las tablas de rutas de gateway para IGW/VGW. Trace por separado las conexiones de frontend y backend del proxy ALB. [S28]

## 5. Rutas fuera de la inspección centralizada

| Ruta | Motivo para validarla por separado | Control complementario propuesto |
|---|---|---|
| Tráfico de Pod en el mismo nodo | Puede no llegar nunca a la VPC/TGW | CNI, NetworkPolicy y autorización del servicio |
| VPC local/otra subred | El prefijo local es más específico que la ruta predeterminada | Diseño compatible de rutas locales o controles de CNI/SG |
| Emparejamiento/otro attachment de TGW | Puede usar una ruta diferente | Rutas efectivas e inventario de conexiones |
| PrivateLink/endpoints de gateway | Es diferente de la salida pública predeterminada | IAM, políticas de endpoint/recurso y autorización de aplicaciones |
| IPv6/NAT64/proxy | No está cubierto solo por IPv4 `0.0.0.0/0` | Compatibilidad del servicio/dispositivo y rutas `::/0` |
| Administración/estado de salud | Tiene un propósito distinto del tráfico inspeccionado | Orígenes restringidos y registros |

En determinadas condiciones, las rutas locales de VPC pueden redirigirse a dispositivos; no es correcto afirmar que sea “imposible” ni que se “centralice automáticamente”. Verifique el tipo de ruta, los destinos admitidos y las restricciones de CIDR. [S28]

Las direcciones de Pod/nodo de EKS, SNAT de CNI y los modos de Security Groups for Pods afectan la visibilidad y las rutas. Las políticas de Pod y las rutas de inspección de VPC son configuraciones diferentes. [S33] [S34] [S44]

## 6. Persistencia y tiempo de espera de inactividad

La persistencia predeterminada se basa en la **tupla de cinco elementos**: direcciones de origen/destino, puertos de origen/destino y protocolo. Las alternativas compatibles usan una **tupla de tres elementos** (par de direcciones/protocolo) o una **tupla de dos elementos** (par de direcciones), pero **estos modos no son compatibles cuando está habilitado el modo de dispositivo de TGW**. Este patrón central usa persistencia por tupla de cinco elementos. Los modos con menos elementos pueden concentrar la carga; revise sus restricciones de implementación y capacidad. [S25]

El tiempo de espera por inactividad de TCP es de 350 segundos de forma predeterminada y puede cambiarse a entre 60 y 6000 segundos con persistencia por tupla de cinco elementos. El tiempo de espera de UDP es fijo: 120 segundos. No dé por hecho que la personalización de TCP funciona con los modos de tupla de dos o tres elementos. Revise de manera independiente los tiempos de espera del dispositivo, NAT, la aplicación, TGW y `TcpEstablishedTimeout` de la ENI de destino; un tiempo de seguimiento más corto en la ENI puede causar descartes mientras GWLB sigue considerando activa la conexión. [S24]

Tras expirar el tiempo de inactividad de TCP, un SYN nuevo inicia un flujo nuevo, mientras que los paquetes de datos de la conexión anterior se descartan. Un paquete UDP enviado tras la expiración puede formar un flujo nuevo. Los tiempos de espera más largos no equivalen a compartir el estado entre dispositivos. Pruebe las señales de actividad, la reanudación después de inactividad, gRPC/WebSocket de larga duración y UDP. [S24]

## 7. Estado de salud, conmutación por error y apertura ante fallos

| Estado/configuración | Comportamiento documentado de AWS | Verificación operativa |
|---|---|---|
| Un destino en mal estado | Los flujos nuevos usan los destinos saludables disponibles | Comportamiento configurado para los flujos existentes |
| `target_failover.on_unhealthy=no_rebalance` | Los flujos existentes permanecen asignados | Posibles descartes silenciosos en el destino en mal estado |
| `target_failover.on_unhealthy=rebalance` | Se redistribuyen los flujos existentes | Pérdida de sesión en dispositivos independientes |
| Anulación del registro | El comportamiento sigue `on_deregistration` | Drenaje, reducción de escala y actualizaciones |
| Todos los destinos en mal estado | GWLB selecciona aleatoriamente un destino en mal estado por flujo y lo mantiene hasta un reinicio o un tiempo de espera; AWS documenta descartes hasta que el destino vuelva a estar saludable | Verifique el resultado documentado; que una falla solo de salud siga reenviando tráfico es una hipótesis para una prueba de concepto |
| Ningún destino registrado | No hay destino para los flujos nuevos; verifique los descartes | Recuperación de una flota vacía; distinga los flujos existentes en proceso de drenaje |

`target_failover.on_unhealthy` y `target_failover.on_deregistration` deben tener el mismo valor. El valor predeterminado es `no_rebalance`. Las comprobaciones de estado admiten TCP, HTTP y HTTPS; ajuste el protocolo, el puerto y la ruta al dispositivo. [S25] [S26]

La documentación actual también ofrece `send_tcp_reset.on_unhealthy.enabled` y `send_tcp_reset.on_deregistration.enabled`. Su valor predeterminado es `false`, se aplican solo a TCP y requieren persistencia por tupla de cinco elementos (`stickiness.enabled=false`) con `no_rebalance`. No pueden habilitarse con `rebalance` ni con persistencia por tuplas de menos elementos. Pruebe la reconexión, los reintentos y las operaciones empresariales duplicadas después del RST; esto no es una migración de sesiones sin interrupciones. Revise el tiempo de drenaje durante la anulación del registro. [S25]

**GWLB no omite directamente los dispositivos cuando todos los destinos están en mal estado.** AWS documenta la selección aleatoria de destinos por flujo y los descartes de tráfico hasta que el destino seleccionado vuelva a estar saludable. Las decisiones son independientes entre zonas; con el balanceo entre zonas deshabilitado, revise los destinos aptos en cada AZ. El balanceo entre zonas amplía el conjunto de destinos aptos, pero sigue siendo importante tener en cuenta el comportamiento de los flujos nuevos y existentes. [S26]

El antiguo blog de implementación utiliza “modo de apertura ante fallos” para referirse a que los flujos existentes permanecen en los destinos que han fallado. Ese término no es una garantía de disponibilidad ni una función de omisión directa; distíngalo de las configuraciones locales de apertura ante fallos de los dispositivos. Que una falla solo de salud siga reenviando tráfico es una prueba que se debe realizar, no la expectativa de recuperación documentada. [S32] [S25] [S26]

El balanceo entre zonas puede usar destinos saludables de otra AZ, pero no replica el estado ni repara un endpoint zonal. Revise los costos entre AZ, la capacidad y las interrupciones de sesiones. Pruebe por separado la pérdida de GWLBE/AZ y la pérdida de destinos. Dé prioridad a los atributos actuales del grupo de destinos frente a declaraciones antiguas del blog de implementación según las cuales GWLB nunca envía RST. [S24] [S25] [S27] [S32]

## 8. MTU, fragmentos, NACL y rutas de comprobación de estado

AWS documenta un tamaño máximo de paquete de 8500 bytes y 68 bytes de sobrecarga de GENEVE. GWLB no proporciona fragmentación ni descubrimiento de MTU de ruta en nombre de la ruta. Una MTU de carga de trabajo grande no demuestra que se admita un tamaño equivalente a través de TGW, NAT y los dispositivos. [S24] [S32]

Revise lo siguiente:

- MTU de extremo a extremo, margen de la interfaz GENEVE del dispositivo y gestión de MSS de TCP.
- Paquetes grandes, datagramas UDP, TLS/HTTP2, cargas y fragmentos.
- UDP exterior 6081 frente a protocolos de la carga útil interior en SG, NACL y políticas del dispositivo.
- Accesibilidad y respuesta del puerto de comprobación de estado, y un canario real de inspección.
- Puertos de solicitud/retorno y tuplas exteriores reales a través de NACL sin estado.
- Requisitos actuales de IPv6, encapsulación e ICMP/ICMPv6 para cada producto.

Un puerto abierto o un destino saludable por sí solos no demuestran que haya inspección. [S26] [S32]

## 9. Comprobaciones de solo lectura en un entorno aprobado

Estos ejemplos de AWS CLI son de solo lectura. Defina variables específicas de la tarea que correspondan a recursos propios y a una región explícita. No se ejecutaron durante esta investigación.

```bash
aws elbv2 describe-load-balancer-attributes \
  --region "$INSPECTION_REGION" --load-balancer-arn "$INSPECTION_GWLB_ARN"

aws elbv2 describe-target-group-attributes \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws elbv2 describe-target-health \
  --region "$INSPECTION_REGION" --target-group-arn "$INSPECTION_TARGET_GROUP_ARN"

aws ec2 describe-vpc-endpoints \
  --region "$INSPECTION_REGION" --vpc-endpoint-ids "$INSPECTION_ENDPOINT_ID"

aws ec2 describe-route-tables \
  --region "$INSPECTION_REGION" --route-table-ids "$INSPECTION_ROUTE_TABLE_ID"

aws ec2 describe-transit-gateway-vpc-attachments \
  --region "$INSPECTION_REGION" \
  --transit-gateway-attachment-ids "$INSPECTION_TGW_ATTACHMENT_ID"
```

Compare los atributos de balanceo entre zonas, la persistencia y la conmutación por error de los destinos, el estado de salud, el estado/AZ del endpoint, las rutas/asociaciones y `ApplianceModeSupport` del attachment. Las asociaciones de tablas de rutas de TGW, la propagación y las rutas efectivas requieren consultas adicionales; estos seis comandos por sí solos no demuestran simetría.

## 10. Pruebas de fallos y criterios de aceptación

Ejecute el siguiente plan en un entorno aislado y aprobado.

| Prueba | Observaciones requeridas |
|---|---|
| Canario benigno permitido/denegado | Tuplas de cinco elementos de solicitud/respuesta, destino, política/perfil y resultado de la aplicación |
| Falla de salud de un único destino | Sesiones antiguas/nuevas y comparación entre `no_rebalance` y `rebalance` |
| Todos los destinos en mal estado | Entrega a destinos en mal estado, inspección/errores; no se debe suponer una omisión directa |
| Flota vacía | Descartes de flujos nuevos frente al drenaje de los existentes, detección y recuperación |
| Función TCP RST | Restricciones de tupla de cinco elementos/sin rebalanceo, reconexión y reintentos |
| Pérdida de AZ/ruta del endpoint | Falla del endpoint frente a la del destino, conmutación por error y recuperación |
| Reducción de escala/actualización gradual | Drenaje, interrupciones, disponibilidad y coherencia de políticas |
| Cambios de NAT/rutas | Traducción antes/después, rutas de retorno y bucles |
| MTU/inactividad/IPv6 | Paquetes grandes, sesiones de larga duración y rutas compatibles |
| Rutas fuera de la inspección centralizada | Rutas locales, de endpoint, emparejamiento y Pod, con controles complementarios |

La aceptación debe combinar **SLO empresariales, inspección/bloqueo observados, comportamiento de sesiones antiguas/nuevas, capacidad N-1, rutas de omisión documentadas y responsables de reversión/recuperación**. Esta actualización no implementó infraestructura, no inyectó fallos ni midió el rendimiento.

## Siga aprendiendo

- [Palo Alto y Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [WAF y protección del origen](./14-waf-edge-api-security.md)
- [Defensa en profundidad basada en incidentes](./13-defense-in-depth-incident-response.md)
- [Cuestionario del capítulo](../quizzes/security/16-gwlb-geneve-inspection-quiz.md)

## Referencias y base de la investigación

Fuentes primarias consultadas el 15-10-2026; S70 a S78 se consultaron el 15-12-2026. Antes de realizar cambios, vuelva a comprobar los avisos y las restricciones del producto o la rama seleccionados.

- [S24: AWS: Gateway Load Balancers][S24]
- [S25: AWS GWLB: Atributos del grupo de destinos][S25]
- [S26: AWS GWLB: Comprobaciones de estado][S26]
- [S27: AWS PrivateLink: Endpoints de Gateway Load Balancer][S27]
- [S28: AWS VPC: Opciones de tablas de rutas][S28]
- [S29: AWS: Inspección centralizada con GWLB y TGW][S29]
- [S30: AWS: Escenarios de NAT Gateway][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S32: AWS: Prácticas recomendadas para implementar GWLB][S32]
- [S33: EKS: Seguridad de red][S33]
- [S34: Kubernetes: Políticas de red][S34]
- [S39: API de AWS ELB: Parámetros de CreateLoadBalancer][S39]
- [S40: API de AWS EC2: Parámetros de CreateVpcEndpoint][S40]
- [S42: AWS GWLB: Grupos de destinos][S42]
- [S44: EKS: Acceso saliente a Internet y SNAT][S44]
- [S70: Novedades de AWS: Integración nativa de Transit Gateway con Gateway Load Balancer (17-11-2026)][S70]
- [S71: AWS Transit Gateway: Attachments de funciones de red][S71]
- [S72: AWS Transit Gateway: Administración de un attachment de función de red del tipo Gateway Load Balancer][S72]
- [S73: AWS Transit Gateway: Enrutamiento del tráfico a través de un attachment de función de red][S73]
- [S74: Novedades de AWS: Transit Gateway comparte el contexto de recursos con los firewalls (17-11-2026)][S74]
- [S75: AWS Network Manager: Uso compartido del contexto con servicios de seguridad][S75]
- [S76: Novedades de AWS: Reglas de Network Firewall con reconocimiento de contexto para firewalls conectados a Transit Gateway (16-11-2026)][S76]
- [S77: AWS Network Firewall: Reglas con reconocimiento de contexto][S77]
- [S78: AWS Transit Gateway: NAT 1:1][S78]

[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S27]: https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-load-balancer-endpoints.html
[S28]: https://docs.aws.amazon.com/vpc/latest/userguide/route-table-options.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S32]: https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-deploying-gateway-load-balancer/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
[S39]: https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_CreateLoadBalancer.html
[S40]: https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_CreateVpcEndpoint.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S70]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-gwlb-integration/
[S71]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nf-fw.html
[S72]: https://docs.aws.amazon.com/vpc/latest/tgw/manage-nf-attachment-gwlb.html
[S73]: https://docs.aws.amazon.com/vpc/latest/tgw/route-traffic-nf-attachment.html
[S74]: https://aws.amazon.com/about-aws/whats-new/2026/11/transit-gateway-firewall-context-sharing/
[S75]: https://docs.aws.amazon.com/network-manager/latest/tgwnm/context-stores.html
[S76]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-context-aware-rules/
[S77]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/context-aware-rules.html
[S78]: https://docs.aws.amazon.com/vpc/latest/tgw/tgw-nat.html
