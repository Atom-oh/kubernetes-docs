# Guía de selección entre Sidecar y modo Ambient (resultados de pruebas en EKS 1.36)

> **Versiones de prueba declaradas**: Istio 1.30.2 / EKS 1.36.2 / Fortio 1.69.4
> **Fecha del informe original**: 21 de agosto de 2026 · **Revisión del contenido**: 11 de septiembre de 2026

Este documento conserva las mediciones declaradas de mTLS, NetworkPolicy, latencia y despliegue. No se adjuntaron los archivos sin procesar completos ni los scripts exactos de ejecución, y esta revisión no volvió a crear los clústeres de AWS. Las comprobaciones de configuración y aritmética no constituyen una replicación independiente de estos resultados.

El apéndice ahora es una **ilustración de laboratorio revisada** que corrige defectos concretos de los scripts y la configuración. No debe describirse como la fuente exacta de las cifras históricas. Conserve las versiones reales del software, los digests de las imágenes, las políticas y los artefactos junto con cualquier medición nueva; no vuelva a etiquetar estos resultados como Istio 1.31 ni como otra versión.

Prueba directa en AWS: [Istio sidecar vs. ambient on EKS: latency, proxy CPU, rollout failures and L7 policy pitfalls](https://blog.atomai.click/istio-on-eks/) (en coreano) se midió por separado de este informe, en EKS 1.36 e Istio 1.31.2.

## Resumen de la decisión

| Requisito | Sidecar | Ambient (L4, sin waypoint) | Ambient (L7, con waypoint) | Cilium |
|---|---|---|---|---|
| mTLS | Se informa que las comprobaciones STRICT pasaron | Se informa que las comprobaciones STRICT pasaron | Se informa que las comprobaciones STRICT pasaron | No se midió; la autenticación mutua de identidades y WireGuard/IPsec habilitados por separado no se controlan con un único interruptor equivalente a STRICT |
| NetworkPolicy | Funcionó la regla probada para el puerto de la aplicación | El flujo probado también necesitó TCP 15008 | El flujo probado también necesitó TCP 15008 | No se midió; Cilium aplica Kubernetes NetworkPolicy estándar y las extensiones CiliumNetworkPolicy/de ámbito de clúster |
| P50 declarado por encima de la línea base |+1.29 ms|+0.04 ms|+1.86 ms|No se midió|
| Despliegue sin ajustes |324 HTTP 503 +2 errores no HTTP /60,000|0 HTTP 503 +195 errores no HTTP /60,000|1,528 HTTP 503 +84 errores no HTTP /59,913|No se midió|
| Despliegue reforzado |0 errores observados /60,000|0 errores observados /60,000|648 HTTP 503 /60,000|No se midió|

Ambient L4 presentó una pequeña diferencia observada en P50 y menos respuestas no satisfactorias que el modo sidecar sin ajustes en este informe. Tanto sidecar como Ambient L4 registraron cero errores en las muestras reforzadas. Un recuento de cero HTTP 503 no equivale por sí solo a cero tiempo de inactividad, y la fracción de errores observada en el waypoint no establece una tasa de fallos intrínseca ni demuestra que la reutilización de IP sea su causa.

Elija primero las funciones requeridas y después valide los errores totales, la latencia, la identidad y las operaciones con respecto al presupuesto de la carga de trabajo. La columna de Cilium describe únicamente capacidades documentadas; Cilium no se implementó en este ciclo de pruebas.

## 1. mTLS: resultados de las pruebas (EKS 1.36.2, Istio 1.30.2)

El informe original menciona un clúster dedicado `mesh-isolated-test`, su propia VPC, nodos Amazon Linux 2023 arm 64 m 7g.xlarge y PeerAuthentication con ámbito de namespace en modo STRICT en los tres namespaces de la malla. Se informó que las versiones de Kubernetes del plano de control y de los nodos de trabajo eran la 1.36.2.

Los intentos registrados de acceder mediante texto sin cifrar a las IP de los Pod fallaron:

```text
plaintext-client -> sidecar echo pod:8080  => connection reset
plaintext-client -> ambient-L4 echo:8080  => EOF
plaintext-client -> ambient-L7 echo:8080  => EOF
```

Las llamadas registradas en la malla a los Service devolvieron HTTP 200 en los tres modos. Las cabeceras de respuesta relacionadas con Envoy diferían, pero la presencia o ausencia de una cabecera no demuestra el cifrado ni que se haya seguido toda la ruta del proxy.

Los comandos de certificados inspeccionaron proxies que tenían o solicitaban certificados. Un proxy no es la entidad emisora de certificados:

| Carga de trabajo | Proxy inspeccionado | ID SPIFFE | CA raíz |
|---|---|---|---|
| echo de ambient-L4 | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l4/sa/default` | compartida |
| echo de ambient-L7 | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l7/sa/default` | compartida |
| echo de sidecar | istio-proxy | `spiffe://cluster.local/ns/mesh-test-sidecar/sa/default` | compartida |


Los ID mostrados son **identidades de namespace/ServiceAccount**. Los Pod de echo y de cliente que usan la misma ServiceAccount predeterminada comparten esa identidad; no son ID SPIFFE únicos por Pod. Istiod o la CA configurada proporciona los certificados de las cargas de trabajo.

Los casos negativos y positivos declarados concuerdan con la aplicación de STRICT para esos flujos. No demuestran que estén cubiertas todas las rutas, protocolos, fuentes o vías de evasión del clúster. Ambient utiliza la ruta de captura del espacio de nombres de red de Istio CNI y HBONE en TCP 15008; el modo sidecar utiliza el proxy de la carga de trabajo. Consulte la [guía de mTLS](../security/01-mtls.md) para conocer los límites de aplicación.

## 2. NetworkPolicy: resultados de las pruebas

El informe utilizó la aplicación de políticas de red de VPC CNI e identificó el agente como `v1.3.5-eksbuild.3`. No archiva la configuración/versión completa del complemento, los endpoints de las políticas ni pruebas del estado de los nodos. Conserve la versión declarada en los resultados históricos.

**Prueba registrada del puerto de entrada, después de que el autor declarara haber confirmado la aplicación de la política:**

| Modo | Resultado |
|---|---|
| sidecar | ✅ 200 OK (sin verse afectado) |
| ambient-L4 | ❌ bloqueado (`i/o timeout`) |
| ambient-L7 | ❌ bloqueado (`i/o timeout`) |


**Resultado registrado después de permitir 8080 y HBONE15008:**

| Modo | Resultado |
|---|---|
| ambient-L4 | ✅ 200 OK (restablecido) |
| ambient-L7 | ✅ 200 OK (restablecido) |


Estos resultados muestran la importancia de HBONE para la ruta probada. No significan que todas las políticas existentes funcionen sin cambios con sidecar ni que permitir 15008 constituya una política ambient completa de privilegio mínimo. Importan los selectores de origen, las rutas del waypoint, el egreso de DNS/plano de control y la implementación de CNI. La política de red ve el puerto del túnel; use una política adecuada de identidad/puerto para el tráfico que circula dentro de él.

El autor informó que recrear los Pod después de habilitar la aplicación hizo que un control negativo surtiera efecto. Esa es una observación para la configuración declarada, no una prueba de que todos los agentes actuales solo puedan asociarse durante CNI ADD ni de que las políticas no se apliquen retroactivamente de forma universal. Verifique la reconciliación y la aplicación real antes de medir. La documentación actual de AWS distingue el inicio estándar, que permite el tráfico hasta que se configura la política, del inicio estricto, que necesita permisos explícitos para las dependencias requeridas.

La documentación actual de AWS admite los Pod administrados por controladores, incluidos Deployments, StatefulSets, DaemonSets y Jobs; los Pod independientes tienen limitaciones adicionales. Cilium admite por separado NetworkPolicy estándar y sus propios CRD de políticas. No debe inferirse ninguno de esos comportamientos a partir de un resultado obtenido con otra implementación.

## 3. Latencia: resultados de las pruebas (T5)

El informe describe una prueba Fortio en estado estable con 200 QPS solicitadas durante 60 segundos y 16 conexiones, con 12,000 solicitudes satisfactorias por caso en el mismo clúster Graviton:

| Caso | P50 | P75 | P90 | P99 | P99.9 |
|---|---|---|---|---|---|
| no-mesh (línea base) | 0.82ms | 1.33ms | 1.73ms | 1.97ms | 2.00ms |
| sidecar | 2.11ms | 2.60ms | 2.89ms | 3.91ms | 8.00ms |
| ambient-L4 (sin waypoint) | 0.86ms | 1.34ms | 1.74ms | 1.98ms | 2.93ms |
| ambient-L7 (con waypoint) | 2.68ms | 3.06ms | 3.63ms | 3.98ms | 7.67ms |


Las diferencias de P50 declaradas son 1.29 ms para sidecar, 0.04 ms para Ambient L4 y 1.86 ms para Ambient L7. Esas restas son correctas. Antes de considerar insignificante una diferencia pequeña o aplicarla a un presupuesto de trading/SLO, hacen falta la variación entre ejecuciones repetidas, los detalles de los recursos y la ubicación, y el JSON real de los resultados.

El apéndice usa un comando de Fortio basado en la duración. QPS solicitadas × duración representa el trabajo nominal ofrecido, no garantiza un recuento exacto de llamadas; use DurationHistogram.Count/RetCodes registrados para cada ejecución. No actualice las etiquetas de las versiones históricas sin volver a ejecutar y conservar el experimento.


## 4. Despliegue sin tiempo de inactividad: resultados de la prueba 503 (hallazgo principal)

### Antecedentes

La terminación de Pod, la propagación de endpoints, el drenaje de la aplicación/proxy, los pools de conexiones y los tiempos de espera pueden afectar a los fallos del despliegue. La atribución original a una condición de carrera por reutilización de IP de destino y a la falta de una notificación de ztunnel es una **hipótesis**, no una causa establecida por los recuentos mostrados. Confírmela con los indicadores de respuesta del proxy, los hosts ascendentes reales, las cronologías de endpoints/UID de Pod y las pruebas de conexión antes de atribuir el resultado a un único mecanismo.

El informe usó seis réplicas de echo y un cliente Fortio en cada namespace de la malla, solicitó 100 QPS durante 600 segundos y reinició repetidamente el Deployment de destino. Se pretendía que los manifiestos de la aplicación coincidieran; los recursos de proxy inyectados/compartidos y la exposición real durante el despliegue seguían siendo distintos según el modo.

### Resultados

| Modo | Ciclos de despliegue | Solicitudes | Recuento de 503 | Tasa de 503 | Resultados no HTTP (-1) | Sockets usados |
|---|---|---|---|---|---|---|
| sidecar | 42 | 60,000 | 324 | **0.5%** | 2 (0.0%) | 350 |
| ambient-L4 (sin waypoint) | 64 | 60,000 | **0** | **0%** | 195 (0.3%) | 1,652 |
| ambient-L7 (con waypoint) | 65 | 59,913 | 1,528 | **2.6%** | 84 (0.1%) | 2,486 |


El artículo original también proporcionó este resumen anotado, no los artefactos completos legibles por máquina:

<details>
<summary>Recuentos registrados (anotaciones interpretativas corregidas)</summary>

```text
[sidecar]      42 rollouts, Sockets used: 350 (client concurrency: 16)
  Code 200 : 59674 (99.5 %)
  Code 503 : 324 (0.5 %)
  Code  -1 : 2   (0.0 %)

[ambient-L4]   64 rollouts, Sockets used: 1652
  Code 200 : 59805 (99.7 %)
  Code  -1 : 195 (0.3 %)   <- no HTTP response recorded; not a 503

[ambient-L7]   65 rollouts, Sockets used: 2486
  Code 200 : 58301 (97.3 %)
  Code 503 : 1528 (2.6 %)
  Code  -1 : 84  (0.1 %)
  (59,913 counted calls; nominal offered calls: 60,000; avg latency 50.4ms vs. ~2-3ms for the other two modes)

```

</details>

Interprete los valores teniendo en cuenta estas limitaciones:

1. Las fracciones HTTP 503 calculadas a partir de las llamadas contabilizadas son 324/60,000 =0.54% y 1,528/59,913 ≈2.55%; su proporción es de aproximadamente 4.72. El redondeo original de 0.5%/2.6% y la expresión «unas 5 veces» describen esta muestra, no un multiplicador intrínseco del producto.
2. Ambient L4 tuvo 195 fallos no HTTP, por lo que cero HTTP 503 no equivale a cero fallos. Fortio -1 incluye resultados no HTTP; para conocer la causa específica —restablecimiento, EOF o tiempo de espera— hacen falta los errores subyacentes.
3. La diferencia de 87 llamadas respecto de las 60,000 nominales no demuestra que 87 solicitudes iniciadas nunca se completaran. Una ejecución en modo temporal puede contabilizar menos llamadas. Conserve el valor declarado de 59,913 y la latencia media de 50.4 ms sin inventar el estado de las solicitudes faltantes.
4. SocketCount de Fortio describe los sockets del cliente. No mide directamente el pool ascendente del waypoint. Dieciséis sockets coincidirían con la concurrencia configurada del cliente bajo reutilización sostenida, pero no prueban que todas las conexiones ascendentes estuvieran sanas.
5. Los recuentos de despliegues completados fueron 42/64/65; Ambient L7, no L4, tuvo el recuento más alto. La exposición desigual durante el despliegue y la falta de artefactos de recursos/cronologías limitan la comparación causal.

### Seguimiento: después del refuerzo del apagado ordenado

El informe original aplicó a todos los modos una espera de preStop de 10 segundos y un periodo de gracia de terminación del Pod de 40 segundos. Sidecar también recibió EXIT_ON_ZERO_ACTIVE_CONNECTIONS=true y terminationDrainDuration 30s:

| Modo | Ciclos de despliegue | Código 200 | Código 503 | Código -1 | Sockets usados | Latencia media |
|---|---|---|---|---|---|---|
| sidecar (reforzado) | 42 | 60,000 (100%) | **0** | **0** | 16 | 2.630ms |
| ambient-L4 (reforzado) | 38 | 60,000 (100%) | **0** | **0** | 395 | 1.189ms |
| ambient-L7 (reforzado) | 45 | 59,352 (98.9%) | 648 (1.1%) | **0** | 678 | 3.843ms |


| Modo | Tasa de errores de línea base | Tasa de errores reforzada | Cambio |
|---|---|---|---|
| sidecar | 0.5% 503 + 0% TCP | 0% 503 + 0% TCP | **0 HTTP 503 observados en esta muestra** |
| ambient-L4 | 0% 503 + 0.3% TCP | 0% 503 + 0% TCP | **0 errores no HTTP observados en esta muestra** |
| ambient-L7 | 2.6% 503 + 0.1% TCP | 1.1% 503 + 0% TCP | Tasa de 503 reducida a más de la mitad |


Estas son observaciones de las muestras especificadas. Sidecar modificó **dos factores**, por lo que el resultado no puede atribuirse únicamente a preStop. También difieren los recuentos de despliegues reforzados: 42/38/45. El ajuste del apagado de la carga de trabajo mejoró los resultados declarados, pero no demuestra que los errores restantes del waypoint compartan una misma causa ni que los otros dos modos vayan a tener siempre cero errores.

El periodo de gracia incluye preStop y la terminación del contenedor. Una espera de diez segundos da tiempo, pero no confirma que se haya propagado la actualización de todos los endpoints. En el código publicado de la versión 1.30.2, EXIT_ON_ZERO_ACTIVE_CONNECTIONS espera primero el periodo mínimo de drenaje configurado y luego consulta cada segundo las estadísticas de conexiones del listener descendente. Esa rama no usa el temporizador ordinario terminationDrainDuration; los límites de terminación de Kubernetes y los errores de observación siguen siendo importantes. No lo describa como una salida inmediata ni como un máximo incondicional de 30 segundos.

### El riesgo de usar reintentos como mitigación: resultados de las pruebas (T2)

El informe original describe un servicio de pedidos con seis réplicas, un recolector y un cliente, con una configuración de 20 solicitudes/s, ejecuciones de 300 segundos y una política VirtualService con tres reintentos y un tiempo de espera de dos segundos por intento. Se conservan los siguientes valores como **declarados, no reproducidos de forma independiente**:

| Modo | Ciclos de despliegue | Solicitudes enviadas | Fallos visibles para el cliente, según lo declarado | Informes duplicados (según lo declarado) |
|---|---|---|---|---|
| sidecar (reintento de VirtualService) | 11 | 9,135 | 15 (0.16%) | **0** |
| ambient-L7 (reintento de waypoint) | 12 | 7,229 | 21 (0.29%) | **0** |


El apéndice original no permite sustentar estas interpretaciones:

- Su único cliente secuencial se ejecutaba indefinidamente, nunca imprimía estadísticas y solo incrementaba el contador de envíos si había éxito. Con un límite de 20 iteraciones/s, una ejecución de 300 segundos no puede dar cuenta de 9,135 ni 7,229 iteraciones; el retraso de 0.1 segundos del servidor limita aún más la tasa alcanzada.
- Un tiempo de espera del cliente de tres segundos puede vencer antes de que terminen los intentos nominales: el original más tres reintentos de dos segundos. Un fallo final no demuestra que se agotaran todos los reintentos.
- Los errores de informe del recolector se descartaban mientras el servidor de pedidos devolvía 201. El restablecimiento del contador coincidió con un cliente que ya estaba en ejecución, y los manifiestos de ambient copiados seguían apuntando a los Service del namespace de sidecar.
- X-Request-Id es un identificador de proxy/trazado, no necesariamente un ID inmutable de una orden de negocio. Un recuento de cero informes duplicados con observación incompleta no demuestra que no se ejecutaran repetidamente las operaciones de negocio.
- Las bajas tasas finales de fallos no demuestran que se activaran los reintentos. El informe no incluyó las rutas efectivas, los contadores de reintentos ni las entregas reales.

El apéndice revisado hace que el controlador tenga límites y sea observable, usa un identificador de negocio separado y trata los fallos del observador como un resultado desconocido/de error. No corrige la procedencia de las cifras antiguas. Su recolector en memoria no es un registro duradero de transacciones ni una implementación de idempotencia.

### Separar los fallos sin reintentos de los que estos ocultan

La selección del plano de datos para mTLS y la política de reintentos HTTP son decisiones independientes. Envoy de sidecar y Envoy del waypoint pueden reintentar solicitudes HTTP en L7; ztunnel es un [proxy L4](https://istio.io/latest/docs/ambient/architecture/data-plane/) y no puede interpretar HTTP 503 ni volver a enviar una solicitud HTTP.

Para contar con una línea base justa, establezca explícitamente attempts:0 en las rutas de escritura como POST/PUT/PATCH/DELETE y mida por separado lo siguiente:

- Errores HTTP y fallos no HTTP antes de los reintentos.
- Contadores Envoy upstream_rq_retry y upstream_rq_retry_success del proxy/clúster pertinente.
- Recuentos de entregas ascendentes/registros del observador, incluidas las solicitudes originales.
- Éxito/fallo final del cliente y contabilización completa del cliente.
- ID estables repetidos de órdenes de negocio, fallos del observador y reinicios del observador.

| Plano de datos | Significado de mTLS/cifrado | Ubicación del reintento L7 | Uso recomendado |
|---|---|---|---|
| Istio sidecar | mTLS con certificado SPIFFE de la carga de trabajo | Envoy por Pod | Línea base conservadora para rutas críticas no idempotentes |
| Istio ambient L4 | mTLS de carga de trabajo mediante HBONE entre ztunnel | Ninguna | Primer candidato cuando solo se requieren mTLS de Istio y política L4 |
| Istio ambient L7 | HBONE más Envoy del waypoint | Waypoint compartido | Añadir solo a los Service que requieran enrutamiento HTTP o política L7 |
| Cilium fuera de banda + WireGuard/IPsec | La autenticación mutua de identidades y el cifrado del transporte, como WireGuard/IPsec, se seleccionan por separado | Ninguna en la capa de cifrado L3/L4 | Planos de datos Cilium existentes que necesiten política de identidad y cifrado de red |


La entrada de Cilium se refiere a su capa de autenticación/cifrado L3/L4; no significa que Cilium carezca de funciones opcionales de proxy L7. Aquí no se midió su rendimiento ni su comportamiento durante el despliegue.

Cilium 1.20.1 también ofrece un [cifrado transparente ztunnel beta](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst) independiente, que se selecciona con `encryption.type: ztunnel`. Proporciona mTLS de cargas de trabajo TCP con inscripción de namespaces; ambos extremos deben estar inscritos. Excluye ClusterMesh y los Pod que usan la red del host, y la guía publicada advierte que las políticas L4 ordinarias no funcionan en esta ruta, salvo cuando apuntan al puerto HBONE 15008. Se trata de una opción de despliegue distinta, con sus propios requisitos de CA/inicialización.

El ztunnel beta no formó parte de las mediciones declaradas en este capítulo.

> **Regla operativa:** si mTLS es el único requisito, valide primero Ambient L4 y añada waypoints solo a los Service que necesiten política L7 o enrutamiento HTTP este-oeste. Mantenga sidecar como línea base para rutas críticas no idempotentes cuando los errores totales de ambient, medidos con los reintentos de escritura deshabilitados, superen el presupuesto de errores de la carga de trabajo. Los reintentos de la aplicación y la idempotencia también requieren controles independientes.

### Nota sobre el aislamiento de las pruebas

El autor original informó de interferencias/desaparición de recursos en un clúster compartido y de un cambio del contexto actual de la estación de trabajo durante un intento inicial de usar un clúster dedicado. No se adjunta ningún archivo forense, así que esos informes no identifican una causa de eliminación ni establecen que haya un defecto de Istio.

El requisito útil es el aislamiento explícito: un clúster de pruebas controlado, comprobaciones específicas de kubeconfig/contexto/servidor, inventario completo de recursos y conservación de artefactos. El apéndice anterior omitía las comprobaciones de contexto descritas en su narrativa. El procedimiento revisado las hace explícitas. Los namespaces por sí solos no garantizan condiciones independientes de CPU/red o del plano de control.

## 5. Recomendación: enfoque por niveles

Los niveles de carga de trabajo son etiquetas de planificación, no garantías de seguridad:

| Requisito de la carga de trabajo | Candidato | Validación necesaria |
|---|---|---|
| Solo mTLS y política L4 | Primero Ambient L4; conservar una línea base sidecar probada cuando corresponda | Identidad real, aplicación de NetworkPolicy/puerto interno, fallos totales y latencia |
| Enrutamiento HTTP o autorización L7 | El waypoint, sidecar del cliente o gateway adecuado | Asociación correcta de políticas, configuración efectiva y presupuesto de errores de la carga de trabajo |
| Órdenes críticas no idempotentes | Cualquier plano de datos seleccionado con una política explícita de reintentos de escritura y controles de corrección del lado del servidor | ID de negocio estables, idempotencia/transacciones duraderas, pruebas de pérdida de respuesta y recuperación |
| API de lectura, notificaciones y procesos por lotes | Elegir según la semántica real y las funciones necesarias | Las notificaciones y los procesos por lotes pueden tener efectos secundarios; incluso las lecturas que admiten reintentos pueden amplificar la carga |

La coexistencia declarada de tres namespaces de malla es útil, pero no demuestra que todas las implementaciones mixtas, cargas de trabajo o combinaciones de políticas sean seguras.

### Limitaciones de L4 solamente: ¿puedo seguir haciendo despliegues canary?

ztunnel no proporciona enrutamiento por cabecera/ruta HTTP para cada solicitud, duplicación de tráfico ni reintentos HTTP. Un gateway de ingreso **administrado por Istio** puede tomar decisiones de enrutamiento L7 antes de reenviar el tráfico a backends ambient. Gateway API es una API, no necesariamente un Deployment de Envoy: el comportamiento depende de GatewayClass/controlador.

Istio VirtualService puede seleccionar subconjuntos de DestinationRule; los backendRefs de HTTPRoute estándar normalmente seleccionan Service. No los describa como si fueran la misma API de subconjuntos.

Para enrutar solicitudes HTTP este-oeste, la decisión L7 debe tomarse en la ruta real del cliente/gateway/waypoint. Añadir un sidecar solo al destino B no hace que un cliente Ambient L4 elija B-v 1/B-v 2 mediante una política HTTP de salida. Use el waypoint de B, un proxy adecuado del lado del cliente u otro salto L7 diseñado explícitamente. La distribución a nivel de conexión L4 y las estrategias de despliegue basadas en réplicas son distintas de la división HTTP por solicitud.

Revise los requisitos reales de funciones, el comportamiento de CNI/políticas, los reintentos de escritura y las mediciones propias de la carga de trabajo. La siguiente ilustración de laboratorio recopila pruebas nuevas; no puede establecer retroactivamente los hechos que faltan en el informe original.


## Apéndice: reproducción de estas pruebas

Este es un procedimiento revisado para un seguimiento controlado, no una garantía de que copiarlo y pegarlo reproduzca los resultados originales. Las comprobaciones locales abarcan la sintaxis, la generación de configuración y el comportamiento del cliente/observador Python. La planificación de los Pod en el clúster, la asociación de políticas de la malla, la aplicación de CNI y la integridad de las mediciones siguen requiriendo validación en el laboratorio real.

### A. Aprovisionamiento del clúster (eksctl)

Lo siguiente es el **archivo de entrada archivado** que describe el informe original. Explica las opciones de nodos/red; esta auditoría no lo ejecutó:

<details>
<summary>eksctl-cluster.yaml registrado</summary>

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: mesh-isolated-test
  region: ap-northeast-2
  version: '1.36'
  tags:
    purpose: istio-sidecar-vs-ambient-retest
    ephemeral: 'true'
availabilityZones:
- ap-northeast-2a
- ap-northeast-2c
vpc:
  nat:
    gateway: Disable
managedNodeGroups:
- name: mesh-test-ng-arm64
  instanceType: m7g.xlarge
  amiFamily: AmazonLinux2023
  desiredCapacity: 3
  minSize: 3
  maxSize: 3
  volumeSize: 40
  privateNetworking: false
  labels:
    role: istio-mesh-test
  tags:
    ephemeral: 'true'
addons:
- name: vpc-cni
- name: coredns
- name: kube-proxy
- name: eks-pod-identity-agent
```

</details>

Una versión secundaria de Kubernetes, complementos sin fijar y la selección actual de AMI no recrean exactamente el parche original del plano de control, la imagen de los nodos ni las versiones del agente. Una disposición de prueba con subred pública y sin NAT no es una recomendación para producción; los endpoints privados, IPv 6 o el egreso basado en NAT dependen de los requisitos reales de red.

Use un clúster de pruebas aprobado y aislado para el trabajo nuevo y registre su ARN/endpoint de API, las versiones de los nodos/AMI/kernel, la configuración de CNI/agente y el inventario de recursos. No active políticas que antes estaban inactivas ni reemplace CRD compartidos en un clúster no relacionado.

### B. Instalación de Istio (CRD de Gateway API + perfil ambient)

Establezca estas entradas a partir del registro del clúster previsto. Los helpers seleccionan explícitamente el kubeconfig/contexto y vuelven a comprobar la correspondencia con el servidor de API:

```bash
set -euo pipefail
: "${TEST_KUBECONFIG:?Set the dedicated kubeconfig file}"
: "${TEST_CONTEXT:?Set its explicit test context}"
: "${ISTIOCTL_BIN:?Set the path to the intended Istio 1.30.2 CLI}"
: "${EXPECTED_API_SERVER:?Set the approved API-server URL}"
: "${NS:?Select the test namespace}"
: "${RUN_DIR:?Set a new artifact directory for this run}"
case "$NS" in
  mesh-test-base|mesh-test-sidecar|mesh-test-ambient-l4|mesh-test-ambient-l7) ;;
  *) echo "Unexpected test namespace" >&2; exit 1 ;;
