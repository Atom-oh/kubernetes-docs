# Cuestionario sobre los criterios para aprobar automáticamente cambios en políticas de IAM

1. ¿Por qué no aprobar automáticamente un cambio para el que `ValidatePolicy` no muestra ninguna advertencia?
   - A) No puede leer las políticas de confianza
   - B) Comprueba la sintaxis y las prácticas recomendadas, no el alcance aprobado
   - C) Siempre devuelve un fallo
   - D) La llamada es de pago

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Comprueba la sintaxis y las prácticas recomendadas, no el alcance aprobado**

**Explicación:**
Incluso `s3:*` en todos los recursos no generó ninguna advertencia de seguridad.

</details>

2. ¿Por qué quitar un `Deny` puede devolver `PASS` si solo se compara el documento modificado?
   - A) La versión de la API es antigua
   - B) Los roles no pueden incluir `Deny`
   - C) El alcance de los permisos de ese documento no aumentó y no se ven las demás políticas
   - D) Nunca se comprueba `Deny`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El alcance de los permisos de ese documento no aumentó y no se ven las demás políticas**

**Explicación:**
Añade a ambos el mismo permiso para todos los recursos y compara solo los `Deny`.

</details>

3. ¿Cuál debería ser el veredicto predeterminado de la función de decisión?
   - A) Aprobar automáticamente
   - B) Rechazar
   - C) Aleatorio
   - D) Revisión humana

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Revisión humana**

**Explicación:**
Aprueba solo cuando se superan todas las comprobaciones requeridas; los estados desconocidos deben revisarse.

</details>

4. `s3:ListAllMyBuckets`, en la lista de bajo riesgo, se bloqueó en exceso. ¿Cuál parece ser el motivo?
   - A) Se consideró que `Resource: *` incluía el recurso crítico
   - B) Un error 429
   - C) Falta una clave de condición
   - D) El `Version` de la política

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se consideró que `Resource: *` incluía el recurso crítico**

**Explicación:**
No se detecta cualquier `*`; `sqs:ListQueues` se aprobó en la misma prueba.

</details>

5. ¿De dónde deberían proceder la lista de bajo riesgo y el script de comprobación?
   - A) De la descripción del PR
   - B) De una rama protegida que quien solicita el cambio no pueda editar
   - C) De archivos incluidos en la solicitud de cambio
   - D) Del equipo de quien solicita el cambio

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) De una rama protegida que quien solicita el cambio no pueda editar**

**Explicación:**
Si se incluyen en la solicitud, quien solicita el cambio puede ampliar la lista y aprobarse a sí mismo.

</details>

[Volver al documento](../../security/23-iam-policy-auto-approval.md)
