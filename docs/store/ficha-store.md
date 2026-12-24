# Ficha de la Microsoft Store — Anonimizador jurídico

Textos para Partner Center (Store ID `9PK1J429MNN5`). Idiomas del paquete: español (España,
`es-ES`) y gallego (`gl-ES`), los dos declarados en `instalador/msix/AppxManifest.xml`, así que
Partner Center pedirá una ficha para cada uno.

## Pricing and availability
- Precio: **Gratis**. Sin compras dentro de la aplicación.
- Mercados: todos (por defecto).
- Visibilidad: pública.

## Properties
- Categoría: **Empresa**, subcategoría **Legal y RR. HH.** (*Business › Legal & HR*). Es donde
  buscará el público al que va dirigido (despachos, procuradores, gestorías, administración).
  Alternativa: Productividad (sin subcategoría).
- URL de la política de privacidad:
  `https://github.com/jllfontan-bot/anonimizador-juridico/blob/main/docs/store/politica-privacidad.md`.
- Condiciones de uso: `docs/store/condiciones-de-uso.md` (es y gl en el mismo archivo), enlazadas
  en «Términos de licencia adicionales» de cada ficha:
  `https://github.com/jllfontan-bot/anonimizador-juridico/blob/main/docs/store/condiciones-de-uso.md`.
- Sitio web: https://github.com/jllfontan-bot/anonimizador-juridico
- Contacto de soporte: jllfontan@gmail.com
- La aplicación no recoge datos personales; no requiere cuenta; no tiene publicidad.

## Age ratings (cuestionario IARC)
- Categoría: **Aplicación** (no juego).
- Violencia, sexo, lenguaje soez, drogas, apuestas: **No** a todo.
- ¿Los usuarios interactúan o intercambian contenido entre ellos?: **No**.
- ¿Comparte la ubicación del usuario?: **No**.
- ¿Permite compras digitales?: **No**.
- ¿Acceso sin restricciones a internet (navegador web)?: **No**. La aplicación no se conecta a
  internet; solo los dos enlaces de «Acerca de» (código fuente y texto de la licencia) se abren
  en el navegador del sistema, y únicamente si el usuario los pulsa.
- Resultado esperado: apta para todos los públicos (PEGI 3 / equivalente).

**Logotipos de la ficha** (subir en cada idioma): `instalador/msix/logo/Store_ficha_300x300.png` (logotipo 1:1)
y `instalador/msix/logo/Store_destacada_1920x1080.png` (imagen destacada 16:9).

## Store listing (es-ES)

**Nombre:** Anonimizador jurídico

**Descripción corta** (≤ 270 caracteres):
Anonimiza documentos jurídicos en tu propio ordenador: sustituye nombres, DNI, teléfonos,
direcciones y otros datos personales por códigos, conservando el formato. Sin internet: las
identidades quedan en un registro cifrado local, con reversión controlada.

**Descripción:**
Anonimizador jurídico sustituye los nombres, DNI y demás datos personales de documentos jurídicos por códigos (PERSONA_000001, [DIRECCIÓN], [TELÉFONO]…) antes de compartirlos, publicarlos o usarlos fuera del expediente. Pensado para despachos de abogados, procuradores, gestorías y administraciones públicas. Todo el proceso se hace en tu ordenador: ni los documentos ni ningún dato salen nunca a internet.

QUÉ HACE
• Lee documentos .txt, .docx, .odt y .pdf (también escaneados, con OCR), hojas de cálculo (.xlsx, .ods, .csv), imágenes (.jpg, .png, .tif y otras) y archivos .zip, uno a uno o una carpeta entera.
• Guarda el resultado con el mismo formato que el original: los .docx y .odt conservan tablas, listas y estilos; en los PDF los datos se eliminan de verdad del archivo, no se tapan con un recuadro; las hojas de cálculo conservan sus hojas, celdas y la mayor parte del formato, pero no los gráficos, imágenes, enlaces, macros ni metadatos, entre otras cosas, y algunas fórmulas se cambian por su valor: el programa avisa de lo principal que quita.
• Detecta personas y más de quince tipos de identificador: DNI/NIE, pasaporte, teléfono, correo, dirección, matrícula, IBAN, tarjeta, número de la Seguridad Social, referencia catastral, número de colegiado, CSV, números de referencia y de expediente, N.R.P., y el nombre de usuario en las rutas de archivo (C:\Users\…).
• Da a cada persona un código estable, el mismo en todos los documentos de un caso. Dos nombres iguales sin un DNI que lo confirme nunca se fusionan: se tratan como personas distintas y el programa avisa del posible homónimo.
• Revisa también el nombre del archivo, para que no deje a la vista la identidad que el contenido ya tapa.
• Si lo pides, guarda además una copia en Markdown (.md) del texto ya anonimizado, con sus títulos, listas, tablas y páginas (de las hojas de cálculo, también lo que está oculto), lista para leerla con otras herramientas sin convertirla.
• No anonimiza a jueces, magistrados, letrados de la Administración de Justicia ni médicos forenses que actúan en su función (criterio de la AEPD), y los lista aparte para que compruebes la exención.

