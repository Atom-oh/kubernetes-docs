# Verificación de la equivalencia de resultados del código heredado migrado con IA

> **Serie re:Invent 2026 · Parte 30**\
> **Entorno de prueba**: original COBOL de 392 líneas (GnuCOBOL 3.2), destino Java 21, Gemini Helium en Antigravity CLI 1.6.4 (10 ejecuciones por método en nivel bajo y 5 en nivel medio)\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Tanto si primero redactas los requisitos como si traduces directamente, la referencia para determinar la equivalencia es **el resultado del programa original**. Comparar el documento con el código siempre da un resultado satisfactorio cuando ambos comparten el mismo error.

```mermaid
flowchart LR
  I[Frozen inputs] --> O[Run original COBOL] --> G[Expected files + exit code]
  I --> N[Run translated Java<br/>in a container without network] --> C[Byte comparison]
  G --> C
```

## 1. Cómo producir la referencia

Usa el resultado del **mismo compilador y las mismas opciones** que en producción. En este experimento se usó:

```bash
cobc -x -std=ibm -fno-arithmetic-osvs -fbinary-truncate -fsign=ebcdic
```

Se conservaron 48 entradas de puntuación (20 ordinarias y 28 de límites) en un lugar al que el agente no podía acceder, y un caso solo se consideró coincidente si coincidían todos los bytes de los tres archivos de salida y el código de salida. Los compiladores IBM pueden manejar el desbordamiento de manera diferente.

## 2. Reglas que van más allá de la sintaxis: la forma de un campo

| Original | Traducción errónea típica |
|---|---|
| `0 - 1` en `PIC 9` (sin signo) da 1 | -1 |
| `COMPUTE WS-DAYS(PIC 9(3)) = a - b` equivale a `abs(a-b) % 1000` | `a - b` |
| `WRITE NEW-REC FROM ACCT-REC`: los campos que no se modifican conservan sus bytes | Analizar como número y volver a dar formato (`…4` y `…D` se convierten ambos en `D`) |
| Un campo de informe de siete dígitos descarta los dígitos de mayor valor | Imprimirlo todo |

```java
BigDecimal wsDaily = wsRate.divide(BigDecimal.valueOf(wsYearDays), 8, RoundingMode.DOWN); // PIC 9V9(8)
wsDays = Math.abs(wsTxnDay - wsLastDay) % 1000;                                          // PIC 9(3), unsigned
```

Conservar el registro de 80 bytes tal como se leyó y **sobrescribir solo los campos modificados** evita las diferencias entre bytes.

## 3. Resultados (nivel bajo, 10 ejecuciones por método)

| Método | Entradas ordinarias | Media en límites (de 28) | Tiempo | Tokens de salida |
|---|---|---:|---:|---:|
| Traducción directa | 200/200 | 23.4 (21–27) | 60 s | 11.8k |
| Primero, documentar | 200/200 | 24.5 (22–27) | 91 s | 19.0k |
| Traducir y luego revisar de nuevo | 200/200 | 24.8 (23–26) | 73 s | 14.9k |
| Solo documentar | 180/200 | 22.5 (16–26) | 57 s | 10.9k |

- El tiempo y los tokens de «solo documentar» no incluyen la redacción del documento.
- La diferencia de 1.1 casos entre «primero, documentar» y «directa» tuvo un valor p = 25 % en una prueba de permutación, por encima del 2.5 % preestablecido. Eso no demuestra que **no** haya diferencia.
- Para los tres métodos que recibieron el código fuente, probar solo entradas ordinarias habría dado resultados satisfactorios en todos los casos. La mayoría de los 113 fallos en sus 30 ejecuciones se debieron a cómo COBOL almacena los números, no a las reglas de negocio.
- En el nivel medio, los cuatro métodos obtuvieron un promedio de 27.2–27.4. Esa no era la pregunta prevista y refleja el comportamiento de un solo modelo.

## 4. Errores del documento que se trasladaron al código

En diez documentos, 246 de 280 celdas eran correctas, faltaban 32 y 2 eran erróneas. Dos documentos afirmaban que el contador de retiros se desborda y pasa a `9`, y los cuatro programas Java creados a partir de ellos (dos por documento) calcularon `(cnt + 9) % 10` (el original da 1). Revisar el documento no permite detectar este error; solo una entrada que **empiece con una reversión y ningún retiro** lo revela. La traducción directa cometió el mismo error en 2 de 10 ejecuciones.

Asocia a cada oración que exprese una regla una entrada verificada mediante la ejecución del original y marca las oraciones no verificadas con «necesita verificarse con el original». En un pequeño cambio de regla (cinco pares), disponer del documento no cambió el Java resultante; en una ocasión, solo se actualizó el código y el documento quedó desactualizado.

## 5. Procedimiento de verificación

1. Ejecuta el original y conserva los pares de entrada y salida (enmascara los datos personales).
2. Para cada campo, incluye 0, el máximo, el máximo + 1 y valores negativos; añade fechas invertidas, de años bisiestos y de fin de año, un archivo vacío y un orden aleatorio.
3. Dale al agente una sola entrada de práctica con su resultado esperado y oculta las entradas y respuestas de puntuación; bloquea también las lecturas fuera del entorno aislado.
4. Compara los bytes y el código de salida.
5. Registra la causa de cada diferencia y corrige el código y el documento a la vez.

```bash
# The wrong Java from section 4. Needs Java 21 and Python 3 (no COBOL compiler)
git clone --depth 1 https://github.com/Atom-oh/tech-blog.git
cd tech-blog/assets/data/cobol-spec-migration
mkdir -p ~/cobol-lab/java ~/cobol-lab/new
javac -d ~/cobol-lab/java measured/runs/low/spec-01/Intpost.java
cp cases/boundary/b04-reversal-first/*IN ~/cobol-lab/new
java -cp ~/cobol-lab/java Intpost ~/cobol-lab/new
python3 scripts/compare-output.py cases/boundary/b04-reversal-first/ACCTOUT ~/cobol-lab/new/ACCTOUT \
  --lrecl 80 --fields account:1:8,balance:21:11   # exit 0 same, 1 different, 2 cannot compare
```

## 6. Límites

Un programa de 392 líneas y un modelo; no extrapoles estos resultados a sistemas grandes, bases de datos, pantallas ni otros modelos. No se probaron la función de especificaciones de Kiro ni las pruebas basadas en propiedades. La evaluación de los documentos fue un juicio de IA, revisado parcialmente por el agente que los redactó, no por una persona; por eso, la cifra de 246 celdas correctas es generosa.

## Referencias

- [Pedirle a la IA que migre COBOL antiguo (coreano)](https://blog.atomai.click/cobol-spec-migration/) · [fuente, indicaciones, scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/cobol-spec-migration)
- [GnuCOBOL](https://gnucobol.sourceforge.io/) · [Especificaciones de Kiro](https://kiro.dev/docs/specs/)

[Cuestionario](../quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
