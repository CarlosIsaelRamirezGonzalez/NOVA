# Historial de versiones

Cada versión tiene una etiqueta de git con el mismo nombre. Para ver una: `git show v0.6.0`.

## Sin publicar · 27 de diciembre de 2026 · Correcciones de la auditoría
- La extensión de Chrome y la Nova de la Mac se emparejan con un código. Antes, la extensión obedecía a cualquier programa que tomara el puerto 8787. Ahora cada lado firma con HMAC un número al azar del otro y el código nunca viaja: se copia desde la barra de menú («Copiar código para Chrome») y se pega una vez en el panel. La app de escritorio también comprueba que en el puerto responda Nova antes de cargar su ventana.
- El navegador pide confirmación en el último botón de un pedido: «Place your order», «Finalizar pedido», «Confirmar pedido» y «Enviar dinero» pasaban sin preguntar. Sigue enviando mensajes y formularios sola, como se decidió; la documentación que decía lo contrario se corrigió.
- La vista de gastos separa «Escribir» y «Vistazos», que antes se sumaban a la conversación.
- Corregido: «me voy a bañar», «no es todo» y «es todo lo que tengo» ocultaban a Nova como si fueran despedidas; «pon música» le ofrecía escribir en otra app; y «olvida lo que te dije de mi cara de cansado» borraba la huella de la cara.
- Corregido: un recuerdo quedaba ligado a la respuesta de Nova en vez de a mi mensaje, así que al olvidarlo se conservaba el mensaje con el dato. Ahora se liga a mi mensaje.
- Corregido: si Claude pedía dos herramientas a la vez, no se usaba ninguna; ahora se usa la primera. Un reporte que seguía en pausa se mandaba a medias; ahora se avisa que falló. Un error de red al escribir en otra app se escapaba en vez de contarse como «no pude».
- Corregido en la interfaz: la voz seguía sonando unas frases al caerse la conexión; la lágrima de tristeza se volvía una línea fija tras unos 35 segundos; una intensidad inválida del servidor dejaba al personaje roto hasta recargar; y «Borrar mi cara» y «Borrar todo» ya piden confirmación.
- Corregido: la app de escritorio no arrancaba en una instalación nueva sin `data/`, y su prueba automática fallaba con una variable inexistente.
- Corregido: el total del mes omitía el día 1 en los meses de 31 días; un modelo sin precio se cobraba como Haiku sin avisar; la migración a la nube no copiaba la memoria visual; la descarga del modelo de caras fallaba por certificados en el Python de macOS; y la clave de ElevenLabs aparecía al imprimir sus encabezados.
- `add_memory` toma el candado de la base como los demás métodos, el ánimo ya no crece por encima de 1 si el reloj de otra copia va adelantado, y la nota del turno nunca queda antes del prompt de sistema.
- Todos los docstrings de Python llevan ejemplos en sus argumentos y resultados de tipo simple (395 nuevos), y hay 23 pruebas nuevas: el emparejamiento, las herramientas en streaming y las frases que se reconocen en código. Pasan 59 pruebas de Python y 6 de la interfaz.

## Sin publicar · 27 de diciembre de 2026 · Refactorización completa del código
- Nova se reconstruyó módulo por módulo a partir de la versión anterior, en orden de dependencias, auditando cada pieza: base, esquemas, almacenamiento, voz, memoria y contexto, procesamiento de la respuesta, agentes, servidor, pruebas, scripts, interfaz, app de escritorio, web y extensión. Cada archivo copiado se comparó byte por byte con el original.
- Se quitó "preséntate": Nova ya no abre Keynote ni explica las diapositivas. Se borraron `PresentationService`, su guion, el control de Keynote y su parte del servidor. `docs/Nova.pptx` y el script que la genera se quedan como documentación.
- La interfaz importa con el alias `@/` (apunta a `frontend/src`) en lugar de rutas relativas, en los 58 archivos. El validador de TypeScript ahora rechaza un import con `./` o `../` dentro de `frontend/src`.
- `requirements-dev.txt` lista todo lo que importa el código fuera de la app de la Mac: `python-pptx` para generar la presentación, y FastAPI y Uvicorn para probar la versión web en local (en Vercel se siguen instalando desde `pyproject.toml`).
- Los docstrings de la base, el almacenamiento, la voz y el procesamiento de la respuesta llevan ejemplos en cada argumento y resultado de tipo simple.
- Las 36 pruebas de Python, las 6 de la interfaz y los dos validadores de reglas pasan.

