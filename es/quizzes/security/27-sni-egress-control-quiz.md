# Cuestionario: Bloqueo de la suplantación de SNI con validación de IP resueltas por Route 53

1. Con una lista de permitidos basada únicamente en SNI, ¿qué ocurre si el nombre SNI corresponde a un dominio permitido, pero la IP pertenece a otro servidor?
   - A) El firewall no puede verlo
   - B) Se permite
   - C) Siempre se bloquea
   - D) DNS lo rechaza

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Se permite**

**Explicación:**
El cliente elige el SNI; no está vinculado a la IP.

</details>

2. ¿Qué limitación tiene comprobar únicamente la política?
   - A) Se permite todo el tráfico UDP
   - B) Los registros desaparecen
   - C) Se permite cualquier IP resuelta con cualquier nombre
   - D) Se permiten las IP que nunca se resolvieron

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Se permite cualquier IP resuelta con cualquier nombre**

**Explicación:**
Solo la condición de la regla comprueba el nombre.

</details>

3. ¿Por qué se bloquea un servidor que está en una AZ distinta de la del firewall?
   - A) Las tablas de rutas ignoran la AZ
   - B) El SNI es específico de cada AZ
   - C) Hay un retraso en CloudWatch
   - D) Los registros de búsqueda son específicos de cada AZ

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Los registros de búsqueda son específicos de cada AZ**

**Explicación:**
Coloca un endpoint en cada AZ.

</details>

4. ¿Qué ocurre al añadir una regla con una condición de nombre mientras la política está en `ALERT`?
   - A) Las conexiones que no coincidan se bloquean de inmediato
   - B) Todo se registra únicamente
   - C) La política pasa a REJECT
   - D) No tiene ningún efecto

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Las conexiones que no coincidan se bloquean de inmediato**

**Explicación:**
`ALERT` se aplica únicamente a la comprobación de la política.

</details>

5. ¿Qué no bloquea esto?
   - A) Una consulta UDP 53 a una IP de DNS externa que nunca se consultó
   - B) El acceso al bucket de otro tenant a través del endpoint de S3 permitido
   - C) Una conexión directa a una IP sin consulta previa
   - D) La suplantación de SNI con otro nombre (con una condición de nombre)

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El acceso al bucket de otro tenant a través del endpoint de S3 permitido**

**Explicación:**
El nombre y la IP son auténticos, por lo que se necesita una política de endpoint.

</details>

[Volver al documento](../../security/27-sni-egress-control.md)
