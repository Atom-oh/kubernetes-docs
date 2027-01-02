# Alcance de la garantía del aislamiento de VM verificado formalmente

> **Serie re:Invent 2026 · Parte 5**\
> **Entorno de prueba**: Verus 0.2026.12.20, Rust 1.100.1, contenedor de Ubuntu 24.04 en Linux arm64\
> **Última actualización**: 28 de diciembre de 2026

AWS presenta Nitro Isolation Engine como el componente cuyo aislamiento de VM cuenta con una prueba verificada por máquina. Esta página explica **qué especificación, sobre qué modelo y bajo qué supuestos** garantiza dicha prueba. Un pequeño modelo en Rust, probado con Verus, demuestra tres formas en las que la verificación formal puede quedarse corta.

Esta página no prueba el motor. Los resultados experimentales que se muestran a continuación no demuestran que Nitro Isolation Engine sea seguro ni que sea inseguro.

## 1. Dónde se sitúa Nitro Isolation Engine

Nitro Isolation Engine es un programa en Rust que se ocupa de la parte del hipervisor encargada del aislamiento de VM. El resto del hipervisor no accede directamente a la memoria de los invitados; le solicita operaciones al motor mediante hipercalls definidas. Según AWS, se presentó por primera vez en re:Invent 2025 y está [disponible en todas las instancias Graviton5 desde el 11 de junio de 2026](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/).

```mermaid
flowchart TB
    VMA[Guest VM A] --> HV
    VMB[Guest VM B] --> HV
    HV[Hypervisor<br/>scheduling, devices] -->|hypercall| NIE[Nitro Isolation Engine<br/>Rust: VM creation, vCPU, memory]
    NIE --> HW[Graviton5 hardware]
    PROOF[Isabelle/HOL proof<br/>over a µRust model] -. verifies .-> NIE
```

