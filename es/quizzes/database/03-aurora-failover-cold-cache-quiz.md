# Cuestionario sobre la gestión de la caché de búfer y la caché del clúster tras una conmutación por error de Aurora PostgreSQL

1. ¿Qué se pasa por alto en un simulacro de conmutación por error si solo se comprueba que las escrituras se hayan realizado correctamente?
   - A) La capacidad de almacenamiento
   - B) La política de IAM
   - C) El nombre del grupo de parámetros
   - D) La latencia y los fallos provocados por una caché fría

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) La latencia y los fallos provocados por una caché fría**

**Explicación:**
Las escrituras respondieron en 0,5 s, pero la p50 tardó 118 s.

</details>

2. ¿Cuál de las siguientes es una condición para designar un lector de CCM?
   - A) Un lector de nivel 0 con la misma clase y tamaño que el escritor
   - B) Varios lectores de nivel 0
   - C) Una instancia más pequeña
   - D) Nivel 15

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Un lector de nivel 0 con la misma clase y tamaño que el escritor**

**Explicación:**
Estas son las condiciones documentadas.

</details>

3. ¿Qué se observó con un valor ligeramente menor de `shared_buffers`?
   - A) CCM cambia el nivel
   - B) Puede que no se caliente aunque el estado indique 100 %
   - C) El clúster se detiene
   - D) Se corrige automáticamente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Puede que no se caliente aunque el estado indique 100 %**

**Explicación:**
Comprueba pg_buffercache en el lector.

</details>

4. Según el cálculo h⁸, ¿qué tasa de aciertos se necesita aproximadamente para la p50?
   - A) 75 %
   - B) 99,99 %
   - C) 91,7 %
   - D) 50 %

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) 91,7 %**

**Explicación:**
Se resuelve h⁸ = 0.5.

</details>

5. ¿Qué ocurrió con CCM activado y un lector atendiendo otra tabla?
   - A) Recuperación inmediata
   - B) Falló la conmutación por error
   - C) El escritor no cambió
   - D) El impacto inicial fue menor, pero la recuperación apenas fue más rápida

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El impacto inicial fue menor, pero la recuperación apenas fue más rápida**

**Explicación:**
No se determinó la causa de la recuperación lenta. La contención de la caché parece explicar únicamente por qué la caché del lector estaba llena al 73 %.

</details>

[Volver al documento](../../database/03-aurora-failover-cold-cache.md)
