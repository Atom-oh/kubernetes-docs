# Montajes de Amazon S3 Files: tiempos de sincronización, ruta de lectura, escrituras simultáneas y costo

> **Serie re:Invent 2026 · Partes 17 y 18**\
> **Entorno de prueba**: región de Seúl, EC2 `m7g.xlarge` (Amazon Linux 2023 arm64, kernel 6.18, amazon-efs-utils 4.0.2), Lambda Python 3.13 (arm64)\
> **Mediciones realizadas el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

[S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/) ([compatibilidad con Lambda](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-lambda-amazon-s3/)) monta un bucket de S3 como sistema de archivos. El bucket es la fuente de verdad; una capa de **almacenamiento de alto rendimiento** contiene copias de archivos recientes y cambios que aún no se han exportado. La integración con EKS queda fuera del alcance de este documento.

## 1. Estructura

```mermaid
flowchart LR
    P[Program] --> K[Linux NFS 4.2 client<br/>127.0.0.1] --> E[efs-proxy<br/>TLS and IAM] --> H[High-performance storage]
    E --> S[(S3 bucket)]
    H <-->|sync| S
```

```bash
mount -t s3files fs-0123456789abcdef0:/ /mnt/s3files
echo "demo" > /mnt/s3files/demo/memo.txt     # appears as an S3 object after about a minute
```

El [montaje](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html) es `hard`, así que, si se pierde la conexión, `read()` **se bloquea** en lugar de fallar ([nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html)); configura tiempos de espera en la aplicación. No se pueden desactivar el cifrado ni la autenticación de IAM.

## 2. Ruta de lectura

1. Un archivo modificado que aún no se haya exportado se lee desde el sistema de archivos, independientemente de su tamaño.
2. Si no está en el almacenamiento de alto rendimiento, se lee desde S3.
3. Incluso si está presente, **una sola solicitud de lectura de 1 MiB o más se dirige a S3** ([rendimiento](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html)).

De forma predeterminada, los archivos de menos de 128 KiB se importan al acceder por primera vez a un directorio.

```yaml
ImportDataRules:
  - {Prefix: "", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 131072}
  - {Prefix: "tuned/", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 209715200}
ExpirationDataRules: [{DaysAfterLastAccess: 1}]   # default 30 days
```

| Lectura (mediana de 20 mediciones; 100 para la fila aleatoria de 4 KiB; cachés vaciadas) | Carpeta | S3 directo |
|---|---|---|
| 64 KiB, primera / segunda lectura | 218 ms / 12.5 ms | 28 ms |
| 1 MiB, segunda lectura | 84 ms | 36 ms |
| 100 MiB, segunda lectura | 387 ms | 1,054 ms (una solicitud), 335 ms (10 en paralelo) |
| 4 KiB aleatorios de 100 MiB (predeterminado / ajustado) | 25 ms / 3.8 ms | 29 ms |

- La primera lectura lenta de 64 KiB corresponde a la importación de los archivos pequeños del directorio; después de ejecutar `ls`, tarda 12.5 ms.
- Un solo archivo de alrededor de 1 MiB puede ser más lento a través de la carpeta. Entre 128 KiB y 1 MiB solo se midieron 1,000,000 bytes, así que prueba con tus archivos.
- Sin `echo 3 > /proc/sys/vm/drop_caches`, se mide la caché de páginas (100 MiB en 9 ms).

## 3. Retrasos de visibilidad

| Ruta | Observación |
|---|---|
| Carpeta a S3 | Se exporta **tras 60 segundos de inactividad**; para 16 KiB, el tiempo hasta aparecer en S3 fue de 61.2–66.0 s |
| Edición de un archivo existente, visible en la carpeta de otro servidor | 2–26 ms |
| S3 a carpeta | normalmente 1–2 s |
| S3 a carpeta después de ejecutar `ls`/`stat` sobre ese nombre | **hasta 60.1 s** |

- Un archivo reescrito cada 50 s no apareció en S3 durante 5 minutos ([sincronización](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)). Rota los registros anexados en archivos nuevos.
- El cliente NFS también almacena en caché el mensaje «no existe ese nombre» hasta que vencen los atributos del directorio (30–60 s). Comprueba si existe enumerando el directorio, en lugar de usar `os.path.exists()`.

```python
while "result.txt" not in os.listdir(folder):
    time.sleep(1)
```

Con `noac,lookupcache=none`, el tiempo fue de 0.9–1.5 s, a costa de más solicitudes (`noac` hace que las escrituras sean síncronas).

- La primera exportación y los fallos permanentes se muestran como un atributo extendido (los fallos que se reintentan automáticamente no se muestran).

```bash
getfattr --only-values -n "user.s3files.status;$(date -u +%s)" memo.txt
```

Supervisa en CloudWatch [`PendingExports`, `ExportAge`, `ExportFailures`, `LostAndFoundFiles`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-monitoring-cloudwatch.html). Cambiar el nombre de una carpeta implica copiar y eliminar cada objeto en S3, así que avisa a los consumidores de S3 mediante un archivo marcador (sugerencia, no medida).

## 4. Escrituras simultáneas

**Sin bloqueos, si dos servidores modifican un archivo y la primera versión se sobrescribe antes de exportarse (aproximadamente un minuto), no se puede recuperar**: no está en las versiones ni en `lost+found`.

