# Cuestionario sobre la selección de límites de aislamiento para la ejecución de código no confiable

1. Diez MicroVM mostraron solo dos ID de arranque. ¿Qué implica esto para el diseño?
   - A) No se puede usar la suspensión
   - B) Los secretos creados durante la compilación de la imagen se comparten, así que créalos en el hook `/run`
   - C) Las VM no están realmente aisladas
   - D) Debes cambiar de región

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Los secretos creados durante la compilación de la imagen se comparten, así que créalos en el hook `/run`**

**Explicación:**
Las VM continúan desde la misma instantánea.

</details>

2. Un Pod de sandbox está atascado en 0.11 Gbps. ¿Qué compruebas primero?
   - A) `terminationGracePeriodSeconds`
   - B) El digest de la imagen
   - C) Las anotaciones de limitación predeterminadas (tanto de ancho de banda como de paquetes/s)
   - D) Las solicitudes de CPU

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Las anotaciones de limitación predeterminadas (tanto de ancho de banda como de paquetes/s)**

**Explicación:**
Se aplican reservas de tokens independientes de 100 Mbps y 1,500 pps, y las anotaciones solo se leen al crear el Pod.

</details>

3. Tres Pods comparten un mismo rol de Pod Identity. ¿Cuál solicitud de `Decrypt` se completó correctamente?
   - A) La solicitud del Pod normal
   - B) La solicitud del sandbox aislado con atestación
   - C) La solicitud del sandbox confidencial sin atestación
   - D) La solicitud del sandbox confidencial con atestación

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) La solicitud del sandbox confidencial con atestación**

**Explicación:**
La política de la clave requiere PCR17, y los Pods aislados se miden con un valor fijo.

</details>

4. Al comparar `docker pause` para un contenedor con la suspensión de una MicroVM, ¿qué afirmación es verdadera?
   - A) La pausa mantiene ocupada la memoria del host
   - B) La pausa libera recursos de cómputo y memoria
   - C) La suspensión pierde la memoria
   - D) Ambos separan el kernel

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La pausa mantiene ocupada la memoria del host**

**Explicación:**
La reanudación es rápida, pero la memoria permanece en el host.

</details>

5. El número de versión del kernel coincide en un Pod normal y uno de sandbox. ¿Qué se deduce?
   - A) El nodo se reinició
   - B) La versión por sí sola no permite saberlo; comprueba la compilación, el ID de arranque y el tiempo de actividad
   - C) Sin duda, es el mismo kernel
   - D) No se aplicó el sandbox

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La versión por sí sola no permite saberlo; comprueba la compilación, el ID de arranque y el tiempo de actividad**

**Explicación:**
En la medición, la versión coincidía, pero la compilación y el ID de arranque eran diferentes.

</details>

[Volver al documento](../../security/20-code-execution-isolation.md)