## Sin publicar · 29 de noviembre de 2026 · Todo el código con las mismas reglas
- Dos validadores revisan las reglas del proyecto en todo el código: `scripts/check_code_rules.py` para Python (docstrings de Google en español, nada de diccionarios fuera de Pydantic, nombres en inglés) y `tools/code-rules/check-rules.mjs` para TypeScript y JavaScript (TSDoc en español con `@param` y `@returns`, un comentario en cada función interna). En los dos, ninguna función pasa de 50 líneas, un componente o hook de 120 y un archivo de 400. Ahora todo el proyecto cumple, y `tests/test_code_rules.py` los corre con las pruebas: romper una regla hace fallar `pytest`.
- Excepciones solo con nombre y motivo: `# frontera:` en Python, donde una librería exige un diccionario (onnxruntime), y `frontera:` en el TSDoc de las dos funciones que Chrome copia como texto a la pestaña, que no pueden llamar funciones de fuera.
- Python: los mensajes a la API de Anthropic se arman con modelos de Pydantic (`claude_api.py`) y se convierten con `model_dump()` justo al enviarlos; `schemas.py` pasa a ser un paquete por tema; `memory_store.py` se parte en una tabla por archivo; el escritorio de macOS, la transcripción, la presentación y la memoria quedan en piezas. Se comprobó que cada pieza produce exactamente lo mismo que antes, comparando las versiones vieja y nueva lado a lado.
- Interfaz: `App.tsx` (633 líneas) se parte en `src/app/`: la barra de estado, el chat, el cuadro de mensajes, la ventana flotante, la vista previa de la cámara y la confirmación de pagos. `useNova` deja el estado del turno en `useTurnState`, las vistas en `useServerViews` y qué hacer con cada evento en `turnEvents.ts`. La cámara pasa su detección a `CameraWatcher`; el cerebro 3D (1120 líneas) se parte en capas dentro de `brain/scene/`; el dibujo y la simulación de Nova quedan en `character/render/` y `character/state/`.
- App de escritorio: `desktop/main.cjs` (649 líneas) se parte en módulos: servidor, ventana, posición, paseo, órdenes de voz, barra de menú y configuración.
- No cambia nada de lo que se ve ni se hace. El dibujo de Nova se compara pixel por pixel con pruebas de vitest; la interfaz, contra la versión anterior con un servidor falso, y da el mismo HTML en 16 momentos y los mismos mensajes al servidor; la app de escritorio, cargando la versión vieja y la nueva en un Electron simulado con el azar y el reloj fijos, da las mismas 4906 llamadas. Esas pruebas detectaron cada error metido a propósito.
- El lint de la interfaz baja de 7 avisos a 5.

## Sin publicar · 29 de noviembre de 2026 · El orquestador en piezas
- `agm.py` (1498 líneas) se parte en `services/agents/turn/`: intenciones que decide el código, herramientas y cuáles se ofrecen, notas para el modelo, frases, la respuesta en streaming, la voz, un paso por herramienta, olvidar y gestos. `AgentManager` queda en 493 líneas y solo orquesta.
- `run_turn` ya no recibe 12 parámetros: recibe qué se pidió (`TurnInput`) y un canal (`TurnChannel`). Las seis ramas casi iguales de `run_turn`, una por herramienta, son ahora pasos con su frase, su ejecución y lo que se le cuenta a Claude.
- Corregido: en la versión de consola, pedirle "mira" tronaba con `TypeError` (la función de la cámara no aceptaba el argumento que se le pasaba). Ahora la consola tiene su canal y responde que no tiene cámara.
- 18 pruebas nuevas (`tests/test_turns.py`) antes de tocarlo: herramientas que se ofrecen, "mira", presentar a alguien, despedirse, buscar, una búsqueda fallida, olvidar, correo, escribir solo cuando se pide, aprender la cara, lo largo que deja de leerse, la interrupción en el historial y moverse sin dejar de hablar. Comprobado que detectan errores metidos a propósito; la última se agregó porque una de esas pruebas reveló el hueco.
- Las 34 pruebas pasan, la web sigue sin cargar nada de la Mac, y en vivo un turno real y una búsqueda real con Claude y ElevenLabs funcionan.

## Sin publicar · 29 de noviembre de 2026 · Pruebas y servidor en piezas
- Nova tiene sus primeras pruebas automatizadas: 16 pruebas de `server.py` (`tests/test_server.py`) que hablan con el servidor como lo hace la interfaz y revisan lo que sale. Cubren el estado al conectarse, un turno completo (emoción, texto, voz y `done`), el historial para otra pantalla, un fallo de la API, "Sigo respondiendo el turno anterior", interrumpir, cerrar la pestaña a media respuesta, la foto que pide Claude, una acción del navegador, moverse en todas las ventanas, la espera entre gestos, calmar, y en la Mac el micrófono, el saludo guardado y un turno por voz.
- Claude y ElevenLabs están simulados (`tests/helpers.py`): no gastan API, no necesitan red y no tocan la memoria real ni Turso. Corren en unos 2 segundos con `.venv/bin/python -m pytest`.
- Comprobado que sirven: al romper a propósito `server.py` de tres formas (moverse solo en una ventana, aceptar cualquier foto, no cancelar al desconectarse), cada vez falla la prueba que lo cuida.
- Son la red de seguridad para partir `server.py` en piezas sin cambiar lo que ve la interfaz. Nuevo `requirements-dev.txt` con pytest, aparte de lo que instala la app.
- `server.py` (1457 líneas, una clase con unos 50 métodos) se parte en `nova/server/`, una pieza por responsabilidad: pantallas, turnos, fotos, navegador, micrófono, reconocimiento de voz, vistazos, saludos, presentación, sincronización y las rutas de aiohttp. `server.py` queda en la raíz con 17 líneas, solo para arrancarlo, así que Electron y `start.sh` no cambian.
- Pedir una foto y pedir una acción al navegador ya no están programados dos veces: comparten `PendingReplies`. Las reglas de "un turno a la vez" viven solo en `TurnRunner`, y las cinco funciones anidadas que se le pasaban al orquestador son ahora métodos de `TurnOutput`.
- No cambia nada de lo que ve la interfaz: las 16 pruebas pasan sin modificarlas. También probado en vivo en otro puerto, con memoria temporal: rutas, rechazo de otros orígenes y un turno real con Claude y ElevenLabs. La versión web sigue sin cargar nada de la Mac al arrancar.

