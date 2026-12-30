# Cuestionario de referencia de red de Pods

Estas preguntas se refieren al informe del 2 de septiembre de 2026, no a garantías universales de rendimiento o facturación.

1. Medido con `ping -c 200 -i 0.05`, ¿cómo cambió el RTT promedio entre Pods al pasar de estar en el mismo nodo → en nodos distintos de la misma AZ → en AZ distintas?
   - A) 0.040 ms → 0.544 ms → 0.339 ms: la comunicación entre AZ fue más rápida que dentro de la misma AZ
   - B) Las tres rutas quedaron dentro de un margen de ruido de alrededor de 0.3 ms
   - C) En esta ejecución, 0.040 ms → 0.339 ms → 0.544 ms: unos +0.30 ms y +0.21 ms entre ubicaciones adyacentes
   - D) 0.040 ms → 0.339 ms → 5.4 ms: el límite de la AZ elevó el RTT a varios milisegundos

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) En esta ejecución, 0.040 ms → 0.339 ms → 0.544 ms: unos +0.30 ms y +0.21 ms entre ubicaciones adyacentes**

**Explicación:**
Los promedios de ping informados se basaron en 200 sondas por ruta, con 0/200 pérdidas. La diferencia entre la ruta entre AZ y la ruta dentro de la misma AZ es de 0.205 ms, que se redondea a 0.21 ms; la diferencia entre la ruta entre AZ y la ruta dentro del mismo nodo es de 0.504 ms. Los percentiles p50 de HTTP fueron 0.259 → 0.461 → 0.704 ms. Restar la mediana de HTTP a la media de ping no permite aislar el costo del espacio de usuario. La cifra de 5.4 ms corresponde al RTT de TCP bajo carga, cuya ubicación en la cola no se midió. Los +1.29 ms del informe independiente de Istio son una diferencia p50 del escenario completo, obtenida con otro hardware y otra carga de trabajo; no son un costo medido de un único proxy que pueda sumarse a estos valores.

</details>

2. Un único flujo TCP de iperf3 (`-P 1`) se detuvo en 4.96 Gbps tanto en la ruta dentro de la misma AZ como en la ruta entre AZ; 8 flujos (`-P 8`) alcanzaron 9.94 Gbps en ambas. ¿Cuál es la mejor explicación de estas dos cifras?
   - A) 4.96 Gbps significa que se saturó un núcleo de CPU del cliente; los 8 flujos son más rápidos porque usan más núcleos
   - B) 4.96 Gbps concuerda con el límite habitual de 5 Gbps para un solo flujo; los flujos paralelos se acercaron al pico de ráfaga de 10 Gbps de esta instancia m5.xlarge
   - C) 4.96 Gbps es el ancho de banda de referencia de la instancia m5.xlarge, y los 8 flujos gastaron créditos de ráfaga para alcanzar el pico
   - D) Las tramas jumbo (MTU 9001) no estaban activas para el flujo único

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) 4.96 Gbps concuerda con el límite habitual de 5 Gbps para un solo flujo; los flujos paralelos se acercaron al pico de ráfaga de 10 Gbps de esta instancia m5.xlarge**

**Explicación:**
El ancho de banda de referencia de la instancia m5.xlarge es de 1.25 Gbps y su pico de ráfaga de mejor esfuerzo es de 10 Gbps; las pruebas de 20 s no demuestran que el pico esté disponible de forma sostenida. El uso de CPU del proceso cliente fue del 19.5 % / 20.0 % en las rutas entre nodos, frente al 99.8 % en la prueba de un solo flujo a 29.97 Gbps dentro del mismo nodo. Estos valores respaldan una interpretación basada en límites de ancho de banda, sin descartar todos los posibles cuellos de botella del host. Las retransmisiones aumentaron de 4 / 2 a 5,874 / 5,979; no se recopilaron contadores de ENA, por lo que no se ha demostrado que hubiera limitación de tráfico. AWS también documenta hasta 10 Gbps dentro de un grupo de ubicación de clúster y hasta 25 Gbps para flujos ENA Express aptos dentro de la misma AZ: los 5 Gbps no son un valor universal.

</details>

