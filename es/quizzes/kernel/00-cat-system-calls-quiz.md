# Qué hace el kernel cuando cat lee un archivo: cuestionario

1. Si `openat` devuelve 5, ¿de qué descriptor debe leer `cat`?
   - A) 3, el primer número disponible habitual
   - B) 5, el valor devuelto por `openat`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) 5, el valor devuelto por `openat`**

**Explicación:** Los números de descriptor dependen de las posiciones que ya use el proceso. Para esta apertura, sigue el valor devuelto.

</details>

2. ¿Qué indica `read(5, "hi", 4096) = 2`?
   - A) El kernel copió dos bytes en el búfer.
   - B) El archivo tiene exactamente 4096 bytes.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El kernel copió dos bytes en el búfer.**

**Explicación:** 4096 limita esta solicitud. Por sí sola, una lectura corta no demuestra que el archivo haya llegado a su fin.

</details>

3. ¿Qué código se ejecuta en modo kernel cuando root ejecuta `cat`?
   - A) Todas las instrucciones de `cat`
   - B) El código del kernel que gestiona la llamada al sistema

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) El código del kernel que gestiona la llamada al sistema**

**Explicación:** UID 0 influye en las decisiones de acceso. El programa sigue ejecutando sus propias instrucciones en modo usuario.

</details>

[Qué hace el kernel cuando cat lee un archivo](../../kernel/00-cat-system-calls.md)