REVISIÓN HUMANA Y AVISOS
Ningún sistema automático detecta el 100 % de los datos personales de un documento real. Por eso el programa:
• Permite revisar cada documento antes de guardarlo: desmarcar lo que no es una persona, tapar lo que se haya escapado o generalizar un dato.
• Vuelve a escanear el texto ya anonimizado y avisa de posibles fugas (lo que todavía parece un nombre o un número identificativo).
• Avisa de riesgos de efecto mosaico (combinaciones como profesión + lugar + edad que pueden identificar a alguien) y de datos de categoría especial (art. 9 RGPD). Estos riesgos no se corrigen solos: los decide quien revisa.
Para lotes grandes hay un modo automático; el resumen indica qué documentos conviene revisar.

REGISTRO CIFRADO Y REVERSIÓN CONTROLADA
La correspondencia entre cada código y la persona real se guarda cifrada en tu ordenador (carpeta Documentos\Anonimizador), con la clave en el Administrador de credenciales de Windows. Recuperar una identidad exige una contraseña de reversión y un motivo, y queda anotado en una auditoría cifrada cuyas entradas no se pueden editar ni borrar desde el programa. Como se puede revertir, en términos del RGPD el resultado es una seudonimización: tú decides quién accede al registro.

TODO EN LOCAL
No hay cuentas, ni publicidad, ni analítica. El programa no se conecta a internet: el reconocimiento de texto, el modelo de lenguaje y todo lo necesario van dentro del paquete.

Interfaz en castellano o gallego. Software libre con doble licencia, a tu elección: EUPL v1.2 o AGPL-3.0, con el código fuente publicado. Se distribuye sin garantía: no sustituye la revisión profesional del documento ni el asesoramiento jurídico.

Desarrollado con la ayuda de Claude, la inteligencia artificial de Anthropic. El programa no está afiliado a Anthropic. Claude y Anthropic son marcas de Anthropic, PBC.

AGRADECIMIENTOS
A José Manuel Piñeiro, por sus ideas, aportaciones y correcciones para llevar a buen término esta aplicación.