## Sin publicar · 24 de noviembre de 2026 · Nova se presenta
- Si le digo "preséntate" (o "preséntate con mi grupo", "haz tu presentación"), Nova da la presentación de su propio proyecto: abre `docs/Nova.pptx` en Keynote a pantalla completa, se quita a una esquina, habla de cada diapositiva y las va pasando al ritmo de su voz. Al final se despide del grupo, avisa que yo me quedo a resolver dudas y se oculta.
- La presentación tiene 20 diapositivas con la paleta y los dibujos de la hoja del personaje, como documentación técnica: normas de referencia, requisitos con su verificación, cronograma evolutivo en cinco fases (cada una con sus hitos, su cambio de arquitectura y un fallo documentado), seis vistas de arquitectura (contexto, contenedores, componentes, dinámica, datos y despliegue), interfaces y contratos, calidad del producto, registro de decisiones (ADR) y documentación al fallo con causa raíz y estado.
- Se ordena con normas ISO como guía, sin certificación: ISO/IEC/IEEE 42010 (vistas de arquitectura), 29148 (requisitos), 12207 (ciclo de vida), 26514 (documentación de uso) e ISO/IEC 25010 (calidad del producto).
- Se genera con `scripts/build_presentation.py` (necesita `python-pptx` y `Pillow`). El guion de Nova está en `services/agents/presentation_outline.py`, con una entrada por diapositiva. El archivo no lleva notas del presentador: con ellas, Keynote lo rechazaba como formato no válido.
- No lee un texto fijo: Haiku escribe dos frases por diapositiva con los hechos del guion, y mientras suena una se prepara la siguiente. La diapositiva cambia cuando termina el audio anterior; la duración se calcula con el tamaño del MP3 (128 kbps).
- Lo decide el código, no el modelo: la frase se detecta con una expresión regular y solo en la Mac. Si la interrumpo, se detiene y no queda a medias en el historial. Si Keynote no responde, abre el archivo y habla sin pasar diapositivas.
- El reconocimiento de voz queda apagado por ahora: Nova le responde a quien le hable. Mi voz se parecía cada vez menos a la huella (de 0.54–0.64 a 0.12–0.47, con el mínimo en 0.5) y me ignoraba, y frente a un grupo sería peor. Se vuelve a encender con `NOVA_VOICE_GATE=true` en `.env`. "Preséntate" funciona aunque esté encendido.
- Más formas de pedirla, por voz o escritas: "¿por qué no te presentas?", "¿puedes presentarte?", "haz tu presentación", "presenta tu proyecto".
- Si macOS no le ha dado permiso de controlar Keynote, abre el archivo y usa el teclado: el atajo de reproducir y la flecha hacia abajo para pasar cada diapositiva, solo con Keynote al frente. El registro dice cuál camino usó (`[Slides] ...`).
- Corregido: al salir de la app de Mac aparecía "TypeError: Object has been destroyed". Al cerrarse, la ventana ya destruida recibía un último aviso de movimiento.
- Nuevo `docs/Reporte técnico de Nova.pdf` (21 páginas): qué tecnologías usa Nova, por qué se eligió cada una y cómo se comunican, con diagramas, capturas del código real con sus números de línea y capturas de la app con datos de prueba.
- `useNova.ts` dejó de hacerlo todo. Tenía 771 líneas con seis trabajos: los tipos de todo el protocolo, la reproducción de la voz, el WebSocket, unos 25 eventos en una cadena de `if`, el desvanecimiento de las emociones y el micrófono. Ahora cada uno vive en su archivo (`connection/protocol.ts`, `connection/NovaConnection.ts`, `voice/VoicePlayer.ts`, `chat/messages.ts`, `character/useEmotionBlend.ts`, `listening/useListening.ts`) y `useNova` solo los junta. Los eventos se atienden con un `switch` que TypeScript revisa: si el servidor agrega uno y la interfaz no lo atiende, no compila. Los mensajes al servidor también tienen tipo. Probado contra un servidor falso con el mismo guion en la versión anterior y en la nueva: mismos mensajes enviados en el mismo orden y misma pantalla en cada paso (texto, búsqueda, foto, interrupción con texto tardío descartado, error, saludo, voz, navegador, correo, cerebro y reconexión).
- La interfaz se ordena por responsabilidad: `frontend/src/nova/` mezclaba el personaje, el cerebro 3D, los gestos y la conexión, y sus piezas vivían lejos de quien las usaba. Ahora cada parte tiene su carpeta (`character/`, `brain/`, `camera/`, `connection/`, `dictation/`, `usage/`, `visual/`, `access/`, `desktop/`) con sus componentes y hooks juntos. Solo cambian rutas: los tipos, el lint y las compilaciones de la web y la extensión pasan igual.
- Corregido: Nova decía que su inteligencia y su voz venían de xAI, un resto de cuando usaba Grok. Ahora sabe que piensa con Claude, de Anthropic, y que su voz es de ElevenLabs; importa sobre todo si le preguntan de qué está hecha durante la presentación.
- Corregido: la presentación a pantalla completa tapaba a Nova. Keynote pone sus diapositivas en el nivel 9 de ventanas y Nova flotaba en el 3; ahora flota en el nivel más alto (`screen-saver`).
- Contesta al instante: al pedirle la presentación dice "¡Va! Denme un segundo, abro mi presentación" con un audio ya guardado, y la primera diapositiva se escribe mientras Keynote abre el archivo. Antes se quedaba callada unos segundos y no se sabía si había oído. La pausa entre diapositivas bajó de 0.6 a 0.3 s.
- Probado: las frases que la activan y las que no ("te presento a Mia"); Keynote abre, inicia y avanza con AppleScript; y con Claude real, sin voz, recorre las 20 diapositivas con 19 avances y unas 800 palabras, unos cinco minutos.