El tamaño de la prueba depende de la fecha de la fuente: unas 260.000 líneas ([anuncio de TYPES](https://lists.seas.upenn.edu/pipermail/types-announce/2025/012222.html), diciembre de 2025) y unas 330.000 líneas ([documento técnico](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf), junio de 2026). Estas cifras incluyen líneas del **modelo y de la prueba**. No representan ni el tamaño del código del motor ni el alcance de la garantía.

## 2. Comparación entre pruebas y verificación

| Aspecto | Pruebas aleatorias | Verificación formal |
|---|---|---|
| Qué cubre | Las entradas que se ejecutaron realmente | Todas las entradas incluidas en el modelo |
| Precondición | La configuración de prueba debe llegar a la condición del defecto | El modelo y los supuestos deben corresponderse con la realidad |
| Qué significa un fallo | Se ejecutó un contraejemplo | **No se pudo demostrar** que se cumpliera la propiedad |

El ejemplo del documento técnico: una instrucción con tres argumentos de 64 bits tiene 2^192 entradas. Las pruebas exhaustivas son imposibles; una prueba trata «cualquier valor» de una sola vez.

## 3. Un pequeño modelo reproducible

Unas 90 líneas de Rust modelan cómo un hipervisor entrega páginas a las VM y las recupera, con unas 110 líneas de especificación e indicaciones para la prueba. Una página con `owner[p] == 0` está libre; `vm + 1` significa que pertenece a esa VM. Las dos propiedades corresponden a la **propiedad única** y al **borrado antes de reutilizar** del documento técnico.

```mermaid
sequenceDiagram
    participant A as VM A
    participant E as page allocator
    participant B as VM B
    A->>E: alloc(slot)
    E-->>A: zero-filled page p, owner[p]=A+1
    A->>E: write(p, secret)
    A->>E: release(slot)
    E->>E: scrub(p): zero every word
    E->>E: owner[p]=0
    B->>E: alloc(slot)
    E-->>B: page p (contents are 0)
```

La postcondición de una asignación satisfactoria afirma tanto que la nueva página está a cero como que **lo que ve cualquier otra VM no cambia**.

```rust
if ok {
    &&& valid(w, vm, slot)
    &&& !mapped(w, vm, slot)
    &&& w2 =~~= put(w, vm, slot, Some(zeros(words)))
}
```

La propiedad única es una afirmación cuantificada universalmente sobre toda la tabla. Debido al `forall`, una sola prueba sirve para 4 VM o para 256.

Verus verifica [una función a la vez](https://verus-lang.github.io/verus/guide/requires_ensures.html). Al comprobar `release`, solo usa el `ensures` de `scrub`, no su cuerpo.

```rust
pub fn release(&mut self, vm: usize, slot: usize) -> (ok: bool)
    requires old(self).inv(),
    ensures final(self).inv(), final(self).words == old(self).words, final(self).slots == old(self).slots,
        release_ok(old(self).world(), final(self).world(), vm, slot, ok),
{
    match self.lookup(vm, slot) {
        None => false,
        Some(p) => {
            self.scrub(p);
            self.table[vm][slot] = None;
            self.owner[p] = 0;
            true
        }
    }
}
```

Los bucles también se [verifican de forma aislada](https://verus-lang.github.io/verus/guide/while.html), así que necesitan una cláusula `invariant` y otra `decreases` que demuestre la terminación.

### Ejecución

Solo se necesitan git y Docker (aproximadamente 1 GB de imagen, sin cuenta de AWS; no se ejecutó en x86).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/verified-vm-isolation
cd assets/data/verified-vm-isolation/scripts
docker build -t page-proof .
docker run --rm -it page-proof
```

```text
$ verus --no-cheating src/main.rs
verification results:: 13 verified, 0 errors
$ patch -p1 < variants/01-bug.patch      # removes the scrub call in release()
$ verus src/main.rs
error: postcondition not satisfied
verification results:: 12 verified, 1 errors
```

`--no-cheating` rechaza marcadores como `external_body`, que indican al verificador que confíe en lugar de comprobar.

## 4. Comparación de 10 defectos

Los defectos y la cantidad de pruebas se [fijaron antes de las ejecuciones](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/verified-vm-isolation/plan.md). Las pruebas utilizaron `uniform`, que extrae valores de manera uniforme, y `edge`, que incorpora valores límite como 0, el máximo y entre 255 y 257 VM. Después de cada operación, el estado de todas las VM se compara con un modelo de referencia escrito por separado.

- **Siete defectos** también fueron detectados por `uniform`, con una mediana de entre la operación 19 y la 2.102 (el más tardío, en la 5.967).
- **El defecto 7** (omite el borrado tras comprobar solo los 32 bits inferiores): `edge` lo detectó de inmediato; `uniform` no lo detectó.
- **El defecto 8** (el número del propietario se almacena en `u8`, por lo que la VM número 256 parece no tener propietario): `uniform`, fijado en 4 VM, no puede llegar a ese caso (`edge` incorpora rondas con entre 255 y 257 VM).
- **El defecto 9** (el contador de escrituras está en `u8` y vuelve a 0 tras 256): las rondas de 200 operaciones no pueden llegar a ese caso, y tampoco lo detectó `uniform` al ampliarlo a 5.000 operaciones por ronda.
- **La prueba rechazó los 10.** Con 1.000 millones de operaciones cada uno, `uniform` no detectó 3 defectos y `edge` no detectó 1.

La prueba no encuentra un valor que active el defecto. Informa de **la línea cuyo cumplimiento no se puede demostrar**.

```text
error: invariant not satisfied before loop
  --> src/pages.rs:76:23
76 |             invariant me == vm + 1, *self == *old(self), self.inv(), p <= self.owner@.len(),
   |                       ^^^^^^^^^^^^
note: recommendation not met: value may be out of range of the target type …
73 |         let me = (vm + 1) as u8;
```

A la inversa, **que una prueba falle no significa necesariamente que haya un defecto.** Borrar una página desde el final da el mismo resultado, pero se rechaza porque el invariante «las primeras i palabras son 0» ya no se cumple; al cambiar las líneas `invariant` y `decreases`, la prueba pasa. Mantener la prueba al día tiene un coste cuando se modifica el código.

## 5. Tres formas de pasar la prueba y aun así filtrar información

Las tres variantes indican `13 verified, 0 errors`.

| Tipo | Variante | `--no-cheating` | Pruebas aleatorias, 1.000 millones de operaciones |
|---|---|---|---|
| A. Especificación incompleta | Elimina «a cero» de la postcondición y del invariante de asignación, y luego elimina el borrado | Pasa | Ambos modos lo detectaron en las 5 semillas (operaciones 16–88) |
| B. Supuesto de confianza incorrecto | Declara con `external_body` que se borran 16 palabras, pero borra 8 | **Rechazado** | Ambos pasan (nunca se alcanza esa ruta) |
| C. Canal fuera del modelo | Omite el borrado de las páginas en las que nunca se escribió | Pasa | Pasa |

**A. Especificación incompleta.** La herramienta comprueba exactamente lo que está escrito. Sin «a cero», también pasa el código en el que una VM nueva lee los datos de la VM anterior.

```text
$ /tmp/A-spec-gap peek
VM 1이 새 페이지를 받음: true
VM 1이 읽은 내용: VM0-secret-key-0123456789-abcdef
```

El programa imprime en coreano: «La VM 1 recibió una página nueva» y «contenido leído por la VM 1».

**B. Supuesto de confianza.** [`external_body`](https://verus-lang.github.io/verus/guide/reference-attributes.html) da por sentado el contrato sin examinar el cuerpo y, de forma predeterminada, nada informa de una discrepancia. Las páginas de prueba tenían como máximo 8 palabras, así que nunca se llamó a esta ruta. Al aumentar únicamente el tamaño de página a 32 palabras en la prueba `uniform`, se detectó el defecto en un máximo de 141 operaciones para las 5 semillas. Las pruebas complementan lo que da por sentado una prueba formal, **solo cuando la configuración realmente ejecuta ese código**.

**C. Canal temporal.** El modelo no incluye el tiempo, así que no se puede expresar ninguna propiedad temporal. La tabla muestra el acierto al adivinar si una VM escribió en memoria basándose en la duración de la llamada `destroy`, que limpia 256 páginas (1 MiB), con 25 semillas y 25.000 intentos por variante.

| Código | Aciertos |
|---|---|
| Solo borra las páginas escritas (C) | 24.999 / 25.000 |
| Siempre borra (correcto) | 12.824 / 25.000 (51,3 %) |

En C, la llamada tarda aproximadamente 0,7 µs cuando no se escribió nada y suele tardar unos 52 µs cuando sí se escribió (en ocasiones, más de 90 µs). La máquina también ejecutaba otras tareas, así que solo es significativa la separación entre las dos distribuciones, no los valores absolutos. Al recalcularlo por semilla, el 51,3 % del código correcto da t≈2.1; es probable que haya un sesgo real, pero no constituye una prueba sólida y no se identificó su causa. Esto se midió dentro de un mismo programa, no entre VM.

Incluso cuando se cumplen ambas propiedades, **las propiedades que van más allá de ellas deben especificarse por separado**. Con una sola página, la respuesta «no quedan páginas» bastó para que la VM 0 transmitiera un valor a la VM 1, y el código que no restablece `owner` al liberar obtuvo `13 verified`, pero falló a partir de la tercera asignación.

## 6. Supuestos y alcance indicados en los documentos del motor

Lo siguiente resume documentos de AWS y no se verificó de forma independiente (consultado el 27 de diciembre de 2026).

| Área | Qué indican los documentos | Mitigación (documentos) |
|---|---|---|
| Especificación | Se supone que coincide con la intención. Si los flujos de información permitidos se especifican de forma demasiado amplia, la prueba se cumple, pero la garantía es más débil | Los equipos de desarrollo y verificación comparten la especificación; los elementos de desclasificación se enumeran explícitamente |
| Supuestos de confianza | Compilador de Rust, hardware Graviton5, cargador de arranque y firmware, núcleo y entorno de ejecución de Isabelle, traducción manual de Rust→µRust, disposición simplificada de los bits de la tabla de páginas | Para el compilador, la traducción y la tabla de páginas: reproducir trazas del binario real frente al modelo (solo en parte para el hardware). Se supone que el cargador de arranque y el firmware son correctos |
| Fuera del modelo | Caché, predicción de saltos, ejecución especulativa | Los secretos se mantienen fuera del espacio de direcciones del motor (salvo mientras se ejecuta esa VM); no se comparte la caché L1 |
| Alcance | Creación y configuración de VM, administración de vCPU y memoria. Gestión de abortos, en parte. No se incluyen administración de dispositivos, interrupciones virtuales, actualización en vivo ni migración. La ejecución concurrente en varias CPU no forma parte del modelo | Pruebas convencionales y reglas de bloqueo; el bloqueo se prueba por separado con Iris y Verus. Los errores de código fuera del modelo todavía pueden invalidar la prueba |

Las propiedades que se mencionan son confidencialidad e integridad, corrección funcional, ausencia de errores en tiempo de ejecución y seguridad de memoria. **La disponibilidad no está entre ellas.** Que las operaciones cubiertas terminen y que los bloqueos no produzcan interbloqueos no es lo mismo que afirmar que «el servidor nunca se detiene». Las vulnerabilidades dentro de un invitado y la configuración de grupos de seguridad no guardan relación con esta prueba.

El documento técnico afirma que siempre se realiza el borrado antes de reutilizar una página y que el nuevo propietario no puede verla antes de que termine el borrado. Leída literalmente, esta afirmación tampoco omite las páginas que ya están a cero. Solo a partir de esa frase no se pudo determinar si la propiedad demostrada es «se realiza una operación de borrado» o «el contenido que ve el nuevo propietario está a cero». En este último caso, también podría pasar código que omita el borrado, como en el tipo C (esta es una interpretación). No se encontró en el documento técnico ningún análisis de canales que filtren información por el propio tiempo de procesamiento.

## 7. Lista de comprobación para «verificado formalmente»

1. ¿Qué propiedad se demostró (confidencialidad, seguridad de memoria, corrección funcional, …)?
2. ¿Hasta dónde llega el alcance y cómo se comprueba el resto?
3. ¿Qué se da por sentado (compilador, hardware, herramienta de prueba, modelo escrito a mano)?
4. ¿Qué impide los canales que no están en el modelo (tiempo, caché, concurrencia, agotamiento de recursos)?
5. ¿El código que se ejecuta es el mismo que se probó? El documento técnico indica que la versión probada se confirma de forma remota durante el arranque y que las actualizaciones en vivo agregan registros firmados (la propia función de actualización queda fuera de la prueba). No se encontró en los documentos si se vuelve a probar cada implementación.
6. ¿Puede comprobarlo un tercero? En junio de 2026, AWS dijo que **planea** permitir que se revisen el código fuente y las pruebas; no se confirmó si eso ya ocurrió. Las herramientas [AutoCorrode](https://github.com/awslabs/AutoCorrode) utilizadas para la prueba son públicas.

## Alcance y límites de las mediciones

- Ejecutado directamente: pruebas de 24 variantes de código, dos tipos de pruebas aleatorias por defecto (5 semillas, hasta 200 millones de operaciones por semilla) y el experimento temporal (25.000 intentos por variante).
- Añadido posteriormente: la prueba con páginas de 32 palabras, la prueba con rondas de 5.000 operaciones y una repetición del experimento temporal con 25 semillas (no se usa el 52,3 % obtenido para el código correcto con las primeras 5 semillas).
- El modelo cubre únicamente la ejecución secuencial en una CPU: no incluye varias CPU, dispositivos ni cachés.
- No confirmado: el comportamiento real del motor, sus archivos de prueba ni la ejecución en x86.

## Referencias

- [Artículo fuente (en coreano)](https://blog.atomai.click/verified-vm-isolation/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/verified-vm-isolation)
- [Presentación de Nitro Isolation Engine](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/) · [Documento técnico](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)
- [Amazon Science: estructura de la prueba](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) · [Resumen de ITP 2026](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2026.1)
- [Guía de Verus](https://verus-lang.github.io/verus/guide/) · [Kani](https://model-checking.github.io/kani/)
- [Contenedores que comparten el kernel](../kernel/04-containers-share-kernel.md) · [Cuestionario](../quizzes/security/21-verified-vm-isolation-quiz.md)