**Novedades de esta versión (1.2.4):**
Corrección importante. En PDF escaneados y en fotos o imágenes de documentos, una página de lado o del revés podía guardarse sin tapar nada y sin avisar; ahora se endereza antes de leerla (tarda más). En las tablas de Word y ODT, y en las tablas con los rótulos en la primera columna y una persona en cada columna (también en hojas de cálculo, .csv y PDF), algún nombre o DNI podía quedar a la vista o llevar el código de otra persona; ahora se unen el nombre, los apellidos y el DNI de cada persona, estén en filas o en columnas. Si anonimizaste escaneos girados o documentos con tablas así con una versión anterior, revísalos o anonimízalos de nuevo a partir del original. En las tablas también se tapan menos palabras que no son personas, como cofradías, cooperativas o rótulos de formulario. Límites: en las tablas de un PDF sin líneas, en las escaneadas y en las giradas dentro de un .txt o .md con más texto puede escaparse algún nombre. Revisa siempre el resultado: ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.2.3:**
Más estabilidad al leer imágenes, escaneos y capturas. Si el lector de imágenes (Tesseract) falla, el programa lo intenta una segunda vez; si vuelve a fallar, no guarda el resultado de ese archivo y lo avisa con un código, para no arriesgar que quede algo sin tapar. En una carpeta o un .zip, se para tras 3 documentos seguidos con ese fallo, en lugar de repetirlo en todos los demás; los archivos ya hechos se conservan, pero un .zip a medias no se crea. Cuando algo falla, el botón «Copiar informe» copia un resumen técnico sin nombres de archivo ni datos de los documentos: el programa no lo envía, lo mandas tú si quieres ayuda. Además, el programa lleva dentro un componente de Visual C++ que antes tomaba de Windows. Revisa siempre el resultado: ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.2.2:**
Corrección importante. En las tablas guardadas como texto o en .csv, y en las hojas de cálculo sin una cabecera reconocida, apellidos, nombres y DNI repartidos en columnas podían quedar a la vista; ahora esas columnas se detectan por la cabecera o por su contenido (sin una cabecera útil, con ayuda de las listas de nombres del INE). En las capturas de pantalla y otras imágenes digitales, solas o dentro de un PDF, podían quedar nombres sin tapar; ahora se leen con varias pasadas y sin mezclar columnas. Las fotos y los escaneos se leen como antes, y una captura tarda bastante más (unos 13 segundos en lugar de 3). En .docx y .odt, el texto de las imágenes insertadas no se anonimizaba; ahora sí, pero no pasa por la pantalla de revisión: compruébalas en el resultado. Si anonimizaste archivos de ese tipo con una versión anterior, revísalos o anonimízalos de nuevo. Además, icono y logotipo nuevos. Revisa siempre el resultado: ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.2.1:**
Corrección importante en PDF: en los documentos cuyas letras están dibujadas como trazos (por ejemplo, algunos certificados, diplomas o documentos de diseño) y que además tienen algo de texto normal, como el sello de una firma, nombres, DNI y otros datos podían quedar a la vista sin ningún aviso, y la copia en Markdown (.md) tampoco recogía esa parte. Ahora ese texto se lee con reconocimiento de texto (OCR) y se anonimiza. Cuando hay un dato en él, la página se guarda como imagen, con el dato borrado: se ve igual, pero su texto ya no se puede seleccionar ni buscar. Además, ahora quita las firmas manuscritas que detecta en PDF e imágenes (pegadas, escaneadas o dibujadas) y escribe en su lugar [SINATURA]. Esa detección es aproximada: puede escaparse alguna, sobre todo en tinta negra y sin un «Fdo.» o un nombre cerca, o quitarse un dibujo que se le parezca. Si anonimizaste archivos PDF o imágenes con una versión anterior, revísalos o anonimízalos de nuevo. También: en las hojas de cálculo, el texto que no se ve cuenta ahora como contenido oculto; un .pdf que no es un PDF ya no cierra el programa, y un registro que no se puede abrir muestra su aviso en vez de un error. El reconocimiento de texto puede no leer algunos rótulos o titulares: revisa siempre el resultado, ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.2.0:**
Corrección importante: en documentos .docx, el texto de las notas al pie y finales, de los cuadros de texto y de los controles de contenido podía quedar sin anonimizar. Ahora se lee y se anonimiza. Los objetos incrustados de un .docx se quitan (queda su imagen) y el programa avisa del texto que todavía no revisa: el de los gráficos y SmartArt de un .docx y el de los objetos incrustados de un .odt. En .odt se borran además los autores de los cambios registrados y las direcciones de correo de los enlaces. Si anonimizaste archivos .docx u .odt con una versión anterior, revísalos o anonimízalos de nuevo. Además, ahora anonimiza también hojas de cálculo (.xlsx, .ods, .csv) y las guarda en su formato, con sus hojas, celdas y la mayor parte del formato. Los gráficos, imágenes, enlaces, macros y metadatos no pasan, entre otras cosas, y algunas fórmulas se cambian por su valor: el programa avisa de lo principal que quita. También tapa el nombre de usuario en las rutas de archivo (C:\Users\…). Revisa siempre el resultado: ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.1.2:**
Correcciones en la detección: ahora se tapan los nombres escritos con los apellidos primero y en mayúsculas («APELLIDO APELLIDO NOMBRE»), las direcciones abreviadas con «AV», «AVD», «CL» o «PZA» y los nombres seguidos del tipo de derecho en las tablas de titulares del Catastro. La copia en Markdown (.md) mejora: marca los títulos de los PDF, quita las cabeceras y pies repetidos y une las líneas cortadas. El explorador de archivos incorporado abre en las carpetas reales de Windows (Escritorio y Documentos), también cuando están en otro disco. Los archivos .zip que están dentro de una carpeta ya se abren y se anonimizan como los demás (antes se saltaban sin avisar), y la ventana también anonimiza un .zip indicado directamente: sale un .zip anonimizado con la misma estructura de carpetas. Lo que no se puede analizar, los .zip dentro de otro .zip y los .zip dañados o con contraseña no se incluyen y quedan listados en pantalla. Si anonimizaste una carpeta con archivos .zip con una versión anterior, esos .zip no se anonimizaron: vuelve a procesarlos. Revisa siempre el resultado: ninguna detección automática lo encuentra todo.

