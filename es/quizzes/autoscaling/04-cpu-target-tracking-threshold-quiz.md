# Cuestionario sobre cómo establecer un umbral de seguimiento del objetivo de CPU mediante mediciones

1. ¿Qué determina el objetivo de CPU?
   - A) Solo el precio de la instancia
   - B) Solo el número de vCPU
   - C) El tamaño de la memoria
   - D) El límite de latencia, el tiempo hasta disponer de nueva capacidad y la tasa de crecimiento

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El límite de latencia, el tiempo hasta disponer de nueva capacidad y la tasa de crecimiento**

**Explicación:**
El mismo servidor osciló entre el 49 y el 80 %.

</details>

2. ¿Qué es una vCPU de Intel m7i?
   - A) Un hilo SMT
   - B) Un núcleo físico
   - C) Un socket
   - D) Un nodo NUMA

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Un hilo SMT**

**Explicación:**
Una vCPU de Graviton es un núcleo físico.

</details>

3. Con métricas de 1 minuto, ¿qué fue lo que más contribuyó a la espera?
   - A) La compilación de la aplicación
   - B) El tiempo de detección (alarma)
   - C) El arranque de la instancia
   - D) El DNS

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El tiempo de detección (alarma)**

**Explicación:**
Desde la alarma hasta la primera respuesta transcurrieron entre 12 y 20 s.

</details>

4. ¿Qué hizo que la alarma quedara en INSUFFICIENT_DATA?
   - A) Un grupo vacío
   - B) El costo de la monitorización detallada
   - C) Elegir el nombre de la métrica de OpenTelemetry
   - D) Un TargetValue bajo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Elegir el nombre de la métrica de OpenTelemetry**

**Explicación:**
Comprueba el estado de la alarma.

</details>

5. ¿Qué más se debe verificar en un generador de carga?
   - A) El tamaño medio de la respuesta
   - B) La versión de TLS
   - C) El número de regiones
   - D) Si las solicitudes se enviaron según lo previsto

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Si las solicitudes se enviaron según lo previsto**

**Explicación:**
El margen de CPU no fue suficiente.

</details>

[Volver al documento](../../autoscaling/04-cpu-target-tracking-threshold.md)
