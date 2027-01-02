# Selección del límite de aislamiento para ejecutar código no confiable

> **Serie re:Invent 2026**\
> **Entorno de pruebas**: Docker 25.0.16, Lambda MicroVMs (`al2023-1` 4.3, ARM_64, Tokio), Nitro Sandboxes en Amazon EKS 1.37 Auto Mode (m7g.xlarge, Seúl)\
> **Mediciones realizadas el**: 20 de diciembre de 2026 (UTC)\
> **Última actualización**: 28 de diciembre de 2026

Al ejecutar código que nadie ha revisado, como el generado por un agente de IA, la primera decisión de diseño es el límite de aislamiento. Esta página compara la estructura, la configuración y el comportamiento de los contenedores runc, las Lambda MicroVMs de AWS y los Nitro Sandboxes de EKS, con resultados obtenidos mediante la misma aplicación de sondeo, y explica sus limitaciones.

## 1. Estructura de los tres límites

```mermaid
flowchart TB
    subgraph C[Container: runc]
        C1[process] --> CK[host kernel<br/>namespace, cgroup, seccomp]
    end
    subgraph M[Lambda MicroVMs]
        M1[process] --> MK[guest kernel] --> MV[Firecracker VM<br/>host operated by AWS]
    end
    subgraph N[EKS Nitro Sandboxes]
        N1[Pod] --> NK[guest kernel] --> NV[Nitro hypervisor VM<br/>your EC2 node]
    end
```

| Elemento | Contenedor | Lambda MicroVMs | Nitro Sandboxes (EKS) |
|---|---|---|---|
| Límite | namespace y cgroup, con el kernel del anfitrión compartido | Un kernel invitado por VM | Una VM y un kernel invitado por Pod |
| Quién opera el anfitrión | Tú | AWS (sin instancias ni redes que administrar) | Tu nodo EC2; AWS aplica el límite |
| Duración máxima | Ilimitada | 8 horas (`maximumDurationInSeconds` 28,800) | Ciclo de vida del Pod |
| Prueba del entorno de ejecución | Ninguna | No medida | Atestación de Nitro Secure Module |

[Contenedores que comparten el kernel](../kernel/04-containers-share-kernel.md) explica en detalle el uso compartido del kernel. Al ejecutar el mismo sondeo en Docker, se obtiene la misma versión del kernel y el mismo ID de arranque que en el anfitrión. El kernel del anfitrión gestiona directamente las llamadas al sistema, por lo que una vulnerabilidad del kernel conecta el código generado, los contenedores vecinos y el anfitrión a través de un mismo kernel.

## 2. Lambda MicroVMs

### 2.1 Imagen y hooks del ciclo de vida

Sube a S3 un archivo zip con el Dockerfile y la aplicación, y llama a `CreateMicrovmImage`. Lambda crea la imagen, ejecuta la aplicación y toma una instantánea de la memoria y el disco. `RunMicrovm` reanuda la ejecución desde esa instantánea.

```dockerfile
FROM public.ecr.aws/lambda/microvms:al2023-minimal
RUN dnf install -y python3 && dnf clean all
COPY app.py /app/app.py
EXPOSE 8080 9000
CMD ["python3", "/app/app.py"]
```

```json
"hooks": {
  "port": 9000,
  "microvmHooks": {
    "run": "ENABLED", "runTimeoutInSeconds": 2,
    "resume": "ENABLED", "resumeTimeoutInSeconds": 2,
    "suspend": "ENABLED", "suspendTimeoutInSeconds": 5,
    "terminate": "ENABLED", "terminateTimeoutInSeconds": 5
  },
  "microvmImageHooks": {
    "ready": "ENABLED", "readyTimeoutInSeconds": 60,
    "validate": "ENABLED", "validateTimeoutInSeconds": 30
  }
}
```

Cada MicroVM tiene su propio endpoint HTTPS. Las solicitudes llevan un token de `CreateMicrovmAuthToken` en el encabezado `X-aws-proxy-auth`.

### 2.2 Inicio, suspensión y reanudación

```mermaid
sequenceDiagram
    participant Cl as Client (Seoul)
    participant API as Lambda API (Tokyo)
    participant VM as MicroVM
    Cl->>API: RunMicrovm
    Cl->>API: CreateMicrovmAuthToken
    Cl->>VM: GET / (token)
    VM-->>Cl: 200
    Cl->>API: SuspendMicrovm
    Note over VM: memory and disk kept, snapshot storage billed instead of compute
    Cl->>API: ResumeMicrovm (or auto resume on request)
```

