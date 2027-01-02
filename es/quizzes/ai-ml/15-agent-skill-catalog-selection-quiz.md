# Cuestionario sobre el tamaño del catálogo de habilidades del agente y la precisión de selección

1. ¿Qué compruebas primero cuando falla la búsqueda top-k?
   - A) Si la respuesta estaba en la lista
   - B) La temperatura del modelo
   - C) La longitud de la respuesta
   - D) El nombre de la región

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Si la respuesta estaba en la lista**

**Explicación:**
Si no está en la lista, ningún modelo puede seleccionarla.

</details>

2. ¿Cómo gestionas los nombres de habilidades inventados?
   - A) Barajar la lista
   - B) Comprobar en el código que el nombre esté en la lista mostrada
   - C) Eliminar las descripciones
   - D) Aumentar el esfuerzo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Comprobar en el código que el nombre esté en la lista mostrada**

**Explicación:**
Trata una comprobación fallida como `NONE`.

</details>

3. ¿Por qué conviene almacenar en caché una lista de roles?
   - A) Las respuestas son más cortas
   - B) El modelo es más pequeño
   - C) Es idéntica byte por byte en todas las solicitudes
   - D) Utiliza búsqueda

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Es idéntica byte por byte en todas las solicitudes**

**Explicación:**
Una lista de búsqueda cambia con cada pregunta.

</details>

4. ¿Qué sale mal si solo sumas `usage.inputTokens`?
   - A) La salida se cuenta dos veces
   - B) El costo pasa a ser cero
   - C) Cambian los precios regionales
   - D) Se omiten los tokens de lectura y escritura de la caché

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Se omiten los tokens de lectura y escritura de la caché**

**Explicación:**
El total de entrada es la suma de los tres valores.

</details>

[Volver al documento](../../ai-ml/15-agent-skill-catalog-selection.md)
