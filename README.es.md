# complete-tweaks

> **Hecho con IA.** Todo lo técnico de este repositorio lo hizo Claude, el asistente de IA de Anthropic: la
> ingeniería inversa, el código y la documentación. Trabajamos juntos sobre el juego en vivo: yo probé cada paso y
> decidí cómo tenía que quedar, y el resultado es el que buscaba. No revisé el código en detalle; soy programador,
> pero no especialista en bajo nivel/x86 ni en modding de juegos. Por eso dejé aquí todo lo necesario para comprobar,
> recompilar o mejorar el trabajo, por si alguien con esa experiencia quiere revisarlo o llevarlo más lejos. Ver
> [docs/RESEARCH.md](docs/RESEARCH.md) (en inglés).

[English](README.md) · **Español**

**complete-tweaks** es un mod pequeño para **LEGO Star Wars: The Complete Saga** (PC, Steam) que reúne cuatro
correcciones en un solo `.asi`:

- **Recogida de piezas:** tu personaje recoge las piezas **en cuanto caen donde estás**, como se siente en LEGO Star
  Wars II y en los juegos LEGO posteriores, en vez de esperar a que cada pieza termine de rebotar.
- **Tres correcciones de tirones:** eliminan los tirones que provoca el juego mientras precarga la siguiente parte de
  un nivel en segundo plano y mientras compila shaders durante la partida.

## Qué corrige

### Recogida de piezas

En The Complete Saga, una pieza que sale de un objeto roto es un objeto físico. El juego solo la convierte en algo que
puedes recoger una vez que ha **dejado de rebotar por completo**. Si ya estás parado ahí, igual tienes que
esperar.

Cada vez que una pieza **toca el suelo**, el mod comprueba si un jugador que puede recoger (vivo, sin reaparecer) está
al alcance. Si es así, la pieza se recoge ahí mismo, con la propia rutina de recogida del juego: contador, efecto de
vuelo al HUD y sonido. Si no, la pieza sigue rebotando con normalidad.

- La animación de rebote de la pieza, la gravedad, el comportamiento en reposo y los escombros se dejan exactamente
  como los dibuja el juego. Solo cambia el momento en que una pieza se vuelve recogible.
- Funciona para ambos jugadores.
- Las piezas que se sueltan cuando muere tu personaje se crean ya tendidas en el suelo; no les afecta.
- Opcional: recoger también piezas en el aire (ver `StudGrabMode`).

Es una aproximación ajustada a ojo, no idéntica a LEGO Star Wars II; la comparación está en
[docs/RESEARCH.md](docs/RESEARCH.md) (en inglés) (parte 1).

### Tirones (stuttering)

> [!NOTE]
> **Los tirones no tienen que ver con la tasa de FPS en sí**, sino con cómo trabaja el juego por dentro: carga, espera
> y prepara los shaders de una forma que detiene el dibujo. Eso es lo que corrige el mod. Juegues a 60, a 200 o a 400
> FPS, ocurren igual; solo que mientras más alta es la tasa, más se notan.
>
> Probado entre 60 y 120 FPS. A tasas mayores debería funcionar igual, siempre que el juego las soporte: eso depende
> del juego y no de estas correcciones.

Cada nivel se divide en secciones. Mientras juegas, el juego carga en un hilo en segundo plano la sección que hay tras
la salida más cercana, para que entrar en ella sea instantáneo. Tres cosas de ese sistema causan tirones visibles, tanto
en Windows como en Linux y sin importar la velocidad del disco:

#### Tirones por precarga repetida

Tirones constantes mientras permaneces en una zona, cada vez que vas allí. Ejemplo: Episodio I capítulo 2, donde el
personaje de salto alto derriba los pilares.

El juego solo tiene espacio para una sección precargada. Cuando dos salidas están casi a la misma distancia, la "más
cercana" cambia sin parar y el juego carga la sección A, la descarta, carga la C, la descarta... unas dos veces por segundo,
sin descanso.

**Con complete-tweaks:** la sección ya precargada se conserva hasta que otra salida esté claramente más cerca
(histéresis).

#### Tirones por compilación de shaders

Un tirón fuerte de 100-700 ms la primera vez que aparece en una sesión un material, efecto o escena nuevos: en mitad
de los niveles, en escenas, tras las cargas. Desaparece al reiniciar el nivel y vuelve al reiniciar el juego.

El motor compila sus shaders desde código fuente HLSL en tiempo de ejecución con `D3DXCompileShader`, en el hilo de
carga, **mientras mantiene el bloqueo de renderizado del motor**. El hilo principal necesita ese bloqueo para dibujar
un fotograma, así que espera hasta que termina la compilación.

