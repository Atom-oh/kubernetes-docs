# Cuestionario sobre inventario y gestión de propiedad de agentes de IA

1. ¿Pueden los registros de `Converse` por sí solos distinguir una función de traducción de una sola ejecución de un agente?
   - A) Por región
   - B) No, no pueden
   - C) Por `modelId`
   - D) Por hora de llamada

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No, no pueden**

**Explicación:**
Ambos son `Converse`; debes comprobar si hay un bucle en el código.

</details>

2. La detección automática muestra 3. ¿Qué informe es correcto?
   - A) Se eliminaron los demás
   - B) CloudTrail no es necesario
   - C) 3 entre los tipos compatibles; las demás rutas requieren comprobaciones independientes
   - D) La empresa tiene 3 agentes

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) 3 entre los tipos compatibles; las demás rutas requieren comprobaciones independientes**

**Explicación:**
No aparecieron los agentes en Lambda ni en servidores.

</details>

3. ¿Por qué no aparecen las llamadas a `bedrock-mantle` en el historial predeterminado de CloudTrail?
   - A) La llamada falló
   - B) Región diferente
   - C) Tienen más de 90 días
   - D) Son eventos de datos que requieren configuración

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Son eventos de datos que requieren configuración**

**Explicación:**
Según la documentación, se registran como eventos de datos.

</details>

4. Se rechazan las llamadas nuevas justo después de la cuarentena. ¿Qué es correcto?
   - A) El trabajo en curso puede continuar; comprueba el estado y los resultados
   - B) Todo el trabajo se ha detenido
   - C) Se revocaron los permisos del rol
   - D) Se eliminó el registro

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El trabajo en curso puede continuar; comprueba el estado y los resultados**

**Explicación:**
El trabajo continuó hasta los 82–84 s, y los permisos del rol siguen vigentes.

</details>

5. ¿Por qué no se debe confiar únicamente en un prefijo del nombre de sesión de AgentCore?
   - A) El Registry lo sobrescribe
   - B) Cualquiera que pueda asumir el rol puede imitarlo
   - C) Los nombres de sesión están vacíos
   - D) CloudTrail no lo registra

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Cualquiera que pueda asumir el rol puede imitarlo**

**Explicación:**
Haz la comparación con un registro `AssumeRole` que incluya `invokedBy`.

</details>

[Volver al documento](../../security/24-ai-agent-inventory.md)
