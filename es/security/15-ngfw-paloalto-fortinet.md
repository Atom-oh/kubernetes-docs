# Diseño y operaciones de Palo Alto y Fortinet NGFW en AWS/EKS

> **Base de la revisión**: Guías oficiales de integración de VM-Series/FortiGate-VM con AWS GWLB y avisos de seguridad de los proveedores. Revise los ejemplos en función de la rama compatible y el modo de implementación elegidos.
> **Última actualización**: 16 de diciembre de 2026

Un NGFW aplica las políticas configuradas a las sesiones que lo atraviesan. Añadir un dispositivo no garantiza la inspección de todos los flujos de VPC o Pod. Este capítulo compara los requisitos de integración, la administración, TLS, las sesiones y la capacidad; luego enlaza con la [validación de la ruta de GWLB](./16-gwlb-geneve-inspection.md).

## 1. Elegir el modelo de implementación

| Modelo | Estructura | Evidencia de PoC |
|---|---|---|
| Inspección distribuida | Rutas y dispositivos en las VPC de las cargas de trabajo | Rutas locales, separación por AZ y coherencia de políticas entre flotas |
| Inspección centralizada | Tráfico seleccionado de varias VPC a través de TGW/VPC de inspección | Simetría, modo de dispositivo de TGW, NAT y excepciones |
| Inserción de GWLB | GWLBE entrega el tráfico a una flota compatible con GENEVE | Encapsulación, estado de salud, reasignación de flujos y políticas de los dispositivos |
| Servicio administrado por el proveedor | Implementación administrada de NGFW compatible | Enrutamiento, políticas, registros y responsabilidades de cuenta específicos del producto |

La inspección centralizada cubre el tráfico que se enruta a TGW. Verifique por separado la conectividad local de VPC, local de nodo y de otros tipos. Los endpoints de GWLB y el modo de dispositivo de TGW no proporcionan inspección sin un dispositivo. [S24] [S29] [S30]

VM-Series es distinto de Palo Alto Cloud NGFW; FortiGate-VM es distinto de FortiWeb. Ajuste la compatibilidad, las características y los avisos al producto real. La exclusión de Cloud NGFW en CVE-2026-0322 se aplica a ese aviso. [S03]

### Actualización de diciembre de 2026: opciones de AWS Network Firewall para comparar

Una PoC de un proveedor suele compararse con AWS Network Firewall. Varios cambios de finales de 2026 modifican esa comparación, así que registre cuáles de ellos usa realmente la configuración de referencia.