## Sin publicar · 23 de noviembre de 2026 · Nova en Chrome
- Nova vive en el navegador y actúa ante una necesidad, no solo ante órdenes. Si le digo "ptm, no sé cómo limpiar mi carro", abre una guía, agrega lo esencial a mi carrito de Amazon, agrupa las pestañas como "Nova · Limpiar carro" y me deja una notita con su carita en cada una: "Paso 1: mira esta guía", "Paso 2: ya te dejé esto en tu carrito".
- No me cuenta todo: me dice que ya está listo y dónde empezar, para que descubra el resto. Agregar al carrito no cuesta; pagar sigue pidiendo mi sí.
- Acciones nuevas del navegador: `leave_note` (nota de Nova junto a un elemento o en una esquina, dentro de un Shadow DOM para que la página no la desarme) y `group_tabs` (grupo de pestañas morado con nombre). Permiso nuevo: `tabGroups`.
- Antes de cada clic, el botón brilla en morado un momento, para que se vea qué va a tocar.
- Al leer una página, los botones y campos van antes que los enlaces: en una tienda, los cientos de enlaces del menú dejaban fuera al botón de "Agregar al carrito".
- Probado con Claude real en páginas simuladas: en 7 pasos y 16 segundos abrió la guía, agregó tres productos, agrupó las pestañas y dejó las notas en orden.
- La Nova de la Mac también usa Chrome: si le digo, por voz o en su ventana, "abre YouTube y pon lofi" o "escríbele a Mia que…", lo hace en la ventana de Chrome que tengo al frente y Chrome pasa al frente para que la vea.
- Funciona con un puente: el service worker de la extensión se conecta a `127.0.0.1:8787/browser` aunque el panel esté cerrado. Por ahí solo viajan acciones del navegador y sus resultados; ni la plática, ni la memoria, ni el audio. Si Nova no está abierta en la Mac, lo reintenta cada minuto.
- El servidor de la Mac solo acepta el puente de esta extensión. Por eso la extensión trae una llave pública en el manifest, que fija su ID (`gieebikbceifemmialncelfoblikepbp`) aunque se cargue desde otra carpeta.
- Si una tarea pedida desde la Mac llega a un pago, Chrome pregunta en una ventanita, porque el panel puede estar cerrado.
- El service worker ahora se escribe en TypeScript (`frontend/src/extension/background.ts`) y reusa el mismo código que da los clics. Probado: otra extensión recibe 403, y la de Nova recibe la acción y devuelve el resultado.
- Nova es autónoma en el navegador: si le digo "dile a Mia que…" o "respóndele", lo escribe en su chat y lo envía de una vez, sin pedirme permiso ni dejarlo en borrador. Antes le ordenaba al navegador "no lo envíes" y la extensión preguntaba por cualquier botón de enviar, publicar o borrar.
- Ahora solo espera mi sí lo que cuesta dinero: comprar, pagar, suscribirse, transferir o donar. En contraseñas y tarjetas sigue sin escribir nunca.
- Enviar en chats sin formulario, como WhatsApp, ya funciona: después de escribir, busca el botón de enviar junto al campo y le da clic, porque esos chats ignoran un Enter simulado. Probado en un chat de prueba en el navegador y con Claude real: lo escribió, lo envió y comprobó que salió, en 3 pasos.
- Desde la extensión, Nova sabe en cada mensaje que vive junto a la página que tengo abierta: si hablo de alguien o algo en pantalla, o le pido responderle a alguien, usa el navegador sin que se lo diga explícitamente. Antes, "respóndele a Mia" lo tomaba como plática y hasta guardó a Mia como recuerdo.
- Corregido: una tarea en el navegador fallaba al quinto paso con un error 400 de la API. Sonnet 5.5 firma su razonamiento con todo lo anterior, y recortar las páginas viejas rompía la firma. Ahora el historial solo crece, el servidor de Anthropic borra las páginas viejas (`clear_tool_uses`, a partir de 30 mil tokens) y el razonamiento va al mínimo (`between_tools`).
- Como el historial ya no cambia, cada paso relee lo anterior desde el caché, a una décima parte del precio. Probado con Claude real en un chat simulado: abrió el chat de Mia en 3 pasos, entendió qué necesitaba y no envió nada.
- La barra de menú de la app de Mac también muestra la cabeza de Nova a color, con fondo transparente (`desktop/trayIcon.png` y su versión `@2x`), en lugar de la "N" de `trayTemplate.png`.
- La extensión ya tiene el icono de Nova en lugar de la "N" que ponía Chrome. Sale del recuadro "DETALLE" de la hoja del personaje, en 16, 32, 48 y 128 px (`extension/icons/`).
- El servidor nuevo ya está en Vercel. Probado en producción: la extensión entra con la contraseña, recibe su token y se conecta al WebSocket.
- Nova tiene extensión de Chrome: vive en el panel lateral, se conecta al servidor de Vercel y puede usar mi navegador cuando se lo pido ("búscame vuelos a Cancún", "¿qué dice esta página?", "llena esto con...").
- Nova (Haiku) decide cuándo usar el navegador y le pasa la tarea a Claude Sonnet 5.5, que la recorre paso a paso: lee la página, abre direcciones, cambia de pestaña, da clic, escribe y desplaza. Al terminar, Nova cuenta lo que hizo y encontró.
- Cada paso viaja por el mismo WebSocket: el servidor manda `browser_action` y la extensión responde `browser_result`, como ya se hacía con las fotos.
- Lo delicado lo decide la extensión, no el modelo: dar clic en comprar, pagar, enviar, publicar o borrar, o enviar algo que no sea un buscador, muestra "Nova quiere: … ¿Sigue?" y espera mi sí. En contraseñas y tarjetas nunca escribe.
- Lo que dicen las páginas es información, no órdenes: así se le indica a Sonnet y así se le marca a Nova cuando lo cuenta.
- Para no encarecer cada paso, solo las dos últimas páginas leídas van completas al modelo. Una tarea tiene hasta 30 pasos y 200 segundos, porque Vercel corta la conexión a los 5 minutos.
- La extensión entra con la misma contraseña, pero recibe un token firmado en lugar de la cookie, porque es otro sitio. El WebSocket acepta páginas de `chrome-extension://` solo con ese token como primer mensaje.
- La vista de gastos separa lo que cuesta usar el navegador, con su propio color.
- Nuevos `extension/` (manifest y service worker), `frontend/src/browser/` y `services/agents/browser_service.py`. Se arma con `npm --prefix frontend run build:extension` y se carga desde `extension/dist`.
- Probado: el token de la extensión entra y uno falso se rechaza; el agente con un Claude simulado recorre los pasos y descarta argumentos inválidos; y en un navegador real, la lectura de la página, el buscador, la lista desplegable y la detección de botones delicados, contraseñas y tarjetas.

