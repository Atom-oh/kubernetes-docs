# Qué hace el núcleo cuando cat lee un archivo

> **Semana de seguridad 1 · Día 1**\
> **Última actualización**: 17 de diciembre de 2026

Escribes `cat note.txt` y ves `hello` en tu terminal. **¿Quién decidió que podías leer ese archivo?**

En [Fundamentos de Linux](../basics/01-linux-basics.md), viste cómo inspeccionar los permisos con `ls -l`. Imagina que cada programa tuviera que comprobar esos bits por sí mismo. Un programador podría simplemente omitir esa comprobación. Linux responsabiliza al núcleo de comprobar el acceso cuando un programa solicita abrir un archivo.

## Modo usuario y modo núcleo

El núcleo administra recursos compartidos como la memoria, los archivos y los dispositivos. La CPU restringe las operaciones que puede realizar el código que se está ejecutando.

- En **modo usuario**, `cat` procesa el nombre del archivo y prepara espacio en la memoria para los datos. No puede cambiar libremente la configuración de protección de memoria de la CPU.
- En **modo núcleo**, el código del núcleo puede consultar estructuras de datos protegidas y pedir a los controladores de dispositivos que realicen tareas.

Una **llamada al sistema** permite que un programa solicite una operación específica al núcleo. Normalmente, el programa llama a una función de la biblioteca C que prepara los argumentos y ejecuta una instrucción especial de la CPU.

```text
User mode       cat supplies a name          cat gets a result
                        │                           ▲
                      openat                   3 or an error
                        ▼                           │
Kernel mode       resolve path ── check access ── return
```

Sigue la flecha hacia abajo. La CPU empieza a ejecutar código del núcleo en un punto de entrada designado. Cuando el núcleo retorna, la CPU reanuda la ejecución del código de usuario. La lectura del archivo y la escritura del resultado requieren, cada una, otro paso a través de este límite.

## ¿Qué cambia con root?

La cuenta de Linux `root` tiene el identificador de usuario (UID) 0. El **modo de la CPU** determina qué instrucciones privilegiadas puede ejecutar el código. Las **credenciales del proceso** indican al núcleo a quién corresponden los permisos que debe aplicar.

Supongamos que solo el propietario puede leer un archivo. Tanto el propietario como otro usuario normal ejecutan `cat`. Ambos programas empiezan en modo usuario y entran en el núcleo. Sin privilegios adicionales, el segundo usuario recibe `Permission denied` al intentar abrir el archivo. Incluso el código que deniega el acceso se ejecuta en modo núcleo.

Una copia de `cat` iniciada por root sigue los mismos pasos. Por lo general, root en el host tiene privilegios que le permiten eludir ciertas comprobaciones de permisos de archivos. Linux divide los privilegios en **capacidades**. Un proceso con UID 0 en un contenedor puede tener un conjunto limitado de capacidades.

## Cuando un nombre de archivo se convierte en un número

Supongamos que `note.txt` contiene cinco letras ASCII y un salto de línea. Esta es una forma en que una sesión de terminal lee esa línea.

1. **Abrir.** Con `openat`, el programa proporciona un nombre y solicita acceso de solo lectura. El sistema de archivos virtual (VFS) ofrece una interfaz común para distintos sistemas de archivos. El núcleo recorre la ruta, comprueba los permisos y, si todo va bien, devuelve un **descriptor de archivo (fd)**. En este ejemplo, el número `3` hace referencia al archivo abierto en este proceso.
2. **Leer.** Los argumentos de `read` son el fd `3`, una región de memoria llamada búfer y un número máximo de bytes. Para las lecturas normales de archivos locales con búfer, el núcleo busca los datos del archivo en la memoria, en la **caché de páginas**. Obtiene del almacenamiento los datos que faltan. En este caso, copia seis bytes al búfer y adelanta seis posiciones el cursor del archivo.
3. **Escribir.** El programa usa `write` para enviar esos bytes a la salida estándar (fd `1`). El terminal los muestra porque está conectado a la salida estándar.
4. **Comprobar si se llegó al final.** La siguiente llamada a `read` devuelve cero, lo que indica el fin del archivo. El programa libera el descriptor con `close(3)`.

