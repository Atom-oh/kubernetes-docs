# Autorizar llamadas a herramientas de agentes de IA fuera del modelo: cuestionario

1. En una política de lista de permitidos, ¿qué ocurre con una herramienta de reembolso que se acaba de agregar?
   - A) Se deniega hasta que se agregue un permiso
   - B) Se ejecuta de inmediato
   - C) El modelo decide
   - D) Cambia a `LOG_ONLY`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se deniega hasta que se agregue un permiso**

**Explicación:**
Si no hay ningún permiso coincidente, se deniega por defecto.

</details>

2. ¿Puede una política de 50 000 por llamada detener tres reembolsos de 40 000?
   - A) Sí, el Gateway suma los importes automáticamente
   - B) No, el registro de herramientas debe contabilizar los totales acumulados
   - C) Sí, Cedar recuerda los totales
   - D) Sí, mediante el prompt

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No, el registro de herramientas debe contabilizar los totales acumulados**

**Explicación:**
La política solo evalúa la llamada actual.

</details>

3. ¿Qué código de estado HTTP suele acompañar a una denegación de una política?
   - A) 500
   - B) 429
   - C) 200; por eso hay que comprobar el error de JSON-RPC
   - D) 403

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) 200; por eso hay que comprobar el error de JSON-RPC**

**Explicación:**
Si solo se tiene en cuenta el código de estado, las denegaciones se cuentan como éxitos.

</details>

4. ¿Cómo gestiona el registro las solicitudes simultáneas de forma segura?
   - A) Leer, comprobar y luego escribir
   - B) Pedirle al modelo que ordene las llamadas
   - C) Aumentar el tiempo de espera
   - D) Una actualización condicional que comprueba y registra en una sola solicitud

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Una actualización condicional que comprueba y registra en una sola solicitud**

**Explicación:**
Si los pasos se separan, ambos pueden leer el mismo valor y pasar la comprobación.

</details>

5. Si `LOG_ONLY` muestra 0 denegaciones, ¿qué es lo correcto?
   - A) Verificar con una herramienta de prueba inocua que las denegaciones se contabilicen
   - B) Concluir que todo está bien
   - C) Eliminar la política
   - D) Quitar los permisos

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Verificar con una herramienta de prueba inocua que las denegaciones se contabilicen**

**Explicación:**
Sin permiso del motor, las llamadas se ejecutan sin dejar registro.

</details>

[Volver al documento](../../ai-ml/11-agent-tool-call-authorization.md)