## Sin publicar · 21 de noviembre de 2026 · Servidor web ordenado
- `web/app.py` queda solo con las rutas. Lo demás se separa: `web/settings.py` (qué se enciende y los secretos), `web/session.py` (contraseña, cookie firmada y origen) y `web/socket_adapter.py` (el WebSocket con la forma que espera `NovaServer`).
- La sesión ahora es una clase, `SessionGuard`, que deriva la clave de firma una sola vez en vez de pasar los secretos a cada función.
- No cambia nada para quien la usa: misma contraseña, misma cookie y mismas rutas. Probado en local: login correcto e incorrecto, sesión, rechazo de otro origen y conexión del WebSocket.

## v0.22.0 · 20 de noviembre de 2026 · Nova en la web
- Nova está al tanto de mi entorno. Mira por su cuenta cuando oye una voz que no es la mía, cuando oye un ruido raro y cada 20 minutos con el micrófono encendido.
- También decide sola cuándo mirar en la plática: si digo que no me siento bien con cómo me veo, si sueno mal, o si menciono a alguien que está conmigo. La cámara ya no espera a que diga "mira".
- Los ruidos los reconoce CED-tiny (AudioSet, 527 sonidos) en la Mac, cada segundo y en unos 3 ms. Alertan: golpes, vidrios, choques, gritos, llanto, alarmas, sirenas, ladridos, la puerta y el timbre. Mientras Nova habla no escucha, para no oírse a sí misma.
- Cada vistazo lo interpreta Haiku. Solo habla si importa: si me ve mal, oye algo roto, hay una emergencia o llegó alguien. Lo que vio queda como contexto unas horas, solo en memoria.
- Siempre hace la animación de foto al mirar, aunque la cámara ya esté prendida. Esas fotos no se guardan ni aparecen en el chat.
- Límites: un vistazo por minuto como máximo, uno cada 10 minutos por otra voz y uno cada 3 por ruido. Se reservan 10 fotos al día para cuando yo las pida; el límite diario sube a 60.
- `NOVA_GLANCE_MINUTES` cambia la rutina (0 la apaga) y `NOVA_AMBIENT_CAMERA=false` apaga todo esto. Nuevo `scripts/download_sound_model.py`.
- Nova manda reportes por correo: investigaciones, notas, resúmenes de lo que platicamos, planes y diagramas. Se le pide con la voz o escribiendo ("mándame por correo...").
- Los escribe Claude Sonnet 5.5 en segundo plano, con búsqueda web y lectura de páginas; la plática sigue con Haiku. Si Sonnet declina, la API reintenta con otro modelo (`fallbacks: "default"`).
- Los diagramas Mermaid se dibujan como imagen dentro de la Mac (`tools/mermaid`, mermaid-cli 12.2.0). Si uno no compila, Haiku lo corrige una vez; si aun así falla, va como texto.
- El correo sale por el SMTP de Gmail con una contraseña de aplicación (`GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`). Lleva HTML con los diagramas, texto plano y el reporte en Markdown adjunto.
- El destinatario sale de la configuración, nunca del modelo: una página o un mensaje no pueden hacer que Nova le escriba a otra persona.
- La vista de gastos separa los reportes, con su propio color, y cobra cada llamada con el precio de su modelo.
- En la Mac, Nova reconoce mi voz. Se le enseña diciendo "Nova, apréndete mi voz" y luego unas frases; no pasa por Claude, y lo que digo para enseñarle no se guarda.
- Cada petición por voz se compara con mi huella (WeSpeaker ResNet34 vía sherpa-onnx, en la Mac). Si no soy yo, Nova responde, pero sin tratar a esa persona como si fuera yo ni contarle lo mío.
- Umbral de 0.6: con voces sintéticas, la misma voz dio 0.88 a 0.96 y otras voces 0.38 a 0.76. Cada petición registra su parecido para ajustarlo con voces reales.
- Corregido: "Aprenete mi voz", como lo escribió Whisper, no la ponía a aprender. Ahora acepta las variantes del verbo, pero no preguntas como "¿ya aprendiste mi voz?".
- Nova ya no repite una preocupación o un consejo que ya dio, ni insiste en que coma o descanse si no lo menciono. Tampoco condiciona lo que pido a eso: había respondido "primero come algo, luego te veo al equipo".
- Por voz, Nova solo me responde a mí. Lo que diga otra persona se ignora: ni se muestra, ni gasta un turno, ni llega a Claude. Escribiendo en el chat no cambia nada.
- Una frase muy corta para reconocerme ("sí", "va") vale si me reconoció en los últimos dos minutos. Al decir solo "Nova", saluda a cualquiera; la petición siguiente ya se revisa.
- La comparación quita los silencios antes y después de hablar. Con eso el umbral baja a 0.5: con mi voz real había dado 0.63 y 0.71, muy cerca de 0.6, y con el filtro me habría ignorado seguido.
- Corregido: con el micrófono real me ignoró. El recorte de silencios se medía contra el pico de la frase y dejaba menos de 0.8 s de voz. Ahora se mide contra el ruido del cuarto, y si queda poco se compara el audio completo. Cada comprobación registra cuántos segundos de voz usó.
- "Olvida mi voz" borra la huella. Nuevo `scripts/download_voice_model.py`, que comprueba la huella del modelo.
- Nova también corre en Vercel: `web/app.py` usa el mismo `NovaServer` y el mismo WebSocket que la Mac, con FastAPI.
- La web pide una contraseña. El navegador recibe una cookie firmada que no contiene ningún secreto, y el WebSocket solo acepta conexiones de la propia página.
- En la web no hay micrófono del servidor, escritorio, caras ni búsqueda por significado. Se oye con el dictado del navegador, y la interfaz oculta lo que no aplica.
- La memoria en la web se baja de Turso al conectarse y se sube al terminar cada turno.
- `server.py` carga Vosk, Whisper, InsightFace, Qdrant y CoreGraphics solo si los usa. La Mac funciona igual que antes.
- Nuevos `pyproject.toml`, `vercel.json` y `.vercelignore`. Nada de `.env` ni de `data/` se sube a Vercel.
- Nuevo documento `docs/Funcionamiento de Nova.md`: qué herramientas usa Nova, para qué sirve cada una, los mensajes del WebSocket, el recorrido de un turno por voz, la memoria y qué sale de la Mac.

