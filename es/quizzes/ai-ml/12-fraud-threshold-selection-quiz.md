# Cuestionario sobre cómo elegir un umbral de detección de fraude según el costo de los errores

1. ¿Por qué la exactitud no sirve cuando el fraude es muy poco frecuente?
   - A) Aprobar todas las transacciones da una puntuación del 99.88 %, por lo que no permite distinguir entre modelos
   - B) No se puede calcular la exactitud
   - C) Siempre es cero
   - D) Siempre es del 50 %

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Aprobar todas las transacciones da una puntuación del 99.88 %, por lo que no permite distinguir entre modelos**

**Explicación:**
Cuenta por separado los fraudes no detectados y los bloqueos falsos.

</details>

2. ¿Qué ocurre con el umbral de costo mínimo a medida que aumenta `C_miss / C_block`?
   - A) Siempre es 0.5
   - B) Baja (se bloquean más transacciones)
   - C) Sube
   - D) No cambia nunca

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Baja (se bloquean más transacciones)**

**Explicación:**
0.960 con una proporción de 1x y 0.0002 con una proporción de 1,000x.

</details>

3. ¿Qué se debe hacer con el umbral cuando se implementa un modelo nuevo?
   - A) Restablecerlo a 0.5
   - B) Nada, se adapta automáticamente
   - C) Versionarlo junto con el modelo
   - D) Mantener el valor anterior

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Versionarlo junto con el modelo**

**Explicación:**
Cambiar únicamente la semilla hizo que pasara de 0.095 a 0.160.

</details>

4. ¿Qué se necesita antes de evaluar el beneficio de la revisión humana?
   - A) Añadir más árboles
   - B) Añadir GPU
   - C) Volver a calcular la exactitud
   - D) Medir la exactitud de los revisores

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Medir la exactitud de los revisores**

**Explicación:**
Con una exactitud supuesta del 90 %, la ganancia casi desapareció.

</details>

[Volver al documento](../../ai-ml/12-fraud-threshold-selection.md)