| Caso (10 ejecuciones cada uno; prueba del contador con 5 conjuntos) | Resultado |
|---|---|
| Cambio en la carpeta aún sin exportar + cambio en S3 | Prevalece S3; la versión de la carpeta se mueve a `.s3files-lost+found-*` (no se exporta y se cobra por su almacenamiento) |
| Dos servidores guardan con 2 s de diferencia | Solo se conserva la versión posterior; no queda ninguna versión de la anterior |
| Contador hasta 100 (2 servidores x 50, 5 conjuntos) | sin bloqueo: 32–52; con `flock`: 100 |

```python
with open("count.txt.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    n = int(open("count.txt").read())
    with open("count.txt", "w") as f:      # closed before the lock is released
        f.write(str(n + 1))
```

Debido a la semántica close-to-open de NFS, **cierra el archivo antes de liberar el bloqueo y ábrelo después de adquirirlo**, y usa un archivo de bloqueo separado. `flock` es consultivo y no impide que otros escritores escriban directamente en S3, así que [asigna un solo escritor a cada ruta](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html).

## 5. Lambda

Archivo de 1 GiB, 1,769 MB:

| Método | Lectura completa |
|---|---|
| Carpeta, secuencial | 31.4 s |
| Carpeta, 8 `os.pread` en paralelo | 14.3 s |
| S3 directo | 14.5 s |
| Descarga a `/tmp` | 15.2 s |

Para leer 1 MiB de un archivo de 1 GiB, una lectura parcial de la carpeta (0.09 s) o una solicitud GET de rango de S3 (0.10 s) es más rápida que descargarlo (13.1 s). Con 512 MB, las lecturas en paralelo y las lecturas directas tardaron más o menos lo mismo; las lecturas secuenciales llegaron a 96 s.

```python
import os
from concurrent.futures import ThreadPoolExecutor

MIB = 1 << 20
fd = os.open(path, os.O_RDONLY)
def piece(at):
    n = 0
    while n < 8 * MIB and (b := os.pread(fd, MIB, at + n)):
        n += len(b)
    return n

with ThreadPoolExecutor(8) as ex:
    total = sum(ex.map(piece, range(0, os.fstat(fd).st_size, 8 * MIB)))
```

**Concede `s3:ListBucket`.** Si solo se conceden `GetObject`/`GetObjectVersion`, como en el [ejemplo de la documentación de Lambda](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html), las lecturas funcionan, pero la comprobación del ayudante de montaje recibió un 403 y parecía que las lecturas directas de S3 estaban desactivadas: los cargos por lectura de S3 Files en la misma prueba pasaron de unos 0.2 USD a 30 (por cada 1,000 ejecuciones). Las funciones con menos de 512 MB necesitan que `DirectS3Read` esté en `ENABLED` (no medido). Comprueba que `DataReadBytes` en CloudWatch esté cerca de 0 cuando solo se leen archivos grandes.

## 6. Costo

[Mínimos](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html): 32 KiB por lectura o escritura, 4 KiB de metadatos y 10 KiB de almacenamiento por archivo; por eso, un archivo de 4 KiB genera cargos equivalentes a 8 veces su tamaño para lecturas y escrituras, y a 2.5 veces su tamaño para almacenamiento. **Calculado** con los precios de Seúl (no se verificó ninguna factura):

| 1 millón x 4 KiB | S3 Files | S3 directo |
|---|---|---|
| Primera importación desde S3 | 2.75 USD | n/a |
| Una lectura después de la importación | 1.14 USD | 0.35 USD |
| Una escritura (incluida la exportación) | 8.05 USD | 4.50 USD |
| Almacenamiento al mes | S3 + 3.15 USD | 0.10 USD |

Las lecturas de 1 MiB o más no generaron cargos por lectura de datos de S3 Files (GET de S3 más 4 KiB de metadatos).

## 7. Cómo elegir

| Opción | Adecuada para | No adecuada para |
|---|---|---|
| S3 Files | Varios servidores leen y editan archivos de S3 como si fueran carpetas; un retraso de exportación de 1 minuto es aceptable | Leer desde S3 justo después de guardar; editar un archivo desde ambos lados |
| API de S3 | Visibilidad inmediata en S3 ([consistencia](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)) | Programas que solo aceptan rutas |
| [Mountpoint for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html) (no medido) | Lecturas intensivas, escritura de archivos nuevos | Edición de archivos, bloqueos |
| [EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html) (no medido) | Ediciones compartidas sin S3 | Datos que también se necesitan mediante S3 |

El grupo de seguridad del destino de montaje debe permitir el puerto 2049 únicamente desde el grupo de seguridad de cómputo.

## Límites

No se verificaron `lookupcache=pos`, facturas reales, directorios con millones de archivos, decenas de hosts simultáneos, la visibilidad de archivos nuevos en otros servidores ni escrituras continuas durante más de 5 minutos.

## Referencias

- [Artículo fuente (coreano)](https://blog.atomai.click/s3-files-mount/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/s3-files-mount)
- [Requisitos previos de IAM](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) · [STG303](https://youtu.be/xH2zxbHAUxw)
- [Cuestionario](../quizzes/storage/02-s3-files-mount-quiz.md)
