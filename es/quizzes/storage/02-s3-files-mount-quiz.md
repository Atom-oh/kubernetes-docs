# Cuestionario sobre montajes de archivos de Amazon S3: sincronización, ruta de lectura, concurrencia y costos

1. Dos servidores guardan el mismo archivo con 2 s de diferencia, sin bloqueos. ¿Cuál es el contenido final?
   - A) Está en lost+found
   - B) Es una versión de S3
   - C) Se produce un error de conflicto
   - D) No se puede recuperar, ni siquiera en las versiones

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No se puede recuperar, ni siquiera en las versiones**

**Explicación:**
Se sobrescribió antes de exportarse.

</details>

2. ¿Cuándo aparece en S3 un archivo que se reescribe cada 50 s durante 5 minutos?
   - A) Aproximadamente un minuto después de que se detenga la escritura
   - B) Cada 50 s
   - C) Cada 60 s
   - D) Inmediatamente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Aproximadamente un minuto después de que se detenga la escritura**

**Explicación:**
Necesita 60 segundos sin actividad.

</details>

3. ¿De dónde proviene una lectura de 1 MiB o más?
   - A) /tmp
   - B) S3
   - C) Almacenamiento de alto rendimiento
   - D) Solo de la caché de páginas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) S3**

**Explicación:**
La regla depende del tamaño de la solicitud.

</details>

4. ¿Cómo se puede evitar una demora de hasta 60 s al esperar un objeto nuevo de S3?
   - A) Adquirir un bloqueo `flock`
   - B) Añadir `sleep 75`
   - C) Listar el directorio
   - D) Repetir `os.path.exists()`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Listar el directorio**

**Explicación:**
Las consultas negativas se almacenan en caché.

</details>

5. ¿Qué efecto se observó en Lambda al faltar `s3:ListBucket`?
   - A) El montaje falló
   - B) Todas las lecturas devolvieron 403
   - C) Las lecturas se volvieron 10 veces más lentas
   - D) No hubo errores; las lecturas directas de S3 parecían desactivadas y el costo aumentó

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) No hubo errores; las lecturas directas de S3 parecían desactivadas y el costo aumentó**

**Explicación:**
La latencia era similar, por lo que es fácil no darse cuenta.

</details>

[Volver al documento](../../storage/02-s3-files-mount.md)