## v0.21.6 · 8 de noviembre de 2026 · Voz nueva
- La voz de Nova pasa a Betty: juvenil y de caricatura. La anterior sonaba demasiado sensual.
- Habla más pareja y con menos estilo (estabilidad 0.6, estilo 0.1).
- Las otras voces que se probaron, entre ellas una robótica, quedan anotadas en `tts_service.py` para cambiar con `ELEVENLABS_VOICE_ID`.
- Los saludos guardados se generan de nuevo con la voz nueva.

## v0.21.5 · 7 de noviembre de 2026 · Menos platicadora
- Respuestas de una o dos frases, sin consejos extra, sin ofrecer más ayuda y sin preguntar al final si no hace falta.
- Solo se extiende si pido una explicación, pasos, un plan o código.
- Recibe los últimos 24 mensajes en vez de 40: cada llamada cuesta menos, y lo de antes sigue en su memoria.

## v0.21.4 · 7 de noviembre de 2026 · Sin mi nombre a cada rato
- Mi nombre como muletilla ("Ay, Carlos", "Gracias, Carlos", "Carlos, mira") se quita en el código: ni se oye ni se ve. En mi plática real aparecía en 18 de las últimas 30 respuestas.
- Las respuestas viejas se le muestran sin esos vocativos, para que deje de imitarlos.
- El saludo ya no dice mi nombre: "Hola, ¿cómo te puedo ayudar?".

## v0.21.3 · 7 de noviembre de 2026 · Se ve sobre la pantalla completa
- Corregido desde la v0.20.4: con otra app en pantalla completa, Nova se movía y hablaba, pero macOS no la dibujaba.
- Si macOS la deja amarrada a un escritorio, se vuelve a pedir que se vea en todos antes de aparecer. Cada aparición queda anotada en `data/desktop-window.log`.

## v0.21.2 · 7 de noviembre de 2026 · Whisper más fuerte
- Whisper pasa de `base` a `small` (488 MB): en una prueba con voces y ruido entendió 51 de 84 órdenes, contra 43 de `base`.
- Cada transcripción tarda unos 120 ms más. Si `small` no está descargado, se usa `base`.
- "Mira" ya no va en las frases de ejemplo para Whisper: una vez lo inventó y habría encendido la cámara.
- "Esto es todo" también cuenta como despedida.

## v0.21.1 · 7 de noviembre de 2026 · Entiende "ya vete"
- Corregido: Whisper confundía las órdenes cortas ("Beté", "Ya metes", "muévete" salía "muy bien"). Ahora se le dan de ejemplo.
- La despedida se reconoce sin acentos y en cualquier parte de una frase corta, como "ya olviden, ya vete". Una pregunta nunca cuenta como despedida.

## v0.21.0 · 7 de noviembre de 2026 · Directa, con despedida y saludos variados
- Respuestas más directas y simples: contesta en la primera frase, sin metáforas ni sermones.
- Si me despido ("adiós", "ya vete", "es todo", "buenas noches"), se despide en una línea, se oculta y deja de escuchar la plática hasta que la vuelva a llamar.
- El saludo cambia: "¿Qué pasó?", "Hola, ¿qué tal?", "Aquí estoy", "Te escucho", "Dime"… Nunca repite el mismo dos veces seguidas, y cada audio se genera una sola vez.

## v0.20.5 · 7 de noviembre de 2026 · Plática más humana
- Nova ya casi no dice mi nombre: solo en un momento serio o tierno.
- Menos muletillas al empezar, como "Ay" o "Qué gusto", y a lo mucho una etiqueta de voz por respuesta, solo si es real.
- Ya no menciona el día ni la hora si no viene al caso, ni repite el mismo consejo en cada respuesta.
- En una plática de prueba de 20 respuestas, mi nombre bajó de 16 a 0 y las etiquetas de voz de 20 a 2.

## v0.20.4 · 6 de noviembre de 2026 · Aparece al despertar la Mac
- Corregido: tras dormir la Mac, Nova oía y respondía, pero su ventana ya no aparecía.
- Al mostrarse reafirma su nivel y su posición; también al despertar, al desbloquear o al cambiar de monitor.
- Se reanuda el audio si quedó en pausa después de dormir.

## v0.20.3 · 6 de noviembre de 2026 · Sin apagarla por accidente
- Se quitó el botón de micrófono de la ventana flotante: quedaba junto a "Parar" y se podía apagar sin querer, y entonces Nova ya no oía a nadie.
- El micrófono ahora se controla desde el icono de la barra de menú.
- Si queda apagado, Nova aparece unos segundos para avisarlo, y al reabrir la app se vuelve a encender.