esac
check_mesh_context() {
  local actual
  actual=$(kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
    config view --minify -o jsonpath='{.clusters[0].cluster.server}') || return 1
  if [ "$actual" != "$EXPECTED_API_SERVER" ]; then
    echo "API-server mismatch; stopping" >&2
    return 1
  fi
}
kmesh() {
  check_mesh_context &&
    kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
imesh() {
  check_mesh_context &&
    "$ISTIOCTL_BIN" --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
check_mesh_context
mkdir -p "$RUN_DIR"
```

Esto evita depender del valor de contexto actual compartido; no protege contra todos los cambios simultáneos de clúster o credenciales. Mantenga controlado el archivo dedicado y conserve la identidad de clúster verificada.

La versión declarada era Istio 1.30.2. La afirmación de compatibilidad con Gateway API1.1.0 del apéndice original no estaba respaldada por un archivo del paquete instalado. Las dependencias/conformidad de la versión publicada 1.30.2 usan 1.5.1. Para los casos revisados de Gateway/HTTPRoute, use el paquete estándar correspondiente después de comprobar los demás controladores instalados; no considere la entrada más reciente del catálogo como prueba de compatibilidad.

```bash
# Only for a new dedicated lab needing this compatible bundle.
kmesh apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
imesh manifest generate -f ambient-overlay.yaml > "$RUN_DIR/istio-rendered.yaml"
# Review the render, existing ownership and installed version before installation.
imesh install -f ambient-overlay.yaml
```

Ambient L4 por sí solo no requiere un recurso waypoint. Este experimento incluye un caso L7, por lo que se necesitan recursos Gateway API compatibles antes de crear el waypoint. Use la CLI/versión de Istio prevista y la ruta de actualización admitida; no actualice en silencio una prueba histórica a una versión nueva.

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  profile: ambient
  values:
    cni:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
    ztunnel:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
  components:
    pilot:
      k8s:
        affinity:
          nodeAffinity:
            requiredDuringSchedulingIgnoredDuringExecution:
              nodeSelectorTerms:
              - matchExpressions:
                - key: kubernetes.io/arch
                  operator: In
                  values:
                  - arm64
```

La afinidad arm 64 de CNI, ztunnel e Istiod de esta superposición se comprobó con una renderización sin conexión nativa de 1.30.2. Una renderización no es una prueba de despliegue.

### C. Manifiestos de namespace y cargas de trabajo

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-base
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-sidecar
  labels:
    istio-injection: enabled
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l4
  labels:
    istio.io/dataplane-mode: ambient
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l7
  labels:
    istio.io/dataplane-mode: ambient
```

La siguiente plantilla de aplicación corresponde a un caso. Cambie cada metadata.namespace al caso seleccionado y aplique con `-n "$NS"` explícito para que un desajuste provoque un error. Mantenga equivalentes los ajustes de la aplicación, pero registre también las diferencias en la configuración del proxy compartida/inyectada.

<details>
<summary>Plantilla revisada de carga de trabajo de echo y Fortio</summary>

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
  labels:
    app: echo
spec:
  replicas: 6
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: echo
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        args:
        - server
        - -http-port
        - '8080'
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /fortio/
            port: 8080
          initialDelaySeconds: 2
          periodSeconds: 3
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  selector:
    app: echo
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fortio-client
  namespace: mesh-test-sidecar
  labels:
    app: fortio-client
spec:
  replicas: 1
  selector:
    matchLabels:
      app: fortio-client
  template:
    metadata:
      labels:
        app: fortio-client
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: fortio-client
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        command:
        - /usr/bin/fortio
        args:
        - server
        - -http-port
        - '8081'
        - -redirect-port
        - disabled
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
```

</details>

La nueva ilustración fija la versión declarada de Fortio a un digest de registro comprobado durante esta revisión y especifica los puertos HTTP explícitamente. El informe original no archivó el digest de la imagen ni todos los ajustes del protocolo; estas revisiones no demuestran que la ejecución anterior usara bytes idénticos. La imagen de Fortio está basada en scratch: use su binario, no presuponga que contiene utilidades como sh/curl/cat.

### D. mTLS: PeerAuthentication (§1)

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-sidecar
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l4
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l7
spec:
  mtls:
    mode: STRICT
```

Para el namespace L7:

```bash
imesh waypoint apply -n mesh-test-ambient-l7 --enroll-namespace --wait
kmesh -n mesh-test-ambient-l7 get gateways.gateway.networking.k8s.io -o yaml
```

Verifique la inyección/inscripción real de los Pod, los certificados y la ruta del tráfico del Service antes de generar carga. El rechazo de texto sin cifrar a una IP de Pod directa prueba la aplicación L4; no demuestra que todas las llamadas posibles pasen por un waypoint o una política L7.

### E. NetworkPolicy (§2)

Incorpore la activación de NetworkPolicy a través de su propietario en la configuración **existente y revisada** del complemento:

```json
{"enableNetworkPolicy":"true"}
```

Registre la versión real de CNI/agente y el modo de inicio estándar/estricto. No reemplace a ciegas otros ajustes del complemento con una actualización de un solo campo y OVERWRITE. Compruebe los endpoints de políticas generados y el tráfico de control negativo después de la reconciliación. Si la configuración instalada lo requiere, vuelva a crear los Pod de prueba previstos; la observación histórica no es una regla universal de falta de aplicación retroactiva.

```bash
kmesh -n "$NS" get policyendpoints.networking.k8s.aws
```

La prueba 1 y la prueba 2 son alternativas sucesivas para el mismo nombre de carga de trabajo/política seleccionada:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
```

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 15008
```

Aplique cada una en el namespace del caso seleccionado. Estas reglas de puerto, que deliberadamente no restringen el origen, son un experimento de conectividad, no un aislamiento completo de tenants. Otras políticas seleccionadas se combinan con ellas. Pruebe los requisitos reales de DNS, plano de control, origen y puerto interno/identidad; no dé por sentado que permitir un puerto de túnel conserva todos los límites de las políticas originales.


### F. Prueba de despliegue + 503 (T1, §4)

Para cada caso, comience con cargas de trabajo listas y un directorio de artefactos nuevo. El bucle acotado que sigue registra los intervalos del despliegue junto con los resultados reales de Fortio. Su inicio no constituye una barrera atómica con el generador de carga: use las marcas de tiempo para identificar el periodo de exposición coincidente, incluido un despliegue que termine después de que se detenga la carga.

```bash
# Run after loading the context helpers above. Requires GNU timeout.
DUR=600
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
kmesh -n "$NS" rollout status deployment/fortio-client --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
STOP_FILE="$RUN_DIR/stop-rollouts"
test ! -e "$STOP_FILE"
trap 'touch "$STOP_FILE"' EXIT INT TERM
(
  begin=$(date +%s)
  while [ $(( $(date +%s) - begin )) -lt "$DUR" ] && [ ! -e "$STOP_FILE" ]; do
    cycle_start=$(date +%s)
    kmesh --request-timeout=15s -n "$NS" rollout restart deployment/echo || exit 1
    kmesh --request-timeout=75s -n "$NS" rollout status deployment/echo \
      --timeout=60s || exit 1
    printf '%s,%s\n' "$cycle_start" "$(date +%s)" >> "$RUN_DIR/rollout-times.csv"
  done
) >"$RUN_DIR/rollouts.log" 2>&1 &
ROLLOUT_PID=$!

check_mesh_context
load_status=0
timeout --signal=TERM --kill-after=5s "$((DUR+30))s" \
  kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
  -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 100 -t "${DUR}s" -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio.json" 2>"$RUN_DIR/load.log" || load_status=$?
touch "$STOP_FILE"
rollout_status=0
wait "$ROLLOUT_PID" || rollout_status=$?
trap - EXIT INT TERM
if [ "$load_status" -ne 0 ] || [ "$rollout_status" -ne 0 ]; then
  echo "Invalid run: inspect load/rollout logs" >&2
  exit 1
fi
jq -e '.DurationHistogram.Count > 0 and (.RetCodes | type == "object")' \
  "$RUN_DIR/fortio.json" >/dev/null
```

Conserve el JSON de resultados, ambos registros stderr, los intervalos del despliegue, las cronologías de Pod/endpoints y la configuración del proxy. Un tiempo de espera agotado o un despliegue fallido invalida la ejecución; no trate silenciosamente una salida parcial como una muestra correcta. `SocketCount` mide los sockets del lado del cliente Fortio.

Para el seguimiento, incorpore el fragmento adecuado de abajo al Deployment de echo existente. Son **fragmentos de combinación estratégica**, no manifiestos autónomos de Deployment: el primero es el cambio común de la aplicación; el segundo también modifica los ajustes de apagado del proxy sidecar.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  template:
    metadata:
      annotations:
        proxy.istio.io/config: |
          terminationDrainDuration: 30s
          proxyMetadata:
            EXIT_ON_ZERO_ACTIVE_CONNECTIONS: "true"
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
```

Repita el experimento en un directorio de ejecución nuevo y etiquete los factores modificados. El hook de ciclo de vida sleep del kubelet se puede usar en la versión de Kubernetes declarada; compruebe por separado la compatibilidad de la función en clústeres más antiguos. El periodo de gracia del Pod incluye preStop. El sleep no confirma la convergencia de endpoints, y la ruta de salida exit-on-zero del proxy no garantiza un máximo de drenaje fijo de 30 segundos.

### G. Prueba de latencia (T5, §3)

Use cargas de trabajo estables, sin el bucle de despliegue:

```bash
# No rollout loop for this steady-state case.
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
kmesh -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 200 -t 60s -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio-latency.json" 2>"$RUN_DIR/latency.log"
jq '{Version, RequestedQPS, ActualQPS, ActualDuration,
     count: .DurationHistogram.Count, RetCodes, SocketCount}' \
  "$RUN_DIR/fortio-latency.json"
```

Informe los recuentos reales, las QPS alcanzadas, los códigos de error, todos los percentiles requeridos y la variación entre ejecuciones. Solicitar 200 QPS durante 60 segundos es un ajuste de carga, no una prueba de que se hayan hecho exactamente 12,000 llamadas satisfactorias.

### H. Observación de ejecuciones duplicadas (T2, §4)

El siguiente arnés de pruebas revisado sustituye al cliente sin límites y a los fallos silenciosos del observador del original. Registra un `Idempotency-Key` estable para cada orden lógica del cliente; no se usan cabeceras de trazado Envoy como identificador de negocio. Intencionalmente **no deduplica** órdenes ni implementa una transacción de negocio duradera.

Guarde el ConfigMap como t 2-configmap.yaml:

<details>
<summary>Cliente acotado, servidor de pedidos y observador en memoria</summary>

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: t2-scripts
  namespace: mesh-test-sidecar
data:
  order_server.py: |
    import http.server
    import os
    import time
    import urllib.error
    import urllib.request

    COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "http://collector:9090/record")


    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/order":
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            command_id = self.headers.get("Idempotency-Key", "").strip()
            if not command_id:
                self.send_response(400)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            time.sleep(0.1)  # Processing delay before the observer record, not a post-commit delay.
            try:
                request = urllib.request.Request(
                    COLLECTOR_URL, data=command_id.encode(), method="POST"
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    response.read()
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                # The record may have committed before an ambiguous transport failure.
                print(f"observer outcome unknown for {command_id}: {error}", flush=True)
                self.send_response(503)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(201)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, fmt, *args):
            pass


    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 8080), Handler).serve_forever()
  collector.py: |
    import http.server, json, threading

    lock = threading.Lock()
    counts = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/record":
                self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
            length = int(self.headers.get("Content-Length", 0))
            rid = self.rfile.read(length).decode().strip()
            with lock:
                counts[rid] = counts.get(rid, 0) + 1
            self.send_response(200); self.send_header("Content-Length","0"); self.end_headers()

        def do_GET(self):
            with lock:
                total = len(counts)
                deliveries = sum(counts.values())
                dupes = {k: v for k, v in counts.items() if v > 1}
            if self.path == "/dupes":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes), "dupes": dupes}).encode()
            elif self.path == "/stats":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes)}).encode()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 9090), Handler).serve_forever()
  client.py: |
    import json
    import math
    import os
    import time
    import urllib.error
    import urllib.request
    import uuid


    def run():
        target = os.environ.get("TARGET_URL", "http://order:8080/order")
        rps = float(os.environ.get("RPS", "20"))
        duration = float(os.environ.get("DURATION_SECONDS", "300"))
        timeout = float(os.environ.get("TIMEOUT_SECONDS", "12"))
        if not all(math.isfinite(value) and value > 0 for value in (rps, duration, timeout)):
            raise ValueError("RPS, DURATION_SECONDS and TIMEOUT_SECONDS must be finite and positive")
        interval = 1.0 / rps
        attempted = succeeded = failed = 0
        start = time.monotonic()
        deadline = start + duration
        while time.monotonic() < deadline:
            tick = time.monotonic()
            command_id = str(uuid.uuid4())
            attempted += 1
            request = urllib.request.Request(
                target, data=b"{}", method="POST", headers={"Idempotency-Key": command_id}
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    response.read()
                    if 200 <= response.status < 300:
                        succeeded += 1
                    else:
                        failed += 1
            except urllib.error.HTTPError as error:
                error.close()
                failed += 1
            except (urllib.error.URLError, TimeoutError, OSError):
                failed += 1
            pause = min(interval - (time.monotonic() - tick), deadline - time.monotonic())
            if pause > 0:
                time.sleep(pause)
        elapsed = time.monotonic() - start
        return {
            "attempted": attempted,
            "succeeded": succeeded,
            "failed": failed,
            "requested_rps_cap": rps,
            "elapsed_seconds": elapsed,
            "achieved_rps": attempted / elapsed if elapsed else 0,
        }


    if __name__ == "__main__":
        print(json.dumps(run()), flush=True)
```

</details>

El retraso de 0.1 segundos del servidor de pedidos ocurre **antes** del registro en el observador, así que no prueba la pérdida de respuesta posterior a la confirmación de una transacción. Un tiempo de espera/error del recolector devuelve 503 y deja un resultado desconocido: el observador podría haber registrado el dato antes de perderse su respuesta. Un éxito del cliente significa que el observador confirmó la recepción en este modelo de prueba, no que se haya demostrado una ejecución empresarial real exactamente una vez.

Guarde los primeros cuatro recursos siguientes como t 2-servers.yaml y el Job final como order-client-job.yaml. Use un recolector nuevo, sin clientes anteriores, para cada caso y cambie metadata.namespace de forma coherente en todas partes. Los nombres cortos de Service mantienen las llamadas dentro del namespace seleccionado.

<details>
<summary>Deployments de collector/order, Service y Job acotado del cliente</summary>

```yaml
apiVersion: v1
kind: Service
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  selector:
    app: collector
  ports:
  - port: 9090
    targetPort: 9090
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  replicas: 1
  selector:
    matchLabels:
      app: collector
  template:
    metadata:
      labels:
        app: collector
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: collector
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/collector.py
        ports:
        - containerPort: 9090
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 9090
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: v1
kind: Service
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  selector:
    app: order
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order
  template:
    metadata:
      labels:
        app: order
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: order
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/order_server.py
        env:
        - name: COLLECTOR_URL
          value: http://collector:9090/record
        ports:
        - containerPort: 8080
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 8080
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: batch/v1
kind: Job
metadata:
  generateName: order-client-
  namespace: mesh-test-sidecar
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 360
  template:
    metadata:
      labels:
        app: order-client
      annotations:
        sidecar.istio.io/nativeSidecar: 'true'
    spec:
      restartPolicy: Never
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
      containers:
      - name: order-client
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/client.py
        env:
        - name: TARGET_URL
          value: http://order:8080/order
        - name: RPS
          value: '20'
        - name: DURATION_SECONDS
          value: '300'
        - name: TIMEOUT_SECONDS
          value: '12'
        volumeMounts:
        - name: scripts
          mountPath: /scripts
          readOnly: true
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
```

</details>

El Job no tiene reintentos automáticos y usa la anotación native-sidecar para que la inyección de sidecar seleccionada no impida que el Job termine. Esa anotación no inscribe un Pod ambient ni habilita por sí misma la inyección de sidecar. Verifique el Pod real del Job y la inscripción del namespace. Las plantillas revisadas añaden comprobaciones de disponibilidad TCP y fijan la imagen de Python a un digest de registro verificado durante la revisión; el informe anterior no archivó ese digest. El comportamiento local de Python se probó con la biblioteca estándar de Python 3.9 del host; esta revisión no ejecutó el contenedor Python 3.12 ni desplegó estos recursos.

El cliente es **secuencial**: RPS20 limita los nuevos intentos, pero no garantiza una tasa constante de 20 QPS en circuito abierto. El retraso de 0.1 segundos del servicio y los fallos reducen el rendimiento alcanzado. DURATION_SECONDS limita el inicio de nuevas solicitudes; la última solicitud puede prolongar el tiempo transcurrido hasta alcanzar su tiempo de espera. El JSON final incluye attempted/succeeded/failed y achieved_rps, con attempted = succeeded + failed.

Empiece con rutas explícitas sin reintentos para la orden y la escritura del observador **juntas** en order-no-retry.yaml:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 0
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: collector-observer-no-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - collector
  http:
  - name: observer-record
    match:
    - method:
        exact: POST
      uri:
        exact: /record
    route:
    - destination:
        host: collector
        port:
          number: 9090
    timeout: 10s
    retries:
      attempts: 0
```

Para un experimento de reintentos deliberadamente inseguro **y solo aislado**, sustituya la política de order por el order-retry-experiment.yaml que aparece a continuación. Mantenga la política del recolector sin reintentos. El experimento pretende revelar posibles entregas repetidas; no es una recomendación de reintentar escrituras en producción.

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 3
      perTryTimeout: 2s
      retryOn: 503,reset,connect-failure
```

Tres reintentos permiten hasta cuatro intentos. El ajuste de dos segundos por intento y el tiempo de espera de diez segundos de la ruta interactúan con el tiempo de conexión/inicialización; el tiempo de espera de doce segundos del cliente proporciona una ventana de observación mayor, pero no demuestra que se hayan hecho todos los intentos. Capture la configuración real del proxy y los contadores de reintentos.

En la línea de Istio 1.30 declarada, VirtualService con ambient es una función Alpha, y no se admite mezclarla con la configuración de tráfico de Gateway API. No instale un HTTPRoute que compita en este experimento. Compruebe las rutas efectivas en el sidecar del cliente real o en el waypoint de destino; Ambient L4 por sí solo no puede aplicar esta política de reintentos HTTP.

```bash
# A fresh collector and no earlier client must be running for this case.
# Replace metadata.namespace in every input with NS; explicit -n catches mismatches.
kmesh -n "$NS" apply -f t2-configmap.yaml -f t2-servers.yaml -f order-no-retry.yaml
kmesh -n "$NS" rollout status deployment/collector --timeout=120s
kmesh -n "$NS" rollout status deployment/order --timeout=120s
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-before.json"

# For the deliberate retry experiment only, replace the no-retry policy with
# order-retry-experiment.yaml and verify the effective proxy configuration first.
JOB_RESOURCE=$(kmesh -n "$NS" create -f order-client-job.yaml -o name)
JOB_NAME=${JOB_RESOURCE#*/}
if ! kmesh -n "$NS" wait --for=condition=complete "$JOB_RESOURCE" --timeout=370s; then
  kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client-failed.log" || true
  echo "Invalid/incomplete client run" >&2
  exit 1
fi
kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client.json"
jq -e '.attempted > 0 and .attempted == (.succeeded + .failed)' \
  "$RUN_DIR/client.json" >/dev/null
kmesh -n "$NS" get pods -l "batch.kubernetes.io/job-name=$JOB_NAME" \
  -o json >"$RUN_DIR/client-pods.json"
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-after.json"
kmesh -n "$NS" logs -l app=order -c order --prefix --tail=-1 \
  --max-log-requests=10 >"$RUN_DIR/available-order.log"
kmesh -n "$NS" exec deployment/collector -c collector -- python3 -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9090/dupes', timeout=5).read().decode())" \
  >"$RUN_DIR/observer.json"
```

Este controlador gestiona la preparación y la contabilización, pero **no** inicia el bucle de despliegue de order. Para hacer una prueba de rotación, coordine una versión acotada de §F dirigida a deployment/order durante la ventana del cliente de 300 segundos y conserve ambas cronologías. Sin esa coordinación, la salida corresponde a una prueba del observador en estado estable.

No restablezca el observador mientras haya un cliente en ejecución. Compare los UID de Pod del recolector y los recuentos de reinicios antes y después, conserve todos los errores de order/observador y use una retención de registros que sobreviva a la eliminación de Pod. El comando anterior obtiene solo los registros que siguen disponibles en los Pod actuales. Un reinicio del observador, registros faltantes o un error del observador invalidan cualquier afirmación de detección completa de duplicados. Para investigar la seguridad de transacciones reales hacen falta un registro duradero por orden y pruebas controladas de pérdida de respuesta posterior a la confirmación.

## Referencias y límites de verificación

- [Versión de Istio 1.30.2](https://github.com/istio/istio/releases/tag/1.30.2), [dependencias publicadas](https://github.com/istio/istio/blob/1.30.2/go.mod) y [implementación del apagado del proxy](https://github.com/istio/istio/blob/1.30.2/pkg/envoy/agent.go)
- [Estado de las funciones L7 de ambient de Istio 1.30](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/l7-features/index.md) y [gestión del tráfico](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/traffic-distribution/index.md)
- [Hooks del ciclo de vida de contenedores de Kubernetes](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) y [contenedores sidecar nativos](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [NetworkPolicy de Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html) y [modos de configuración/inicio](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Compatibilidad de políticas de Cilium](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/policy/index.rst)
- [Código fuente y uso de Fortio 1.69.4](https://github.com/fortio/fortio/tree/v1.69.4) y [compilación del contenedor](https://github.com/fortio/fortio/blob/v1.69.4/Dockerfile)

La generación de configuración, las comprobaciones de Schema, la aritmética y las pruebas HTTP locales respaldan las correcciones concretas anteriores. No reproducen las mediciones históricas de EKS ni establecen el rendimiento en producción, la compatibilidad con una combinación de complementos no probada o la ejecución de operaciones de negocio exactamente una vez.
