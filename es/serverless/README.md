# Descripción general de AWS Lambda

> **Última actualización**: 28 de diciembre de 2026

Orientación basada en mediciones sobre las opciones de ejecución de AWS Lambda, cuyos modelos de concurrencia y costos difieren, para equipos que las ejecutan junto con cargas de trabajo de Kubernetes. Siempre que un entorno de ejecución atienda varias solicitudes, **mantén el estado por solicitud fuera de las variables globales**.

| Documento | Qué abarca |
|----------|----------------|
| [Concurrencia en las funciones web de Lambda](./01-lambda-web-functions-concurrency.md) | Entornos utilizados para 200 solicitudes simultáneas, defectos de estado global, precios y despliegue gradual ponderado |
| [Punto de equilibrio de las instancias administradas de Lambda](./02-lambda-managed-instances-break-even.md) | Costos según la concurrencia promedio, errores 429 y desbordamiento |