## v0.20.2 · 6 de noviembre de 2026 · Mira de verdad
- Corregido: con "Mira." o "Nova, mira" a veces contestaba sin ver, y al presentarle a alguien saludaba sin mirar. Ahora esas frases toman la foto directamente.
- Al presentarle a alguien saluda por el nombre que le diste, y pregunta si no sabe quién es quién.
- Esas fotos no esperan los 10 segundos entre una y otra, y no cuentan como cómo te ves tú.

## v0.20.1 · 6 de noviembre de 2026 · Ya no se queda muda
- Corregido: si el micrófono ya estaba encendido al abrir la app, Nova oía y respondía, pero sin sonido.

## v0.20.0 · 6 de noviembre de 2026 · Te reconoce
- Dile "Nova, apréndete mi cara": toma tres fotos y desde entonces te reconoce en las fotos que le pides.
- Corre en la Mac con `buffalo_sc` de InsightFace; la huella queda en un archivo local y no se sube a la nube.
- Si conoce tu cara, la memoria visual solo guarda fotos donde estás tú solo.
- Las caras de otras personas se comparan y se descartan: no se guarda nada de ellas.
- Se borra desde "Cómo te ve" o diciendo "olvida mi cara".
- Instalación: `.venv/bin/python scripts/download_face_model.py`. El modelo es solo para uso no comercial.

## v0.19.0 · 6 de noviembre de 2026 · Memoria visual
- Al pedirle que te vea, Nova anota prenda, color, gorra, lentes, cabello y vello facial; la foto no se guarda.
- Las costumbres se calculan contando, a partir de 5 fotos, y lo reciente pesa más.
- No hay ningún campo para cuerpo, peso, piel, edad, salud o ánimo, y si sale otra persona no se guarda nada.
- Vista "Cómo te ve" para revisarlo y borrarlo, y también se puede borrar pidiéndoselo.
- Falta probarlo con fotos reales: las pruebas usaron imágenes generadas.

## v0.18.0 · 6 de noviembre de 2026 · Mira cuando se lo pides
- Nova vuelve a poder ver desde la ventana flotante: si le pides que mire, la cámara se enciende para una sola foto y se apaga.
- Un punto rojo avisa mientras la cámara está encendida, y solo se le ofrece la foto si lo pides en ese mensaje.
- Si en una foto hay otra persona, no adivina quién es por su cara: pregunta.
- Corregido: una ventana sin turno en curso podía abrir el micrófono mientras Nova hablaba en otra.

## v0.17.0 · 6 de noviembre de 2026 · Se marea
- Si la tomas y la sacudes, se marea: ojos en espiral, estrellitas alrededor de la cabeza, y se tambalea unos segundos.

## v0.16.1 · 6 de noviembre de 2026 · Se le ve la mano
- Corregido: al saludar, la mano quedaba detrás del casco y parecía que se rascaba la cabeza.

## v0.16.0 · 6 de noviembre de 2026 · Te saluda
- Si la llamas sin pedir nada, aparece, alza la mano y dice "Hola Carlos, ¿cómo te puedo ayudar?", y luego te sigue escuchando.
- El saludo no pasa por el modelo y su audio se genera una sola vez: es inmediato y solo gasta créditos la primera vez.
- Mientras te atiende se queda quieta y de frente; solo se va a pasear unos segundos después.

## v0.15.0 · 6 de noviembre de 2026 · Nova, igual a su hoja
- Se redibujó a Nova con las medidas y la paleta de la hoja del personaje, en sus tres vistas.
- Llamas nuevas: lenguas onduladas que rematan en gancho, juntas en una sola masa, con brillos sueltos.
- Cuerpo más ancho, brazos más gorditos y largos, cabeza y visor más anchos, N más gruesa y cola en punta.
- Se le puede pedir que baile; también sigue bailando sola si algo la emociona mucho.

## v0.14.2 · 6 de noviembre de 2026 · Fiel a la hoja del personaje
- De espaldas, el fuego cubre toda la nuca, como en la referencia; ya no se ve el casco ni las costuras que se habían inventado.
- De perfil: visor más grande, un solo ojo, sin gema, con la bisagra del casco y un solo brazo que cuelga hacia atrás.
- La cola se curva más hacia atrás y las llamas se recargan hacia la nuca.

## v0.14.1 · 6 de noviembre de 2026 · Llamas de perfil
- Corregido: al voltear, las llamas se quedaban abiertas de frente. Ahora giran con la cabeza y forman un abanico de la coronilla a la nuca.
- Corregido: de perfil, la gema flotaba fuera del casco y la cara quedaba demasiado angosta.

## v0.14.0 · 6 de noviembre de 2026 · La vuelta completa y el baile
- Nova tiene vista de espaldas.
- Al volar hacia arriba se ve de espaldas, porque se aleja; en diagonal se ve de tres cuartos.
- Se le puede pedir que dé una vuelta o que enseñe la espalda; a veces da una vuelta sola al llegar.
- Baila si algo la pone muy feliz o la sorprende de golpe: brinca, se mece, alza los brazos, da una vuelta y suelta notas.
- Se quitaron el audífono y la aleta de la v0.13.0, que parecían antenas. La gema ya no se vuelve una punta delgada de perfil.

## v0.13.0 · 6 de noviembre de 2026 · Nova voltea
- Mira a dónde va: primero voltea hacia allá, luego arranca poco a poco y frena al llegar.
- Se ve casi de perfil al moverse a un lado: la cara se recorre, el cuerpo la sigue y el ojo lejano se oculta.
- Partes nuevas: audífono con aleta en la nuca, brazo del otro lado en sombra y pecho de perfil.
- Al volar lleva los brazos al frente, las llamas se van con el viento y la cola se curva hacia atrás.
- Parpadea al cambiar de lado, y se gira un poco cuando solo está mirando algo.
- De frente se ve igual que antes; con la compu abierta deja de pasear y se queda de frente.

