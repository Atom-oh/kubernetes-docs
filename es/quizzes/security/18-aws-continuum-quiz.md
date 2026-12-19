# Cuestionario sobre AWS Continuum

> **Última actualización**: 15 de diciembre de 2026

[Leer el capítulo](../../security/18-aws-continuum.md)

### 1. En las vulnerabilidades de código de Continuum, ¿qué es un problema?

- A) Cualquier resultado sin procesar del escáner que Continuum ingiere de las herramientas de seguridad existentes
- B) Un hallazgo confirmado que se convierte en un elemento de trabajo con evidencias y parches
- C) Un problema de GitHub que Continuum abre en el repositorio después de cada análisis completado
- D) Un hallazgo de Security Hub reenviado por el recopilador

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Un hallazgo confirmado que se convierte en un elemento de trabajo con evidencias y parches**

**Explicación:** Un hallazgo es una vulnerabilidad notificada individual que Continuum valida para determinar si se puede explotar. Un hallazgo confirmado se convierte en un problema que incluye la gravedad, las evidencias de validación y los parches que genera Continuum. El entorno, la integración, el recopilador y el análisis son los demás recursos de la referencia de la API.

</details>

### 2. Un equipo de Seúl quiere ejecutar pruebas de penetración con Continuum desde Asia-Pacífico (Seúl). ¿Qué afirmación es correcta al 15 de diciembre de 2026?

- A) No se ofrece en Seúl
- B) Para acceder desde Seúl se necesita una solicitud para la versión preliminar con acceso restringido a través de la página de versiones preliminares de Continuum
- C) Solo está disponible en Seúl en la nueva experiencia de la consola de Continuum
- D) Sí, a través de la consola y la API de AWS Security Agent

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Sí, a través de la consola y la API de AWS Security Agent**

**Explicación:** La publicación del 30 de septiembre de 2026 añadió Seúl, y la página de resiliencia de AWS Security Agent enumera 15 regiones, incluida ap-northeast-2. La página de comparación enumera las regiones de pruebas de penetración de la consola de Continuum como Este de EE. UU. (Norte de Virginia) y Oeste de EE. UU. (Oregón).

</details>

### 3. ¿Dónde está disponible de forma general Continuum para las vulnerabilidades de código?

- A) En todas las regiones comerciales de AWS donde está disponible AWS Security Hub
- B) En las 15 regiones donde se ofrecen pruebas de penetración
- C) En Este de EE. UU. (Norte de Virginia) y Oeste de EE. UU. (Oregón)
- D) En Este de EE. UU. (Norte de Virginia), Oeste de EE. UU. (Oregón) y Asia-Pacífico (Seúl)

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) En Este de EE. UU. (Norte de Virginia) y Oeste de EE. UU. (Oregón)**

**Explicación:** La publicación del lanzamiento del 22 de octubre de 2026 indica que está disponible en Este de EE. UU. (Norte de Virginia) y Oeste de EE. UU. (Oregón). El catálogo regional de API no enumera las API de código de Continuum para ap-northeast-2.

</details>

### 4. El anuncio del 22 de octubre indica que puedes cambiar las vulnerabilidades de código del modo Learn al modo Enforce. ¿Qué muestra la referencia actual de la API?

- A) Configuración de creación de parches, modo de enfoque y presupuesto de problemas, pero ningún ajuste de Enforce
- B) Un campo operatingMode con los valores LEARN y ENFORCE en cada entorno
- C) El modo Enforce ya está activado de forma predeterminada en todos los entornos recién creados
- D) El modo Enforce se activa para cada solicitud de incorporación de cambios añadiéndole una etiqueta de GitHub

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Configuración de creación de parches, modo de enfoque y presupuesto de problemas, pero ningún ajuste de Enforce**

**Explicación:** La referencia de actualización del entorno expone patchCreationPolicy (ENABLED o DISABLED), focusMode, issueBudget y network.allowedDomains. La publicación del lanzamiento indica que actualmente cada corrección requiere aprobación humana. Considera Enforce como anunciado, no como configurable.

</details>

### 5. ¿Cómo lee Continuum el estado de Kubernetes de un clúster de EKS conectado?

- A) Mediante un agente DaemonSet que Continuum instala en kube-system con una cuenta de servicio de solo lectura
- B) Mediante un punto de conexión público del clúster restringido a rangos de direcciones IP propiedad de AWS
- C) A través del servicio de comunicación del clúster de EKS con RBAC de solo lectura
- D) Mediante el emparejamiento de VPC entre una VPC administrada por Continuum y la VPC del clúster

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) A través del servicio de comunicación del clúster de EKS con RBAC de solo lectura**

**Explicación:** La guía del usuario indica que no hay ningún punto de conexión público, emparejamiento de VPC ni agente. El acceso se concede mediante un rol de solo confianza `ContinuumKubernetesReader-<collector-id>`, una entrada de acceso al grupo continuum:readers y un ClusterRole con permisos get/list/watch, sin acceso a Secrets.

</details>

### 6. ¿Por qué el archivo de configuración de Envoy Gateway nunca debe contener credenciales literales cuando un clúster está conectado a Continuum?

- A) El recopilador conserva el archivo completo
- B) Continuum reescribe el archivo para eliminar la configuración de enrutamiento que no necesita
- C) Envoy Gateway lo rechaza
- D) El archivo se publica en Security Hub como parte de cada hallazgo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) El recopilador conserva el archivo completo**

**Explicación:** El recopilador lee ConfigMaps específicos por nombre y conserva solo la configuración de enrutamiento, excepto el archivo de configuración de Envoy Gateway, que conserva completo. En su lugar, referencia un Kubernetes Secret con valueFrom.

