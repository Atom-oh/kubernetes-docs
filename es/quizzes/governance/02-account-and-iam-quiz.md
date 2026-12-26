# Cuestionario sobre la estructura de cuentas y los límites de IAM

> Este cuestionario evalúa tu comprensión de [Estructura de cuentas y límites de IAM](../../governance/02-account-and-iam.md).

---

1. ¿Cuál es el alcance del límite de 100 grupos de Identity Center?
   - A) Todos los grupos de la organización
   - B) Todos los grupos de una cuenta
   - C) Los grupos asignados a un conjunto de permisos en una cuenta, o a una aplicación
   - D) Los usuarios que hayan iniciado sesión simultáneamente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Los grupos asignados a un conjunto de permisos en una cuenta, o a una aplicación**

**Explicación:**
Se aplica a cada combinación de conjunto de permisos y cuenta, no a la suma de todos los grupos de la cuenta entre los distintos conjuntos de permisos. Tampoco exige ABAC de forma universal.

</details>

---

2. ¿Qué hay que tener en cuenta al planificar la separación de una cuenta que usa una VPC compartida?
   - A) Todos los recursos se eliminan de inmediato
   - B) Planificar la migración teniendo en cuenta el requisito de pertenecer a la misma organización y los límites de creación o reemplazo tras dejar de compartir la VPC
   - C) Las subredes de RAM siguen compartiéndose con organizaciones externas
   - D) EKS mueve las VPC automáticamente

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Planificar la migración teniendo en cuenta el requisito de pertenecer a la misma organización y los límites de creación o reemplazo tras dejar de compartir la VPC**

**Explicación:**
Los recursos existentes pueden seguir funcionando después de dejar de compartir la VPC, pero la creación de recursos nuevos y el escalado o reemplazo de servicios administrados pueden verse afectados. Prepara una alternativa que pueda funcionar de forma independiente antes de salir de la organización.

</details>

---

3. ¿Cómo puede un clúster compartido acceder a los recursos de AWS de otra cuenta?
   - A) Emitiendo siempre claves de usuario de IAM
   - B) Eligiendo, según corresponda, el encadenamiento de roles de destino, las políticas de recursos compatibles o IRSA
   - C) Creando exactamente dos roles para cada carga de trabajo
   - D) Editar `aws-auth` concede permisos de AWS

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Eligiendo, según corresponda, el encadenamiento de roles de destino, las políticas de recursos compatibles o IRSA**

**Explicación:**
El requisito de que el rol principal de Pod Identity esté en la misma cuenta no exige un rol de destino para cada solicitud. Distingue la cuenta del clúster de la cuenta que solo es propietaria de una base de datos.

</details>

---

4. ¿Qué ocurre cuando se combinan las políticas de acceso y Kubernetes RBAC?
   - A) Solo se aplica la más reciente
   - B) Los permisos de autorización se combinan y ninguno restringe al otro
   - C) No se pueden combinar
   - D) RBAC siempre prevalece

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Los permisos de autorización se combinan y ninguno restringe al otro**

**Explicación:**
Revisa las concesiones y superposiciones intencionales. La automatización es útil, pero no es un requisito previo de la API.

</details>

---

5. Una cuenta miembro no tiene un contacto alternativo de seguridad. ¿Cómo se puede configurar de forma centralizada con AWS Organizations?
   - A) Solo iniciando sesión como usuario raíz de cada cuenta miembro, porque Organizations no puede cambiar los contactos de las cuentas miembro
   - B) Habilitando el acceso de confianza para AWS Account Management y ejecutando `put-alternate-contact --account-id` desde la cuenta de administración o la cuenta del administrador delegado
   - C) Asociando una SCP que copie los contactos alternativos de la cuenta de administración a todas las cuentas miembro existentes y a todas las que se creen más adelante
   - D) Sustituyendo el correo electrónico raíz de cada cuenta miembro por el alias del equipo de seguridad, porque AWS solo envía avisos de seguridad a esa dirección

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Habilitando el acceso de confianza para AWS Account Management y ejecutando `put-alternate-contact --account-id` desde la cuenta de administración o la cuenta del administrador delegado**

**Explicación:**
La organización también debe tener habilitadas todas las funciones. La cuenta de administración no puede indicar su propio ID y configura su contacto sin `--account-id`. Los contactos alternativos se añaden al correo electrónico raíz, que sigue recibiendo todas las comunicaciones; las SCP no configuran contactos.

</details>

---

6. Ejecutas `aws ec2 modify-instance-metadata-defaults --http-tokens required` en una región. ¿Qué cambia?
   - A) Todas las instancias existentes de todas las regiones pasan inmediatamente a IMDSv2
   - B) Las instancias nuevas de esa región usan IMDSv2 de forma predeterminada; las instancias existentes conservan su configuración
   - C) Se rechazan en toda la organización las llamadas a la API realizadas con credenciales obtenidas mediante IMDSv1
   - D) Se desactiva el punto de conexión de metadatos en las instancias nuevas de esa región, por lo que los Pods y los agentes de los nodos ya no pueden leer las credenciales de los nodos

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Las instancias nuevas de esa región usan IMDSv2 de forma predeterminada; las instancias existentes conservan su configuración**

**Explicación:**
El valor predeterminado se puede sobrescribir al lanzar la instancia; `--http-tokens-enforced enabled` hace que fallen los lanzamientos que no cumplan los requisitos. Busca las instancias restantes con `ImdsV1Enabled` y las llamadas reales a IMDSv1 con `MetadataNoToken`; después, cámbialas con `modify-instance-metadata-options`. Rechazar las credenciales obtenidas mediante IMDSv1 requiere una denegación con `NumericLessThan` `{"ec2:RoleDelivery": "2.0"}`, no esta configuración.

</details>