**Con complete-tweaks:** el bloqueo de renderizado se libera mientras se compila un shader (compilar nunca toca el
dispositivo gráfico) y se retoma después, de modo que el juego sigue dibujando. Además, los shaders compilados se
guardan en `CompleteTweaks-cache` junto al juego, de modo que las cargas posteriores se saltan el compilador.

#### Movimiento entrecortado durante la precarga

Cerca de medio segundo de movimiento entrecortado cada vez que se precarga una sección (ejemplo: el pantano más
adelante en el mismo capítulo).

Mientras el cargador trabaja, el hilo principal duerme 20 ms en cada fotograma para dejar la CPU al cargador. Eso era
sensato para las CPU de un solo núcleo de 2007; hoy limita el juego a unos 45 fps. A 30 fps el juego solo duerme 1 ms,
por eso limitar a 30 fps lo "arreglaba".

**Con complete-tweaks:** el hilo principal solo cede el turno en lugar de dormir. El cargador corre en otro núcleo de
todos modos.

#### Resultados

Probado en el Episodio I capítulo 2 y en escenas del modo historia, a 120 FPS, desde un inicio limpio del juego con la
caché de shaders vacía: no quedó ningún tirón. En esa sesión el juego compiló 398 shaders (3.4 s de compilación en
total, el más largo de 730 ms), todos sin bloquear el fotograma.

## Próximamente

- Un ajuste del **campo de visión (FOV)** de la cámara. En pantallas muy panorámicas el juego puede sentirse como
  con zoom; el ajuste de FOV aleja un poco la cámara para que veas más a tu alrededor.

## Versiones de las tiendas

El objetivo es que funcione con las versiones de **Steam** y de **GOG**. Por ahora solo está probado con la de Steam.
La de GOG suele traer el mismo juego sin la protección de Steam, pero su ejecutable no tiene por qué ser idéntico, así
que está pendiente de comprobar. Si el mod no reconoce el ejecutable, no toca nada y lo indica en el registro.

Para cualquier otra versión, el código está abierto: las direcciones y cómo se encontró cada una están en
[docs/RESEARCH.md](docs/RESEARCH.md) (en inglés), así que se puede adaptar, a mano o con ayuda de una IA.

