# Concurrencia, estado global y costos en las funciones web de Lambda

> **Serie re:Invent 2026 · Parte 23**\
> **Entorno de prueba**: Región de Seúl, Node.js 24, Express 5.3.0, CloudFront hacia un endpoint `IamAuth`\
> **Mediciones**: 26 de diciembre de 2026\
> **Última actualización**: 28 de diciembre de 2026

En la computación predeterminada de Lambda, el entorno de ejecución de una función de eventos procesa una solicitud a la vez (los entornos de [Managed Instances](./02-lambda-managed-instances-break-even.md) procesan varias). Las [funciones web de Lambda](https://docs.aws.amazon.com/lambda/latest/dg/web-functions.html) aceptan varias solicitudes simultáneas por entorno (límite de 1 a 128, valor predeterminado de 64; 2 vCPU y 2 GB por entorno).

## 1. El límite dinámico

El límite configurado **no es una garantía**. Lambda [elige el límite efectivo](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-scaling.html), que empieza siendo bajo para una función nueva.

| Entornos que responden a 200 solicitudes simultáneas | Cantidad |
|---|---|
| Función de eventos | 191–198 |
| Función web recién creada | 59–73 |
| Tras varios minutos de carga sostenida | 2–3 |

La función nueva procesó 2 solicitudes simultáneas por entorno y comenzó con 142–145 entornos; tras una carga sostenida, procesó 64 y usó 5. La cantidad de espacios (entornos × concurrencia por entorno) fue aproximadamente entre 1,4 y 1,6 veces la cantidad de solicitudes, lo que concuerda con que se inicie un entorno nuevo con una ocupación de aproximadamente el 70 % (deducido de los resultados, no documentado). La cuota regional predeterminada de 2.000 vCPU equivale a 1.000 entornos, por lo que una función limitada a 2 alcanzaría ese límite cerca de las 1.400 solicitudes simultáneas (cálculo).

`maxEnvironments` limita la concurrencia y `rateLimit` limita las solicitudes por segundo. Según la documentación, una función que alcanza su límite devuelve 429 sin poner las solicitudes en cola, y un 503 sin el encabezado `lambda-web-error-type` indica que Lambda está descartando carga. Reintenta solo las solicitudes idempotentes, con retroceso exponencial y variación aleatoria.

## 2. Defectos del estado global

```js
// Bug: shared by every request
let currentUser;
app.get('/me', async (req, res) => {
  currentUser = req.user;
  await loadProfile();            // another request overwrites it here
  res.json({ user: currentUser });
});
// Fix: request scope
app.get('/me', async (req, res) => {
  const user = req.user;
  await loadProfile();
  res.json({ user });
});
```

¿Cuántos de 40 usuarios distintos que realizaron solicitudes simultáneas recibieron el valor de otra persona?

| Estado | Entornos | Variable global | Código corregido |
|---|---|---|---|
| Función nueva | 18 | 20–22 | no medido |
| Justo después de 200 solicitudes | 40 | 0 | 0 |
| Tras una carga sostenida | 4–5 | 33–36 | 0 |

**Muchos entornos activos ocultan el defecto.** Los archivos de `/tmp` con nombres fijos se comportan igual; usa un nombre único por solicitud. Antes de desplegar, ejecuta el servidor como **un solo proceso** y llámalo simultáneamente como distintos usuarios (el archivo `scripts/local.sh` del artículo original reproduce una mezcla de 39/40). Una solución provisional es `maxConcurrencyPerEnvironment: 1`.

## 3. Costos (estimados con los precios de lista de Seúl)

Las funciones de eventos cobran por las solicitudes y por la duración × memoria. Las funciones web cobran por las solicitudes, el tiempo real de CPU y **la memoria durante todo el tiempo que los entornos permanecen activos**.

- 200 conexiones SSE de 90 s: la función web costó aproximadamente 1/8 de lo que costó la función de eventos (512 MB), y aproximadamente 1/73 una vez que se redujo la cantidad de entornos.
- Ráfagas cortas que esperaban 0,2 s por operaciones de E/S: antes de la carga sostenida, la función web costó entre 33 y 35 veces más; los entornos permanecieron activos unos 300 s después de las solicitudes y la memoria representó aproximadamente el 90 % de la factura.
- Tras una carga sostenida, el costo fue aproximadamente entre 1,4 y 1,5 veces mayor. No se midió el tráfico durante todo el día.

## 4. Controladores limitados por CPU

Con `pbkdf2Sync` bloqueando el bucle de eventos, las solicitudes ligeras tardaron entre 149 y 321 ms; con `pbkdf2` asíncrono, entre 27 y 42 ms. Para cálculos largos en JavaScript se necesitan `worker_threads` o una concurrencia menor (no medido).

## 5. Despliegue y seguridad

- Usa `AuthType: IamAuth`, CloudFront OAC y una política limitada mediante `aws:SourceArn` a tu distribución. Esto solo restringe el acceso a través de CloudFront, así que también autentica a los usuarios en la aplicación (por ejemplo, verificando un token). Si se ejecuta `aws lambda-web deploy` sin un tipo de autenticación, se crea un endpoint `ApplicationManaged` (público).
- Una revisión nueva no hereda ninguna configuración; copia la configuración actual. Desplaza el tráfico mediante revisiones ponderadas, comenzando con el 10 %. El estado pasó a ser `Successful` en 2,2–3,2 s, pero después de mover el 100 % del tráfico, siguieron llegando respuestas de la versión anterior durante un máximo de 3,3–6,9 s (tras la reversión, llegaron respuestas de v2 durante un máximo de 8,2–8,6 s).
- Las revisiones leen el código original en S3, así que eliminar el artefacto elimina también la posibilidad de volver a esa versión ([documentación](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-code-s3.html)).
- Un tiempo de espera agotado durante la transmisión conserva el estado 200 y trunca el cuerpo, así que verifica que haya un marcador de fin. No se garantiza que se envíe `SIGTERM`; no confíes en el apagado para guardar datos.

## Límites

No se midieron las condiciones exactas ni la memoria del límite, un límite de 128, Python ni otras regiones. 2 de 62.865 solicitudes devolvieron 500 por una causa desconocida.

## Referencias

- [Artículo original (en coreano)](https://blog.atomai.click/lambda-web-functions-200-requests/) · [Aplicación, plantilla, scripts y datos sin procesar](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-web-functions-200-requests)
- [Cuestionario](../quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
