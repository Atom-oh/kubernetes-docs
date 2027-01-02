# Cuestionario sobre el bloqueo y la detección de la exfiltración de datos mediante consultas DNS

1. ¿Eliminar todas las reglas de salida del grupo de seguridad bloquea las consultas DNS predeterminadas de la VPC?
   - A) Solo agregar una NACL lo bloquea
   - B) Usar la tabla de rutas
   - C) No, filtra con DNS Firewall
   - D) Sí

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) No, filtra con DNS Firewall**

**Explicación:**
Los grupos de seguridad y las NACL no filtran el tráfico del Resolver.

</details>

2. ¿Qué ocurre si hay una regla `ALERT` antes de una regla de bloqueo?
   - A) La regla de bloqueo se evalúa después de la alerta
   - B) Ambas bloquean
   - C) La regla se rechaza
   - D) Las consultas coincidentes pasan y solo generan una alerta

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Las consultas coincidentes pasan y solo generan una alerta**

**Explicación:**
La evaluación se detiene en la primera coincidencia.

</details>

3. ¿Qué riesgo presenta una entrada amplia `*.partner.example`?
   - A) La exfiltración mediante subnombres puede pasar
   - B) Todas las consultas fallan
   - C) El costo pasa a ser 0
   - D) Se ignoran los CNAME

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) La exfiltración mediante subnombres puede pasar**

**Explicación:**
Los nombres bajo un dominio permitido pasan.

</details>

4. Si hay 0 alertas de tunelización LOW, ¿qué afirmación es correcta?
   - A) La detección es del 100 %
   - B) Eso no demuestra que no haya exfiltración
   - C) No hay ninguna
   - D) Se puede eliminar la regla

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Eso no demuestra que no haya exfiltración**

**Explicación:**
La detección puede pasar por alto algunas consultas, y las reglas anteriores pueden consumirlas.

</details>

5. ¿Qué significa que un dominio ocupe un puesto alto en el análisis de registros?
   - A) Que se confirmó que es benigno
   - B) Que es un objetivo para bloquear automáticamente
   - C) Que es un candidato para revisar primero
   - D) Que se confirmó que hay exfiltración

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Que es un candidato para revisar primero**

**Explicación:**
Los dominios legítimos con alta cardinalidad también pueden ocupar puestos altos.

</details>

[Volver al documento](../../security/26-dns-exfiltration-firewall.md)