</details>

### 7. Continuum informa que no se puede acceder desde Internet a un controlador vulnerable. ¿Cómo debes interpretar ese resultado?

- A) Como prueba de que no existe ninguna ruta de red hacia el controlador
- B) Como equivalente a un hallazgo de Network Scanning procedente de direcciones IP propiedad de AWS
- C) Como resultado de una prueba de penetración
- D) Como una señal de priorización deducida de la configuración

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Como una señal de priorización deducida de la configuración**

**Explicación:** La página Adding AWS context indica que Continuum no realiza una prueba formal de accesibilidad de red. Para obtener pruebas, usa pruebas de rutas, como la prueba de origen directo del capítulo 13.

</details>

### 8. Si no hay ninguna política del cliente, ¿qué paquetes bloquea Continuum para la cadena de suministro de software?

- A) Cualquier paquete que tenga al menos un CVE con una gravedad publicada
- B) Los paquetes incluidos en el catálogo CISA KEV, que se bloquean de forma predeterminada
- C) Los paquetes que coinciden con la línea base de paquetes maliciosos
- D) Ninguno, si no hay una política del cliente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Los paquetes que coinciden con la línea base de paquetes maliciosos**

**Explicación:** La línea base siempre está activada, siempre está en modo ENFORCE y no se puede desactivar. KEV e INSPECTOR_SEVERITY solo bloquean si añades una regla que los use.

</details>

### 9. Una regla de la cadena de suministro en modo AUDIT coincide con un paquete y no se aplica ninguna excepción. ¿Cuál es la decisión?

- A) Acción evaluada DENY, acción de aplicación ALLOW
- B) Acción evaluada ALLOW, acción de aplicación DENY, motivo NO_DENY_MATCH
- C) Ambas acciones son DENY
- D) No se registra ninguna decisión, porque las reglas AUDIT solo se registran en CloudWatch

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Acción evaluada DENY, acción de aplicación ALLOW**

**Explicación:** AUDIT muestra qué se bloquearía sin detener las instalaciones. El motivo es POLICY_RULE_MATCHED, y el cliente solo aplica la acción de aplicación.

</details>

### 10. ¿Qué hace Continuum para agentes (versión preliminar con acceso restringido) con los agentes que se ejecutan en Amazon EKS?

- A) Elimina los agentes no registrados
- B) Mueve los Pods de los agentes a Fargate para aislarlos de otras cargas de trabajo
- C) Reescribe el rol de IAM de cada agente para eliminar los permisos que excedan los necesarios para su tarea
- D) Los publica en AWS Agent Registry para que sus propietarios los reclamen

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Los publica en AWS Agent Registry para que sus propietarios los reclamen**

**Explicación:** Según el anuncio del 1 de diciembre de 2026, inventaría los agentes de AWS, Azure y Google Cloud, junto con su identidad, permisos, modelos y herramientas, y publica los agentes de EKS en AWS Agent Registry. Está en versión preliminar con acceso restringido en cuatro regiones, que no incluyen Seúl.

</details>

### 11. Tu aplicación se ejecuta detrás de CloudFront, un origen de VPC y un ALB interno. ¿Qué configuración de prueba de penetración sigue las convenciones de este curso?

- A) Cambiar el ALB a acceso desde Internet durante la ventana de pruebas
- B) Probar a través del dominio de CloudFront y dejar sin cambios las reglas del ALB
- C) Añadir temporalmente 0.0.0.0/0 al grupo de seguridad del ALB y quitarlo después
- D) Asignar una IP pública a un Pod para que quien realiza las pruebas pueda acceder directamente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Probar a través del dominio de CloudFront y dejar sin cambios las reglas del ALB**

**Explicación:** Probar el dominio de CloudFront ejercita la ruta pública real, incluido AWS WAF. Para los servicios solo internos, usa la configuración de VPC y registra cualquier excepción de entrada junto con un responsable y una fecha de vencimiento.

</details>

### 12. ¿Qué dice la página de resiliencia de AWS Security Agent sobre la inferencia para las pruebas de penetración en Asia-Pacífico (Seúl)?

- A) La inferencia se mantiene en Seúl
- B) No se usa inferencia de modelos
- C) Se usa inferencia global entre regiones comerciales
- D) Una SCP puede mantenerla en Seúl

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Se usa inferencia global entre regiones comerciales**

**Explicación:** Bombay, Seúl, Singapur y São Paulo usan inferencia global entre regiones. Para las pruebas de penetración, la inferencia entre regiones siempre está activada y las SCP no cambian el enrutamiento. Ten en cuenta esto al evaluar los requisitos de residencia de los datos.

</details>

### 13. ¿Qué afirmación sobre pausar y reanudar las ejecuciones de pruebas de penetración es correcta?

- A) Se pueden reanudar dentro de los 7 días posteriores a su creación; las ejecuciones de CI/CD no se pueden pausar
- B) Cualquier ejecución se puede reanudar en cualquier momento, siempre que se conserven sus hallazgos
- C) Solo se pueden pausar las ejecuciones de CI/CD
- D) Una ejecución finalizada con Stop run se puede reanudar más adelante con credenciales nuevas

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Se pueden reanudar dentro de los 7 días posteriores a su creación; las ejecuciones de CI/CD no se pueden pausar**

**Explicación:** La guía de AWS Security Agent cuenta los 7 días desde la creación. Una ejecución finalizada con Stop run no se puede reanudar; las canalizaciones inician una ejecución nueva por cada cambio.

</details>
