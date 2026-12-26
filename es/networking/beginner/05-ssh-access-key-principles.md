# Principios del intercambio de claves SSH, las claves de host y las claves de usuario

> **Versiones compatibles**: OpenSSH 10.2 (usado en el laboratorio). Los principios se aplican en general al protocolo SSH 2.0  
> **Última actualización**: 23 de diciembre de 2026

[Acceso remoto con SSH](05-ssh-access.md) | [Curso](README.md) | [Laboratorio](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [Cuestionario](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

Ejecutar `ssh server` una vez usa criptografía de clave pública tres veces. Las tres involucran «claves», pero protegen cosas diferentes.

| Parte | Pregunta a la que responde | Qué protege |
|---|---|---|
| **Intercambio de claves** | ¿Puede alguien que escucha a escondidas leer el contenido? | El contenido de la sesión |
| **Clave de host** | ¿Es este realmente el servidor al que quería conectarme? | La identidad del servidor |
| **Clave de usuario** | ¿La persona que se conecta es un usuario autorizado? | El acceso a la cuenta |

Después de leer esta página, podrás encontrar las tres partes en la salida de `ssh -v` y decir en cuál se detuvo una conexión fallida. Para ver los pasos para preparar un servidor y registrar una clave, consulta [Acceso remoto con SSH](05-ssh-access.md).

## Antes de empezar: firmas y huellas digitales

- Un **par de claves** consta de una clave privada y una clave pública creadas juntas. Solo el propietario tiene la clave privada. Cualquiera puede ver la clave pública.
- Una **firma** se crea con la clave privada y se verifica con la clave pública. Si la verificación tiene éxito, significa que quien tiene la otra mitad de esta clave pública firmó este contenido. La clave privada nunca se envía a la otra parte.
- Una **huella digital** es un hash corto de una clave pública (`SHA256:…`), que se usa para compararla en lugar de la clave larga.
- Las claves tienen **tipos** como ED25519, ECDSA y RSA. Son nombres de métodos de firma. `curve25519` se parece, pero es un método de intercambio de claves.

En SSH, tanto la clave de host como la clave de usuario son **claves de firma**. No se usan para cifrar contenido.

## Orden de una conexión

![Los cuatro pasos de una conexión SSH. En 1 Negociación, ambas partes intercambian versiones y listas de algoritmos. En 2 Intercambio de claves, intercambian solo los valores públicos de claves temporales y derivan las mismas claves de sesión. En 3 Verificación del servidor, el servidor firma con su clave privada de host y el cliente compara la clave con known_hosts. A partir de aquí, las claves de sesión cifran el tráfico. En 4 Inicio de sesión, el cliente firma con la clave privada de usuario y el servidor comprueba authorized_keys.](../../.gitbook/assets/en-networking-beginner-05-ssh-access-key-principles-0.svg)

El diagrama separa los pasos 2 y 3, pero el servidor envía su valor público temporal, su clave pública de host y su firma juntos en **una sola respuesta** ([RFC 4253, sección 8](https://www.rfc-editor.org/rfc/rfc4253#section-8)).

## 1. Negociación de versiones y algoritmos

Una vez establecida la conexión TCP, cada parte anuncia su versión. Luego intercambian listas de los algoritmos compatibles. Hay una **lista independiente para cada elemento**, como el intercambio de claves, la clave de host y el cifrado.

La regla para elegir es sencilla: recorrer **la lista del cliente desde el principio y tomar el primer elemento que también admita el servidor** ([RFC 4253, sección 7.1](https://www.rfc-editor.org/rfc/rfc4253#section-7.1)). Si no hay ningún elemento en común, la conexión termina aquí con un error como `no matching key exchange method found`. Esto ocurre mucho antes de que se compruebe cualquier contraseña o clave.

```text
debug1: kex: algorithm: mlkem768x25519-sha256      ← key exchange method chosen
debug1: kex: host key algorithm: ssh-ed25519       ← host key signature method chosen
```

`kex` es la abreviatura de intercambio de claves. El tipo de clave de usuario no se decide aquí. Se determina por separado en el paso 4.

## 2. Intercambio de claves: creación de claves de sesión

Ahora las dos partes necesitan un secreto para cifrar su tráfico. Enviar el secreto directamente lo revelaría a quien escuchara a escondidas. El intercambio de claves permite que ambas partes **lleguen al mismo secreto sin enviarlo**.

1. El cliente y el servidor crean, cada uno, una clave temporal que se usa solo para esta conexión.
2. Cada uno envía únicamente el valor que es seguro hacer público.
3. Cada uno combina su propio valor secreto con el valor público de la otra parte y obtiene el mismo resultado. Alguien que solo haya visto los valores públicos no puede calcularlo.

Esta es una descripción de la familia clásica de Diffie-Hellman. El método predeterminado actual, `mlkem768x25519-sha256`, añade un segundo método (ML-KEM) y combina los dos resultados. Las matemáticas son distintas, pero el resultado es el mismo: un secreto que solo conocen las dos partes.

Las **claves de sesión** se derivan de este secreto. Son las que realmente cifran el tráfico, con una clave distinta para cada dirección, y se descartan cuando termina la conexión.

Las claves temporales ofrecen una ventaja. Si más adelante se filtra la clave privada de host del servidor o tu clave privada de usuario, eso por sí solo **no descifra sesiones grabadas anteriormente**. Esta propiedad se llama confidencialidad directa perfecta ([RFC 4251, sección 9.3.7](https://www.rfc-editor.org/rfc/rfc4251#section-9.3.7)).

### Por qué el intercambio de claves por sí solo no basta

El intercambio de claves no te dice **quién** es la otra parte. Alguien en el medio podría realizar un intercambio de claves contigo y otro con el servidor. Ambas conexiones estarían cifradas, pero el contenido seguiría quedando expuesto. Por eso hace falta el paso 3.

## 3. Clave de host: verificación del servidor

Un servidor conserva las **claves de host** creadas cuando se configuró por primera vez. Por lo general hay un par por cada tipo, y el servidor usa el tipo elegido durante la negociación. Envía la clave pública de host y una firma junto con su respuesta al intercambio de claves. Lo que firma es un hash de ambas versiones, las listas de algoritmos, la clave pública de host, los valores públicos temporales y el secreto que acaba de crearse.

El cliente comprueba dos cosas.

1. **¿Es válida la firma?** Esto demuestra que la otra parte tiene la mitad privada de esta clave de host y participó en **este mismo intercambio de claves**. Alguien en el medio usa valores temporales distintos con cada parte, así que no puede reutilizar la firma del servidor real.
2. **¿Esta clave pertenece al servidor que conozco?** La firma por sí sola no puede indicarlo. Un servidor falso puede firmar correctamente con su propia clave. Por eso el cliente compara la clave con su registro en `known_hosts`.

### Confianza en la primera conexión

Un servidor que nunca has visitado no tiene ningún registro, así que ssh te pregunta.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Escribir `yes` sin comprobarlo significa **«confiar en ella esta vez y, a partir de ahora, compararla con esta clave»**. Esto se llama TOFU, confianza en el primer uso. Aun así, impide que alguien se limite a escuchar. Pero si alguien estaba en medio durante esa primera conexión, registrarás la clave del servidor falso.

Puedes cerrar esta brecha obteniendo la huella digital de antemano por **una vía que no sea SSH**, como la consola del servidor o un valor que te haya proporcionado el administrador. Pégala en la solicitud `[fingerprint]`; ssh se conectará solo si coincide con la que envió el servidor. Un valor obtenido al ejecutar `ssh-keyscan` a través de la misma conexión de red no sirve como prueba, porque alguien en el medio también podría cambiar esa respuesta.

### Cuando cambia la clave de host

Si llega una clave distinta de la registrada, ssh muestra la advertencia `REMOTE HOST IDENTIFICATION HAS CHANGED!` y se detiene. Hay varias explicaciones posibles.

- Se reinstaló el servidor o se volvió a generar su clave de host.
- Ahora hay otro servidor que usa el mismo nombre o IP. Esto es común en la nube.
- El servidor es el mismo, pero envió un **tipo** de clave de host que no figura en `known_hosts`. En ese caso, la salida muestra el tipo de la clave registrada, como en `Offending ED25519 key`.
- Hay alguien en el medio.

**ssh no sabe cuál de estas situaciones se da.** Una persona tiene que decidir. Primero verifica la nueva huella digital por otra vía y, solo si es correcta, elimina el registro anterior con `ssh-keygen -R servername`. Eliminar primero el registro o desactivar la comprobación con `StrictHostKeyChecking no` también permite el paso justo a la situación que la advertencia pretende evitar.

Después de la comprobación, ambas partes empiezan a usar las claves de sesión. En `ssh -v`, las líneas `SSH2_MSG_NEWKEYS` marcan ese momento. Hasta entonces, **la clave de usuario no se ha enviado al servidor**. Las líneas `identity file` que aparecen cerca del principio de la salida solo indican que ssh está buscando archivos de claves en tu equipo. `type -1` significa que no pudo cargar allí una clave pública, por ejemplo, porque el archivo no existe.

## 4. Clave de usuario: inicio de sesión a través del canal cifrado

Ahora le toca comprobar al servidor. Normalmente, `ssh` de OpenSSH procede así ([RFC 4252, sección 7](https://www.rfc-editor.org/rfc/rfc4252#section-7)).

1. El cliente envía la clave pública y pregunta: «¿Puedo iniciar sesión con esta clave?» → `Offering public key`
2. El servidor la busca en el archivo `authorized_keys` de esa cuenta y responde: «Sí, demuéstralo». → `Server accepts key`
3. El cliente firma con la clave privada y envía la firma. El contenido firmado incluye el **identificador de sesión** de esta conexión y el nombre de la cuenta.
4. El servidor verifica la firma con la clave pública. → `Authenticated to`

El identificador de sesión procede del intercambio de claves del paso 2, por lo que es distinto en cada conexión. Un servidor falso que reciba tu firma no puede presentársela a otro servidor. Las contraseñas son distintas: viajan por el canal cifrado, pero el servidor al otro extremo recibe la contraseña en sí.

## Conceptos erróneos comunes

**«La clave de usuario cifra el tráfico».** No. Lo hacen las claves de sesión del paso 2. El tráfico se cifra exactamente igual cuando inicias sesión con una contraseña. En el [paso 5 del laboratorio](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md), puedes ver que el cifrado ya había empezado en una conexión cuya clave de usuario fue rechazada.

**«Al iniciar sesión, envío mi clave privada al servidor».** No. Lo que se envía al servidor es la clave pública y una firma. Si alguien te pide el archivo de tu clave privada o te dice que lo subas a un servidor, las instrucciones son incorrectas.

**«`known_hosts` y `authorized_keys` son archivos parecidos».** Apuntan en direcciones opuestas.

| | `known_hosts` | `authorized_keys` |
|---|---|---|
| Ubicación | `~/.ssh/known_hosts` en el cliente | `~/.ssh/authorized_keys` en la cuenta del servidor |
| Contiene | **Claves públicas de host** de los servidores | **Claves públicas de usuario** de los usuarios |
| Quién comprueba → a quién | Cliente → servidor | Servidor → usuario |
| Si está vacío | Pregunta como si el servidor fuera nuevo | `Permission denied (publickey)` |

Ambos contienen únicamente claves públicas, pero **no cualquiera puede editarlos**. Quien pueda añadir una línea a `authorized_keys` puede iniciar sesión en esa cuenta.

## Cómo identificar dónde se detuvo una conexión

| Lo que muestra la pantalla o `ssh -v` | Se detuvo en | Qué comprobar primero |
|---|---|---|
| `no matching key exchange method found` | 1. Negociación | Los métodos de intercambio de claves que admite cada parte |
| `The authenticity of host … can't be established` | 3. Verificación del servidor | Una huella digital obtenida por otra vía |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | 3. Verificación del servidor | La nueva huella digital y el motivo del cambio; el tipo de clave que aparece después de `Offending` |
| `Permission denied (publickey)` sin `Offering` | 4. Inicio de sesión | Si el cliente encontró una clave para ofrecer (ruta de `-i`, configuración) |
| `Offering` pero sin `Server accepts key` | 4. Inicio de sesión | La cuenta y `authorized_keys` en el servidor, los permisos del archivo y los tipos de clave permitidos |

En el último caso, el cliente no puede saber por qué se rechazó la clave. Busca el motivo en el servidor; quizá debas subir `LogLevel` a `VERBOSE` o un nivel superior para verlo. Si el servidor también permite iniciar sesión con contraseña, ssh puede pedir una contraseña en lugar de fallar de inmediato.

## Poscuántica: las tres partes cambian por separado {#post-quantum}

Un ordenador cuántico lo bastante potente podría romper la criptografía de clave pública de uso extendido en la actualidad. Todavía no existe ningún ordenador así. SSH está adoptando métodos nuevos y **cada una de las tres partes cambia por su cuenta**.

| Parte | Ejemplo de método poscuántico | Activado de forma predeterminada en OpenSSH | ¿Urgente? |
|---|---|---|---|
| Intercambio de claves | `mlkem768x25519-sha256` | Un método poscuántico está activado de forma predeterminada desde la versión 9.0. Este método está activado desde la 9.9 y es la primera opción desde la 10.0 | Primero |
| Clave de host, clave de usuario | `ssh-mldsa44-ed25519` | 10.6 | Más adelante |

**El intercambio de claves va primero por el riesgo de «guardar ahora y descifrar después».** El tráfico grabado hoy podría conservarse y descifrarse en el futuro, así que el tráfico actual solo está protegido si haces el cambio hoy. Desde OpenSSH 10.1, ssh muestra `connection is not using a post-quantum key exchange algorithm` cuando el intercambio de claves es clásico. No te está diciendo que te desconectes. Significa que OpenSSH del servidor es antiguo o que su configuración omite los métodos poscuánticos, así que debes averiguar cuál de las dos cosas ocurre.

**Las claves de firma son menos urgentes.** Una firma solo se verifica en el momento de la conexión. Poder falsificar firmas en el futuro no permite a nadie acceder a una conexión que ya terminó. Basta con hacer el cambio antes de que exista un ordenador así ([explicación de OpenSSH](https://www.openssh.org/pq.html)).

Una [publicación de blog que midió esto en EC2 (en coreano)](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/) presenta un caso real en el que las partes cambiaron por separado. En un servidor Amazon Linux 2023 (OpenSSH 9.9p1, t4g.small), cambiar la política criptográfica cambió el intercambio de claves de `curve25519-sha256` a `mlkem768x25519-sha256`. La clave de host siguió siendo `ssh-ed25519`, y el tipo de clave de usuario poscuántica aún no estaba en la lista de tipos permitidos ([medición sin procesar](https://github.com/Atom-oh/tech-blog/blob/9f41d92/assets/data/ec2-post-quantum-ssh-login-key/measured/al2023-kex.txt)).

Para conocer las formas de registrar una clave nueva en EC2 y los casos en los que fallan, consulta las [vías de registro](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#routes) de la publicación. Para saber qué cambiar ahora y qué puede esperar, consulta su [tabla de decisiones](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#decision).

## Comprueba lo que aprendiste

Una colega estrenó una computadora portátil y transfirió de forma segura únicamente su clave privada de usuario. No transfirió `known_hosts`. ¿Qué cambia cuando se conecta a un servidor que usa a diario?

<details>
<summary>Mostrar respuesta</summary>

ssh pregunta por la clave de host del servidor como si nunca la hubiera visto, porque la computadora nueva no tiene ningún registro de ese servidor. Una vez que ella verifica la huella digital y responde, el inicio de sesión funciona. `authorized_keys` del servidor sigue teniendo esta clave de usuario. Esto demuestra que los dos archivos sirven para comprobaciones en direcciones opuestas.

</details>

## Pruébalo tú mismo

- [Laboratorio de intercambio de claves SSH, clave de host y clave de usuario](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md): interpreta `ssh -v` con dos contenedores y cambia la clave de host y `authorized_keys`.
- [Interpreta la salida y los síntomas en el cuestionario](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

## Alcance de esta página

Esta página trata las conexiones SSH que inician sesión con una clave pública. No trata los certificados SSH (CA), el reenvío del agente, las claves de seguridad de hardware ni el reenvío de puertos. La salida de ejemplo procede de OpenSSH 10.2p1 en el entorno del laboratorio; el texto puede variar según la versión.

## Referencias

- Protocolo: [arquitectura de RFC 4251](https://www.rfc-editor.org/rfc/rfc4251) · [autenticación de RFC 4252](https://www.rfc-editor.org/rfc/rfc4252) · [capa de transporte de RFC 4253](https://www.rfc-editor.org/rfc/rfc4253)
- Manuales de OpenSSH: [ssh(1)](https://man.openbsd.org/ssh.1) · [ssh_config(5)](https://man.openbsd.org/ssh_config.5) · [sshd(8)](https://man.openbsd.org/sshd.8) · [ssh-keygen(1)](https://man.openbsd.org/ssh-keygen.1)
- OpenSSH: [criptografía poscuántica](https://www.openssh.org/pq.html) · [notas de las versiones](https://www.openssh.com/releasenotes.html)
- Mediciones y decisiones sobre la migración: [Claves de inicio de sesión SSH poscuánticas en EC2 (en coreano)](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)