Para los archivos más grandes, el programa puede repetir los pasos de lectura y escritura. El núcleo lleva la cuenta de la posición en el archivo abierto, así que el programa puede continuar sin volver a buscar la ruta.

## Laboratorio local — sigue una línea

Usa un terminal de Linux con `strace` y GNU `cat`. El trazador muestra las llamadas al sistema y sus valores de retorno. Este ejercicio crea dos archivos temporales y los elimina después. Solo la traza se envía a `trace.log`, mientras que la salida estándar permanece conectada al terminal.

```bash
(
  workdir=$(mktemp -d) || exit 1
  cd "$workdir" || exit 1
  printf 'hello\n' > note.txt
  strace -o trace.log -e trace=open,openat,read,write,close cat note.txt
  grep -A 4 'note.txt' trace.log
  rm note.txt trace.log
  rmdir "$PWD"
)
```

A continuación aparece la salida de una ejecución local en Linux. La primera línea procede de `cat`. Las cinco líneas restantes proceden de `grep` y empiezan con el nombre del archivo.

```text
hello
openat(AT_FDCWD, "note.txt", O_RDONLY)  = 3
read(3, "hello\n", 131072)              = 6
write(1, "hello\n", 6)                  = 6
read(3, "", 131072)                     = 0
close(3)                                = 0
```

Busca el `3` que aparece después del primer signo igual. El núcleo resolvió la ruta relativa al directorio actual (`AT_FDCWD`) y abrió el archivo para leerlo (`O_RDONLY`). La línea siguiente usa ese mismo `3` como primer argumento de `read`.

Compara `131072`, el tamaño máximo solicitado, con `6`, la cantidad real de bytes. Cuenta el salto de línea (`\n`) después de `hello` para obtener seis bytes. En la línea siguiente, el primer argumento cambia a `1`, ya que `write` envía los datos a la salida estándar.

Es posible que veas `open`, un descriptor o un tamaño de búfer diferente, o una secuencia distinta de llamadas. Si un contenedor restringe el trazado y ves `Operation not permitted`, prueba con un host Linux local o una máquina virtual personal con Linux. La traza por sí sola no permite saber si el núcleo accedió al disco.

## Comprueba lo que has aprendido

Supongamos que la traza muestra `openat(...) = -1 EACCES (Permission denied)`. ¿Entró la CPU en modo núcleo?

<details>
<summary>Mostrar respuesta</summary>

Sí. El núcleo procesó la solicitud y denegó el acceso. El programa no recibió ningún descriptor de este archivo que pudiera pasar a una lectura posterior. Entrar en el núcleo y obtener permiso para realizar una operación son acontecimientos distintos.

</details>

[Repasa los descriptores y los valores de retorno en el cuestionario](../quizzes/kernel/00-cat-system-calls-quiz.md)

## Contenedores y el siguiente concepto: memoria virtual

Ejecutar `cat /data/note.txt` en dos contenedores puede producir resultados distintos. Si se montan sistemas de archivos diferentes en `/data`, el núcleo puede resolver la misma ruta en archivos distintos. Los espacios de nombres de montaje separan los conjuntos de puntos de montaje visibles para los procesos. [Funciones del núcleo detrás de los contenedores](./01-container-primitives.md) explora este mecanismo.

Hoy nos detuvimos en el búfer que recibió los bytes. Si dos procesos pasan la misma dirección numérica de búfer, ¿escribirán en la misma memoria? Para responder, hace falta conocer el siguiente concepto: la **memoria virtual**. El núcleo proporciona a cada proceso su propio espacio de direcciones y asigna cada dirección por separado a una ubicación de la memoria física. Dos procesos que pasan la misma dirección suelen apuntar a distintas ubicaciones de memoria.

## Referencias

- [Documentación del núcleo de Linux · Gestión de entrada y salida](https://docs.kernel.org/core-api/entry.html)
- [Documentación del núcleo de Linux · Sistema de archivos virtual](https://docs.kernel.org/filesystems/vfs.html)
- [Páginas del manual de Linux · capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- [open(2) / openat(2)](https://man7.org/linux/man-pages/man2/open.2.html) · [read(2)](https://man7.org/linux/man-pages/man2/read.2.html) · [write(2)](https://man7.org/linux/man-pages/man2/write.2.html) · [close(2)](https://man7.org/linux/man-pages/man2/close.2.html)
- [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html)
