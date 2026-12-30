# Cuestionario: bloquear el acceso de los Pod a las credenciales del nodo y revocar sesiones

1. ¿Qué afirmación sobre la ruta de IMDS de un Pod que usa Pod Identity es correcta?
   - A) Pod Identity bloquea la ruta automáticamente
   - B) Se elimina el rol del nodo
   - C) Solo se bloquea IMDSv1
   - D) Aún puede obtener credenciales del rol del nodo, a menos que se bloquee la ruta

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Aún puede obtener credenciales del rol del nodo, a menos que se bloquee la ruta**

**Explicación:**
El SDK simplemente usa primero el rol dedicado.

</details>

2. ¿Qué no bloquea el límite de saltos 1?
   - A) Un Pod con hostNetwork
   - B) Una solicitud de token de IMDSv2 de un Pod normal
   - C) Los Pod normales en todos los espacios de nombres
   - D) Un Pod normal que usa IRSA

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Un Pod con hostNetwork**

**Explicación:**
hostNetwork usa directamente la red del nodo.

</details>

3. Si primero revocas y dejas IMDS abierto, ¿qué sucede?
   - A) No se emiten credenciales
   - B) Se pueden volver a obtener credenciales nuevas
   - C) Los nodos pasan a NotReady
   - D) Se deshabilita el rol

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Se pueden volver a obtener credenciales nuevas**

**Explicación:**
Se emite una sesión nueva después del punto de corte. Bloquea primero.

</details>

4. Después de la revocación, todos los nodos aparecen como Ready. ¿Qué se deduce?
   - A) La revocación falló
   - B) El acceso a S3 funciona con normalidad
   - C) Inicia un Pod nuevo y comprueba la extracción de la imagen, la IP y Pod Identity
   - D) No hay ningún problema

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Inicia un Pod nuevo y comprueba la extracción de la imagen, la IP y Pod Identity**

**Explicación:**
GetCallerIdentity no se puede denegar, así que los nodos siguen en estado Ready.

</details>

[Volver al documento](../../security/30-node-credential-exposure-response.md)