3. ¿Cómo puede diferir el rendimiento HTTP informado con un grupo fijo, aunque las dos pruebas de iperf3 con ocho flujos alcanzaran 9.94 Gbps?
   - A) El enlace entre AZ reduce a la mitad el ancho de banda del tráfico de solicitud/respuesta
   - B) Aumentaron los errores y los reintentos en la ruta entre AZ
   - C) El nodo que alojaba srv-b tenía una CPU más lenta que el nodo de srv-a
   - D) Un ciclo cerrado constante con unas 16 solicitudes en vuelo concuerda con rendimiento ≈ 16 / latencia media; las tasas observadas difieren un 33.5 %, sin demostrar una penalización universal de las AZ

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Un ciclo cerrado constante con unas 16 solicitudes en vuelo concuerda con rendimiento ≈ 16 / latencia media; las tasas observadas difieren un 33.5 %, sin demostrar una penalización universal de las AZ**

**Explicación:**
Las medias informadas fueron 0.355 / 0.415 / 0.624 ms. Dividir 16 por esas duraciones da 45,070 / 38,554 / 25,641 qps, valores cercanos a los 44,991 / 38,507 / 25,602 informados. (38,507 − 25,602) / 38,507 ≈ 33.5 %. La ley de Little describe la concurrencia, el rendimiento y el tiempo medio en las condiciones de estado estable indicadas; no identifica una causa exclusiva de la demora. El informe registra cero errores y el mismo tipo de instancia para ambos servidores; ninguno de esos datos respalda las opciones B o C. La contención de CPU podría contribuir a la cola más lenta dentro del mismo nodo, pero no se confirmó mediante un perfil de rendimiento.

</details>

4. Con la misma carga de 100 qps / 4 conexiones, ¿cómo cambió el p50 de HTTP entre AZ al cambiar a `-keepalive=false` (una conexión TCP nueva por solicitud)?
   - A) 0.704 ms → 1.517 ms (+0.813 ms), más del doble; establecer la conexión añade trabajo, pero este experimento no aísla cada componente
   - B) No cambió; el kernel reutiliza las conexiones de todos modos
   - C) 0.704 ms → 0.813 ms, un pequeño aumento
   - D) El p50 no cambió; solo empeoró el p99

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) 0.704 ms → 1.517 ms (+0.813 ms), más del doble; establecer la conexión añade trabajo, pero este experimento no aísla cada componente**

**Explicación:**
Las medianas con keepalive desactivado fueron 0.664 / 1.079 / 1.517 ms, aumentos de 0.405 / 0.618 / 0.813 ms. La última cifra es un aumento, no la nueva mediana, por lo que C es incorrecta. El establecimiento de la conexión contribuye, pero restar un RTT de ping no mide por separado un costo fijo de 0.3 ms por socket. Vale la pena probar la reutilización de conexiones con la aplicación. No se midió TIME_WAIT y depende del extremo que cierre la conexión y del comportamiento de terminación de esta.

</details>

5. ¿Qué estima el informe para 223,376,179,200 bytes de carga útil usando su conversión explícita a GB decimales y $0.01/GB en cada extremo de EC2?
   - A) $0 (el tráfico dentro de una Región es gratuito)
   - B) $2.23 ($0.01 por GB, cobrado una sola vez)
   - C) Unos $4.47 según el modelo de carga útil en GB decimales del informe, aplicando $0.01/GB tanto en el extremo emisor como en el receptor; no se verificó una factura real
   - D) El tráfico hasta el ancho de banda de referencia de 1.25 Gbps es gratuito; solo se cobra el exceso de ráfaga

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Unos $4.47 según el modelo de carga útil en GB decimales del informe, aplicando $0.01/GB tanto en el extremo emisor como en el receptor; no se verificó una factura real**

**Explicación:**
La carga útil exacta fue de 223,376,179,200 bytes. El modelo histórico divide entre 10⁹ y multiplica por $0.01 dos veces, lo que da unos $4.47; las tres ejecuciones de iperf3 entre AZ suman 260,633,264,128 bytes y unos $5.21 según el mismo modelo. Una dirección de la carga útil puede generar cargos en ambos extremos. Los precios públicos de `get-products` no representan la factura pagada de una cuenta, y esta auditoría no demostró que las unidades facturadas de EC2 equivalgan a GB decimales de carga útil. Concilie las unidades de medición de CUR, la sobrecarga del protocolo, ambos extremos y los descuentos aplicables. Los 18 intervalos a 9.92–9.94 Gbps no crean un tramo gratuito de transferencia correspondiente al ancho de banda de referencia.

</details>