**Novedades de la versión 1.1.1:**
Corrección: en documentos .odt (LibreOffice), también dentro de un .zip, un nombre escrito justo después de un salto de línea manual (Mayús+Intro), un tabulador o varios espacios seguidos podía quedar sin anonimizar, entero o en parte. Ahora se tapa, también en la copia en Markdown (.md). Además, un nombre partido por un salto de línea manual ya no impide guardar el documento en .docx. Si anonimizaste archivos .odt con una versión anterior, revísalos o anonimízalos de nuevo.

**Novedades de la versión 1.1.0:**
Nueva opción para guardar, junto a cada documento anonimizado, una copia en Markdown (.md) con el mismo texto anonimizado (títulos, listas, tablas y páginas), lista para leerla con otras herramientas sin convertirla. Doble licencia: EUPL v1.2 o AGPL-3.0, a elección del usuario. La página «Acerca de» muestra los textos completos de las dos licencias e indica que el programa se ha desarrollado con la ayuda de Claude, de Anthropic.

**Novedades de la versión 1.0.0:**
Primera versión publicada en la Microsoft Store. Los datos de trabajo (registro cifrado, idioma elegido y registro de errores) se guardan en Documentos\Anonimizador, para que no se pierdan al desinstalar o actualizar. Si ya usabas el instalador anterior del programa, la primera vez se copia tu registro a esa carpeta (el original no se toca) y la pantalla de inicio te lo avisa. Nueva página «Acerca de» con la versión, la licencia y el enlace al código fuente, y acceso al manual de uso desde la pantalla de inicio.

**Características del producto** (hasta 20, una por línea):
- Funciona 100 % en local: los documentos nunca salen del ordenador
- .txt, .docx, .odt, .pdf (también escaneados), hojas de cálculo, imágenes y .zip
- Conserva el formato original del documento
- Redacción real en PDF: el dato se elimina, no se tapa
- Más de 15 tipos de identificador: DNI/NIE, IBAN, teléfono, dirección, CSV…
- Código estable por persona en todos los documentos de un caso
- Los posibles homónimos nunca se fusionan
- Anonimiza también el nombre del archivo
- Revisión humana antes de guardar, o modo automático para lotes
- Avisos de posibles fugas, efecto mosaico y datos de categoría especial
- Exención de jueces, magistrados, LAJ y forenses en su función, revisable
- Carpetas enteras, con progreso y cancelación del lote
- Registro de identidades cifrado, con la clave en el llavero de Windows
- Reversión con contraseña, motivo obligatorio y auditoría cifrada
- Interfaz en castellano y gallego
- Software libre (EUPL-1.2 o AGPL-3.0). Sin cuentas, publicidad ni recogida de datos
- Copia opcional en Markdown (.md) del texto anonimizado
- Desarrollado con la ayuda de Claude, la IA de Anthropic (sin afiliación a Anthropic)

**Palabras clave** (hasta 7): anonimizar, anonimización, seudonimización, RGPD, protección de datos, documentos jurídicos, abogados

**Capturas:** 6, de 1920×1080, con datos inventados (`docs/fonte/datos_exemplo.py`), hechas a partir de las capturas de `docs/fonte/img/`: pantalla de inicio, progreso de un lote, revisión con posibles homónimos y fugas, resultado guardado, reversión controlada.

**Información de copyright:** © 2026 José Luis López Fontán. Doble licencia EUPL-1.2 o AGPL-3.0. Datos: INE (CC BY 4.0) y Nomenclátor de Galicia de la Xunta de Galicia (CC BY-SA 4.0).

