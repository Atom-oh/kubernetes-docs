# 08. Cuestionario sobre Elastic Load Balancing para Envoy

> **Última actualización**: 15 de diciembre de 2026

Volver al [capítulo](../../networking/08-elb-for-envoy.md).
Elige una respuesta por pregunta y explica qué sección del capítulo la respalda.
Son ejercicios de razonamiento de diseño, no afirmaciones de que se haya implementado un proxy.

1. ¿Qué reparto de responsabilidades coincide con la documentación de ELB para Envoy?
   - A) AWS ejecuta un plano de control xDS para cada proxy, y tú aplicas los parches al sistema operativo.
   - B) AWS opera y escala la flota, aplica parches del sistema operativo y versiones de parche de Envoy dentro de la versión menor que elegiste; tú eres responsable de la configuración de Envoy, de ajustarla y de tu propio plano de control xDS, si usas uno.
   - C) AWS reescribe tu configuración de Envoy para eliminar los filtros no compatibles, y tú dimensionas las instancias.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) AWS opera y escala la flota, aplica parches del sistema operativo y versiones de parche de Envoy dentro de la versión menor que elegiste; tú eres responsable de la configuración de Envoy, de ajustarla y de tu propio plano de control xDS, si usas uno.**

**Explicación:** La guía del usuario indica que la corrección de la configuración, las herramientas de depuración y el ajuste del rendimiento son responsabilidad tuya, mientras que el escalado, la disponibilidad, los parches del sistema operativo y las versiones de Envoy que cumplen los requisitos son responsabilidad del servicio. Las versiones de parche dentro de una versión se aplican por ti; la publicación What's New y las preguntas frecuentes indican que se aplican automáticamente los parches de Envoy para los CVE. «Tú ejecutas tu propio plano de control xDS; ELB para Envoy no proporciona uno». El servicio rechaza las configuraciones no válidas en vez de reescribirlas, y no hay instancias que debas dimensionar.

</details>

2. Llamas a `UpdateProxyConfiguration` con un bootstrap que supera la validación del esquema, pero hace referencia a un archivo que no está en el archivo de configuración. ¿Qué ocurre?
   - A) La actualización falla en la etapa `envoy --mode validate`, no se aplica y la configuración anterior sigue atendiendo el tráfico.
   - B) Envoy se reinicia con la configuración nueva y devuelve 503 por el archivo que falta.
   - C) El servicio elimina la referencia y aplica el resto de la configuración.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La actualización falla en la etapa `envoy --mode validate`, no se aplica y la configuración anterior sigue atendiendo el tráfico.**

**Explicación:** La validación consta de dos etapas. La API comprueba el esquema de forma síncrona; antes de iniciar o reiniciar Envoy, el servicio ejecuta `envoy --mode validate` en toda la configuración, lo que detecta comprobaciones de inicio como la ausencia de archivos. Una configuración que falla en la segunda etapa no se aplica, y el proxy puede mostrar `action-required` con `InvalidCustomerConfigurationContents`.

</details>

3. La única entrada pública del curso es CloudFront, que pasa por un origen de VPC a un balanceador de carga interno. ¿Qué dicen los documentos consultados para el capítulo sobre colocar detrás un proxy de ELB para Envoy?
   - A) Los orígenes de VPC admiten todos los tipos de Elastic Load Balancing, así que el proxy funciona como origen.
   - B) La página de CloudFront incluye ALB, NLB e instancias EC2 como orígenes de VPC; ELB para Envoy no aparece en la lista, así que el curso no lo usa en el perímetro ni lo expone a Internet como alternativa.
   - C) Haz que el proxy sea de acceso público y restríngelo con un grupo de seguridad que permita `0.0.0.0/0` en el puerto 443.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La página de CloudFront incluye ALB, NLB e instancias EC2 como orígenes de VPC; ELB para Envoy no aparece en la lista, así que el curso no lo usa en el perímetro ni lo expone a Internet como alternativa.**

**Explicación:** La página sobre orígenes de VPC menciona ALB, NLB e instancias EC2, y excluye GWLB; ninguna página consultada sobre ELB para Envoy menciona CloudFront. Un proxy de acceso público sería un origen al que se puede acceder directamente desde Internet, lo que rompe el ocultamiento del origen y la regla del curso de que CloudFront sea la única entrada pública. El ingreso de `0.0.0.0/0` nunca es aceptable en este curso.

