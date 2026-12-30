# Cuestionario: Verificación de fundamentación a nivel de oración para respuestas de clientes de IA

1. ¿Quién decide si se aprueba la verificación a nivel de oración?
   - A) La opinión general del modelo
   - B) El modelo que redactó la respuesta
   - C) Solo la puntuación de Guardrails
   - D) El código que lee la tabla generada por el modelo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El código que lee la tabla generada por el modelo**

**Explicación:**
El modelo encuentra evidencia; el código decide.

</details>

2. ¿Cómo detectas que una verificación se omitió silenciosamente?
   - A) Exige pruebas de que la verificación se ejecutó
   - B) Envuélvela únicamente en un bloque try/except
   - C) Aumenta el tiempo de espera
   - D) Reduce la temperatura

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Exige pruebas de que la verificación se ejecutó**

**Explicación:**
`source="INPUT"` no generó ningún error ni devolvió puntuaciones.

</details>

3. ¿Qué verificas después de editar el manual?
   - A) No es necesario volver a medir nada
   - B) Vuelve a medir tanto los bloqueos falsos como las respuestas incorrectas detectadas
   - C) Solo las respuestas incorrectas detectadas
   - D) Solo la latencia

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Vuelve a medir tanto los bloqueos falsos como las respuestas incorrectas detectadas**

**Explicación:**
Los bloqueos bajaron de 105 a 74, pero con Opus 18 se bloquearon elementos nuevos.

</details>

4. ¿Qué importa cuando es necesario restringir la Región de procesamiento?
   - A) Classic está optimizado para coreano
   - B) El formato de salida estructurado requiere procesamiento entre Regiones
   - C) Guardrails Standard requiere un perfil entre Regiones
   - D) Standard permanece en la Región desde la que se realiza la llamada

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Guardrails Standard requiere un perfil entre Regiones**

**Explicación:**
Las solicitudes de Standard pueden procesarse en otra Región de APAC.

</details>

[Volver al documento](../../ai-ml/16-reply-grounding-check.md)