**Pendiente:** que el mod busque el código que corrige por su forma (su "huella" de bytes) en vez de usar posiciones
fijas del ejecutable, para que funcione con otras compilaciones del juego, como la de GOG, sin tener que adaptarlo.
Ya está hecho en [indy-adventures-tweaks](https://github.com/MathiusSolis/indy-adventures-tweaks).

## Instalación

Por ahora no hay releases para descargar: hay que compilarlo (ver [Compilar desde el código fuente](#compilar-desde-el-código-fuente)).
Más adelante se publicarán releases listas para usar.

Requisitos:
- La versión de **Steam** de LEGO Star Wars: The Complete Saga. Las otras versiones se detectan y no se tocan.
- Un cargador de ASI, por ejemplo [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader):
  `dinput8.dll` (compilación Win32) en la carpeta del juego. Si ya usas
  [SagaTweaks](https://github.com/rootBrz/SagaTweaks), ya lo tienes.

Pasos:
1. Compila `CompleteTweaks.asi` y `CompleteTweaks.ini` (ver [Compilar desde el código fuente](#compilar-desde-el-código-fuente)).
2. Copia ambos a la carpeta del juego, junto a `LEGOStarWarsSaga.exe`.
3. **Linux / Steam Deck (Proton):** Wine solo carga un `dinput8.dll` nativo si se lo indicas. Agrega esto a las
   Opciones de lanzamiento del juego en Steam:
   ```
   WINEDLLOVERRIDES="dinput8=n,b" %command%
   ```
4. Inicia el juego. `CompleteTweaks.log` aparece junto al `.asi`. Debería mostrar una línea `Installed: ...` por cada
   corrección, por ejemplo:
   ```
   CompleteTweaks 1.0
   Installed: StudGrabMode 1.00 (floor delay 0.00 s, air off 0.00 s), StudGrabRange 0.40
   Installed: preload hysteresis (0.50) on, preload yield (Sleep 0) on, shader cache on
   ```
   Cada shader que compila el juego también aparece listado ahí.

Para desinstalar, borra `CompleteTweaks.asi` (y, si quieres, la carpeta `CompleteTweaks-cache`; es solo una
optimización y se reconstruye automáticamente). Funciona junto con SagaTweaks (parchean direcciones distintas).

## Configuración (`CompleteTweaks.ini`)

Solo la recogida de piezas tiene opciones, y están en la sección **`[StudGrab]`** (ese es solo el nombre de la
sección). Las correcciones de tirones no tienen opciones: están activas siempre que el `.asi` esté instalado.

```ini
[StudGrab]
StudGrabMode  = 1.0
StudGrabRange = 0.4
```

### `StudGrabMode`: cuándo se puede recoger una pieza (cualquier valor de 0 a 2)

| Valor | Comportamiento |
|---|---|
| `0` | Juego original: solo después de que la pieza deja de rebotar. La recogida de piezas no se parchea (las correcciones de tirones sí). |
| `0`-`1` | Al tocar el suelo, pero solo después de que la pieza haya volado durante (1 - valor) x 1.5 s. |
| **`1`** (predeterminado) | En cualquier contacto con el suelo mientras estás al alcance. |
| `1`-`2` | También en el aire, tras (2 - valor) x 1.5 s. `1.5` da 0.75 s, el mismo retraso que la regla de aire de LEGO Star Wars II. |
| `2` | En el instante en que tu personaje la toca, en el aire o en el suelo. |

### `StudGrabRange`: alcance alrededor de tu personaje (unidades del juego)

La distancia adicional alrededor de la caja de colisión del jugador dentro de la cual se recoge una pieza. El valor
predeterminado `0.4`, más el radio propio de la pieza (0.045), da aproximadamente **0.445**. Ese es prácticamente el
alcance que usa el propio juego para las piezas de plata y de oro que están en el suelo (0.45).

### Valores usados por las correcciones de tirones

Usan valores fijos, elegidos y probados en el juego:
- **Factor de histéresis 0.5**: el juego cambia su precarga solo cuando otra salida está al menos al doble de cerca.
- **Sleep 0 ms** mientras se precarga una sección (el juego original duerme 20 ms por fotograma).

Para cambiarlos, edita `HYST_FACTOR` o los bytes de cesión en `src/completetweaks.c` y recompila.

## Compilar desde el código fuente

En Arch / CachyOS:

```sh
sudo pacman -S mingw-w64-gcc python
make          # builds CompleteTweaks.asi
make dist     # dist/CompleteTweaks-1.0.zip: CompleteTweaks.asi, CompleteTweaks.ini, README.md, LICENSE
```

En otros sistemas sirve cualquier toolchain MinGW-w64 i686 (`i686-w64-mingw32-gcc`, `-as`, `-objcopy`).

Qué hace la compilación:
1. Ensambla los tres cuerpos de hook de `asm/` (`studgrab/grab.s` = contacto con el suelo, `studgrab/touch.s` = en el
   aire, `stutterfix/hyst.s` = histéresis de precarga) en código máquina en bruto (`build/*.bin`).
2. `tools/gen_cave_code.py` incrusta ese código máquina en `src/cave_code.h`.
3. Compila `src/completetweaks.c` como una DLL de 32 bits llamada `CompleteTweaks.asi`.

## Cómo funciona (versión corta)

- Los archivos `.asi` son DLL normales de Windows con otra extensión. El juego carga el cargador de ASI
  (`dinput8.dll`) como si fuera DirectInput, y este carga todos los `.asi` de la carpeta.
- El ejecutable de Steam está protegido por SteamStub, que descifra el código tras el arranque. complete-tweaks espera
  hasta que aparezcan los bytes originales esperados en los puntos de parcheo de cada corrección, y no parchea nada
  en una corrección cuyos bytes nunca coinciden. Las dos correcciones se instalan de forma independiente: si una no
  se encuentra, la otra se instala igualmente, y el registro indica cuál.
- Ambas correcciones guardan su código en espacio sin usar al final de la sección de código del ejecutable, en rangos
  disjuntos (`0x750700`-`0x750800` para el hook de tirones, `0x750840`-`0x751000` para los hooks de piezas).
- Recogida de piezas: `0x46B910`, que se llama en cada rebote, salta a una comprobación de contacto con el suelo
  (jugador al alcance y luego recoger), y `0x42CF20`, que se llama en cada fotograma mientras una pieza vuela, a una
  comprobación en el aire (solo cuando `StudGrabMode > 1`). La recogida llama a las propias funciones del juego
  (`0x46C610`, `0x46B1D0`, `0x64AC90`), en el mismo orden que usa el juego.
- Histéresis de precarga: `0x56084A` (dentro de `FUN_005606d0`, la comprobación por fotograma de "qué sección
  precargar") salta a una pequeña rutina (`0x750700`) que escala la distancia de la salida cuya sección ya está
  precargada y luego regresa a la comparación del propio juego.
- Cesión durante la precarga: en `0x4FF0E1` (dentro de `FUN_004ff0c0`, "dormir mientras corre el cargador"), la
  instrucción que carga el tiempo de sueño se reemplaza por 0.
- Caché de shaders: la importación de `D3DXCompileShader` del juego (ranura de la tabla de importación `0x751320`)
  se redirige a un envoltorio en el `.asi`. En un fallo de caché, el envoltorio libera el bloqueo de renderizado
  (sección crítica `0x91EF70 + id*0x18`, id en `0x297AE20`) si el hilo que llama lo tiene, compila, retoma el
  bloqueo y almacena el bytecode. En un acierto devuelve el bytecode almacenado (`D3DXCreateBuffer` +
  `D3DXGetShaderConstantTable`).

La historia completa está en [docs/RESEARCH.md](docs/RESEARCH.md) (en inglés): direcciones, estructuras, la
comparación con LEGO Star Wars II, cómo se midieron los tirones, los callejones sin salida y cómo se hizo cada
hallazgo.

## Estructura del repositorio

```
src/completetweaks.c     the mod: waits for SteamStub, reads the INI, writes both sets of patches
asm/studgrab/            stud hook bodies: grab.s, touch.s, players.inc, collect.inc (Intel syntax, GNU as)
asm/stutterfix/hyst.s    preload hysteresis hook
tools/gen_cave_code.py   embeds the assembled hooks into src/cave_code.h
tools/studgrab/          research scripts and Ghidra script used for the stud pickup
tools/stutterfix/        research scripts and Ghidra script used for the stutter fixes
docs/RESEARCH.md         reverse-engineering notes and findings (part 1 stud pickup, part 2 stutter)
CompleteTweaks.ini       default configuration
```

## Errores y colaboración

Si encuentras un error, algo que no funciona bien o un problema nuevo del juego, por ejemplo a tasas de FPS altas, abre
un [issue](https://github.com/MathiusSolis/complete-tweaks/issues) en este repositorio. Ayuda mucho que indiques:
- en qué nivel y en qué momento ocurre;
- a cuántos FPS juegas, y si es en Windows o Linux;
- si también pasa sin el mod;
- el archivo de registro del mod (`CompleteTweaks.log`).

Si quieres corregirlo tú, las pull requests son bienvenidas. La idea es reunir las mejoras aquí, para que les sirvan a
todos.

## Mods relacionados

- [SagaTweaks](https://github.com/rootBrz/SagaTweaks) de rootBrz: funciona junto con complete-tweaks.
- [trilogy-tweaks](https://github.com/MathiusSolis/trilogy-tweaks): corrección panorámica para LEGO Star Wars II.
- [lsw-tweaks](https://github.com/MathiusSolis/lsw-tweaks): complemento del parche panorámico de LEGO Star Wars (2005).
- [pirates-tweaks](https://github.com/MathiusSolis/pirates-tweaks): LEGO Pirates of the Caribbean.
- [indy-tweaks](https://github.com/MathiusSolis/indy-tweaks): LEGO Indiana Jones: The Original Adventures.
- [indy-adventures-tweaks](https://github.com/MathiusSolis/indy-adventures-tweaks): LEGO Indiana Jones 2: The Adventure Continues.
- [lego-batman2-tweaks](https://github.com/MathiusSolis/lego-batman2-tweaks): LEGO Batman 2: DC Super Heroes.
- The LEGO Movie Videogame: [lego-movie-tweaks](https://github.com/MathiusSolis/lego-movie-tweaks).
- LEGO Jurassic World: [lego-jurassic-world-tweaks](https://github.com/MathiusSolis/lego-jurassic-world-tweaks).
- LEGO Marvel's Avengers: [lego-marvel-avengers-tweaks](https://github.com/MathiusSolis/lego-marvel-avengers-tweaks).
- LEGO Marvel Super Heroes: [lego-marvel-super-heroes-tweaks](https://github.com/MathiusSolis/lego-marvel-super-heroes-tweaks).
- LEGO Harry Potter: Years 5-7: [lego-harry-potter-years-5-7-tweaks](https://github.com/MathiusSolis/lego-harry-potter-years-5-7-tweaks).
- LEGO Harry Potter Collection: [lego-harry-potter-collection-tweaks](https://github.com/MathiusSolis/lego-harry-potter-collection-tweaks).

## Créditos

- [SagaTweaks](https://github.com/rootBrz/SagaTweaks) de rootBrz: su documentación (`docs/REVERSING.md`,
  `docs/CLASSES.md`) explicó cómo volcar el código descifrado de SteamStub y dio las primeras direcciones conocidas, y
  su código fuente dio las direcciones de las funciones del sistema de archivos usadas durante el rastreo.
  complete-tweaks no incluye código de SagaTweaks y no toca ninguna dirección que SagaTweaks parchee.
- [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader) de ThirteenAG.
- Herramientas: Ghidra, capstone, GNU binutils/MinGW-w64, gdb, Linux `perf`.

## Licencia

GPL-3.0-only, ver [LICENSE](LICENSE). LEGO, Star Wars y el juego pertenecen a sus respectivos propietarios. Este
repositorio no contiene archivos del juego.