</details>

4. Un `ELBProxyConfiguration` establece `ipv4Addressability: internal` y deja sin configurar `ingressCidrs` y `securityGroups`. ¿Quién puede acceder a los puertos del listener?
   - A) Solo los pods de Envoy Gateway.
   - B) Nadie hasta que añadas una regla manualmente.
   - C) Cualquiera en la VPC o en las redes conectadas, porque el grupo de seguridad del frontend administrado por el controlador usa `0.0.0.0/0` de forma predeterminada (además de `::/0` con IPv6).

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Cualquiera en la VPC o en las redes conectadas, porque el grupo de seguridad del frontend administrado por el controlador usa `0.0.0.0/0` de forma predeterminada (además de `::/0` con IPv6).**

**Explicación:** La documentación del controlador especifica el valor predeterminado y explica lo que significa para un proxy interno. Establece `ingressCidrs` con los rangos de los clientes (`ingressPrefixLists` solo añade orígenes además de esos rangos y no reemplaza el valor predeterminado `0.0.0.0/0`), o proporciona tus propios grupos de seguridad. Las reglas que se añadan manualmente al grupo del frontend administrado por el controlador se eliminan en la siguiente conciliación.

</details>

5. ¿Por qué la guía de migración del controlador insiste en instalar una segunda instancia de Envoy Gateway en vez de cambiar la existente para que use el proveedor remoto?
   - A) `infrastructure.type: Remote` se aplica a toda la instalación; todos los Gateway necesitan entonces un `ELBProxyConfiguration` o se quedan sin plano de datos, y los Services de Envoy antiguos siguen enviando tráfico al puerto del clúster, por lo que los Gateway antiguos dejan de atender tráfico aunque sigan mostrando `Programmed`.
   - B) El proveedor remoto solo puede ejecutarse en el espacio de nombres `default`.
   - C) Los recursos de Gateway API deben reescribirse en un grupo de API nuevo.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) `infrastructure.type: Remote` se aplica a toda la instalación; todos los Gateway necesitan entonces un `ELBProxyConfiguration` o se quedan sin plano de datos, y los Services de Envoy antiguos siguen enviando tráfico al puerto del clúster, por lo que los Gateway antiguos dejan de atender tráfico aunque sigan mostrando `Programmed`.**

**Explicación:** El método en paralelo copia cada Gateway con un nombre y un GatewayClass nuevos, lo añade como segundo `parentRef` en las rutas, prueba la dirección nueva y traslada el tráfico mediante el peso de DNS. Las rutas conservan sus reglas; lo que se evita reescribir son los HTTPRoutes y las políticas, no los objetos Gateway ni el DNS.

</details>

6. El registro de acceso predeterminado de Envoy Gateway escribe en `/dev/stdout`. ¿Qué ocurre si esa configuración llega a un proxy de ELB para Envoy mediante xDS?
   - A) Los registros aparecen automáticamente en CloudWatch Logs.
   - B) Se rechaza el recurso y no se aplica la actualización que lo contiene; usa un destino de OpenTelemetry o ALS, o desactiva el registro de acceso.
   - C) El proxy los escribe en un archivo local que descargas mediante la API.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Se rechaza el recurso y no se aplica la actualización que lo contiene; usa un destino de OpenTelemetry o ALS, o desactiva el registro de acceso.**

**Explicación:** Los registradores de acceso a archivos, stderr y stdout no son compatibles, ni siquiera cuando se entregan mediante xDS. El grupo de CloudWatch Logs del proxy contiene registros de la aplicación Envoy (inicio, configuración y errores de conexión), no registros de acceso por solicitud. El ejemplo oficial de primeros pasos desactiva los registros de acceso precisamente por este motivo.

</details>

7. Un filtro Wasm de tu configuración establece `vm_config.runtime` en un entorno de ejecución que no es V8. ¿Qué debes cambiar?
   - A) Nada; se acepta cualquier entorno de ejecución Wasm de Envoy.
   - B) Reescribe el filtro en Lua, porque Wasm no es compatible.
   - C) Usa `envoy.wasm.runtime.v8` o deja vacío el entorno de ejecución, cuyo valor predeterminado es V8.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Usa `envoy.wasm.runtime.v8` o deja vacío el entorno de ejecución, cuyo valor predeterminado es V8.**

