# Descripción general del almacenamiento

> **Última actualización**: 11 de septiembre de 2026

En cuanto ejecutas cargas de trabajo con estado en Kubernetes, el almacenamiento deja de ser «algo que conectas» y se convierte en un ámbito que determina el rendimiento, el costo y la disponibilidad. Esta sección aborda el almacenamiento en la nube en el orden que importa en la práctica: **cómo elegir → qué mide realmente → cómo operarlo**.

## Qué contiene esta sección

| Documento | Qué abarca |
|----------|----------------|
| [Prueba comparativa medida de EBS gp2 frente a gp3](./01-ebs-gp2-gp3-benchmark.md) | Por qué dos volúmenes idénticos de 100 GiB difieren 10 veces en rendimiento: IOPS/latencia/throughput medidos con fio y el precipicio de los créditos de ráfaga de gp2 |
| [Montajes de archivos de Amazon S3](./02-s3-files-mount.md) | Tiempos de sincronización, ruta de lectura, escrituras simultáneas y costo de montar un bucket de S3 como sistema de archivos |
| [Conmutación por error de bases de datos Multi-AZ de EBS](./03-ebs-multi-az-db-failover.md) | RTO, automatización de la conmutación por error y costo de MySQL y PostgreSQL autogestionados en EC2 |

Los fundamentos del almacenamiento de Kubernetes y la configuración práctica de EKS se explican en profundidad en otras partes de este libro. Lee esta sección junto con:

- [Almacenamiento en Kubernetes](../core/04-storage.md): PV/PVC, StorageClass, aprovisionamiento dinámico, modos de acceso
- [Almacenamiento en EKS, parte 1: EBS, EFS](../eks/04-eks-storage-part1.md): instalación del controlador CSI y uso básico
- [Almacenamiento en EKS, parte 2: FSx for Lustre, S3, instantáneas y rendimiento](../eks/04-eks-storage-part2.md)
- [Almacenamiento en EKS, parte 3: supervisión, solución de problemas y costos](../eks/04-eks-storage-part3.md)

## La pila de almacenamiento de un vistazo

Entender la ruta desde una escritura de la aplicación hasta el volumen físico te permite identificar a qué capa atribuir un rendimiento decepcionante:

```text
application write()
  → mounted volume filesystem (ext4/xfs)
    → guest kernel and block device
      → EC2 EBS path (IOPS/bandwidth shared by all volumes)
        → EBS service and volume (per-volume IOPS/throughput limits)
```

Los límites propios del volumen y los **límites de ancho de banda/IOPS de EBS a nivel de instancia** son presupuestos independientes. Una m5.xlarge tiene una línea base de aproximadamente 6.000 IOPS, así que hacer funcionar simultáneamente tres volúmenes gp3 a 3.000 IOPS solicita 9.000 IOPS, por encima de esa línea base sostenida. Comprueba también la capacidad de ráfaga de la instancia y el tráfico de todos los demás volúmenes.

## Cómo elegir el almacenamiento de AWS

| Servicio | Modo de acceso | Características | Ideal para |
|---------|-------------|-----------------|----------|
| **EBS (gp3/io2)** | RWO (un solo nodo) | En bloques; la latencia depende del tipo, la carga y la profundidad de la cola | Bases de datos, estado de un solo Pod |
| **EFS** | RWX (varios nodos) | NFS, latencia de milisegundos, capacidad elástica | Configuración/contenido compartidos, datos compartidos para entrenamiento de ML |
| **FSx for Lustre** | RWX | Sistema de archivos paralelo, alto throughput | HPC, entrenamiento de ML a gran escala |
| **S3 (Mountpoint CSI)** | RWX (con predominio de lectura) | Basado en objetos; semántica de operaciones distinta de POSIX/NFS | Lagos de datos, modelos y artefactos |
| **Almacenamiento de instancias** | Local al nodo | NVMe, latencia mínima, **efímero** | Cachés, datos de barajado, espacio temporal |

RWO permite varios Pods en un mismo nodo; no garantiza el uso por un solo Pod. Las excepciones, como io2 Multi-Attach, requieren compatibilidad aparte y un diseño de concurrencia para el sistema de archivos y la aplicación. Mountpoint S3 no es un sistema de archivos compartido POSIX de propósito general: comprueba que admita las modificaciones, los cambios de nombre y el bloqueo que necesita la carga de trabajo. Los datos del almacenamiento de instancias pueden sobrevivir a un reinicio, pero se pueden perder al detener o terminar la instancia.

## Por qué medir en lugar de leer las fichas técnicas

El almacenamiento es donde más se nota la diferencia entre la ficha técnica y la experiencia real. Estas son las trampas clásicas:

1. **Pocos créditos de ráfaga en gp2**: los volúmenes cuya línea base está por debajo de 3.000 IOPS pueden usar los créditos disponibles para alcanzar una ráfaga. La duración depende del saldo inicial, la capacidad y la carga. Para un volumen de 100 GiB con 3.000 IOPS, el cálculo da unos 33 minutos; una prueba breve puede no detectar el rendimiento posterior al agotamiento.
2. **Límites del volumen frente a límites de la instancia**: consulta el diagrama de la pila anterior.
3. **Las conclusiones cambian con iodepth**: una prueba de latencia con profundidad de cola 1 y una prueba de IOPS con profundidad de cola 32 describen propiedades completamente distintas del mismo volumen.

[La prueba comparativa medida de EBS gp2 frente a gp3](./01-ebs-gp2-gp3-benchmark.md) demuestra cada una de estas trampas con fio.

## Referencias

- [Rendimiento de EBS](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [Límites de EBS en EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ebs-optimized.html)
- [Semántica de Mountpoint S3](https://github.com/awslabs/mountpoint-s3/blob/main/doc/SEMANTICS.md)
