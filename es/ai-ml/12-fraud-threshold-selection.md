# Elegir un umbral de detección de fraude según el costo de los errores

> **Serie re:Invent 2026 · Parte 29**\
> **Entorno de prueba**: Arm Linux, Python 3.12.13, XGBoost 3.5.0, NumPy 2.5.5, transacciones europeas con tarjeta de ULB/Worldline (dos días, septiembre de 2013)\
> **Medición**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

Un clasificador asigna una puntuación a cada transacción y el **umbral** determina si se bloquea. Establece el umbral según el costo de no detectar un fraude y el costo de bloquear por error a un cliente, no según la exactitud.

## 1. Por qué la exactitud no ayuda

El conjunto de evaluación contiene 92,198 transacciones y 114 fraudes. Permitir todas las transacciones da una exactitud del 99.88 %; un umbral que bloquea el 79 % de los fraudes da una exactitud del 99.89 %. En su lugar, cuenta los **fraudes no detectados** y los **bloqueos falsos**.

## 2. Diseño de la evaluación

| Período | Función | Transacciones | Fraudes |
|---|---|---:|---:|
| Primeras 24 horas | Entrenamiento | 144,236 | 272 |
| Siguientes 12 horas | Selección del umbral | 47,292 | 87 |
| Últimas 12 horas | Evaluación | 92,198 | 114 |

```mermaid
flowchart LR
  T[Training window] --> M[XGBoost] --> P[Pick threshold on selection window] --> E[Evaluate once on scoring window]
```

```python
PARAMS = dict(objective="binary:logistic", tree_method="hist", max_depth=4,
              eta=.1, subsample=.8, colsample_bytree=.8, nthread=1)
ROUNDS = 300  # fixed; no early stopping on the selection window
```

Primero establece un límite, «como máximo N transacciones legítimas por cada 10,000», y luego elige el umbral más bajo que lo respete en el período de selección. La regla es `score >= threshold`, así que, si `g` representa las puntuaciones de las transacciones legítimas del período de selección, ordenadas de mayor a menor, usa `np.nextafter(g[floor(N × len(g) / 10000)], inf)`, es decir, el siguiente número de punto flotante. Para N=10, el índice es 47.

## 3. Ampliar el límite

| Límite de transacciones legítimas (por cada 10,000) | Fraudes bloqueados (de 114) | Bloqueos falsos (conjunto de evaluación completo) | Umbral |
|---:|---:|---:|---:|
| 1 | 52 (intervalo del 95 %: 37–55 %) | 0 | 0.996 |
| 5 | 86 (67–82 %) | 24 | 0.619 |
| 10 | 90 (71–85 %) | 73 | 0.105 |
| 20 | 91 (72–86 %) | 162 | 0.019 |
| 100 | 95 (75–89 %) | 913 | 0.0016 |

Al pasar de 5 a 100, se bloquean nueve fraudes más y 889 transacciones legítimas más. Es difícil detectar fraudes con puntuaciones bajas reduciendo el umbral; hacen falta nuevas características. El límite alcanzado en el período de selección no se cumple exactamente más adelante (un límite de 10 dio 7.9), así que vuelve a contar después del despliegue.

### Efecto de la tasa base

Calculado con `precision = p × 0.789 / (p × 0.789 + (1 - p) × 0.00079)`, suponiendo que el rendimiento se mantiene: con una tasa de fraude de 1 por cada 10,000, la precisión es del 9 %; con una tasa de 10, es del 50 %; con una tasa de 100, es del 91 %. No copies la precisión de otro servicio.

## 4. Elegir según el costo

```text
cost = missed_fraud × C_miss + false_block × C_block
```

Elige el valor de costo mínimo en el período de selección. Para `C_miss / C_block` igual a 1, fue 0.960; para 10, 0.345; para 100, 0.0075; y para 1,000, 0.0002. Difiere hasta aproximadamente cinco veces de la fórmula `1/(1+r)`, que trata las puntuaciones como probabilidades, así que elige a partir de datos anteriores. Solo con una proporción de 1,000, de nueve proporciones, se podría decir que superó 0.5; una elección hecha a partir de 87 fraudes solo establece la dirección general.

```bash
python3 threshold.py pick.csv.gz --check final.csv.gz --miss 100 --block 1 --review 0.5
```

`threshold.py` y los archivos de entrada están en los [datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost).

### Decisión en tres niveles

Los umbrales separados de rechazo y revisión envían a una persona solo las transacciones ambiguas. Suponiendo una revisión perfecta, 29.8 revisiones por cada 10,000 dieron un costo de 255 (268 con un solo umbral). Suponiendo una precisión del 90 % por parte del revisor (`--human 0.9`), el costo subió a 265 y la mejora casi desapareció. La precisión es un supuesto que no se midió, así que mide el desempeño de tus revisores antes de adoptar esta estrategia.

## 5. Trampas de evaluación y operación

- Veinte divisiones aleatorias bloquearon entre el 81 % y el 90 % de los fraudes, por encima de la división ordenada por tiempo (78.9 %). Evaluar solo las últimas 12 horas dio una media similar, del 77.7 %. Toma la evaluación del **período siguiente** como referencia.
- Entrenar diez veces cambiando solo la semilla dio umbrales de 0.095 a 0.160 para el mismo límite. **Versiona juntos el modelo y el umbral** (por ejemplo, en un único valor de Parameter Store).
- La reversión de la protección de despliegue de SageMaker requiere una alarma de CloudWatch. La tasa de errores y la latencia por sí solas no detectan un modelo que bloquea a muchos clientes legítimos, así que configura también una alarma para la **tasa de bloqueos** (una sugerencia, no probada).
- Si no hay forma de confirmar las transacciones bloqueadas, se subcuentan los bloqueos falsos.

## 6. Limitaciones

Con 114 fraudes, los intervalos del 95 % son de aproximadamente ±6–9 puntos. Los datos corresponden a dos días de transacciones europeas con tarjeta de 2013, y `V1`–`V28` son transformaciones anonimizadas, por lo que no se puede comprobar la fuga temporal. No apliques estas cifras a cambios en la distribución de los datos ni a otros tipos de fraude. Los elementos de AWS de la sección 5 provienen de la charla y la documentación; no se desplegaron.

## Referencias

- [El costo de un umbral de detección de fraude (en coreano)](https://blog.atomai.click/fraud-threshold-cost/) · [scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/fraud-threshold-cost)
- [Conjunto de datos de detección de fraude con tarjetas de crédito (ODbL)](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud)
- [Protecciones de despliegue de SageMaker](https://docs.aws.amazon.com/sagemaker/latest/dg/deployment-guardrails.html)

[Cuestionario](../quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
