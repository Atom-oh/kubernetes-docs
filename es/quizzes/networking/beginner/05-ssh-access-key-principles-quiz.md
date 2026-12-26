# Cuestionario sobre los principios del intercambio de claves SSH, las claves de host y las claves de usuario

> **Última actualización**: 23 de diciembre de 2026

[Lección](../../../networking/beginner/05-ssh-access-key-principles.md) | [Laboratorio](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [Curso](../../../networking/beginner/README.md)

Practica la lectura de resultados y síntomas, y decide si se refieren al intercambio de claves, a la clave de host o a la clave de usuario. Las huellas digitales están abreviadas, como en `SHA256:AAAA…`.

1. La conexión falló. Estas son las líneas importantes de `ssh -v`. ¿Cuál es la interpretación correcta?

   ```text
   debug1: Host 'server' is known and matches the ED25519 host key.
   debug1: SSH2_MSG_NEWKEYS received
   debug1: Offering public key: id_ed25519 ED25519 SHA256:BBBB… explicit
   lab@server: Permission denied (publickey).
   ```

   - A) El cliente se detuvo porque la clave de host que envió el servidor es distinta de la registrada.
   - B) Se estableció el canal cifrado, pero el servidor no aceptó la clave de usuario.
   - C) Se rechazó la clave de usuario, por lo que no se generaron claves de sesión y el tráfico no se cifró.
   - D) Los dos extremos no tienen ningún método de intercambio de claves en común, así que la negociación falló.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) Se estableció el canal cifrado, pero el servidor no aceptó la clave de usuario.**

**Explicación:**
La primera línea indica que la comprobación del servidor se completó correctamente, y `NEWKEYS` muestra que las claves de sesión entraron en uso. Después de eso, la clave de usuario ofrecida no fue seguida por `Server accepts key`. A continuación, comprueba la cuenta, `authorized_keys`, los permisos de los archivos y los tipos de clave permitidos en el servidor. Las claves de sesión cifran el tráfico, así que este está cifrado aunque se rechace la clave de usuario.

</details>

2. Ejecutaste `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` en la consola del servidor y obtuviste una huella digital. ¿Qué línea del registro de conexión debería mostrar la misma?

   - A) `Offering public key: id_ed25519 ED25519 SHA256:…`
   - B) `Server accepts key: id_ed25519 ED25519 SHA256:…`
   - C) Las tres líneas, porque una conexión usa una sola clave.
   - D) `Server host key: ssh-ed25519 SHA256:…`

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) `Server host key: ssh-ed25519 SHA256:…`**

**Explicación:**
`/etc/ssh/ssh_host_…` es la clave de host del servidor. A y B muestran la huella digital de la clave de usuario que ofreció el cliente; debería coincidir con la de `ssh-keygen -lf id_ed25519.pub`. Ambas son ED25519, así que fijarse solo en el tipo puede inducir a error. Observa en qué línea aparece la huella digital.

</details>

3. Un servidor que funcionaba hasta ayer ahora muestra `REMOTE HOST IDENTIFICATION HAS CHANGED!`. ¿Qué deberías hacer primero?

   - A) Obtener la huella digital nueva por un medio distinto de SSH y compararla con la del aviso.
   - B) Eliminar el registro antiguo con `ssh-keygen -R`, volver a conectarte y escribir `yes`.
   - C) Configurar `StrictHostKeyChecking no` solo para este servidor y, luego, conectarte.
   - D) Crear una clave de usuario nueva y registrarla en `authorized_keys`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Obtener la huella digital nueva por un medio distinto de SSH y compararla con la del aviso.**

**Explicación:**
ssh no puede distinguir un servidor reinstalado de alguien que se interpone en la conexión. Pregunta al administrador por qué cambió la clave y compara la huella digital con la del aviso. El comando de B es correcto **después** de verificar la huella digital. Si lo usas primero, podrías registrar la clave de un servidor falso. C elimina la comprobación sin resolver la causa. La clave de usuario de D no tiene nada que ver con este paso.

</details>

4. El servidor no se reinstaló. El mismo aviso empezó a aparecer después de que añadieras `HostKeyAlgorithms ecdsa-sha2-nistp256` a la configuración del cliente. El resultado es el siguiente. ¿Cuál es la explicación más probable?

   ```text
   debug1: Server host key: ecdsa-sha2-nistp256 SHA256:CCCC…
   @    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
   Offending ED25519 key in /home/lab/known_hosts:1
   ```

   - A) La configuración convirtió la clave de host ED25519 del servidor en una clave ECDSA.
   - B) La clave de usuario es ED25519 y no es compatible con un servidor que usa una clave de host ECDSA.
   - C) El servidor envió un tipo de clave de host que no figura en el registro.
   - D) El intercambio de claves falló y se reutilizó una clave antigua.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) El servidor envió un tipo de clave de host que no figura en el registro.**

**Explicación:**
`Server host key` es ECDSA y `Offending` es ED25519, así que los tipos son distintos. Un servidor puede tener varios tipos de clave de host, y `known_hosts` registra cada tipo por separado. El momento en que cambiaste la configuración también concuerda con esta explicación. Pero no te quedes solo con una conjetura: verifica la huella digital ECDSA en la consola del servidor y, después, añade el registro.

