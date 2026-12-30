# Cuestionario sobre la priorización de parches de vulnerabilidades con CVSS, EPSS y KEV

1. ¿Cuál se debe priorizar primero: una vulnerabilidad con puntuación 6.1 incluida en KEV en un servidor expuesto a Internet, o una vulnerabilidad con puntuación 9.8 no incluida en KEV en un servidor interno?
   - A) La de 6.1
   - B) La de 9.8
   - C) Solo si se consideran ambas a la vez
   - D) No se puede determinar sin EPSS

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La de 6.1**

**Explicación:**
Se ha confirmado que se explota y los atacantes pueden acceder directamente a ella.

</details>

2. ¿Por qué se debe puntuar con CVSS según la fecha correspondiente?
   - A) Para que coincidan las unidades de EPSS
   - B) Las puntuaciones actuales pueden incluir análisis posteriores a la inclusión en KEV
   - C) Las puntuaciones antiguas siempre son más altas
   - D) NVD las elimina

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Las puntuaciones actuales pueden incluir análisis posteriores a la inclusión en KEV**

**Explicación:**
NVD da prioridad al análisis de las entradas de KEV.

</details>

3. ¿Cuál es la interpretación correcta de 112 frente a 101 (p=0.33)?
   - A) EPSS es claramente mejor
   - B) Ambos detectaron los mismos CVE
   - C) No se puede afirmar que haya una diferencia
   - D) CVSS es claramente mejor

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) No se puede afirmar que haya una diferencia**

**Explicación:**
Solo 54 fueron detectados por ambos, y la diferencia está dentro de lo esperable por azar.

</details>

4. ¿Cuál es la mayor diferencia en el orden mensual?
   - A) CVSS tiene decimales
   - B) EPSS cambia a diario
   - C) KEV es de pago
   - D) Aproximadamente la mitad aún no se había publicado

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Aproximadamente la mitad aún no se había publicado**

**Explicación:**
251 de 494 no se habían publicado cuando se ordenaron.

</details>

5. ¿Qué debe hacer el script si falla la descarga de KEV?
   - A) Marcarlo como desconocido
   - B) Tratar todos los casos como no incluidos
   - C) Usar CVSS como clasificación definitiva
   - D) Salir con el código 0

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Marcarlo como desconocido**

**Explicación:**
«No incluido» y «desconocido» deben seguir siendo distintos.

</details>

[Volver al documento](../../security/25-patch-prioritization.md)
