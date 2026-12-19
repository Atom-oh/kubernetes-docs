# Ruta de estudio de redes para expertos

> **Recursos comprobados**: 15 de septiembre de 2026
>
> **Entorno**: máquinas virtuales desechables con Ubuntu Server 24.04 LTS o Rocky Linux 9 para los ejercicios en el host. Las herramientas de enrutamiento/EVPN y los entornos de nube tienen requisitos previos en capítulos aparte.

Estos cuadernos avanzados siguen al [curso para principiantes](../beginner/README.md). Relaciona los principios de los protocolos con el código y los paquetes; después, evalúa las políticas de enrutamiento, el rendimiento de Linux y los diseños de nube con evidencias.

El objetivo de nivel experto es **definir qué debería ser cierto, poner a prueba hipótesis mediante observaciones y explicar el impacto de un cambio y cómo recuperarse de él**. Un período fijo de estudio o una certificación, por sí solos, no garantizan esa capacidad.

## Comprobación de entrada {#entry-check}

Pasa al capítulo 1 cuando puedas explicar y reproducir lo siguiente:

- Distinguir las funciones de IP, la subred, la puerta de enlace y DNS de las de MAC/ARP.
- Interpretar `ip route get`, `ss` y una captura acotada de `tcpdump`, e identificar el punto de observación.
- Verificar el acceso con claves SSH y la política del cortafuegos del laboratorio; después, restablecer el estado anterior.
- Distinguir un error HTTP, un fallo de conexión y un fallo de resolución de nombres.
- Explicar las funciones de los switches, enrutadores, cortafuegos y balanceadores de carga, las VLAN y el límite LAN/WAN. Antes del capítulo 7, contrasta estos conocimientos con [Fundamentos de redes, parte 5](../../basics/06-network-fundamentals-part5.md).
- Separar las rutas de administración y de experimentación, e identificar tus propios archivos, máquinas virtuales y contenedores.