| Cambio | Lo que indica AWS | Nota para la comparación |
|---|---|---|
| [Política de firewall de próxima generación (NGFW)][S79] (10 de nov.) | Una política `FirewallPolicyV2` con un **motor de firewall** para el control de acceso y un **motor IPS** para grupos de reglas de IPS administrados o personalizados, cada uno con su propia capacidad. Los grupos de reglas integrados consumen capacidad según la demanda; todas las reglas son con estado. Las políticas existentes (Classic) siguen funcionando, y un firewall utiliza un tipo de política u otro. Todas las regiones comerciales y AWS GovCloud (EE. UU.), sin cargo adicional. [S79] [S80] | Compare la política de zona o de seguridad, además de los perfiles de amenazas del dispositivo, con las secciones de firewall e IPS, no con una única lista de reglas Classic. |
| [Marcos ofensivos agénticos en la defensa activa contra amenazas][S81] (14 de dic.) | El grupo de reglas administradas de defensa activa contra amenazas (`AttackInfrastructure`) ahora incluye indicadores de infraestructura de marcos ofensivos agénticos, actualizados por AWS. En una política de próxima generación es un grupo de reglas administradas de tipo IPS en la sección IPS, por lo que se aplica la variante `ActionOrder`. Está disponible donde se ejecuta Network Firewall, incluidas GovCloud (EE. UU.) y China. [S81] [S82] | Antes de comparar las tasas de bloqueo, registre a qué fuentes de inteligencia sobre amenazas se suscribe cada una: la flota del proveedor y la configuración de referencia de AWS. |
| [Asociación de proxy explícito y NAT Gateway][S83] (19 de nov.) | Network Firewall asociado con un NAT Gateway actúa como proxy explícito y como firewall transparente con NAT nativo bajo una sola política. Las VPC, incluidas las que tienen CIDR superpuestos, acceden a él mediante endpoints de VPC, y el tráfico filtrado sale desde la dirección del NAT Gateway. Se indica su disponibilidad en 16 regiones; **Asia Pacific (Seoul) no figura en la lista**. [S83] | El tráfico sale a través del NAT Gateway, así que considérelo una ruta de salida. Compárelo con los modos de proxy explícito del proveedor, incluida la forma en que se distribuye la configuración de proxy a los clientes. |
| [Firewall de Internet automatizado][S84] (**versión preliminar**, 20 de nov.) | Network Firewall con NAT nativo aplicado en los Internet Gateway de las VPC incluidas en el ámbito (VPC seleccionadas, una cuenta, una organización o una OU), para el tráfico entrante y saliente de IGW, sin cambios de enrutamiento. Se entrega con una política predeterminada que usa grupos de reglas administradas por Amazon, incluida la defensa activa contra amenazas, y puede ampliarse a futuras VPC y subredes. Versión preliminar en todas las regiones excepto «MXP», AWS GovCloud y China, según el texto de la publicación. Se inicia desde la consola de Amazon VPC o Network Security Manager. [S84] | Una barrera de protección para los IGW existentes. No modifica el modelo de exposición de esta guía: la única entrada pública sigue siendo CloudFront hacia un balanceador de carga interno mediante un origen de VPC, sin IP públicas en el cómputo. Se aplican las condiciones de la versión preliminar. |
| [Políticas de VPC IPAM][S85] (20 de nov.) | Las políticas de IPAM pueden asignar las direcciones IPv4 públicas que usa el firewall de Internet automatizado a partir de los grupos de IPAM elegidos (BYOIP o bloques contiguos proporcionados por Amazon), en todas las regiones comerciales. Si se agota un grupo, los recursos recurren a direcciones proporcionadas por Amazon. [S85] | También se debe informar del caso de recurso alternativo a los socios que permiten las direcciones de salida mediante una lista de permitidas. |