6. En el Pod predeterminado con `ndots:5` (glibc 2.41), una resolución en frío de `sts.ap-northeast-2.amazonaws.com` (3 puntos) produjo ¿cuántas consultas DNS y respuestas NXDOMAIN en tcpdump?
   - A) 2 consultas, 0 NXDOMAIN: con 3 puntos, el nombre se consulta directamente como absoluto
   - B) En la búsqueda registrada, 10 consultas y 8 NXDOMAIN: cuatro candidatos de búsqueda fallidos usaron A+AAAA cada uno y luego se resolvió el nombre absoluto
   - C) 5 consultas, 4 NXDOMAIN: una consulta A por candidato
   - D) 4 consultas, 2 NXDOMAIN

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) En la búsqueda registrada, 10 consultas y 8 NXDOMAIN: cuatro candidatos de búsqueda fallidos usaron A+AAAA cada uno y luego se resolvió el nombre absoluto**

**Explicación:**
Este Pod tenía la lista de búsqueda registrada, compuesta por cuatro entradas, y el comportamiento AF_UNSPEC de glibc. Sus primeros cuatro candidatos fallaron, lo que produjo ocho NXDOMAIN, antes de que se devolvieran los registros A 10.0.x.x / 10.0.x.x para el nombre absoluto. La cronología de 4.37 ms termina con esa respuesta A, no con la llamada completa del primer proceso; la tabla no mide el tiempo hasta que termina AAAA. Las medianas en caliente informadas fueron 3.78 ms frente a 0.80 ms con un punto final. `cache 30` es un límite máximo de TTL, no demuestra que no haya consultas ascendentes. Con el mismo patrón de respuesta, 1,000 resoluciones/s significarían 10,000 consultas/s y 8,000 NXDOMAIN; eso no significa que el 80 % de la CPU de CoreDNS se utilice en ello. Otros nombres pueden resolverse antes, como ocurrió con `kubernetes.default`, que se resolvió con cuatro consultas.

</details>

7. En el mismo Pod con `ndots:5`, el nombre con aspecto de FQDN `kubernetes.default.svc.cluster.local` (sin punto final) también produjo 10 consultas y 8 NXDOMAIN. ¿Por qué recorrió toda la lista de búsqueda?
   - A) El complemento `kubernetes` de CoreDNS responde de inmediato solo a nombres fuera de la zona `cluster.local`
   - B) glibc siempre trata los nombres que terminan en `svc.cluster.local` como nombres de Service
   - C) El sufijo `.ap-northeast-2.compute.internal` es el primero de la lista de búsqueda y se prueba primero
   - D) Tiene cuatro puntos, menos que el valor ndots 5, por lo que este resolutor probó primero los candidatos de búsqueda; estos fallaron antes de que se resolviera el nombre original, mientras que la búsqueda con punto final omitió la expansión

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Tiene cuatro puntos, menos que el valor ndots 5, por lo que este resolutor probó primero los candidatos de búsqueda; estos fallaron antes de que se resolviera el nombre original, mientras que la búsqueda con punto final omitió la expansión**

**Explicación:**
El resolutor cuenta los puntos; no reconoce un sufijo de Service de Kubernetes como una instrucción para omitir la búsqueda. En este ejemplo fallaron los cuatro candidatos expandidos. El informe indica 2.2 ms para el candidato reenviado, 5.6 ms para ese recorrido por la red, una mediana en caliente de 3.63 ms sin el punto y de 0.46 ms con él; la llamada del primer proceso informada por separado fue de 7.40 ms. Un punto final convierte un nombre DNS en absoluto, pero incluirlo en una URL de la aplicación también requiere un comportamiento compatible de Host/SNI, certificados y firma. No dé por sentado que sea seguro para todas las configuraciones de endpoints HTTPS o del SDK de AWS.

</details>

8. En el Pod configurado con `dnsConfig.options` `ndots:1`, los nombres externos pasaron de 10 a 2 consultas, pero empeoró el nombre corto interno `kubernetes.default` (6 consultas, 4 NXDOMAIN, mediana de 2.04 ms frente a 1.71 ms con ndots:5). ¿Qué ocurrió?
   - A) Este resolutor probó primero el nombre de un punto como absoluto con ndots:1 y luego recurrió a la lista de búsqueda tras recibir NXDOMAIN, exponiendo ese nombre de aspecto interno a un servidor ascendente
   - B) ndots:1 desactiva la caché de CoreDNS
   - C) `kubernetes.default` no se resolvió con ndots:1
   - D) glibc envía A y AAAA de forma secuencial, duplicando el tiempo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Este resolutor probó primero el nombre de un punto como absoluto con ndots:1 y luego recurrió a la lista de búsqueda tras recibir NXDOMAIN, exponiendo ese nombre de aspecto interno a un servidor ascendente**