**Explicación:** El servicio solo admite el entorno de ejecución V8 para filtros Wasm, registradores de acceso, extensiones de bootstrap y sumideros de estadísticas; Envoy rechaza otros entornos de ejecución. Wasm sí es compatible; el tipo de extensión que no lo es son los módulos dinámicos.

</details>

8. Hay una ACL web asociada a un proxy que también ejecuta tu filtro personalizado `ext_authz`. ¿En qué orden reciben una solicitud y qué ocurre de forma predeterminada si AWS WAF no está disponible?
   - A) Tu filtro `ext_authz` se ejecuta primero, porque el servicio inserta el filtro WAF justo antes del filtro del enrutador; de forma predeterminada, las solicitudes se bloquean cuando WAF no está disponible.
   - B) WAF se ejecuta primero en el listener; de forma predeterminada, las solicitudes pasan cuando WAF no está disponible.
   - C) Se ejecutan en paralelo; las decisiones de WAF solo se registran.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Tu filtro `ext_authz` se ejecuta primero, porque el servicio inserta el filtro WAF justo antes del filtro del enrutador; de forma predeterminada, las solicitudes se bloquean cuando WAF no está disponible.**

**Explicación:** El filtro WAF se coloca al final de cada cadena `HttpConnectionManager`, después de tus propios filtros HTTP. `waf.fail_open.enabled` tiene el valor predeterminado `false`; si se establece en `true`, las solicitudes pasan sin inspección. El tráfico gestionado por `tcp_proxy` simple no se inspecciona en absoluto.

</details>

9. Actualizas el archivo de configuración de un proxy que sirve API HTTP/2 y conexiones WebSocket de larga duración. ¿Qué dice la documentación sobre las conexiones durante el cambio?
   - A) Todas las conexiones se cierran de inmediato.
   - B) Envoy se reinicia en caliente y el proceso antiguo drena durante 60 segundos fijos; HTTP/1.1 recibe `Connection: close` y HTTP/2 recibe `GOAWAY`, pero las conexiones TCP y WebSocket no se cierran activamente y dependen de que los clientes las renueven.
   - C) El período de drenaje se puede configurar con una opción de línea de comandos de Envoy.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Envoy se reinicia en caliente y el proceso antiguo drena durante 60 segundos fijos; HTTP/1.1 recibe `Connection: close` y HTTP/2 recibe `GOAWAY`, pero las conexiones TCP y WebSocket no se cierran activamente y dependen de que los clientes las renueven.**

**Explicación:** El período de drenaje es fijo y no se pueden establecer opciones de línea de comandos. Una segunda actualización durante el período de drenaje termina inmediatamente el proceso más antiguo, así que deja al menos 60 segundos entre actualizaciones. Actualizar solo el archivo de configuración no reinicia Envoy. El valor de 60 segundos está documentado para las actualizaciones de tu configuración, no para los parches aplicados por AWS.

</details>

10. Envoy Gateway, tu plano de control xDS, deja de ser accesible durante diez minutos. ¿Qué hacen los proxy en ejecución, según la fuente citada en el capítulo?
   - A) Dejan de aceptar todas las conexiones de escucha hasta que vuelva el plano de control.
   - B) ELB para Envoy los cambia a un plano de control proporcionado por AWS.
   - C) Se comportan como Envoy estándar: la última configuración recibida se mantiene hasta que se restablece la conexión.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Se comportan como Envoy estándar: la última configuración recibida se mantiene hasta que se restablece la conexión.**

**Explicación:** Esto procede de la documentación del protocolo xDS de Envoy, no de una página de AWS. El capítulo añade una inferencia etiquetada: un proceso de Envoy recién iniciado solo tiene su bootstrap hasta que se conecta a xDS, así que la disponibilidad del plano de control forma parte de la disponibilidad del plano de datos. AWS no proporciona un plano de control.

</details>

