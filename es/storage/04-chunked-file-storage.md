# Almacenamiento de archivos fragmentados en S3 y DynamoDB

> **Serie re:Invent 2026 · Parte 33**\
> **Entorno de prueba**: Región de Seúl, `c8gn.2xlarge`, Python 3.9.25, boto3 1.42.97, NumPy 2.0.2, Amazon Linux 2023 (arm64), una muestra creada específicamente (no es una reproducción de Lore)\
> **Medido**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Divide un archivo en fragmentos direccionados por contenido más un **manifiesto** (la lista de fragmentos). Tras una edición, solo se cargan los fragmentos modificados, y una copia simplemente añade un nombre que apunta al manifiesto.

```mermaid
flowchart LR
  F[File] -->|content-defined chunking| C[Chunk: S3 key = SHA-256]
  C --> M[Manifest in S3]
  N[DynamoDB: name → root hash] --> M
```

## 1. Límites de los fragmentos

Con tamaños fijos, insertar un byte al principio cambia todos los fragmentos posteriores. Si se corta donde el hash gear de los últimos 32 bytes es pequeño (al estilo FastCDC), los límites siguen el contenido.

```python
h = (h << 1) + GEAR[b]   # 32-bit
if h < limit:
    cut_here()
```

Con un objetivo de 64 KiB, un mínimo de 16 KiB y un máximo de 256 KiB, la media real fue de 73,3 KiB (1 GiB = 14.296 fragmentos). Las secuencias largas de un mismo valor de byte solo se cortan al alcanzar el máximo. Los archivos cuya longitud nunca cambia pueden usar tamaños fijos sin problema.

## 2. Nueva carga (archivo de 1 GiB, cambio de 1 KiB, mediana de 3)

| Cambio | Objeto completo | Tamaño fijo | Definidos por contenido |
|---|---|---|---|
| Insertar al principio | 1.0GiB | 1.0GiB | 180KiB |
| Insertar en el medio | 1.0GiB | 591MiB | 193KiB |
| Sobrescribir en el medio | 1.0GiB | 128KiB | 156KiB |

- Se envían menos datos, pero encontrar los límites **lee todo el archivo**. En un servidor rápido, una inserción en el medio tardó 1,7 s en ambos casos. Con un enlace de 100 Mbps, solo la transferencia tardaría 86 s frente a 0,02 s (cálculo; no incluye la búsqueda de límites ni el cálculo de hashes).
- Fragmenta también el manifiesto. La lista de fragmentos de 1 GiB ocupa 503 KiB. Para una inserción en el medio, el total enviado, incluidos los fragmentos nuevos, es de 587 KiB con un manifiesto completo y de 151 KiB con uno fragmentado (mediana de 20 ejecuciones calculadas).
- `UploadPartCopy` de S3 también puede enviar solo 5 MiB, pero debes conocer la posición de la edición y tardó 10,3 s.

## 3. Copia de nombres y concurrencia

`TransactWriteItems` escribe el nuevo nombre mientras comprueba el root de origen. Una copia de 1 TiB tardó 0,02 s; una copia de objeto de S3 con partes de 128 MiB y una concurrencia de 256 tardó 1 min 2 s.

```python
self.write(("ConditionCheck", {"Key": {"name": {"S": name}}, "ConditionExpression": "root = :root",
                               "ExpressionAttributeValues": {":root": {"B": ref["root"]}}}),
           ("Put", {"Item": self.item(new, ref), "ConditionExpression": "attribute_not_exists(#n)",
                    "ExpressionAttributeNames": {"#n": "name"}}))
```

Las cargas de fragmentos usan `IfNoneMatch="*"` y `ChecksumSHA256`. Una escritura condicional **evita el almacenamiento duplicado, no la transferencia duplicada**, y se cobran las respuestas 412. Reintenta `TransactionConflict` con espera exponencial; no reintentes `ConditionalCheckFailed`.

Reemplazar un nombre existente también requiere una condición `root = :old`; en la prueba, cada vez ganó exactamente uno de los 10 escritores concurrentes. Esto solo evita las cargas simultáneas, no que se sobrescriba el cambio de un compañero con un archivo descargado antes.

## 4. Eliminación y recolección de basura

- Eliminar fragmentos junto con su origen rompe las copias con `NoSuchKey`. `rm` elimina solo el nombre, y `gc` elimina **solo los fragmentos inalcanzables desde todos los nombres**.
- Ejecutar `gc` durante una carga elimina los fragmentos nuevos que todavía no tienen nombre. Añade una condición a un elemento de bloqueo para garantizar la exclusión mutua.

```python
self.gate("ADD pushers :me", "attribute_not_exists(gc)", **{":me": me})          # push
self.gate("SET gc = :t", "attribute_not_exists(gc) AND attribute_not_exists(pushers)")  # gc (values omitted)
```

Un servicio con cargas constantes necesita además marcar y luego eliminar con demora. Un servicio multiusuario debe separar el acceso para impedir que un hash, por sí solo, permita obtener o explorar el fragmento de otro usuario (no incluido en la muestra).

## 5. Costos y cuándo desaparece el beneficio

El costo inicial de PUT para 1 GiB en fragmentos de 64 KiB, 6,4 centavos, equivale aproximadamente a 2,6 meses de almacenamiento, y la lectura tardó 25,0 s (2,1 s para un solo objeto). La muestra, limitada a una CPU, solo emitió entre 500 y 600 solicitudes por segundo; los fragmentos de 1 MiB tardaron 3,2 s. Algunas clases de almacenamiento cobran como si los objetos de menos de 128 KB tuvieran 128 KB. Todos los precios son cálculos, no se obtuvieron de una factura.

| Archivo (inserción de 1 KiB y demás) | Porcentaje que se vuelve a cargar |
|---|---:|
| Registro sin comprimir | 0.04% |
| Comprimir con gzip y luego fragmentar (insertar en la posición del 10%, porcentaje del archivo comprimido) | 90% |
| Cifrar y luego fragmentar | 100% |
| Versión de lanzamiento de un parche del kernel de Linux en `tar` | 65% |

**Fragmenta primero y comprime cada fragmento**; el cifrado del lado del cliente elimina el beneficio (el cifrado del lado del servidor de S3 no). Los cambios dispersos (1.000 lugares en 1 GiB) vuelven a cargar el 7,6% con fragmentos de 64 KiB y el 69% con fragmentos de 1 MiB. Primero mide dos versiones de tu propio archivo.

```bash
python3 measure_diff.py tar yesterday.pak today.pak
```

Ejecútalo en la [carpeta de scripts](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy/scripts) después de `pip install boto3 numpy`. `tar` es solo el nombre del subcomando para comparar dos archivos de cualquier formato. `chunk_bytes` ÷ `size` en la salida es el porcentaje que volverías a cargar.

## 6. Límites

No hay comparación de rendimiento con Lore, no se usan archivos de juegos reales, no se realizan lecturas ni recolección de basura de un conjunto de 1 TiB de fragmentos distintos y no se prueba ninguna otra Región. La muestra carga archivos completos en memoria y está pensada para realizar experimentos.

## Referencias

- [Editar y copiar archivos grandes sin volver a cargarlos (coreano)](https://blog.atomai.click/chunked-file-copy/) · [scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy)
- [Escrituras condicionales de S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [Transacciones de DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Lore](https://github.com/EpicGames/lore) · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)

[Cuestionario](../quizzes/storage/04-chunked-file-storage-quiz.md)