**Términos de licencia adicionales:** Licencia Pública de la Unión Europea (EUPL) v1.2 — https://interoperable-europe.ec.europa.eu/collection/eupl/eupl-text-eupl-12 — o GNU Affero General Public License v3.0 — https://www.gnu.org/licenses/agpl-3.0.html, a elección del usuario; el paquete, por sus componentes, se distribuye con la AGPL-3.0. Condiciones de uso: https://github.com/jllfontan-bot/anonimizador-juridico/blob/main/docs/store/condiciones-de-uso.md

## Store listing (gl-ES)

**Nome:** Anonimizador jurídico
(Partner Center só deixa escoller entre os nomes reservados. Para usar «Anonimizador xurídico»
habería que reservalo tamén e comprobar que a certificación o acepta co `DisplayName` actual do
manifesto, que é único para os dous idiomas.)

**Descrición curta** (≤ 270 caracteres):
Anonimiza documentos xurídicos no teu propio ordenador: substitúe nomes, DNI, teléfonos,
enderezos e outros datos persoais por códigos, conservando o formato. Sen internet: as
identidades quedan nun rexistro cifrado local, con reversión controlada.

**Descrición:**
Anonimizador jurídico substitúe os nomes, DNI e demais datos persoais de documentos xurídicos por códigos (PERSOA_000001, [ENDEREZO], [TELÉFONO]…) antes de compartilos, publicalos ou usalos fóra do expediente. Pensado para despachos de avogados, procuradores, xestorías e administracións públicas. Todo o proceso faise no teu ordenador: nin os documentos nin ningún dato saen nunca a internet.

QUE FAI
• Le documentos .txt, .docx, .odt e .pdf (tamén escaneados, con OCR), follas de cálculo (.xlsx, .ods, .csv), imaxes (.jpg, .png, .tif e outras) e arquivos .zip, un a un ou un cartafol enteiro.
• Garda o resultado co mesmo formato ca o orixinal: os .docx e .odt conservan táboas, listas e estilos; nos PDF os datos elimínanse de verdade do ficheiro, non se tapan cun recadro; as follas de cálculo conservan as súas follas, celas e a maior parte do formato, pero non os gráficos, imaxes, ligazóns, macros nin metadatos, entre outras cousas, e algunhas fórmulas cámbianse polo seu valor: o programa avisa do principal que quita.
• Detecta persoas e máis de quince tipos de identificador: DNI/NIE, pasaporte, teléfono, correo, enderezo, matrícula, IBAN, tarxeta, número da Seguridade Social, referencia catastral, número de colexiado, CSV, números de referencia e de expediente, N.R.P., e o nome de usuario nas rutas de ficheiro (C:\Users\…).
• Dá a cada persoa un código estable, o mesmo en todos os documentos dun caso. Dous nomes iguais sen un DNI que o confirme nunca se fusionan: trátanse como persoas distintas e o programa avisa do posible homónimo.
• Revisa tamén o nome do ficheiro, para que non deixe á vista a identidade que o contido xa tapa.
• Se o pides, garda ademais unha copia en Markdown (.md) do texto xa anonimizado, cos seus títulos, listas, táboas e páxinas (das follas de cálculo, tamén o que está agochado), lista para lela con outras ferramentas sen convertela.
• Non anonimiza xuíces, maxistrados, letrados da Administración de Xustiza nin médicos forenses que actúan na súa función (criterio da AEPD), e lístaos á parte para que comprobes a exención.

REVISIÓN HUMANA E AVISOS
Ningún sistema automático detecta o 100 % dos datos persoais dun documento real. Por iso o programa:
• Permite revisar cada documento antes de gardalo: desmarcar o que non é unha persoa, tapar o que se escapase ou xeneralizar un dato.
• Volve escanear o texto xa anonimizado e avisa de posibles fugas (o que aínda parece un nome ou un número identificativo).
• Avisa de riscos de efecto mosaico (combinacións como profesión + lugar + idade que poden identificar alguén) e de datos de categoría especial (art. 9 RXPD). Estes riscos non se corrixen sós: decídeos quen revisa.
Para lotes grandes hai un modo automático; o resumo indica que documentos convén revisar.

REXISTRO CIFRADO E REVERSIÓN CONTROLADA
A correspondencia entre cada código e a persoa real gárdase cifrada no teu ordenador (cartafol Documentos\Anonimizador), coa clave no Administrador de credenciais de Windows. Recuperar unha identidade esixe un contrasinal de reversión e un motivo, e queda anotado nunha auditoría cifrada con entradas que non se poden editar nin borrar dende o programa. Como se pode reverter, en termos do RXPD o resultado é unha seudonimización: ti decides quen accede ao rexistro.