</details>

5. Cada conexión muestra el aviso `connection is not using a post-quantum key exchange algorithm`. Un colega dice: «Registra una clave de usuario poscuántica y desaparecerá». ¿Qué deberías responder?

   - A) Correcto. El método de intercambio de claves depende del tipo de clave de usuario.
   - B) No. Comprueba si el servidor permite un intercambio de claves poscuántico.
   - C) No. Hay que volver a generar la clave de host del servidor con un tipo poscuántico.
   - D) Correcto, pero solo después de eliminar la clave de usuario antigua de `authorized_keys`.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: B) No. Comprueba si el servidor permite un intercambio de claves poscuántico.**

**Explicación:**
El intercambio de claves, la clave de host y la clave de usuario se deciden por separado. Cambiar uno no modifica los demás. El aviso se refiere al intercambio de claves, así que comprueba la versión de OpenSSH del servidor y su configuración de `KexAlgorithms`. Normalmente, actualizar el servidor resuelve el problema.

</details>

6. Un atacante lleva desde el mes pasado grabando el tráfico SSH de un servidor. Hoy se filtró la **clave privada de host** de ese servidor. En todas las conexiones se usó `mlkem768x25519-sha256` para el intercambio de claves. ¿Qué puede hacer ahora el atacante?

   - A) Calcular las claves de sesión a partir de la clave privada de host y leer el tráfico grabado.
   - B) Firmar con la clave privada de host e iniciar sesión como un usuario de `authorized_keys`.
   - C) Calcular las claves privadas de los usuarios a partir de las firmas de inicios de sesión anteriores.
   - D) Interceptar la conexión de un usuario y hacerse pasar por ese servidor.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: D) Interceptar la conexión de un usuario y hacerse pasar por ese servidor.**

**Explicación:**
La clave de host protege la identidad del servidor. Un atacante que pueda interceptar las conexiones puede hacerse pasar por el servidor. Quien tenga la clave privada de host puede generar firmas que coincidan con `known_hosts`, así que no aparece ningún aviso. El tráfico anterior está protegido por claves temporales nuevas para cada conexión, y la clave de host no lo descifra. Para iniciar sesión hace falta una clave privada de usuario. Vuelve a generar la clave de host filtrada y comunica a los usuarios la huella digital nueva por otro medio.

</details>

7. Tienes que iniciar sesión en un servidor nuevo. El administrador te dice: «Envíame tu clave y la registraré». ¿Qué deberías enviar y qué deberías recibir a cambio?

   - A) Enviar `id_ed25519.pub` y recibir la huella digital de la clave de host.
   - B) Enviar `id_ed25519` y recibir el archivo `authorized_keys` del servidor.
   - C) Enviar `id_ed25519.pub` y recibir la clave privada de host del servidor.
   - D) Enviar `id_ed25519` junto con su frase de contraseña y no recibir nada a cambio.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: A) Enviar `id_ed25519.pub` y recibir la huella digital de la clave de host.**

**Explicación:**
El servidor necesita tu clave **pública** de usuario para comprobar tu identidad, y tú necesitas la huella digital de la clave de host para comprobar la identidad del servidor. Las comprobaciones se realizan en direcciones opuestas, así que el intercambio se hace por pares. Ninguno de los dos extremos envía una clave privada. Con la huella digital en tu poder, puedes responder con pruebas a la pregunta que aparece la primera vez que te conectas.

</details>

8. Solo comparaste estas líneas de dos registros de conexión. ¿Qué cambió entre las dos conexiones?

   ```text
   # First
   debug1: kex: algorithm: mlkem768x25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit

   # Second
   debug1: kex: algorithm: curve25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit
   ```

   - A) Se conectó a otro servidor, porque el método de intercambio de claves es distinto.
   - B) Se inició sesión con otra clave de usuario para que coincidiera con el método de intercambio de claves.
   - C) Solo cambió el método de intercambio de claves; el servidor y la clave de usuario son los mismos.
   - D) Las claves de sesión no cambiaron y solo cambió el método de firma.

<details>
<summary>Mostrar respuesta</summary>

**Respuesta: C) Solo cambió el método de intercambio de claves; el servidor y la clave de usuario son los mismos.**

**Explicación:**
Las huellas digitales de la clave de host y de la clave de usuario son las mismas en ambos casos. Solo cambia `kex: algorithm`. Comprueba si cambió `KexAlgorithms` o la versión del servidor o del cliente. D es incorrecta: las claves de sesión se generan de nuevo en cada conexión, incluso cuando se usa el mismo método de intercambio de claves.

</details>

## Páginas relacionadas

- [Principios del intercambio de claves SSH, las claves de host y las claves de usuario](../../../networking/beginner/05-ssh-access-key-principles.md)
- [Laboratorio sobre el intercambio de claves SSH, la clave de host y la clave de usuario](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)
- [Acceso remoto con SSH](../../../networking/beginner/05-ssh-access.md)
