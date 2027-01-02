# Priorización de parches de vulnerabilidades con CVSS, EPSS y KEV

> **Serie re:Invent 2026 · Parte 10**\
> **Datos**: publicación de CISA KEV 2026.12.23, 18 archivos EPSS del primer día de cada mes (de julio de 2025 a diciembre de 2026), réplica de NVD\
> **Recopilado el**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Esta página evalúa, con 18 meses de datos públicos, qué aspectos no detecta el ordenamiento basado solo en la gravedad (principalmente CVSS), y luego propone un procedimiento para reordenar. No se usaron recursos de AWS.

## 1. A qué pregunta responde cada fuente

| Fuente | Pregunta | Formato |
|---|---|---|
| [CVSS](https://www.first.org/cvss/v4-0/specification-document) | Qué gravedad tendría si se explotara | 0–10 (9.0+ Crítica, 7.0 Alta, 4.0 Media) |
| [EPSS](https://www.first.org/epss/) | Probabilidad de que se observe actividad de explotación en un plazo de 30 días | 0–100 %, diaria |
| [KEV](https://www.cisa.gov/known-exploited-vulnerabilities) | Si se ha confirmado la explotación | Incluida o no en la lista de CISA |

La guía de usuario de CVSS indica que [no se debe juzgar el riesgo basándose únicamente en la puntuación base](https://www.first.org/cvss/v4-0/user-guide). Las puntuaciones corresponden a cada CVE, así que tampoco muestran **si una falla se encadena con otra en el mismo servidor**. En los ataques a SharePoint de julio de 2025, CISA describió dos fallas (ambas con puntuaciones de Microsoft inferiores a 9.0) como [utilizadas en conjunto](https://www.cisa.gov/news-events/alerts/2025/07/20/update-microsoft-releases-guidance-exploitation-sharepoint-vulnerabilities), y sus [puntuaciones EPSS se mantuvieron por debajo del 1 %](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) hasta el día en que se incluyeron en KEV (22 de julio).

## 2. Método de puntuación

El período se dividió para evitar el razonamiento circular de «corrige primero las vulnerabilidades de KEV y así detectarás bien las de KEV».

```mermaid
flowchart LR
    A[CVSS and EPSS<br/>as of the 1st] --> B[drop existing KEV]
    B --> C[take top k by CVSS<br/>or by EPSS]
    C --> D[score against CVEs added<br/>to KEV before the next 1st]
```

- 18 rondas, con entre 280 000 y 410 000 CVE clasificadas por ronda. `k` es la cantidad de vulnerabilidades Críticas de ese día (alrededor del 14 % del total). Los objetivos evaluados son los 243 de las 494 nuevas entradas de KEV que ya se habían publicado el día de la clasificación; se esperaría que una selección aleatoria detectara 34.
- Las puntuaciones corresponden a **ese día**. NVD [da prioridad al análisis de las entradas de KEV](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth), por lo que las puntuaciones actuales incorporan conocimiento posterior.
- Las reglas se [fijaron en un archivo](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) antes de ver los resultados. Los empates se cuentan como el valor esperado de una selección aleatoria (25 490 CVE obtuvieron 9.8 el 1 de julio de 2025).

## 3. Resultados

- **214 de 1 867 entradas de KEV (11,5 %)** tienen una puntuación inferior a 7.0, frente al 47,3 % de todas las CVE. CVSS no es inútil, pero aplazar todo lo que esté por debajo de 7 pasa por alto aproximadamente 1 de cada 9 vulnerabilidades explotadas.
- De los 243 objetivos evaluados, «solo Críticas» detectó 112 y **pasó por alto 131** (99 Altas, 30 por debajo de 7 y 2 sin puntuación).

| Condición (CVSS frente a EPSS, detección temprana) | Resultado | Conclusión |
|---|---|---|
| 18 meses, presupuesto equivalente a la cantidad de Críticas | 112 frente a 101 | No se puede afirmar que haya una diferencia (McNemar p=0.33) |
| Últimos 6 meses (EPSS v5), presupuesto equivalente a la cantidad de Críticas | 52 frente a 29 | CVSS lleva ventaja (p=0.0008) |
| Primeros 12 meses (EPSS v4), 10 % superior | 36 frente a 65 | EPSS lleva ventaja |

Con presupuestos pequeños (1–5 %), EPSS detectó más durante todo el período, pero esto no se confirmó en el período del modelo reciente. Con el presupuesto equivalente a la cantidad de Críticas, solo 54 fueron detectadas por ambos, así que depender de uno solo hace que se pasen por alto entre 47 y 58 detectadas por el otro.

**Una brecha mayor que el ordenamiento**: de las 494 CVE recién añadidas a KEV, **251 (51 %) aún no se habían publicado el día del ordenamiento**. El 29 % se incluyó en la lista en el plazo de 1 día desde su publicación, el 44 % en el plazo de 7 días y el 59 % en el plazo de 30 días; la mediana fue de 12 días (calculada después de ver los resultados). Un ciclo mensual llega tarde, sin importar el orden.

## 4. Orden recomendado

Este es el **criterio del autor** a partir de las mediciones y las directrices oficiales.

1. **Primero, las entradas de KEV**, incluso las de puntuación baja ([FIRST también recomienda darles prioridad sin importar EPSS](https://www.first.org/epss/using-epss)). Excepción: una falla que no esté en KEV, pero esté expuesta a Internet, sea automatizable y otorgue control total al explotarse, va antes que las entradas de KEV de servidores internos con un plazo de 14 días.
2. Dentro de ellas, primero los **servidores expuestos a Internet**.
3. Para el resto, **alternar** entre el orden de CVSS y el de EPSS. Un cálculo adicional detectó 115 con el presupuesto equivalente a la cantidad de Críticas, sin quedar por debajo de los 112 detectados por una sola fuente (con el 1 %, EPSS por sí solo fue mejor: 38 frente a 34).
4. En los servidores expuestos, corregir los elementos de gravedad Media durante el mismo cambio de imagen o reinicio (efecto no medido).
5. **Volver a comprobar a diario** si se han añadido nuevas entradas a KEV. Si no puedes aplicar el parche ahora, bloquea primero el acceso o desactiva la función.

Para los plazos, la [BOD 26-04 de CISA](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk) (vinculante para las agencias federales de EE. UU.) es un punto de partida útil. Tiene en cuenta la exposición, KEV, la automatizabilidad y el control total.

| Ubicación | En KEV | No está en KEV |
|---|---|---|
| Expuesta a Internet | 3 días (14 si no es automatizable y el impacto es parcial) | 3 días si es automatizable y otorga control total, 14 si cumple una de esas condiciones, 60 si no cumple ninguna |
| Interna | 3 días si es automatizable y otorga control total; de lo contrario, 14 | 60 días si es automatizable; de lo contrario, en la próxima actualización del sistema |

## 5. Aplícalo a tu lista

[`patch_order.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) se ejecuta con Python 3.9 o posterior y no requiere paquetes adicionales. Léelo antes de ejecutarlo.

```bash
curl -fsSLO https://blog.atomai.click/assets/data/patch-order/scripts/patch_order.py
python3 patch_order.py cves.txt              # one CVE per line
python3 patch_order.py inspector-report.csv  # Amazon Inspector CSV report
```

El script muestra encabezados en coreano. Las filas tienen este aspecto (rango, grupo, CVE, fecha de KEV, EPSS, CVSS):

```text
1     KEV   CVE-2025-4123    2026-12-16    98.81%   6.1
...
6     다음  CVE-2023-38545   -             78.32%   9.8
```

`다음` significa «siguiente»: es el grupo que no pertenece a KEV.

- Descarga los archivos completos de KEV y EPSS y realiza las coincidencias localmente en lugar de consultar cada CVE por separado, así que **tu lista de vulnerabilidades no sale de la máquina**.
- Si no se pueden obtener los datos, informa «desconocido» (`확인 불가`) en lugar de «no está en la lista» y devuelve el código de salida 2. Los elementos sin CVE, como `GHSA-`, solo se cuentan.
- No detecta la exposición del servidor, así que el paso 2 te corresponde a ti. La entrada de Inspector solo se probó con un archivo de muestra generado a partir de los nombres de columna documentados en el [informe CSV](https://docs.aws.amazon.com/inspector/latest/user/findings-managing-exporting-reports.html).

La alternancia intercala las dos listas ordenadas y omite las CVE ya seleccionadas; los empates se resuelven según la otra puntuación y, después, el ID de CVE, por lo que el resultado es reproducible.

## 6. Métricas

En vez de contar hallazgos, mide el tiempo desde el **inicio** (momento en que se incluye en KEV o, si ya estaba incluida, momento de la primera detección) hasta el **final** (un nuevo análisis confirma que ya no está) e informa del **elemento abierto durante más tiempo**, en lugar del promedio. Aplicar un parche no significa que el problema haya terminado: es posible que aún se esté ejecutando un kernel antiguo.

## Límites

- Los datos no permiten medir con qué frecuencia se encadenan las vulnerabilidades; solo muestran que también se explotan vulnerabilidades de gravedad baja.
- KEV incluye solo una parte de las vulnerabilidades explotadas y puede llevar retraso. EPSS [aprende a partir de observaciones de explotación](https://www.first.org/epss/how-it-works) y predice una noción más amplia de actividad, así que esto no es una evaluación de EPSS.
- McNemar presupone que las CVE son independientes, por lo que el valor p podría estar subestimado. Los rangos con muchos empates se evaluaron mediante intervalos de confianza del 95 % con bootstrap a nivel mensual.
- No se ha verificado que la lista de una sola organización muestre las mismas proporciones. Se utilizan datos de NVD sin respaldo de NVD; los datos de EPSS son de [FIRST](https://www.first.org/epss).

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/patch-order/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)
- [Aviso de CISA/FBI sobre Ivanti CSA](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-022a) · [Descargas de EPSS](https://www.first.org/epss/data) · [NVD](https://nvd.nist.gov/)
- [Cuestionario](../quizzes/security/25-patch-prioritization-quiz.md)