11. Un equipo copia su alarma de ALB «promedio de `TargetResponseTime` superior a 0.5» a `UpstreamResponseTime` del proxy. ¿Qué está mal?
   - A) Nada; las métricas son idénticas.
   - B) `UpstreamResponseTime` se informa en milisegundos, mientras que `TargetResponseTime` se informa en segundos; por lo tanto, el umbral debería ser 500, no 0.5.
   - C) `UpstreamResponseTime` solo está disponible en los registros de acceso.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) `UpstreamResponseTime` se informa en milisegundos, mientras que `TargetResponseTime` se informa en segundos; por lo tanto, el umbral debería ser 500, no 0.5.**

**Explicación:** La página de métricas del proxy destaca esta diferencia de unidades y también señala que `HTTPCode_ELB_4XX_Count` y `HTTPCode_ELB_5XX_Count` no existen; usa los totales `HTTPCode_Downstream_*`. Las métricas solo se publican mientras fluye tráfico.

</details>

12. El tráfico del proxy se mantiene igual, pero añades una llamada `ext_authz` a cada solicitud. ¿Qué dimensión de LCU es más probable que aumente, según la página de precios?
   - A) Cómputo, porque los filtros personalizados, la autorización externa y Wasm consumen más vCPU por solicitud.
   - B) Flujos, porque cada llamada de autorización es un flujo de cliente nuevo.
   - C) Ninguna; las extensiones solo se facturan a través de los cargos de EC2 del servicio de autorización.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Cómputo, porque los filtros personalizados, la autorización externa y Wasm consumen más vCPU por solicitud.**

**Explicación:** Las LCU de ELB para Envoy se miden cada minuto según los bytes procesados, los flujos, el cómputo (0.05 vCPU por LCU) y la memoria (0.1 GiB por LCU); pagas por la dimensión más alta, además del cargo por hora. La página de precios señala que la autorización externa puede hacer que el cómputo sea la dimensión más alta. El cómputo propio del servicio de autorización también se factura por separado.

</details>

13. Un equipo de plataforma en Seúl quiere ejecutar ELB para Envoy junto a sus clústeres de EKS en `ap-northeast-2`. ¿Qué dice el anuncio de disponibilidad general?
   - A) Seúl es una de las 14 regiones de disponibilidad general.
   - B) Asia Pacífico (Seúl) no está entre las 14 regiones de disponibilidad general; las regiones de Asia Pacífico enumeradas incluyen Tokio, Hong Kong y Singapur.
   - C) El producto es global y no tiene región.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Asia Pacífico (Seúl) no está entre las 14 regiones de disponibilidad general; las regiones de Asia Pacífico enumeradas incluyen Tokio, Hong Kong y Singapur.**

**Explicación:** La publicación What's New enumera las 14 regiones, y Seúl no figura entre ellas. Un proxy se ejecuta en subredes de una VPC en su región y envía tráfico directamente a las IP de los pods, así que hoy un clúster de Seúl no puede usarlo dentro de su región. Vuelve a comprobar la lista de regiones antes de planificar.

</details>

14. En el ejercicio de mesa, el servicio `ext_authz` también comprueba que la IP de origen de quien llama esté en una lista de permitidos de un socio. ¿Por qué esto impide migrar a ELB para Envoy?
   - A) `ext_authz` no puede leer encabezados en ELB para Envoy.
   - B) La guía de migración del controlador indica que los backends ven una dirección propiedad de AWS, no la del cliente, en `X-Forwarded-For` y `X-Envoy-External-Address`; por lo tanto, la lista de permitidos por IP dejaría de coincidir con la dirección del cliente real.
   - C) Las listas de permitidos de socios requieren AWS PrivateLink, que ELB para Envoy reemplaza.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La guía de migración del controlador indica que los backends ven una dirección propiedad de AWS, no la del cliente, en `X-Forwarded-For` y `X-Envoy-External-Address`; por lo tanto, la lista de permitidos por IP dejaría de coincidir con la dirección del cliente real.**

**Explicación:** La lógica que depende de la IP del cliente debe trasladarse a algo que el proxy preserve, como una reivindicación de token, o a una capa anterior, antes de la migración. La misma guía también enumera las direcciones IP estáticas, PrivateLink y Global Accelerator como funcionalidades aún no compatibles, algo importante para los socios que incluyen en listas de permitidos las direcciones del balanceador de carga.

</details>

Finalización: explica cada respuesta con una sección del capítulo y etiqueta los números que uses como **obtenidos de la página citada** o **escenario ilustrativo, no medido**.
