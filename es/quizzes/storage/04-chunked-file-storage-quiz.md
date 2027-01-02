# Cuestionario sobre almacenamiento de archivos en fragmentos en S3 y DynamoDB

1. ¿Qué método conserva la mayoría de los fragmentos después de insertar un byte al principio?
   - A) Un hash del archivo completo
   - B) Carga multipart de 8MiB
   - C) Fragmentación definida por el contenido
   - D) División fija en bloques de 64KiB

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Fragmentación definida por el contenido**

**Explicación:**
Los límites se determinan según el contenido.

</details>

2. ¿Qué impide `IfNoneMatch="*"`?
   - A) La transferencia duplicada
   - B) Todos los cargos por solicitudes
   - C) La recolección de basura
   - D) Almacenar la misma clave dos veces

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Almacenar la misma clave dos veces**

**Explicación:**
Las solicitudes rechazadas siguen enviando el cuerpo y generan cargos.

</details>

3. ¿Por qué puede la recolección de basura interrumpir un archivo que se está cargando?
   - A) Los fragmentos nuevos aún no son accesibles desde ningún nombre
   - B) S3 tiene consistencia eventual
   - C) DynamoDB es lento
   - D) Los fragmentos están cifrados

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Los fragmentos nuevos aún no son accesibles desde ningún nombre**

**Explicación:**
Los fragmentos se escriben antes que el nombre.

</details>

4. ¿Qué orden de procesamiento elimina el beneficio?
   - A) Fragmentar un registro sin comprimir
   - B) Cifrar en el cliente y luego fragmentar
   - C) Fragmentar y luego comprimir cada fragmento
   - D) Cifrado del lado del servidor de S3

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Cifrar en el cliente y luego fragmentar**

**Explicación:**
El cifrado convierte contenido idéntico en bytes diferentes.

</details>

[Volver al documento](../../storage/04-chunked-file-storage.md)
