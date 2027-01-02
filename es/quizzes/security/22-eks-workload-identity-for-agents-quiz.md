# Identidad de cargas de trabajo de EKS: emisión, control de acceso y autenticación de API externas: cuestionario

1. Tres Pods de una misma ServiceAccount obtienen identidades de la plantilla predeterminada. ¿Cuál es el resultado?
   - A) No se emite ninguna identidad
   - B) Los tres obtienen la misma identidad
   - C) Se obtiene una identidad distinta para cada nombre de Pod
   - D) Se obtiene una identidad distinta para cada nodo

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Los tres obtienen la misma identidad**

**Explicación:**
La ruta predeterminada es por ServiceAccount.

</details>

2. ¿Qué dos claves de condición debería comprobar conjuntamente una política del bucket?
   - A) `aws:PrincipalArn` y `s3:prefix`
   - B) `sts:RoleSessionName` y `aws:Region`
   - C) `aws:OriginIdentity/Subject` y `aws:OriginIdentity/Issuer`
   - D) `aws:SourceIp` y `aws:UserAgent`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) `aws:OriginIdentity/Subject` y `aws:OriginIdentity/Issuer`**

**Explicación:**
Los nombres solo son únicos dentro de un proveedor.

</details>

3. Has excluido una carga de trabajo de la política de atestación. ¿Qué es cierto para los Pods que están en ejecución?
   - A) Todos los tokens se revocan inmediatamente
   - B) Solo los JWT dejan de funcionar inmediatamente
   - C) Los Pods se eliminan automáticamente
   - D) Pueden conservar la identidad hasta 6 horas, hasta que se renueve

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Pueden conservar la identidad hasta 6 horas, hasta que se renueve**

**Explicación:**
Las credenciales emitidas no se pueden revocar.

</details>

4. ¿Cómo puedes bloquear solo los JWT nuevos y mantener el funcionamiento de las llamadas a AWS?
   - A) Denegar `sts:GetWebIdentityToken` para ese Subject y ese Issuer en el rol
   - B) Excluirlo de la política de atestación
   - C) Eliminar el proveedor
   - D) Eliminar la plantilla

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Denegar `sts:GetWebIdentityToken` para ese Subject y ese Issuer en el rol**

**Explicación:**
Los otros métodos también afectan a las credenciales de AWS.

</details>

5. Un servicio verificó la firma del JWT. ¿Qué más debe hacer?
   - A) Solicitar un CSR
   - B) Comprobar `iss`, `aud`, `exp` y `sub` para autorizar
   - C) Consultar a AWS cada vez
   - D) Almacenar el token en los registros

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Comprobar `iss`, `aud`, `exp` y `sub` para autorizar**

**Explicación:**
La firma solo demuestra que se emitió.

</details>

[Volver al documento](../../security/22-eks-workload-identity-for-agents.md)