Las opciones administradas de AWS eliminan la necesidad de aplicar parches a los dispositivos y de gestionar GENEVE, pero no eliminan la evidencia que pide este capítulo: la cobertura de rutas, la ubicación de NAT, la atribución de Pod y la retención de registros siguen requiriendo los mismos registros de PoC. Para obtener contexto sobre el uso compartido de contexto de Transit Gateway, que pueden consumir AWS Network Firewall y Palo Alto Networks Software Firewalls, consulte [GWLB y GENEVE](./16-gwlb-geneve-inspection.md#tgw-network-function-attachment).

### Conectar una cuenta nueva: ¿pasa su tráfico por el firewall de inspección?

Cuando una cuenta o VPC nueva se incorpora a una red existente, el tipo de conexión determina si la inspección centralizada llega a ver su tráfico. Dos preguntas lo aclaran: ¿este flujo debe pasar por el firewall central? ¿Se origina en el centro de datos o la oficina, o en otra VPC?

| Conexión | ¿Pasa por la inspección centralizada? | Es adecuada cuando |
|---|---|---|
| Asociación de Transit Gateway (TGW compartido mediante AWS RAM) | Sí, cuando las tablas de rutas de TGW dirigen el flujo a través de la VPC de inspección [S91] | El flujo debe inspeccionarse y se deben reutilizar la política del firewall y el diseño de las tablas de rutas existentes. Cada asociación añade costos. |
| Emparejamiento de VPC | No. El emparejamiento no es transitivo ni admite enrutamiento de extremo a extremo, así que el tráfico no puede pasar en bucle por la VPC de inspección [S91] [S92] | Solo se necesita tráfico entre unas pocas VPC que pueda regirse únicamente por grupos de seguridad y NACL |
| Direct Connect gateway asociado con el gateway privado virtual de la nueva VPC | No para la inspección basada en TGW: el tráfico local llega directamente a la VPC a través de la interfaz virtual privada. Un Direct Connect gateway ya asociado con un TGW no puede también asociarse con un gateway privado virtual, así que se necesita otro Direct Connect gateway, y las VPC de un mismo Direct Connect gateway no pueden tener CIDR superpuestos [S95] | La latencia importa más que la inspección centralizada, y el firewall del centro de datos o los controles de la VPC inspeccionan el flujo |
| AWS PrivateLink (servicio de endpoint NLB) | No en el salto del endpoint al servicio. Los clientes que llegan al endpoint de interfaz a través de TGW aún pueden pasar por la VPC de inspección en el camino. Solo quedan expuestos los puertos de escucha del servicio, las conexiones solo se inician desde el lado del consumidor y los CIDR pueden superponerse [S93] | La cuenta ofrece un único servicio, como una API interna, y no hace falta que se pueda acceder a nada más |

La publicidad de rutas es un control distinto de la inspección. Cuando un TGW está asociado con un Direct Connect gateway, la red local recibe **solo los prefijos permitidos** configurados en esa asociación, no los CIDR de las VPC asociadas. La sorpresa habitual es que un prefijo agregado existente (por ejemplo, `/8` o `/16`) ya abarque el rango de la nueva VPC, por lo que el centro de datos puede enrutar hacia ella desde el primer día; que el tráfico llegue después depende de la asociación y la propagación de la tabla de rutas de TGW. Para mantener separado el nuevo rango, use su propia tabla de rutas en el TGW compartido y ajuste los prefijos permitidos si se necesita anunciar un prefijo más específico. Un segundo TGW conectado mediante emparejamiento también aísla las rutas, pero añade un salto y otro conjunto de tablas de rutas que administrar. [S94]

Registre la conexión elegida en el plan de PoC (sección 8) con una prueba de flujo que demuestre qué ruta se utiliza: un flujo que deba inspeccionarse debe aparecer en los registros del firewall, y se debe explicar según la tabla anterior cualquier flujo que no deba inspeccionarse.

## 2. Integración específica de cada proveedor con GWLB

| Elemento de revisión | Palo Alto VM-Series | Fortinet FortiGate-VM |
|---|---|---|
| Integración | Integración de PAN-OS con GWLB, plantillas del proveedor o configuración manual | Interfaces GENEVE y guías de implementación de una o varias AZ |
| Ruta de datos | Desencapsulación seguida del procesamiento de interfaces, zonas y políticas de seguridad | Desencapsulación seguida del procesamiento de interfaces y políticas |
| Encapsulación | UDP 6081 y versión/modo compatibles | UDP 6081, configuración GENEVE del nodo de GWLB y gestión de TLV de AWS [S42] |
| Requisitos previos de las políticas | Interfaces, zonas, reglas de permiso y perfiles de seguridad | Interfaces GENEVE, políticas de firewall y perfiles UTM/de seguridad |
| Administración | Estructura de Panorama/administración aplicable y auditorías de cambios | Estructura de FortiManager/FortiAnalyzer aplicable y auditorías de cambios |
| Fallos/escalado | Registro/eliminación del registro en GWLB y gestión de sesiones/configuración del dispositivo | Registro/eliminación del registro en GWLB y gestión de sesiones/configuración del dispositivo |

Fuentes: [descripción general de VM-Series][S19], [configuración manual][S20], [habilitación de la integración][S21], [configuración de interfaces de Fortinet][S22] y [guía de implementación de FortiGate][S23]. AWS define por separado el formato TLV GENEVE de GWLB y la clase de opción `0x0108` en su [documentación sobre grupos de destino][S42]. La guía de Fortinet 7.0.0 citada explica los mecanismos de implementación; **no es una versión recomendada para producción**. Compruebe la guía, PSIRT y la imagen correspondientes a la rama compatible que se haya elegido realmente.

### Palo Alto: integración, interfaces y política de zona predeterminada

Ajuste la compatibilidad de la integración con GWLB a las interfaces, zonas, comprobaciones de estado y políticas reales. La guía de habilitación describe el intercambio de las interfaces de administración y datos, así como la habilitación de la inspección con GWLB. Una versión mínima compatible con una característica no es una recomendación de parche seguro actual ni de versión de producción. [S21]

La guía manual indica que no se pueden usar comprobaciones de estado HTTP y recomienda HTTPS/TCP, pero más adelante incluye una frase sobre habilitar HTTP en el paso del perfil de administración. **No convierta esa ambigüedad en una configuración automática.** Verifique los protocolos y las respuestas compatibles en la versión/plantilla elegida y solicite una aclaración al proveedor. Que la comprobación de estado tenga éxito no demuestra que las firmas, las licencias ni las políticas de inspección funcionen. [S20]

AWS también documenta fallos de comprobaciones de estado HTTPS para destinos que solo admiten TLS 1.3; el endpoint de estado debe admitir una versión anterior, como TLS 1.2. Este requisito de estado es independiente de la compatibilidad de TLS de las aplicaciones inspeccionadas. [S26]

La misma guía indica que el tráfico de GWLB se trata como tráfico intrazona y que la regla intrazona predeterminada permite todo el tráfico. Revise la acción predeterminada y los perfiles aplicados para que se deniegue el tráfico que queda fuera de las políticas previstas. Habilitar las interfaces por sí solo no completa la política de bloqueo. [S20]

### Fortinet: validar conjuntamente las interfaces y las políticas

La guía de Fortinet posterior a la implementación usa como par GENEVE la dirección IPv4 de la interfaz de GWLB de la misma AZ y configura la salida de vuelta a través de la interfaz GENEVE receptora. No la sustituya por una dirección de administración/aplicación. Compruebe los metadatos de encapsulación requeridos y la compatibilidad del modo elegido con la documentación de implementación. [S22] [S23]

Una interfaz GENEVE sin las políticas previstas de permiso/denegación y los perfiles de inspección no es suficiente. Un diseño de alta disponibilidad FGCP independiente y los destinos de GWLB independientes también son construcciones distintas. Elija un modo compatible de alta disponibilidad/uso compartido de sesiones del proveedor y valídelo.

## 3. Proteger el plano de administración del dispositivo

```mermaid
flowchart TB
    M["Approved management path + administrator authentication"] --> C["Panorama / FortiManager etc."]
    M --> F["Appliance management interface"]
    C --> F
    G["GWLB data path UDP 6081"] --> P["Appliance inspection interface"]
    F -. "Configuration changes" .-> P
    F --> L["External audit / log storage"]
    P --> L
```

Esta es una separación lógica de responsabilidades; el número real de ENI/subredes depende de la plantilla del proveedor elegida.

Criterios propuestos para la administración:

- Restrinja HTTPS, SSH y las API del dispositivo/administrador a rutas y orígenes de administración aprobados.
- Administre cuentas individuales, privilegio mínimo, MFA compatible y una cuenta de recuperación separada.
- Audite los cambios administrativos/de configuración de los tokens de automatización, SSO y la administración centralizada.
- Compruebe las IP públicas, EIP, escuchas, puertos alternativos y otras ENI para determinar la exposición real.
- Conserve externamente los registros y las revisiones de configuración, y verifique la sincronización horaria.
- Haga un inventario de las ramas compatibles, los hotfixes, las firmas y la compatibilidad del administrador.

Los avisos de PAN-OS recomiendan restringir la administración a direcciones internas de confianza. La RCE de 2026 incluye atacantes autenticados, así que revise tanto las restricciones de origen como la autenticación de administradores. [S03] [S04]

La guía de implementación manual asigna una EIP a la ENI de administración. Considérelo un paso de configuración de ejemplo, no un requisito predeterminado de exposición: antes de adoptar la solución en producción, ajuste el acceso real a la restricción de orígenes internos de confianza indicada en los avisos. [S20] [S03] [S04]

El incidente de SSO de FortiCloud incluyó inicios de sesión entre cuentas y cambios de administrador/VPN. La corrección oficial excluye a los IdP SAML de terceros y a FortiAuthenticator de ese problema; no lo generalice a todos los mecanismos de SSO. [S05] [S06]

## 4. Visibilidad de TLS

| Punto de inspección | Visibilidad predeterminada | Revisión de la inspección de la carga útil |
|---|---|---|
| NGFW antes de la terminación HTTPS | Paquetes, conexiones y metadatos TLS expuestos | Descifrado compatible, claves/certificados y compatibilidad del cliente |
| CloudFront/ALB asociado con WAF | Partes de la solicitud que el recurso proporciona al WAF | Límites de cuerpo/gRPC/tamaño excesivo |
| NGFW en la ruta cifrada de nuevo entre ALB y Pod | Conexión TLS en ese segmento | Descifrado independiente o inspección en la capa de endpoint |
| Segmento mTLS de la malla | Metadatos observables del par/transporte | Confianza de la malla, autorización y ubicación de inspección compatible |

GWLB encapsula con GENEVE en lugar de terminar TLS. GENEVE no es cifrado. La inspección TLS de Network Firewall también requiere una configuración independiente de políticas/certificados. El tránsito por el dispositivo y el descifrado satisfactorio son hechos distintos. [S24] [S31] [S35]

Una PoC de descifrado debe abarcar versiones/cifrados de TLS, HTTP/2, gRPC, WebSocket, mTLS, fijación de certificados, confianza de CA del cliente y excepciones normativas. Registre controles compensatorios para las exenciones. Una configuración llamada «inspección SSL» no demuestra que se hayan inspeccionado todas las cargas útiles cifradas.

Un grupo de destino HTTPS de ALB no demuestra que se valide la confianza del certificado del backend. AWS indica que ALB no valida los certificados de destino; diseñe por separado las comprobaciones de identidad del servidor que sean necesarias. [S38]

### Actualización de diciembre de 2026: validación de IP resuelta para reglas de dominio

Normalmente, una regla de dominio coincide con el nombre que afirma el cliente: el SNI de TLS o el encabezado HTTP `Host`. Desde el [21 de octubre de 2026][S86], AWS Network Firewall también puede comprobar si el Route 53 Resolver de la VPC devolvió realmente la dirección IP de destino de la conexión. Esto cierra la brecha por la que un cliente envía un valor SNI o `Host` permitido a una dirección IP no relacionada, y permite que las reglas basadas en dominios abarquen protocolos que no tienen un campo de dominio, como SFTP y SSH. [S86] [S87]

- **Nivel de política** (validación de IP resuelta): una configuración de política de firewall que comprueba si Resolver resolvió el destino de cualquier dominio y aplica una acción de cumplimiento a las conexiones que no pasan la comprobación. Puede usarse de manera independiente.
- **Nivel de regla** (reglas de dominio resuelto): busca dominios específicos con el tipo de destino de lista de dominios `AWS_ROUTE_53_RESOLVED_DOMAIN` o la palabra clave de Suricata `aws_route_53_resolved_domain`. Requiere la configuración de nivel de política.

La publicación indica que está disponible, sin cargo adicional, en todas las regiones comerciales donde están disponibles Network Firewall y Route 53 Resolver DNS Firewall. Al compararlo con el filtrado SNI o URL de un proveedor, incluya en la PoC los clientes que resuelven nombres fuera del Resolver de la VPC (resolutores personalizados, DNS sobre HTTPS, direcciones codificadas), porque la comprobación se define en función de las respuestas del Resolver de la VPC. [S86] [S87]

## 5. NAT, direcciones originales y atribución de Pod

Correlacione estas observaciones para cada sesión:

| Segmento | Registro |
|---|---|
| Aplicación/Pod | Carga de trabajo/espacio de nombres, ID de solicitud, direcciones de Pod/nodo y hora |
| Nodo/CNI | Comportamiento/modo de SNAT y NetworkPolicy efectiva |
| Dispositivo | Tupla de cinco elementos observada, política/perfil, acción y resultado del descifrado |
| NAT/externo | Dirección traducida, destino, respuestas e intentos repetidos |
| TGW/GWLBE | Asociación, AZ, tabla de rutas e identidad del endpoint |

Después del SNAT del nodo, el dispositivo puede ver una dirección de nodo en lugar de una dirección de Pod. Para la salida IPv4 predeterminada de VPC CNI de VPC fuera de los CIDR de la VPC, EKS documenta la traducción a la dirección principal del nodo; verifique la configuración real de SNAT externo, sistema operativo y enrutamiento, en lugar de darlo por universal. [S44]

Incluso las direcciones de Pod conservadas pueden cambiar cuando se reemplazan los Pods. Distinga entre la política basada en IP y la política basada en identidad/etiqueta de Kubernetes, y correlacione las observaciones de CNI/IPAM. [S33]

Las solicitudes y respuestas que llegan a distintos dispositivos o con tuplas incompatibles pueden interrumpir la inspección con estado. Valide conjuntamente la persistencia, la ubicación de NAT, el modo de dispositivo de TGW y el modo de implementación elegido. El modo de dispositivo de TGW requiere persistencia por tupla de cinco elementos; no se admiten los modos de dos o tres elementos. No añada SNAT arbitrario a un diseño GWLB transparente. [S25] [S29] [S30]

### Actualización de diciembre de 2026: filtros de atributos de contenedor en Network Firewall

Las [asociaciones de contenedores][S90] de AWS Network Firewall mantienen un conjunto dinámico de IP de los Pods de Amazon EKS o las tareas de Amazon ECS en ejecución, que se descubre a partir de eventos del ciclo de vida y que los grupos de reglas referencian en lugar de direcciones codificadas de forma fija. Son la solución de AWS al problema de atribución de Pod descrito arriba, y heredan sus límites: buscan direcciones IP y, **para Amazon EKS, se debe deshabilitar SNAT**, de lo contrario el tráfico llega al firewall con la IP del nodo y las reglas no coinciden. [S90] [S44]

- Los [comodines][S88] (8 de oct.) permiten valores como `app=payments-*` en un filtro. [S88]
- Los [operadores lógicos][S89] (14 de dic.) añaden OR y NOT mediante `AttributeFilterGroups`: hasta 10 grupos con entre 1 y 10 filtros cada uno; un contenedor debe coincidir con todos los filtros de al menos un grupo, y `"Negated": true` excluye una coincidencia. Un contenedor que no tenga la clave del filtro no coincide ni con el filtro ni con su negación. Una configuración de supervisión usa `AttributeFilters` o `AttributeFilterGroups`, pero no ambos. [S89] [S90]
- Cada asociación admite hasta 5 configuraciones de supervisión, cada una para un clúster de la misma región y cuenta. [S90]
- Un grupo de reglas referencia conjuntos de IP normales (hasta 5) o asociaciones de contenedores (hasta 30), pero nunca ambos. En una política de próxima generación, los grupos de reglas de **firewall** no admiten referencias a asociaciones de contenedores; los grupos de reglas **IPS** sí. [S90]

```json
{
  "ClusterArn": "arn:aws:eks:REGION:ACCOUNT:cluster/CLUSTER",
  "AttributeFilterGroups": [
    { "AttributeFilters": [
        { "Key": "namespace", "Value": "payments" },
        { "Key": "tier", "Value": "debug", "Negated": true } ] },
    { "AttributeFilters": [
        { "Key": "app", "Value": "checkout" } ] }
  ]
}
```

Esta configuración de supervisión, adaptada del ejemplo de AWS, registra los Pods del espacio de nombres `payments` cuya etiqueta `tier` no es `debug`, además de los Pods de cualquier espacio de nombres con la etiqueta `app=checkout`. Un Pod de `payments` sin etiqueta `tier` no coincide con el primer grupo; solo se registra si también tiene la etiqueta `app=checkout` y, por lo tanto, coincide con el segundo. Al compararlo con la integración de etiquetas o rótulos de Kubernetes de un proveedor, compare cuánto tarda cada opción en detectar una nueva IP de Pod y qué hace con una IP que acaba de reutilizarse. [S90]

## 6. Sesiones, escalado, licencias y capacidad

GWLB proporciona selección de destinos, estado de salud y conmutación por error de flujos, pero no replica automáticamente el estado entre dispositivos independientes. Pruebe **las sesiones existentes y las nuevas** durante la incorporación/eliminación de destinos, `rebalance`, el reinicio y la pérdida de una AZ. Cuando se necesite alta disponibilidad/uso compartido de sesiones, verifique el modo compatible del proveedor y las condiciones de fallo. [S25]

Plan de medición propuesto:

| Medición | Condiciones que se deben mantener constantes |
|---|---|
| Rendimiento/velocidad de paquetes | Tamaño de paquete, proporción bidireccional, paquetes pequeños y cuerpos grandes |
| Velocidad de conexiones/sesiones simultáneas | TCP/UDP, keepalive y gRPC/WebSocket de larga duración |
| Rendimiento con inspección habilitada | Perfiles reales de IPS, malware, URL, registro y descifrado TLS |
| p50/p95/p99/errores | Ruta de aplicación/dispositivo/TGW/AZ y configuración de referencia |
| Pérdida de N-1/AZ | Capacidad restante de instancias/licencias, CPU/memoria y preparación de políticas |
| Mantenimiento/escalado | Preparación del registro, drenaje, despliegue de políticas/firmas e interrupción de sesiones |

Los valores de las hojas de datos no son una comparación controlada entre proveedores. Registre los límites de puertos, CPU, criptografía y licencias/suscripciones. El costo total incluye las licencias de EC2/EBS y del dispositivo, GWLB/GWLBE, TGW, NAT, transferencia entre AZ, registros y operaciones; calcúlelo por separado para la región real. Esta investigación no incluye cotizaciones de precios ni mediciones de rendimiento.

## 7. Aplicación de parches frente a eliminación del compromiso

| Estado | Comprobaciones requeridas |
|---|---|
| Exposición confirmada | Producto, rama, hotfix, características, exposición y revisión del aviso |
| Parche aplicado | Versión corregida realmente implementada y compatibilidad del administrador/plantilla/firmas |
| Compromiso eliminado | Cambios de administrador/VPN/sistema/configuración y uso de credenciales relacionadas |
| Recuperación demostrada | Funciones de inspección/negocio, administración restringida, sesiones antiguas/nuevas y registros externos |

El análisis de Fortinet de 2025 describe el mantenimiento del acceso después de aplicar parches anteriores a SSL-VPN. Su análisis de SSO de 2026 recomienda auditar/restaurar la configuración y rotar las credenciales cuando se confirme un compromiso. Una versión actual por sí sola no completa la eliminación del compromiso. [S07] [S05]

Para ese problema histórico de enlace simbólico, Fortinet identificó las versiones 7.6.2, 7.4.7, 7.2.11, 7.0.17 y 6.4.16 como versiones que eliminan el enlace durante la actualización, aunque sigue siendo necesario revisar la configuración. Son referencias históricas de corrección, no recomendaciones de versión para 2026. [S07]

Las tablas de versiones corregidas/fechas previstas de PAN-OS pueden cambiar según la rama. En lugar de convertir una versión estática de este capítulo en una instrucción de implementación, vuelva a consultar el aviso al momento de hacer el cambio. [S03]

## 8. Criterios de aceptación de la PoC

Estos son criterios comunes propuestos; compare la facilidad de uso, los costos operativos y el rendimiento una vez superadas las comprobaciones obligatorias.

1. La imagen, la licencia, la rama y la integración oficial son compatibles entre sí.
2. Se puede observar el acceso de administración restringido y los cambios administrativos/de configuración.
3. Se pueden correlacionar las tuplas de solicitudes/respuestas y los perfiles aplicados para las sesiones permitidas y denegadas.
4. Se explican el ámbito/excepciones del descifrado y la compatibilidad con clientes legítimos.
5. Se prueban los casos sin ningún destino en estado saludable, fallo de un solo destino, pérdida de AZ, reducción de escala y actualización con sesiones antiguas/nuevas.
6. Se miden la capacidad N-1 y los SLO de latencia/errores de la aplicación.
7. Se asignan responsables y evidencia a la revisión de avisos, la aplicación de parches, la eliminación del compromiso y la reversión.

## Continúe aprendiendo

- [Inspección con GWLB y GENEVE](./16-gwlb-geneve-inspection.md)
- [WAF y protección del origen](./14-waf-edge-api-security.md)
- [Respuesta a incidentes](./13-defense-in-depth-incident-response.md)
- [Cuestionario del capítulo](../quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)

## Referencias y base de la investigación

Fuentes primarias consultadas el 15-10-2026; S79 a S90 se consultaron el 15-12-2026 y S91 a S95, el 16-12-2026. Vuelva a comprobar los avisos y las limitaciones del producto/rama elegidos antes de hacer cambios.

- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: análisis del abuso de SSO en FortiOS][S05]
- [S06: CISA: catálogo de vulnerabilidades explotadas conocidas][S06]
- [S07: Fortinet: análisis de la actividad de actores de amenazas][S07]
- [S19: VM-Series: integración con GWLB][S19]
- [S20: VM-Series: integración manual con GWLB][S20]
- [S21: VM-Series: habilitación de la integración con GWLB][S21]
- [S22: FortiGate: configuración posterior a la implementación de GWLB][S22]
- [S23: FortiGate: inspección de seguridad con integración de GWLB][S23]
- [S24: AWS: Gateway Load Balancers][S24]
- [S25: AWS GWLB: atributos de grupos de destino][S25]
- [S26: AWS GWLB: comprobaciones de estado][S26]
- [S29: AWS: inspección centralizada con GWLB y TGW][S29]
- [S30: AWS: escenarios de NAT Gateway][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S33: EKS: seguridad de red][S33]
- [S35: AWS Network Firewall: configuraciones de inspección TLS][S35]
- [S38: ALB: grupos de destino][S38]
- [S42: AWS GWLB: grupos de destino][S42]
- [S44: EKS: acceso a Internet saliente y SNAT][S44]
- [S79: AWS What's New: política de firewall de próxima generación de Network Firewall (10-11-2026)][S79]
- [S80: AWS Network Firewall: políticas de próxima generación][S80]
- [S81: AWS What's New: Network Firewall detecta marcos ofensivos agénticos (14-12-2026)][S81]
- [S82: AWS Network Firewall: defensa activa contra amenazas][S82]
- [S83: AWS What's New: asociación de proxy explícito y NAT Gateway de Network Firewall (19-11-2026)][S83]
- [S84: AWS What's New: firewall de Internet automatizado de Network Firewall, versión preliminar (20-11-2026)][S84]
- [S85: AWS What's New: las políticas de VPC IPAM admiten el firewall de Internet automatizado (20-11-2026)][S85]
- [S86: AWS What's New: validación de IP resuelta de Route 53 en Network Firewall (21-10-2026)][S86]
- [S87: AWS Network Firewall: validación de IP resuelta][S87]
- [S88: AWS What's New: comodines para filtros de atributos de contenedor en Network Firewall (08-10-2026)][S88]
- [S89: AWS What's New: operadores lógicos para filtros de atributos de contenedor en Network Firewall (14-12-2026)][S89]
- [S90: AWS Network Firewall: asociaciones de contenedores][S90]
- [S91: AWS Prescriptive Guidance: emparejamiento de VPC y Transit Gateway][S91]
- [S92: AWS Knowledge Center: conectividad de emparejamiento de VPC][S92]
- [S93: Blog de AWS: conectar redes con rangos de IP superpuestos][S93]
- [S94: AWS Direct Connect: interacciones de prefijos permitidos][S94]
- [S95: AWS Direct Connect: asociaciones de gateway privado virtual][S95]

[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S19]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer
[S20]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/manually-integrate-the-vm-series-with-a-gateway-load-balancer
[S21]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/enabling-vm-series-integration-with-a-gwlb
[S22]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/337773/post-deployment-configuration
[S23]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/571235/security-inspection-with-gateway-load-balancer-integration
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S35]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/tls-inspection-configurations.html
[S38]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S79]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-launches-ngfw-policy/
[S80]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/firewall-policies-v2.html
[S81]: https://aws.amazon.com/about-aws/whats-new/2026/12/aws-network-firewall-agentic-offensive-frameworks/
[S82]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/aws-managed-rule-groups-atd.html
[S83]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-proxy-nat-gateway/
[S84]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-automated-internet/
[S85]: https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-ipam-policies-firewall-lambda/
[S86]: https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/
[S87]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation.html
[S88]: https://aws.amazon.com/about-aws/whats-new/2026/10/aws-network-firewall-container-attributes-wildcard/
[S89]: https://aws.amazon.com/about-aws/whats-new/2026/12/network-firewall-logical-operators/
[S90]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/container-associations.html
[S91]: https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-outbound-network-traffic/vpc-region-communication.html
[S92]: https://repost.aws/knowledge-center/vpc-peering-connectivity
[S93]: https://aws.amazon.com/blogs/networking-and-content-delivery/connecting-networks-with-overlapping-ip-ranges/
[S94]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html
[S95]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/virtualgateways.html