| Intervalo (lado del cliente) | Ejecuciones | Mediana | Rango |
|---|---|---|---|
| Llamada a `RunMicrovm` hasta el primer HTTP 200 | 10 | 1.500s | 1.436–1.699s |
| Una solicitud a una MicroVM en ejecución (ida y vuelta Seúl–Tokio) | 10 | 0.125s | 0.119–0.131s |
| `SuspendMicrovm` hasta `SUSPENDED` | 10 | 0.741s | 0.723–0.814s |
| `ResumeMicrovm` hasta el primer 200 (suspendida durante 5s) | 10 | 0.352s | 0.316–0.409s |
| Solicitud a una VM suspendida hasta la respuesta (reanudación automática) | 10 | 0.663s | 0.651–0.672s |
| `ResumeMicrovm` hasta el primer 200 (suspendida durante 120s) | 3 | 0.743s | 0.536–0.750s |

El tiempo de actividad del invitado en la primera respuesta fue de unos 23 segundos, porque la ejecución continúa desde una instantánea tomada después del arranque y la inicialización. En las 10 ejecuciones de suspensión y reanudación, sobrevivieron el contador en memoria, el archivo `/tmp`, el PID y el ID de arranque. El kernel invitado era `6.1.189-236.400.amzn2023.aarch64.microvm`. Con la configuración de referencia de 2 GB / 1 vCPU, el invitado veía 4 CPU y unos 7.8 GiB (se pueden usar hasta 4× la configuración de referencia; el uso por encima de esta solo se factura mientras se utiliza).

### 2.3 Restricciones de diseño derivadas de una instantánea compartida

Las 10 VM tenían solo dos ID de arranque distintos (aparentemente relacionados con las dos compilaciones, una para Graviton3 y otra para Graviton4; no se pudo confirmar qué VM procedía de cada compilación). Los valores generados en el hook `/run` con `secrets.token_hex(8)` eran todos diferentes.

- El ID de sesión, el secreto o la semilla aleatoria que se creen al crear la imagen se comparten entre todas las MicroVM de esa imagen.
- Crea valores por usuario en el hook `/run` o con la primera solicitud, y usa un CSPRNG alimentado por `/dev/urandom`. Para las aplicaciones OpenSSL, la guía recomienda `al2023-minimal`, que incluye una versión de OpenSSL parcheada para ser segura con instantáneas ([instantáneas y unicidad](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html)).
- Las conexiones y credenciales temporales abiertas antes de la suspensión pueden haber caducado al reanudar; vuelve a crearlas en el hook `/resume`.

## 3. EKS Nitro Sandboxes

### 3.1 Configuración

Se requiere Kubernetes 1.36 o posterior. EKS Auto Mode lo admite sin tener que administrar AMI. La especificación del Pod solo necesita una línea `runtimeClassName`.

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata: {name: sandbox-demo, region: ap-northeast-2, version: "1.37"}
vpc:
  id: <VPC ID>
  subnets:
    private:
      ap-northeast-2a: { id: <Subnet ID> }
      ap-northeast-2b: { id: <Subnet ID> }
  clusterEndpoints: {privateAccess: true, publicAccess: false}
