# Cuestionario sobre concurrencia, estado global y costos en funciones web de Lambda

1. ¿Qué significa el límite por entorno de 64?
   - A) Un límite superior; Lambda establece el límite efectivo
   - B) Siempre se usan 64
   - C) Un mínimo de 64
   - D) Un límite para los entornos

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Un límite superior; Lambda establece el límite efectivo**

**Explicación:**
El límite dinámico empieza siendo bajo en las funciones nuevas.

</details>

2. ¿Cuándo pasó inadvertido el error de la variable global durante las pruebas?
   - A) Con un uso elevado de la CPU
   - B) Muchos entornos activos distribuyeron las solicitudes
   - C) Con un solo entorno
   - D) Con await

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Muchos entornos activos distribuyeron las solicitudes**

**Explicación:**
Justo después de 200 solicitudes, 40 usuarios se distribuyeron entre 40 entornos.

</details>

3. ¿Qué se factura después de que terminan las solicitudes?
   - A) El costo por solicitud
   - B) Nada
   - C) La memoria hasta que desaparece el entorno
   - D) El tiempo de CPU

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) La memoria hasta que desaparece el entorno**

**Explicación:**
La memoria se factura durante toda la vida útil del entorno.

</details>

4. ¿Qué significa un 503 sin el encabezado `lambda-web-error-type`?
   - A) Un error de configuración; no se debe volver a intentar nunca
   - B) Un error de autenticación
   - C) Una función eliminada
   - D) Rechazo de carga de Lambda; vuelve a intentarlo con espera progresiva

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Rechazo de carga de Lambda; vuelve a intentarlo con espera progresiva**

**Explicación:**
Según la documentación.

</details>

5. ¿Cómo se debe autenticar el punto de conexión?
   - A) IamAuth con CloudFront OAC y una condición de ARN de distribución
   - B) ApplicationManaged
   - C) Sin autenticación
   - D) Solo una lista de direcciones IP permitidas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) IamAuth con CloudFront OAC y una condición de ARN de distribución**

**Explicación:**
No crees puntos de conexión públicos.

</details>

[Volver al documento](../../serverless/01-lambda-web-functions-concurrency.md)