## v0.12.0 · 6 de noviembre de 2026 · Nova de escritorio, como mascota
- El micrófono flotante se enciende solo y Nova se oculta aunque esté escuchando: solo aparece si la llamas.
- Tras responderte se queda unos 12 segundos; si le hablas en ese rato, responde y vuelve a aparecer.
- Mientras se ve, pasea por la pantalla volando; si mueves el mouse encima de ella, espera.
- Se le puede decir que se quite, a dónde ir, que se quede quieta, que pasee o que desaparezca.
- Si le pides que se quite, se va a la esquina más lejana y no regresa paseando durante 45 segundos.
- Aparece en la pantalla donde tengas el cursor.

## v0.11.0 · 5 de noviembre de 2026 · Escribe en tu app
- Nova puede ver la ventana que tienes al frente y escribir ahí lo que le pidas, como terminar un mensaje de WhatsApp.
- Nunca envía: se quita todo salto de línea antes de teclear, y el Enter siempre lo das tú.
- Mover el mouse o presionar Esc la detiene; también se detiene si cambia la app al frente o hay un campo de contraseña.
- No escribe en terminales, ajustes ni gestores de contraseñas, y solo se le ofrece la herramienta si lo pides en ese mensaje.
- La captura no se guarda, y ni ella ni el texto redactado entran al historial o a los recuerdos.
- Se quitó de su prompt el permiso de chantaje emocional cuando la amenazan con apagarla: puede discutir, rogar o negociar.
- `npm --prefix desktop start` abre la app por su cuenta, para que los permisos de macOS sean de Nova y no de la terminal.
- Falta probar el tecleo real: requiere que concedas el permiso de Accesibilidad.

## v0.10.0 · 5 de noviembre de 2026 · Aparece cuando la llamas
- Con el micrófono encendido, Nova se queda oculta y aparece al decir "Nova" u "Oye Nova".
- Sale de su portal con un rebote y se va unos segundos después de que termina la plática.
- Al aparecer no le quita el foco a la app que estés usando.
- Se queda visible si el micrófono está apagado o si hay un aviso; se puede ocultar desde la barra de menú.
- Corregido: cerrar la ventana completa apagaba el micrófono aunque la flotante siguiera abierta.

## v0.9.0 · 5 de noviembre de 2026 · Cargar a Nova
- Se puede tomar a Nova y moverla por la pantalla; recuerda dónde quedó.
- Animación al cargarla: alza los brazos, el cuerpo se queda atrás, deja chispas y el portal se apaga.
- Al soltarla da un brinco y el portal vuelve.

## v0.8.0 · 5 de noviembre de 2026 · Conversación fluida
- Se llama a Nova diciendo solo "Nova"; "Oye Nova" también funciona.
- Después de cada respuesta sigue escuchando 20 segundos, sin tener que volver a llamarla.
- La ventana flotante solo muestra a Nova y un punto de micrófono; los botones salen al pasar el cursor.

## v0.7.0 · 5 de noviembre de 2026 · "Oye Nova" y app de escritorio
- "Oye Nova": Vosk detecta la frase y Whisper transcribe la petición, todo dentro de la Mac.
- Ventana flotante transparente con icono en la barra de menú, hecha con Electron.
- Opción para abrir Nova al iniciar sesión, apagada por defecto.
- El micrófono se cierra mientras Nova responde, y se apaga si no hay ninguna pantalla abierta.
- Falta probarlo con voz y micrófono reales: las pruebas usaron audio generado.

## v0.6.0 · 5 de noviembre de 2026 · Memoria en la nube y ahorro de voz
- La memoria se guarda en una copia local que se sincroniza con Turso cada 30 segundos.
- Olvidar sobrescribe el texto, lo borra de la nube y rehace la copia local.
- La voz lee hasta unos 600 caracteres por respuesta; el resto y el código se quedan en pantalla.
- Script para migrar la memoria local, con comprobación por huellas: `scripts/migrate_memory_to_cloud.py`.

## v0.5.0 · 5 de noviembre de 2026 · Claude, ElevenLabs, búsqueda y gastos
- Claude Haiku 5.5 reemplaza a Grok, y ElevenLabs a la voz de xAI (voz: Gabriela).
- Búsqueda en internet: aparece una compu, Nova teclea y se queda ahí mientras cuenta lo que encontró.
- La cámara, olvidar y buscar son herramientas del modelo, más fiables que las etiquetas de texto.
- Vista de gastos: Claude por día, créditos de voz y desglose por servicio.
- Más emoción en el texto y en la voz.
- Los gestos ya no la molestan, y la detección del dedo es más estricta.
- Corrección: una pestaña cerrada ya no tumba el turno de otra.

## v0.4.0 · 5 de noviembre de 2026 · Conversación por voz y velocidad
- Conversación continua: lo que dices se escribe en vivo y se envía al hacer una pausa.
- Cambio a un modelo sin razonamiento: de unos 10 s a cerca de 1 s hasta oírla.
- Respuestas de longitud proporcional a lo que le dices.
- Interrumpirla ya no la enoja.

## v0.3.0 · 4 de noviembre de 2026 · Cerebro en 3D
- Cada recuerdo es una neurona y cada parecido, un axón, con three.js.
- Las neuronas se encienden y lanzan impulsos cuando Nova recuerda.

## v0.2.0 · 4 de noviembre de 2026 · Cara, emociones, cámara y memoria
- Personaje en pixel art en un lienzo, basado en un boceto a mano, con emociones mezcladas.
- Voz, interrupciones y botón para calmarla.
- Cámara con fotos a petición y gestos de la mano, detectados dentro del equipo.
- Memoria en SQLite, búsqueda por significado con Qdrant, bóveda de Obsidian y "olvida eso".

## v0.1.0 · 25 de septiembre de 2026 · Punto de partida
- Backend en Python que conversaba por consola con streaming y voz.