autoModeConfig: {enabled: true, nodePools: []}
```

`nodePools: []` crea el clúster sin NodePools integrados. No aparece ningún nodo hasta que crees tu propio NodeClass y NodePool. Para la configuración del sandbox en sí, consulta la [guía de configuración de EKS](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html).

```text
$ kubectl get runtimeclass -o custom-columns=NAME:.metadata.name,OVERHEAD:.overhead.podFixed
NAME                   OVERHEAD
confidential-sandbox   map[eks.amazonaws.com/nitro-sandbox:1 memory:512Mi]
isolated-sandbox       map[eks.amazonaws.com/nitro-sandbox:1 memory:256Mi]
```

Usa `isolated-sandbox` cuando no sea necesario protegerte del operador del nodo, y `confidential-sandbox` cuando no confíes en él. El m7g.xlarge utilizado aquí anunciaba una capacidad de 20 `eks.amazonaws.com/nitro-sandbox`.

### 3.2 Comparación con un Pod normal en el mismo nodo

```text
rec-plain    uname 6.18.65 #2 ...  boot_id 3b40…  uptime 3837s  nproc 4  disk nvme0n1
rec-sandbox  uname 6.18.65 #1 ...  boot_id 61d9…  uptime 17s    nproc 1  disk vda,vdb,vdc  /dev/nsm
```

El número de versión coincide, pero la compilación, el ID de arranque y el tiempo de actividad son distintos. No concluyas que el kernel es el mismo basándote en la cadena de versión.

| Creación hasta estado Ready (imagen ya descargada, 10 ejecuciones) | Mediana | Rango |
|---|---|---|
| Pod normal (runc) | 1.37s | 1.28–3.86s |
| `isolated-sandbox` | 4.58s | 4.47–10.02s |

La diferencia se debe, presumiblemente, a la creación de la VM y al arranque del kernel invitado; no se midieron por separado esos intervalos. Como no parte de una instantánea, le conviene más un grupo de instancias cálidas que reciba trabajo que crear un Pod por solicitud.

### 3.3 Rendimiento (1 vCPU, 2 GiB, mediana de 5)

fio se ejecutó con E/S directa y una profundidad de cola de 16.

| Medición | Pod normal | Sandbox predeterminado | Sandbox, limitaciones desactivadas |
|---|---|---|---|
| CPU `stress-ng matrixprod` (operaciones bogo/s) | 66.18 | 62.98 (−4.8%) | 63.19 (−4.5%) |
| Memoria `stress-ng --stream` (MB/s) | 27,851 | 26,474 (−4.9%) | 26,539 (−4.7%) |
| `stress-ng --get` (operaciones bogo/s) | 15,898 | 17,703 | 17,822 |
| TCP `iperf3` a un Pod en el mismo nodo | 47.66 Gbps | 0.11 Gbps | 27.81 Gbps |
| RTT medio de ping | 0.077ms | 0.221ms | 0.217ms |
| Escritura aleatoria fio 4k (IOPS) | 3,193 | 1,659 | 35,750 |
| Lectura aleatoria fio 4k (IOPS) | 3,197 | 1,582 | 111,263 |

- **Las limitaciones de red predeterminadas** son 100 Mbps y 1,500 paquetes/s tanto para el tráfico de entrada como para el de salida. Con un MTU de 9001, 1,500 pps equivalen a unos 108 Mbps, por lo que 0.11 Gbps es ese límite. El ancho de banda y los pps tienen grupos de tokens independientes; aumentar uno por sí solo no afecta al otro.
- **Las columnas de disco no son comparables.** El `emptyDir` del Pod normal está en el volumen EBS del nodo, mientras que el del sandbox está en un disco virtual de 10 GiB en el invitado. Los límites predeterminados son 1,500 IOPS y 50 MBps. Los 30,000–140,000 IOPS sin límites superan el límite de EBS, por lo que probablemente reflejan una caché del lado del nodo y no el rendimiento real del disco.
- La ventaja del 11 % para las llamadas al sistema de tipo `get` no tiene una causa identificada; no la generalices a las llamadas al sistema en general.

Las limitaciones se configuran mediante anotaciones que se leen una sola vez al crear el Pod.

```yaml
metadata:
  annotations:
    sandbox.amazonaws.com/ingress-bandwidth: "disabled"
    sandbox.amazonaws.com/egress-bandwidth: "disabled"
    sandbox.amazonaws.com/ingress-packets-per-second: "disabled"
    sandbox.amazonaws.com/egress-packets-per-second: "disabled"
    sandbox.amazonaws.com/overlay-disk-bandwidth: "disabled"
    sandbox.amazonaws.com/overlay-disk-iops: "disabled"