**Explicación:**
El orden observado fue `kubernetes.default.` (reenviado, NXDOMAIN después de los 1.6 ms informados), luego `kubernetes.default.bench-net.svc.cluster.local` (NXDOMAIN) y, por último, `kubernetes.default.svc.cluster.local` (172.20.0.1). Esto da seis consultas / cuatro NXDOMAIN, frente a cuatro / dos con ndots:5. `ndots` cambia el orden del cliente, no si está habilitada la caché de CoreDNS. Esta búsqueda de glibc usó pares A/AAAA, pero las opciones de familia de direcciones y del resolutor pueden cambiar ese comportamiento. Los nombres completos de Service reducen los intentos absolutos fallidos con ndots:1. Un punto final omite la búsqueda, pero no garantiza una cantidad determinada de consultas ni una latencia concreta para todos los resolutores y fallos.

</details>

9. ¿Qué interpretación de la repetición de la prueba de Fortio informada con `-r 0.00001` es correcta?
   - A) La primera ejecución tuvo una tasa alta de errores
   - B) La resolución mínima de 1 ms de los segmentos predeterminados era demasiado gruesa para la comparación deseada; el informe repitió la prueba con una resolución de 10 µs, pero un único segmento no implica universalmente un p50 = 0.5 ms
   - C) Con la resolución predeterminada, fortio no calcula el p99.9
   - D) La primera ejecución se había hecho por error sin keepalive

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La resolución mínima de 1 ms de los segmentos predeterminados era demasiado gruesa para la comparación deseada; el informe repitió la prueba con una resolución de 10 µs, pero un único segmento no implica universalmente un p50 = 0.5 ms**

**Explicación:**
En Fortio 1.69.5, `-r` se expresa en segundos: 0.001 equivale a 1 ms y 0.00001 equivale a 10 µs en los segmentos más pequeños. Los segmentos más grandes pueden tener un rango más amplio. Los percentiles se interpolan dentro de los límites de los segmentos, y los valores mínimo y máximo observados afectan al primer y al último segmento. Por lo tanto, la afirmación original «todas las respuestas inferiores a 1 ms implican p50 = 0.5 ms» era incorrecta. Las medianas con keepalive de 0.259–0.704 ms son inferiores a 1 ms, pero algunas colas y medianas de conexiones nuevas superan 1 ms. Conserve el historial de repeticiones de la prueba, los promedios, los histogramas completos y los recuentos de errores del informe, en vez de calificar la interpolación de intrínsecamente carente de sentido.

</details>

10. ¿Por qué el benchmark histórico de la aplicación omitió una comparación de Service/distribución del tráfico?
   - A) fortio no puede apuntar a un nombre DNS de Service
   - B) kube-proxy estaba en modo IPVS, por lo que no había ningún salto de iptables que medir
   - C) Según el informe, un webhook de admisión de LBC que fallaba rechazó las solicitudes de creación de Service del benchmark; las pruebas de la aplicación usaron direcciones IP de Pod sin eludirlo
   - D) Se midió, pero se omitió de las tablas porque coincidía con las cifras de Pod-IP

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Según el informe, un webhook de admisión de LBC que fallaba rechazó las solicitudes de creación de Service del benchmark; las pruebas de la aplicación usaron direcciones IP de Pod sin eludirlo**

**Explicación:**
El diagnóstico histórico informa de LBC v3.2.1, dos réplicas, 48 días en estado CrashLoopBackOff, 9,250 reinicios y `no matches for kind "ListenerSet" in version "gateway.networking.k8s.io/v1"`, seguido de un tiempo de espera de sincronización de caché después de unos 2m18s. Estos son detalles del incidente atribuidos al informe; esta auditoría no recuperó de forma independiente los registros sin procesar ni inspeccionó un clúster activo. Un webhook con `failurePolicy: Fail` rechaza las solicitudes que coinciden con sus reglas, selectores y condiciones; `namespaceSelector: {}` por sí solo no demuestra que se intercepten todas las solicitudes CREATE de Service. El benchmark de la aplicación omitió los Services, mientras que el DNS utilizó el `kube-dns` preexistente. `PreferClose` es ahora el alias obsoleto de `PreferSameZone`; aquí no se probó ninguno de los dos. Tampoco se recopilaron contadores de ENA ni se realizaron repeticiones independientes.

</details>

---

[Volver a los materiales de aprendizaje](../../networking/06-pod-network-benchmark.md) | [Volver a la página principal de redes](../../networking/README.md)
