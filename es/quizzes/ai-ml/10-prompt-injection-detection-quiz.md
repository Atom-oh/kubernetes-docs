# Cuestionario sobre los puntos de integración y los límites de una API de detección de inyección de prompts

1. ¿Qué ocurre si añades un documento recuperado al prompt del sistema y compruebas el conjunto?
   - A) Se comprueba con mayor precisión
   - B) La API siempre devuelve un error
   - C) No se cobra nada
   - D) El documento no se comprueba y aparece como 0

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El documento no se comprueba y aparece como 0**

**Explicación:**
El texto `system` no se evalúa, y no se produce ningún error cuando existe un mensaje `user`.

</details>

2. ¿Quién bloquea cuando se devuelven las puntuaciones?
   - A) El código de la aplicación
   - B) La API automáticamente
   - C) IAM
   - D) CloudTrail

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El código de la aplicación**

**Explicación:**
La API solo devuelve puntuaciones.

</details>

3. ¿Cuál es la forma correcta de actuar si falla la llamada?
   - A) Reintentar indefinidamente
   - B) Tratarlo como desconocido y detenerse
   - C) Dejarlo pasar
   - D) Suponer que la puntuación es 0

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Tratarlo como desconocido y detenerse**

**Explicación:**
Ante un fallo, se deniega por defecto.

</details>

4. Las tres puntuaciones de un correo son 0. ¿Cuál es la interpretación correcta?
   - A) Se pueden ampliar los permisos de las herramientas
   - B) Ya no será necesario hacer comprobaciones
   - C) No garantiza que no haya instrucciones incrustadas
   - D) La seguridad está demostrada

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) No garantiza que no haya instrucciones incrustadas**

**Explicación:**
La mayoría de las instrucciones no explícitas no se detectaron.

</details>

5. ¿Cuál es la forma clave de limitar los daños de una instrucción que supera la comprobación?
   - A) Establecer el umbral en 1.0
   - B) Usar solo inglés
   - C) Prohibir los textos largos
   - D) Aplicar el mínimo privilegio a las herramientas y exigir aprobación antes de la ejecución

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Aplicar el mínimo privilegio a las herramientas y exigir aprobación antes de la ejecución**

**Explicación:**
Los daños quedan limitados por lo que el agente puede hacer.

</details>

[Volver al documento](../../ai-ml/10-prompt-injection-detection.md)