TODO EN LOCAL
Non hai contas, nin publicidade, nin analítica. O programa non se conecta a internet: o recoñecemento de texto, o modelo de linguaxe e todo o necesario van dentro do paquete.

Interface en castelán ou galego. Software libre con dobre licenza, á túa escolla: EUPL v1.2 ou AGPL-3.0, co código fonte publicado. Distribúese sen garantía: non substitúe a revisión profesional do documento nin o asesoramento xurídico.

Desenvolvido coa axuda de Claude, a intelixencia artificial de Anthropic. O programa non está afiliado a Anthropic. Claude e Anthropic son marcas de Anthropic, PBC.

AGRADECEMENTOS
A José Manuel Piñeiro, polas súas ideas, achegas e correccións para levar a bo termo esta aplicación.

**Novidades desta versión (1.2.4):**
Corrección importante. En PDF escaneados e en fotos ou imaxes de documentos, unha páxina de lado ou do revés podía gardarse sen tapar nada e sen avisar; agora endereítase antes de lela (tarda máis). Nas táboas de Word e ODT, e nas táboas cos rótulos na primeira columna e unha persoa en cada columna (tamén en follas de cálculo, .csv e PDF), algún nome ou DNI podía quedar á vista ou levar o código doutra persoa; agora únense o nome, os apelidos e o DNI de cada persoa, estean en filas ou en columnas. Se anonimizaches escaneos xirados ou documentos con táboas así cunha versión anterior, revísaos ou anonimízaos de novo a partir do orixinal. Nas táboas tamén se tapan menos palabras que non son persoas, como confrarías, cooperativas ou rótulos de formulario. Límites: nas táboas dun PDF sen liñas, nas escaneadas e nas xiradas dentro dun .txt ou .md con máis texto pode escaparse algún nome. Revisa sempre o resultado: ningunha detección automática o atopa todo.

**Novidades da versión 1.2.3:**
Máis estabilidade ao ler imaxes, escaneos e capturas. Se o lector de imaxes (Tesseract) falla, o programa téntao unha segunda vez; se volve fallar, non garda o resultado dese ficheiro e avísao cun código, para non arriscar que quede algo sen tapar. Nun cartafol ou nun .zip, para tras 3 documentos seguidos con ese fallo, no canto de repetilo en todos os demais; os ficheiros xa feitos consérvanse, pero un .zip a medias non se crea. Cando algo falla, o botón «Copiar informe» copia un resumo técnico sen nomes de ficheiro nin datos dos documentos: o programa non o envía, mándalo ti se queres axuda. Ademais, o programa leva dentro un compoñente de Visual C++ que antes tomaba de Windows. Revisa sempre o resultado: ningunha detección automática o atopa todo.

**Novidades da versión 1.2.2:**
Corrección importante. Nas táboas gardadas como texto ou en .csv, e nas follas de cálculo sen unha cabeceira recoñecida, apelidos, nomes e DNI repartidos en columnas podían quedar á vista; agora esas columnas detéctanse pola cabeceira ou polo seu contido (sen unha cabeceira útil, coa axuda das listas de nomes do INE). Nas capturas de pantalla e outras imaxes dixitais, soas ou dentro dun PDF, podían quedar nomes sen tapar; agora lense con varias pasadas e sen mesturar columnas. As fotos e os escaneos lense coma antes, e unha captura tarda bastante máis (uns 13 segundos no canto de 3). En .docx e .odt, o texto das imaxes inseridas non se anonimizaba; agora si, pero non pasa pola pantalla de revisión: compróbaas no resultado. Se anonimizaches ficheiros dese tipo cunha versión anterior, revísaos ou anonimízaos de novo. Ademais, icona e logotipo novos. Revisa sempre o resultado: ningunha detección automática o atopa todo.

