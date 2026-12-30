# Cuestionario sobre la conmutación por error de bases de datos autogestionadas en EC2 con volúmenes EBS Multi-AZ

1. La instancia principal falla. ¿Qué hace por sí solo el volumen Multi-AZ?
   - A) Conmuta automáticamente por error
   - B) Inicia la base de datos
   - C) Cambia el DNS
   - D) Conserva los datos en la otra AZ; debes invocar la conmutación por error

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Conserva los datos en la otra AZ; debes invocar la conmutación por error**

**Explicación:**
Implementas la llamada `FailoverVolumes`.

</details>

2. ¿Qué determina principalmente el RTO de M?
   - A) La recuperación tras el fallo de los registros redo/WAL restantes
   - B) El tiempo de conmutación por error del volumen
   - C) Solo el TTL del DNS
   - D) El nombre del tipo de instancia

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La recuperación tras el fallo de los registros redo/WAL restantes**

**Explicación:**
La recuperación representaba entre el 84 % y el 90 % de la diferencia.

</details>

3. ¿Cómo debe configurarse `SourceActiveAvailabilityZone`?
   - A) Déjalo vacío
   - B) Fija la AZ original de la instancia principal en la configuración
   - C) Lee DescribeVolumes cada vez
   - D) La AZ de reserva

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Fija la AZ original de la instancia principal en la configuración**

**Explicación:**
Volver a leerlo puede hacer que el volumen regrese.

</details>

4. ¿Por qué no basta con una comprobación TCP para PostgreSQL?
   - A) Los cortafuegos siempre la bloquean
   - B) El puerto cambia
   - C) Sigue escuchando, pero rechaza conexiones durante el apagado
   - D) No usa TCP

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Sigue escuchando, pero rechaza conexiones durante el apagado**

**Explicación:**
Compruébalo en el nivel del protocolo.

</details>

5. En una conmutación por error falsa, ¿qué no hace el aislamiento?
   - A) Bloquear la E/S de la instancia principal anterior
   - B) Evitar la divergencia
   - C) Las escrituras en la nueva instancia principal
   - D) Cortar las conexiones de los clientes a la instancia principal anterior

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Cortar las conexiones de los clientes a la instancia principal anterior**

**Explicación:**
Se necesitan tiempos de espera para los clientes.

</details>

[Volver al documento](../../storage/03-ebs-multi-az-db-failover.md)
