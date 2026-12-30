# Punto de equilibrio de Lambda Managed Instances

> **Serie re:Invent 2026 · Parte 24**\
> **Entorno de prueba**: Región de Seúl, tres `m8g.large`, función de 2,048 MB, Node.js 24, arm64\
> **Medido**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

[Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances.html) ejecuta funciones en instancias EC2 de tu cuenta; pagas el tiempo de instancia más una tarifa de gestión del 15 %. Haz la comparación según la **concurrencia media** (llamadas por segundo × duración), no según un porcentaje de utilización. Todos los costos se **calculan** a partir de precios públicos bajo demanda, no de facturas.

## 1. Punto de equilibrio

```text
3 instances $0.3807/h ÷ one 2,048 MB function $0.0960/h ≈ 3.97 concurrent executions
```

- Si hoy bastan 512 MB, el punto de equilibrio pasa a **15.9** (el mínimo de Managed Instances es 2 GB).
- La capacidad mínima es de 3 instancias y 3 entornos de forma predeterminada. Es posible escalar a cero, pero durante los minutos que se tarda en volver a escalar se devuelven respuestas 429.
- Tener más posiciones por entorno con el mismo número de instancias mantiene igual la concurrencia del punto de equilibrio y solo cambia la utilización mostrada.

## 2. Configuración

```yaml
InstanceRequirements: { Architectures: [arm64], AllowedInstanceTypes: [m8g.large] }
CapacityProviderScalingConfig: { ScalingMode: Auto, MaxVCpuCount: 12 }
---
MemorySize: 2048
CapacityProviderConfig:
  LambdaManagedInstancesCapacityProviderConfig:
    CapacityProviderArn: !GetAtt Provider.Arn
    PerExecutionEnvironmentMaxConcurrency: 16
    ExecutionEnvironmentMemoryGiBPerVCpu: 2
FunctionScalingConfig: { MinExecutionEnvironments: 3, MaxExecutionEnvironments: 3 }
```

`MaxVCpuCount` limita cuánto de la cuota de EC2 consume el proveedor. CloudFormation publica una versión (`$LATEST.PUBLISHED`) durante el despliegue, así que añadir `AWS::Lambda::Version` a la plantilla inicia un segundo conjunto de entornos (6 instancias en la prueba).

## 3. Resultados (4 ms de CPU más 195 ms de espera)

Una posición es un lugar para una solicitud simultánea: 3 entornos × 16 = 48 posiciones.

| Utilización de las posiciones | Resultado |
|---|---|
| 5% | Lambda estándar cuesta menos |
| 13%, 30%, 60% | Managed Instances cuesta menos (frente a 2,048 MB) |
| 30% | La opción estándar de 512 MB (USD 1.54 por millón) supera a Managed (1.66) |

p50 de 213–216 ms y p99 de 223–229 ms no mostraron diferencias. Cuando se permitió el escalado, el 60% no se mantuvo: bajó al 45% (4 instancias) desde un inicio en frío y al 30% justo después de un aumento repentino (6 instancias, el límite `MaxVCpuCount: 12`). Usa **45% o menos** en las estimaciones (una observación de cada caso). El escalado tardó entre 13 y 16 s en iniciar EC2 y alrededor de un minuto en dejar listo un entorno nuevo.

## 4. Funciones limitadas por CPU

Con 46 ms de trabajo de CPU, con un objetivo de utilización del manejador del 30% (33.8% medido), **el 27.7% de las solicitudes recibió una respuesta 429** y el tiempo fuera del manejador tuvo una p50 de 285 ms: la CPU se agotó primero. CloudWatch atribuyó 934 de las respuestas 429 a la CPU y 1,285 a la concurrencia (182 de 2,401 no tenían un motivo). Los vCPU necesarios ≈ llamadas por segundo × segundos de CPU (72 × 0.046 = 3.3; tres entornos tienen 3). Mide la latencia del cliente, porque el tiempo dentro del manejador no incluye el tiempo en cola.

## 5. Respuestas 429 y desvío

```js
try {
  return await invoke(managed, event);
} catch (e) {
  if (e.name !== 'TooManyRequestsException') throw e;  // spill only on 429
  return await invoke(standard, event);
}
```

Con una sobrecarga sostenida, **desviar las solicitudes de inmediato** añadió menos latencia que reintentarlas primero tres veces (+10.6 ms frente a +186.9 ms), con una tasa de desvío similar (31.3% frente a 30.0%). No desvíes solicitudes por tiempos de espera agotados ni por otros errores, porque es posible que ya se hayan ejecutado. Controla los reintentos del SDK con `maxAttempts: 1`. Las solicitudes desviadas usan la concurrencia de la cuenta, así que comprueba que haya margen disponible.

## 6. Antes de migrar

- Un entorno atiende varias solicitudes, así que en Node.js y otros entornos de ejecución con hilos los valores de las solicitudes en variables globales se mezclan (Python usa procesos separados): 170 de 200 llamadas de 20 usuarios recibieron valores de otro usuario (0 en Lambda estándar). `/tmp` se comparte en todos los entornos de ejecución.
- El código que supera el tiempo de espera no se detiene a la fuerza; comprueba el tiempo restante en `context` (documentación; no se probó).
- Incluye en el costo la ruta de VPC (NAT o puntos de conexión de VPC). Los descuentos de EC2 no se aplican a la tarifa de gestión.
- Calculadora: [`breakeven.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even/scripts). Ejemplo: 80 millones de llamadas al mes, 200 ms, 2 GB, pico de 2×: USD 305.37 para Managed frente a 442.67 para estándar (estimación que incluye USD 11.49 de disco de instancia, `--ebs-gb 42`). Los valores 3.97 y 15.9 anteriores excluyen el disco. Si una flota dimensionada para un pico de 6× funciona todo el mes (suponiendo una utilización de las posiciones del 45%), no hay punto de equilibrio; con un pico de 6× durante una hora al día, la estimación es de unos USD 317, por debajo de los aproximadamente 443 de la opción estándar.

## Límites

Una función, tres instancias, un día. No se comprobaron otros tipos de instancias ni lenguajes, una base de datos real, fallos de AZ ni facturas de Savings Plans.

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/lambda-managed-instances-break-even/) · [Scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even)
- [Escalado](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-scaling.html) · [Precios](https://aws.amazon.com/lambda/pricing/) · [Cuestionario](../quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)