**Novidades da versión 1.2.1:**
Corrección importante en PDF: nos documentos coas letras debuxadas como trazos (por exemplo, algúns certificados, diplomas ou documentos de deseño) e que ademais teñen algo de texto normal, como o selo dunha sinatura, nomes, DNI e outros datos podían quedar á vista sen ningún aviso, e a copia en Markdown (.md) tampouco recollía esa parte. Agora ese texto lese con recoñecemento de texto (OCR) e anonimízase. Cando hai un dato nel, a páxina gárdase como imaxe, co dato borrado: vese igual, pero o seu texto xa non se pode seleccionar nin buscar. Ademais, agora quita as sinaturas manuscritas que detecta en PDF e imaxes (pegadas, escaneadas ou debuxadas) e escribe no seu lugar [SINATURA]. Esa detección é aproximada: pode escaparse algunha, sobre todo en tinta negra e sen un «Asdo.» ou un nome cerca, ou quitarse un debuxo que se lle pareza. Se anonimizaches ficheiros PDF ou imaxes cunha versión anterior, revísaos ou anonimízaos de novo. Tamén: nas follas de cálculo, o texto que non se ve conta agora como contido agochado; un .pdf que non é un PDF xa non pecha o programa, e un rexistro que non se abre amosa o seu aviso no canto dun erro. O recoñecemento de texto pode non ler algúns rótulos ou titulares: revisa sempre o resultado, ningunha detección automática o atopa todo.

**Novidades da versión 1.2.0:**
Corrección importante: en documentos .docx, o texto das notas ao pé e finais, dos cadros de texto e dos controis de contido podía quedar sen anonimizar. Agora lese e anonimízase. Os obxectos incrustados dun .docx quítanse (queda a súa imaxe) e o programa avisa do texto que aínda non revisa: o dos gráficos e SmartArt dun .docx e o dos obxectos incrustados dun .odt. En .odt bórranse ademais os autores dos cambios rexistrados e os enderezos de correo das ligazóns. Se anonimizaches ficheiros .docx ou .odt cunha versión anterior, revísaos ou anonimízaos de novo. Ademais, agora anonimiza tamén follas de cálculo (.xlsx, .ods, .csv) e gárdaas no seu formato, coas súas follas, celas e a maior parte do formato. Os gráficos, imaxes, ligazóns, macros e metadatos non pasan, entre outras cousas, e algunhas fórmulas cámbianse polo seu valor: o programa avisa do principal que quita. Tamén tapa o nome de usuario nas rutas de ficheiro (C:\Users\…). Revisa sempre o resultado: ningunha detección automática o atopa todo.

**Novidades da versión 1.1.2:**
Correccións na detección: agora tápanse os nomes escritos cos apelidos primeiro e en maiúsculas («APELIDO APELIDO NOME»), os enderezos abreviados con «AV», «AVD», «CL» ou «PZA» e os nomes seguidos do tipo de dereito nas táboas de titulares do Catastro. A copia en Markdown (.md) mellora: marca os títulos dos PDF, quita as cabeceiras e pés repetidos e une as liñas cortadas. O explorador de ficheiros incorporado abre nos cartafoles reais de Windows (Escritorio e Documentos), tamén cando están noutro disco. Os ficheiros .zip que están dentro dun cartafol xa se abren e se anonimizan coma os demais (antes saltábanse sen avisar), e a xanela tamén anonimiza un .zip indicado directamente: sae un .zip anonimizado coa mesma estrutura de cartafoles. O que non se pode analizar, os .zip dentro doutro .zip e os .zip danados ou con contrasinal non se inclúen e quedan listados na pantalla. Se anonimizaches un cartafol con ficheiros .zip cunha versión anterior, eses .zip non se anonimizaron: volve procesalos. Revisa sempre o resultado: ningunha detección automática o atopa todo.

**Novidades da versión 1.1.1:**
Corrección: en documentos .odt (LibreOffice), tamén dentro dun .zip, un nome escrito xusto despois dun salto de liña manual (Maiús+Intro), un tabulador ou varios espazos seguidos podía quedar sen anonimizar, enteiro ou en parte. Agora tápase, tamén na copia en Markdown (.md). Ademais, un nome partido por un salto de liña manual xa non impide gardar o documento en .docx. Se anonimizaches ficheiros .odt cunha versión anterior, revísaos ou anonimízaos de novo.

**Novidades da versión 1.1.0:**
Nova opción para gardar, canda cada documento anonimizado, unha copia en Markdown (.md) co mesmo texto anonimizado (títulos, listas, táboas e páxinas), lista para lela con outras ferramentas sen convertela. Dobre licenza: EUPL v1.2 ou AGPL-3.0, á escolla do usuario. A páxina «Acerca de» amosa os textos completos das dúas licenzas e indica que o programa se desenvolveu coa axuda de Claude, de Anthropic.

