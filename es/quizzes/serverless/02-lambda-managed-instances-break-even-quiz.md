# Cuestionario sobre el punto de equilibrio de Lambda Managed Instances

1. ¿Qué cifra se debe usar para calcular el punto de equilibrio?
   - A) Solo la memoria máxima
   - B) La concurrencia promedio
   - C) Solo la utilización de los espacios
   - D) El número de funciones

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La concurrencia promedio**

**Explicación:**
Llamadas por segundo multiplicadas por la duración.

</details>

2. ¿Qué ocurre con una función de 512 MB cuando se migra?
   - A) No cambia nada
   - B) No hay tarifa de administración
   - C) El punto de equilibrio se aleja debido al mínimo de 2 GB
   - D) El costo baja a una cuarta parte

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El punto de equilibrio se aleja debido al mínimo de 2 GB**

**Explicación:**
Se necesitaban unas 15,9 ejecuciones simultáneas.

</details>

3. ¿Qué se agotó primero en las funciones limitadas por CPU?
   - A) Los espacios
   - B) El disco
   - C) Las direcciones IP
   - D) La CPU

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) La CPU**

**Explicación:**
Aparecieron errores 429 con una utilización del handler del 34 %.

</details>

4. ¿Ante qué error debes desviar las solicitudes?
   - A) Solo ante el 429 (TooManyRequestsException)
   - B) Ante todos los errores
   - C) Ante los tiempos de espera agotados
   - D) Ante los errores de permisos

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Solo ante el 429 (TooManyRequestsException)**

**Explicación:**
Es posible que los otros errores ya hayan ejecutado la solicitud.

</details>

5. ¿Dónde es seguro guardar el estado de una solicitud cuando varias solicitudes comparten un entorno?
   - A) En un usuario actual a nivel de módulo
   - B) En una variable local del handler
   - C) En una variable global
   - D) En un archivo de nombre fijo en /tmp

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) En una variable local del handler**

**Explicación:**
Otras solicitudes se intercalan durante `await`.

</details>

[Volver al documento](../../serverless/02-lambda-managed-instances-break-even.md)
