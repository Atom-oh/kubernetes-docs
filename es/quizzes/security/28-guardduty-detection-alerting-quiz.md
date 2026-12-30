# Cuestionario sobre GuardDuty: de la detección a la alerta: latencia, agregación y comprobaciones de brechas

1. Un rol deshabilitó el registro en 5 buckets. ¿Qué no debes suponer a partir de las alertas?
   - A) Que CloudTrail lo registra
   - B) Que la gravedad es Baja
   - C) Que los buckets mencionados son todos
   - D) Que se crea un hallazgo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Que los buckets mencionados son todos**

**Explicación:**
Las actualizaciones de un hallazgo agregado solo muestran una parte.

</details>

2. Si solo se usa `severity >= 4`, ¿qué ocurre con el hallazgo de Public Access Block?
   - A) Se eleva a gravedad Alta
   - B) Llega de inmediato
   - C) No se crea ningún hallazgo
   - D) Tiene gravedad Baja y no llega

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Tiene gravedad Baja y no llega**

**Explicación:**
El hallazgo medido para el bucket fue de 2.0.

</details>

3. ¿Cómo se encuentra un bucket que nunca tuvo el registro habilitado?
   - A) Comprobaciones de estado, como Security Hub CSPM o Config
   - B) Esperar a que GuardDuty genere un hallazgo
   - C) Crear un hallazgo de muestra
   - D) Añadir reglas de EventBridge

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Comprobaciones de estado, como Security Hub CSPM o Config**

**Explicación:**
Los hallazgos de GuardDuty describen cambios.

</details>

4. ¿Qué no pueden verificar los hallazgos de muestra?
   - A) La ruta de EventBridge
   - B) El retraso de las actualizaciones y si se analiza un bucket
   - C) La conexión entre la regla y el receptor
   - D) El texto de la alerta

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El retraso de las actualizaciones y si se analiza un bucket**

**Explicación:**
Las muestras repetidas llegan de inmediato.

</details>

5. Una acción no produjo ningún hallazgo. ¿Cuál es la conclusión correcta?
   - A) La acción falló
   - B) GuardDuty podría estar deshabilitado
   - C) Solo que no se observó en estas condiciones
   - D) GuardDuty nunca podrá detectarla

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Solo que no se observó en estas condiciones**

**Explicación:**
Depende de las condiciones y de las líneas de base aprendidas.

</details>

[Volver al documento](../../security/28-guardduty-detection-alerting.md)