**Novidades da versión 1.0.0:**
Primeira versión publicada na Microsoft Store. Os datos de traballo (rexistro cifrado, idioma escollido e rexistro de erros) gárdanse en Documentos\Anonimizador, para que non se perdan ao desinstalar ou actualizar. Se xa usabas o instalador anterior do programa, a primeira vez cópiase o teu rexistro a ese cartafol (o orixinal non se toca) e a pantalla de inicio avísao. Nova páxina «Acerca de» coa versión, a licenza e a ligazón ao código fonte, e acceso ao manual de uso dende a pantalla de inicio.

**Características do produto** (ata 20, unha por liña):
- Funciona 100 % en local: os documentos nunca saen do ordenador
- .txt, .docx, .odt, .pdf (tamén escaneados), follas de cálculo, imaxes e .zip
- Conserva o formato orixinal do documento
- Redacción real en PDF: o dato elimínase, non se tapa
- Máis de 15 tipos de identificador: DNI/NIE, IBAN, teléfono, enderezo, CSV…
- Código estable por persoa en todos os documentos dun caso
- Os posibles homónimos nunca se fusionan
- Anonimiza tamén o nome do ficheiro
- Revisión humana antes de gardar, ou modo automático para lotes
- Avisos de posibles fugas, efecto mosaico e datos de categoría especial
- Exención de xuíces, maxistrados, LAJ e forenses na súa función, revisable
- Cartafoles enteiros, con progreso e cancelación do lote
- Rexistro de identidades cifrado, coa clave no chaveiro de Windows
- Reversión con contrasinal, motivo obrigatorio e auditoría cifrada
- Interface en castelán e galego
- Software libre (EUPL-1.2 ou AGPL-3.0). Sen contas, publicidade nin recollida de datos
- Copia opcional en Markdown (.md) do texto anonimizado
- Desenvolvido coa axuda de Claude, a IA de Anthropic (sen afiliación a Anthropic)

**Palabras clave** (ata 7): anonimizar, anonimización, seudonimización, RXPD, protección de datos, documentos xurídicos, avogados

**Capturas:** as mesmas pantallas ca en es-ES, coa interface en galego.

**Información de copyright:** © 2026 José Luis López Fontán. Dobre licenza EUPL-1.2 ou AGPL-3.0. Datos: INE (CC BY 4.0) e Nomenclátor de Galicia da Xunta de Galicia (CC BY-SA 4.0).

**Termos de licenza adicionais:** Licenza Pública da Unión Europea (EUPL) v1.2 — https://interoperable-europe.ec.europa.eu/collection/eupl/eupl-text-eupl-12 — ou GNU Affero General Public License v3.0 — https://www.gnu.org/licenses/agpl-3.0.html, á escolla do usuario; o paquete, polos seus compoñentes, distribúese coa AGPL-3.0. Condicións de uso: https://github.com/jllfontan-bot/anonimizador-juridico/blob/main/docs/store/condiciones-de-uso.md#condicións-de-uso--anonimizador-jurídico

## Submission options
**Capacidades restringidas — justificación de runFullTrust** (en inglés, 485 caracteres):
Anonimizador jurídico is a Win32 desktop app (bundled Python runtime, window via WebView2) packaged as MSIX. runFullTrust is needed to run that desktop process: it opens the documents the user picks, saves the anonymized copies next to them or in a folder the user chooses, keeps its encrypted registry in Documents\Anonimizador and stores the key in Windows Credential Manager. It works fully offline: its internal server listens only on 127.0.0.1 and nothing is sent to the internet.

**Notas para la certificación** (en inglés, que es lo que leen los revisores):
No account or credentials are needed and no internet connection is used. To test: create a .txt file with invented data, for example "Marta Lourenzo Vidal, phone 600 123 456, lives at Rúa do Sol, 14, Lugo." Start the app, click «Elegir archivo…» (Choose file) and select it, leave «Comprobar antes de guardar» selected and click «Anonimizar y revisar». On the review screen click «Confirmar revisión y guardar»: a copy named *.anonimizado.txt is saved next to the original with the name, phone and address replaced by codes. The interface language (Spanish/Galician) is switched with the buttons at the top right of the start screen. Working data is stored in Documents\Anonimizador.
