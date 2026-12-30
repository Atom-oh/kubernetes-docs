# Cuestionario sobre el alcance de las garantías del aislamiento de VM verificado formalmente

1. Un colega dice que mil millones de operaciones aleatorias equivalen a una prueba. ¿Qué compruebas primero?
   - A) El rango de entradas y configuraciones que utiliza la prueba
   - B) La generación de CPU utilizada
   - C) El nivel de optimización del compilador
   - D) El tamaño del registro de la prueba

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El rango de entradas y configuraciones que utiliza la prueba**

**Explicación:**
Una prueba limitada a 4 VM nunca puede alcanzar un defecto que solo aparece en la VM número 256, por muchas operaciones que ejecute.

</details>

2. El verificador dice `13 verified, 0 errors`, pero una VM nueva lee los datos antiguos. ¿Cuál puede ser la causa?
   - A) Las semillas de la prueba son iguales
   - B) La especificación no dice «inicializado con ceros»
   - C) Verus no comprueba los bucles
   - D) El número de VM supera el rango de `forall`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) La especificación no dice «inicializado con ceros»**

**Explicación:**
El verificador solo comprueba la especificación que se escribió.

</details>

3. ¿Qué afirmación es cierta cuando el cuerpo de una función `external_body` difiere de su contrato?
   - A) El compilador de Rust informa de la diferencia
   - B) Se produce un panic en tiempo de ejecución
   - C) La configuración predeterminada no informa de nada; `--no-cheating` rechaza el marcador en sí
   - D) Verus comprueba el cuerpo y siempre falla

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) La configuración predeterminada no informa de nada; `--no-cheating` rechaza el marcador en sí**

**Explicación:**
Se da por supuesto el contrato sin leer el cuerpo; hace falta una prueba que invoque realmente esa ruta.

</details>

4. ¿Por qué este modelo de Verus no puede abordar el canal de temporización?
   - A) La página es demasiado pequeña
   - B) Solo hay dos VM
   - C) `decreases` es incorrecto
   - D) El modelo no tiene noción del tiempo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) El modelo no tiene noción del tiempo**

**Explicación:**
Solo se modelan cambios de valores, por lo que no se pueden expresar propiedades sobre la duración.

</details>

5. ¿Qué propiedad no figura entre las que menciona el documento técnico?
   - A) disponibilidad
   - B) confidencialidad
   - C) seguridad de la memoria
   - D) corrección funcional

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) disponibilidad**

**Explicación:**
Las propiedades enumeradas no garantizan que el servidor nunca deje de funcionar.

</details>

[Volver al documento](../../security/21-verified-vm-isolation.md)