```

Los valores predeterminados protegen las cargas de trabajo vecinas; usa `"disabled"` solo con cargas de trabajo de confianza. Las consultas DNS (100/s) y las entradas de conntrack (4,096) también tienen límites predeterminados, y el límite de conntrack no se puede desactivar. Un sandbox limitado a 2 GiB ve 1 CPU y 2,156 MiB en el invitado, y el planificador añade 256 MiB por Pod (512 MiB para confidential).

### 3.4 Restricción de una clave mediante atestación

Un Pod `confidential-sandbox` lleva una política Cedar en la anotación `sandbox.amazonaws.com/policy`. El agente invitado mide la política en PCR17; esta fija el resumen criptográfico de la imagen, el comando, el entorno y los montajes. La política de la clave KMS establece condiciones sobre PCR17. El `Condition` de abajo forma parte de la instrucción `Allow`. La [política completa utilizada](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-code-isolation-microvm-nitro/eks/attest/key-policy.json) también deniega explícitamente `kms:Decrypt` y `kms:ReEncryptFrom` cuando PCR17 o `PCR8:ServiceName` no coinciden; sin esa instrucción `Deny`, otra política o concesión podría permitir el descifrado sin atestación.

```json
"Condition": {
  "StringEqualsIgnoreCase": {
    "kms:RecipientAttestation:PCR17": "<PCR17 from eks-nitro-sandbox-genpolicy>",
    "kms:RecipientAttestation:PCR8:ServiceName": "eks.amazonaws.com"
  }
}
```

Tres Pods con la misma imagen, el mismo comando y el mismo rol de Pod Identity:

| Pod | `Decrypt` sin atestación | `Decrypt` con atestación |
|---|---|---|
| Pod normal | AccessDenied | No aplicable (no tiene `/dev/nsm`) |
| `isolated-sandbox` | AccessDenied | AccessDenied |
| `confidential-sandbox` | AccessDenied | Correcto |

Las credenciales de Pod Identity, a las que también se puede acceder desde el nodo, no bastaban para usar la clave. Todos los Pods aislados sin anotación de política se miden con el mismo PCR17 fijo. Puedes verificar por tu cuenta el documento de atestación mediante su firma COSE_Sign1 ES384 y la cadena de certificados hasta la raíz de AWS Nitro Enclaves.

### 3.5 Fallos observados durante la configuración

| Síntoma | Qué se observó | Acción |
|---|---|---|
| `policy denied ... CreateContainer` | La política incluía `AWS_DEFAULT_REGION`; el contenedor, cuyo manifiesto establecía solo `AWS_REGION`, no lo tenía (no se confirmó la causalidad) | Establece `AWS_DEFAULT_REGION` en el manifiesto. El generador de políticas (`eks-nitro-sandbox-genpolicy` 0.1.4682.0) también requería `enableServiceLinks: false` |
| `CreateLaunchTemplateAuthCheckFailed` | El NodeClass usaba etiquetas personalizadas | Añade los permisos para etiquetas documentados al rol IAM del clúster |
| El nodo permaneció después de eliminar el NodePool | El PDB de `metrics-server` bloqueó el drenaje en un clúster de un solo nodo | Se eliminó el PDB justo antes de borrar el NodePool |

El evento de denegación de la política no indica qué condición falló, por lo que es más rápido leer los valores reales, como `/proc/1/environ`, en un Pod aislado con la misma especificación.

## 4. Criterios de selección

| Situación | Opción adecuada |
|---|---|
| Aislamiento por usuario o sesión, largos períodos de inactividad y ningún servidor que ejecutar | Lambda MicroVMs (tareas de hasta 8 horas) |
| Ya usas EKS y quieres alojar trabajo aislado en nodos con acceso a la VPC | Nitro Sandboxes (diseña un grupo de instancias cálidas y configura las limitaciones) |
| Código revisado y de confianza en el que lo más importante es el tiempo de inicio | Contenedores |
| Tareas pequeñas con datos confidenciales, sin red ni almacenamiento | Nitro Enclaves |
| Necesitas tu propio hipervisor | Virtualización anidada |

Los dos últimos criterios proceden de la [guía del usuario de EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nitro-sandboxes.html).

## 5. Condiciones y límites de las mediciones

- Todos los tiempos se midieron en el lado del cliente, y los tres entornos usan regiones y rutas de llamada distintas (MicroVMs mediante HTTPS de Seúl a Tokio; EKS mediante reenvío de puertos de SSM). Ten en cuenta los tiempos de ida y vuelta al comparar valores absolutos. Lambda MicroVMs está disponible en la región de Seúl desde noviembre de 2026.
- En un anfitrión r8g.4xlarge, el tiempo desde `docker run` hasta HTTP 200 fue de 0.44s (10 ejecuciones, 0.35–0.68s), y `docker unpause` tardó 0.03–0.04s en 4 de 5 ejecuciones. La memoria permanece en el anfitrión mientras el contenedor está pausado.
- No se midieron la sobrecarga de CPU/memoria ni el rendimiento de red de MicroVMs; tampoco se midió la suspensión de Nitro Sandboxes.
- No se comprobaron el tamaño de las instantáneas de MicroVM ni la compatibilidad de M9g con Nitro Sandboxes.
- Los precios dependen de la región y la fecha; consulta los [precios de Lambda](https://aws.amazon.com/lambda/pricing/). Nitro Sandboxes no tiene cargos adicionales.

## Referencias

- [Artículo original (coreano)](https://blog.atomai.click/ai-code-isolation-microvm-nitro/) · [Scripts, manifiestos y resultados sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-code-isolation-microvm-nitro)
- [Anuncio de Lambda MicroVMs](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) · [Anuncio de Nitro Sandboxes](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [Ejecución de Pods aislados en EKS](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html) · [Aislamiento de recursos y limitaciones](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-resource-isolation.html) · [sample-eks-nitro-sandbox](https://github.com/aws-samples/sample-eks-nitro-sandbox)
- [Agent Sandbox en EKS](../ai-ml/09-agent-sandbox.md) · [Alcance de la prueba de aislamiento de VM](./21-verified-vm-isolation.md) · [Cuestionario](../quizzes/security/20-code-execution-isolation-quiz.md)