Usa el [proyecto final para principiantes](../beginner/08-container-cloud-capstone.md) para repasar las habilidades que te falten. Completa la [preparación de las herramientas del entorno invitado](../beginner/README.md#guest-tools) cuando no esté disponible un comando del host.

## Once cuadernos prácticos {#course-map}

Cada fila sigue este esquema: **lectura → experimento o validación del diseño → evidencias → cuestionario explicado**. Los cursos externos proporcionan el alcance de las lecturas; estos cuadernos ofrecen una forma de evaluar tus propios resultados.

| Orden | Cuaderno práctico | Entregable |
|---|---|---|
| 1 | [Proyectos de protocolos e implementación](01-protocol-projects.md) · [Cuestionario](../../quizzes/networking/expert/01-protocol-projects-quiz.md) | Recorrido de la solicitud, correlación de sondeo/respuesta, límites del protocolo y casos límite |
| 2 | [Política de enrutamiento y convergencia](02-routing-policy-convergence.md) · [Cuestionario](../../quizzes/networking/expert/02-routing-policy-convergence-quiz.md) | Anuncios/selección previstos, evidencias de RIB/FIB y reenvío, cronología del fallo y la recuperación |
| 3 | [EVPN/VXLAN en centros de datos](03-datacenter-evpn.md) · [Cuestionario](../../quizzes/networking/expert/03-datacenter-evpn-quiz.md) | Correspondencia entre underlay y overlay, flujos VRF permitidos/prohibidos, rutas y evidencias de encapsulación |
| 4 | [Rutas de paquetes y rendimiento en Linux](04-linux-performance.md) · [Cuestionario](../../quizzes/networking/expert/04-linux-performance-quiz.md) | Colas, contadores y paquetes correlacionados en el tiempo; límites de las mediciones y recuperación |
| 5 | [Diseño de nube y CNI](05-cloud-cni-design.md) · [Cuestionario](../../quizzes/networking/expert/05-cloud-cni-design-quiz.md) | Diseño y evidencias desde DNS hasta el backend y la ruta de retorno |
| 6 | [Automatización y evaluación final](06-automation-capstone.md) · [Cuestionario](../../quizzes/networking/expert/06-automation-capstone-quiz.md) | Evidencias y revisión del cambio que abarcan los estados normal, prohibido, fallido y recuperado |
| 7 | [Diseño de conectividad WAN e híbrida](07-wan-hybrid-connectivity.md) · [Cuestionario](../../quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md) | Ruta prevista en cada dirección, regla de conmutación por error, y qué se reduce (ancho de banda, MTU) cuando falla un enlace |
| 8 | [Diseño de CDN y distribución en el edge](08-cdn-edge-delivery.md) · [Cuestionario](../../quizzes/networking/expert/08-cdn-edge-delivery-quiz.md) | Dónde se responde a una solicitud, explicado a partir de los encabezados de respuesta, y una ruta del edge al origen accesible únicamente mediante CloudFront |
| 9 | [Seguridad en el edge: WAF y defensa contra DDoS](09-edge-security-waf-ddos.md) · [Cuestionario](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md) | Dónde se detiene cada capa de ataque y un plan de reglas WAF en modo de conteo con un criterio para revertir los cambios |
| 10 | [Switches L3 y L4: hardware de reenvío y balanceo de carga](10-l3-l4-switching-load-balancing.md) · [Cuestionario](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md) | Un recorrido detallado de una búsqueda en hardware (SVI, FIB, reescritura de adyacencia), encabezados de paquetes para NAT en línea (de destino), SNAT de un solo brazo y DSR, y una hoja de migración de VIP desde un par de switches L4 locales a un NLB o ALB interno |
| 11 | [Ingeniería de reglas WAF: anatomía de reglas, OWASP CRS y ajuste de AWS WAF](11-waf-rule-engineering.md) · [Cuestionario](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md) | La exclusión más acotada para un falso positivo en CRS y AWS WAF, un conjunto de pruebas de regresión y criterios de promoción |

Las referencias existentes siguen siendo útiles: [fundamentos de protocolos](../../basics/06-network-fundamentals-part1.md), [redes del kernel](../../kernel/02-network-stack.md), [BGP de Calico](../calico/04-bgp-deep-dive.md), [Cilium](../cilium/README.md) y [VPC CNI](../01-vpc-cni.md).

## Elige una especialización {#tracks}

| Orientación | Orden de prioridad | Profundización adicional |
|---|---|---|
| Redes de nube/SRE | 1 → 2 → 4 → 5 → 6 | Rendimiento y fallos en CNI, DNS, balanceadores de carga y límites híbridos |
| Empresa/centro de datos | 1 → 2 → 4 → 3 → 6 | Contrasta los temas restantes de L2/L3, seguridad, virtualización y automatización con el temario oficial de Cisco |
| Protocolos/software de redes | 1 → 2 → 4 → 6 | Proyectos de implementación de transporte y del kernel después de establecer los fundamentos de C/C++ |

Los capítulos 1, 2 y 4 son requisitos previos comunes. Añade el capítulo 3 para la ruta de centros de datos o el capítulo 5 para la nube. La ruta de protocolos/Linux puede usar el experimento del host del capítulo 4 para la evaluación correspondiente del capítulo 6. Completa la evaluación dentro del alcance elegido y luego añade otra especialización. Reserva tiempo para preparar el entorno, realizar intentos fallidos, reproducir los resultados y elaborar informes, además de leer.

## Límites y propiedad de los laboratorios {#lab-contract}

No ejecutes todos los capítulos secuencialmente en un mismo entorno.

| Entorno | Preparación y límites | Comprobación antes de completar |
|---|---|---|
| Observación del host | Máquina virtual desechable del curso para principiantes, herramientas instaladas, tráfico propio | Alcance de la interfaz/proceso/captura, duración y limpieza de tus archivos |
| Enrutamiento/EVPN | Máquina virtual Linux de laboratorio independiente y requisitos de instalación/imágenes de netlab/proveedor seleccionados | Revisión upstream, versiones de herramientas/imágenes, ID/recursos propios del laboratorio y comandos de recuperación |
| Nube | Cuenta/clúster de laboratorio existente y aprobado, con permisos de lectura | Cuenta, región, contexto, espacio de nombres, propietario del recurso y alcance de costos/permisos/validación |
| Diseño/evidencias proporcionadas | Supuestos y evidencias de entrada declarados, sin que necesariamente se disponga del equipo | Distingue la revisión del diseño de la validación del tráfico en vivo y marca lo que no se haya observado |

No copies las direcciones ni los nombres de un dispositivo de netlab/containerlab en la NIC de una máquina virtual para principiantes. Algunos ejercicios requieren imágenes comerciales de NOS, compatibilidad con virtualización o placas adicionales: **comprueba primero cada capítulo y sus requisitos previos upstream**. El prune global de Docker, el desmantelamiento de otros laboratorios y la inyección de fallos en producción no son pasos predeterminados de este curso.

Crea este registro antes de cada experimento. Registrar versiones y revisiones significa capturar las entradas reales; no garantiza la compatibilidad entre combinaciones arbitrarias.

| Registro | Ejemplo |
|---|---|
| ID y propietario del experimento | Un ID que puedas distinguir y el rol responsable |
| Entorno/permisos | Máquina virtual local, contenedor de laboratorio o acceso de solo lectura aprobado a la nube |
| Topología | Nodos, interfaces, direcciones, VRF, rutas de observación y administración |
| Herramientas/entradas | Versiones del SO, kernel, herramientas e imágenes; confirmación upstream; hashes de los archivos de entrada |
| Alcance del tráfico | Origen, destino, protocolo, puertos y duración máxima |
| Línea de base | Rutas, política, estado del servicio y configuración de recuperación |
| Hipótesis/cambio | Resultado previsto y el único elemento que se cambiará |
| Criterios de detención/recuperación | Fallo de administración, recursos inesperados, restauración y nueva comprobación |

## Selección de recursos oficiales {#resources}

Estas son orientaciones de aprendizaje comprobadas el 15 de septiembre de 2026. Confirma por separado el acceso a los materiales del semestre, la matrícula, los evaluadores y la formación programada.

| Recurso | Función en este curso | Antes de usarlo |
|---|---|---|
| [Berkeley CS168](https://www.cs168.io/) | Estructura para arquitectura de Internet, enrutamiento, transporte, centros de datos y proyectos | Elige un semestre público con materiales disponibles y comprueba por separado el acceso a las descripciones, el código y la evaluación |
| [BGP Labs](https://bgplabs.net/) | Práctica progresiva de configuración de BGP, políticas y fallos | Comprueba la [instalación](https://bgplabs.net/install/), la revisión del laboratorio y los requisitos del proveedor/las imágenes |
| [netlab EVPN](https://netlab.tools/module/evpn/) | Diseño de EVPN/VRF/IRB y validación de compatibilidad con funciones | Verifica que los dispositivos seleccionados admitan la función necesaria y la configuración del plano de datos |
| [Bootlin Linux Networking](https://bootlin.com/training/networking/) | Profundización en el kernel, los controladores, el espacio de usuario y el rendimiento | Distingue el material público de la formación de pago; comprueba los requisitos de C/kernel y placas |
| [Cisco Enterprise Infrastructure](https://www.cisco.com/site/us/en/learn/training-certifications/certifications/enterprise/ccie-enterprise-infrastructure/index.html) | Comprobación de la cobertura de diseño, operaciones y automatización empresarial | Elige el temario oficial vigente; FRR no reproduce todos los comportamientos de dispositivos comerciales o ASIC |
| [AWS Advanced Networking](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html) | Alcance del diseño, la implementación, las operaciones y la seguridad de nube/híbridos | Distingue la preparación para el examen del despliegue; establece las condiciones de cuenta, acceso, costos y limpieza |
| [Stanford CS144](https://online.stanford.edu/courses/cs144-introduction-computer-networking) | Opción de formación en C/C++ para implementar protocolos | Verifica la matrícula actual, las tareas públicas y la disponibilidad del repositorio |

Este repositorio no proporciona materiales privados de los cursos ni soluciones. Lee los requisitos del proyecto y crea tu propia implementación, pruebas y justificación del diseño.

## Interpretación de las evidencias {#evidence-rules}

- **Medida:** Observada en el entorno, intervalo de tiempo y tráfico que declaraste.
- **Proporcionada:** Recopilada por otra persona; registra su procedencia, alcance y relación con la original.
- **Ilustrativa/sintética:** Entradas que explican un cálculo o validador. No las informes como tráfico real satisfactorio.
- **Supuesto de diseño:** Condición de diseño no probada. Mantenla marcada como no verificada.

Las observaciones ausentes son `unknown`. Una salida de enrutamiento vacía, la ausencia de paquetes y un tiempo de espera agotado de `ping`, por sí solos, no demuestran una denegación por política ni una causa raíz de extremo a extremo. Una sesión BGP establecida no demuestra que los prefijos ni el comportamiento de reenvío sean los previstos.

## Portafolio final {#portfolio}

Relaciona estos entregables en tu propio entorno:

1. Rutas de ida y retorno de una solicitud, incluidos los puntos de observación.
2. Evidencias tanto del tráfico normal como del **tráfico que debe prohibirse**.
3. Registros de antes/durante/después de un fallo o cambio de política.
4. Condiciones de medición, evidencias faltantes e hipótesis descartadas.
5. Un cambio acotado y una verificación posterior a la recuperación.
6. Resultados de automatización de la [evaluación final](06-automation-capstone.md) y sus límites para la revisión humana.

Conserva las evidencias originales en una ubicación aprobada y usa alias coherentes en las notas públicas. No publiques indiscriminadamente paquetes sin procesar, registros, cuentas ni inventarios de topología.

**Siguiente:** [Capítulo 1: Proyectos de protocolos e implementación](01-protocol-projects.md)
