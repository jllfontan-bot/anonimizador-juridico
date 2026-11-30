# Escondites de datos nos formatos novos (fase 4)

Estes lectores só valen no modo **sen anonimizar**. No modo anonimizado rexéitanse
(`formatos.EXTENSIONS_SO_SEN_ANONIMIZAR`) ata que cada formato teña os seus tests de fuga (punto 6 do
estudo). Excepción: as **follas de cálculo** (`.csv`, `.xlsx`, `.ods`) xa se anonimizan, no
Anonimizador (conservando o formato) e no Reductor (o `.md`), con `follas_anonimizadas.py` (non con
estes lectores); ver «Feito no anonimizador» en cada sección e `tests/test_fugas_follas.py`,
`tests/test_fugas_follas_reductor.py` e `tests/test_fugas_ods.py`. Este documento fixa dúas cousas:

1. **Que le hoxe o modo sen anonimizar** (decisión: o que ve a persoa ao abrir o arquivo, máis os
   comentarios; nunca metadatos).
2. **A lista de escondites** que deberán cubrir os tests de fuga: sitios onde un arquivo garda datos
   persoais que NON están no texto que ve a persoa. Para anonimizar, cada un hai que (a) detectalo e
   anonimizalo, ou (b) borralo do arquivo de saída, ou (c) non lelo e avisalo.

Criterio do modo sen anonimizar: o texto que a persoa ve vai ao `.md` (a IA recibe o que a persoa
leria). O que está agochado -- follas, filas, columnas, diapositivas agochadas -- queda fóra **e
avísase** (`Conversion.avisos`), porque case sempre é material descartado, e porque un `.md` non ten
forma de marcar "isto estaba agochado". Os metadatos do arquivo non son contido e non se len.

## .xlsx

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Follas agochadas e «moi agochadas» (`sheet_state`) | Fóra, con aviso | Anonimizar (ou borrar) tamén as follas agochadas do arquivo de saída |
| Filas e columnas agochadas (incluídas as agochadas por un filtro) | Fóra, con aviso | Idem |
| O que está pero non se ve: ancho ou alto case cero, formato que non amosa nada, letra da cor do fondo (ver abaixo) | Fóra, con aviso | Anonimizar e avisar |
| Comentarios das celas (notas) | **Entran**, sen autor | Anonimizar o texto; o autor do comentario é un nome: borralo |
| Comentarios «con fíos» (threaded, `xl/threadedComments`) e a lista de persoas (`persons`) | Non se len | Hai que borrar a lista de persoas e anonimizar os fíos |
| Metadatos do documento (`docProps/core.xml`: creador, último en modificar, título, asunto, palabras clave, descrición; `app.xml`: empresa, xestor) | Non se len | Borrar |
| Nomes definidos (`definedNames`) e rangos con nome | Non se len | Revisar: poden levar texto |
| Texto de gráficos (títulos, series, categorías) e caixas de texto / formas (`drawings`) | Non se len | Anonimizar |
| Ligazóns (`hyperlink`, fórmula `HYPERLINK`), con URL que pode levar un nome ou un correo | **Entran** as `http(s)` e `mailto:` coma `[texto](url)`; as internas non | Anonimizar o URL (ou deixar só o texto) |
| Validacións de datos (listas desplegables, mensaxes) | Non se len | Revisar |
| Cabeceiras e pés de impresión (`headerFooter`) | Non se len | Anonimizar |
| Fórmulas con texto literal (`="Ana Pena"`) | Entra o valor gardado | Anonimizar o valor **e** a fórmula do arquivo de saída |
| Follas con protección sen contrasinal, comentarios de cambios (`revisions`) | Non se len | Revisar |
| Imaxes incrustadas (DNI escaneado, firma) | Non se len | OCR ou borrar |
| Datos externos / ligazóns a outros libros (`externalLinks`) | Non se len | Revisar: rutas con nome de usuario (`C:\Users\Ana...`) |
| Cor e estilo das celas; o formato dos números SI se aplica (millares, decimais, moeda, `%`, ceros á esquerda) | Só o formato numérico | — |

**Feito no anonimizador** (`follas_anonimizadas.py`, 27/11/2026). O `.xlsx` de saída **constrúese de novo**
con openpyxl e só leva o que se copia expresamente (lista branca); todo o demais queda borrado, porque
nunca se copia o paquete orixinal:

| Escondite | Que se fai |
|---|---|
| Follas agochadas e moi agochadas | Anonimízanse e seguen agochadas; o **nome da folla** tamén se anonimiza |
| Filas e columnas agochadas | Anonimízanse; consérvase o estado agochado, ancho e alto |
| Comentarios (notas) | Texto anonimizado; o autor bórrase |
| `threadedComments` e `persons` | Borrados (o texto do fío que Excel deixa coma nota anonimízase coma un comentario) |
| Metadatos (`core.xml`, `app.xml`, `custom.xml`) | Borrados (autor e último en modificar baleiros) |
| Nomes definidos | Borrados (unha fórmula que os use queda co valor gardado) |
| Gráficos, imaxes, formas, caixas de texto | Borrados |
| Ligazóns (`hyperlink`) | Borradas: queda só o texto da cela, anonimizado |
| Validacións, formato condicional, filtros | Borrados |
| Cabeceiras e pés, configuración de impresión | Borrados |
| Fórmulas | Só quedan as que levan funcións, números e referencias da mesma folla; as que levan texto literal, outra folla, outro libro ou nomes quedan co valor gardado, anonimizado; `CELL`/`INFO` (rutas co usuario do equipo) quedan baleiras, tamén sen texto literal (`=CELL(A1)`) |
| Rutas co usuario (`C:\Users\Ana...`, `/home/ana/`, `\\servidor\usuarios\ana`) en calquera cela | O recoñecedor común `USUARIO` (`recognizers._RUTA_USUARIO`) tapa o segmento do usuario, coma en calquera formato. `CELL`/`INFO` seguen baleiras: a ruta leva tamén cartafoles e nome do arquivo |
| Formato numérico con texto literal | Se o texto ten máis de tres letras, pasa a "General" |
| Protección, `revisions`, `externalLinks`, macros | Borrados |
| Números (teléfonos, DNI sen letra gardados coma número) | Pasan polo NER coma texto; se se tapan, a cela queda co código |

**Avisos** (28/11/2026): todo o que o arquivo de saída xa non leva, ou leva cambiado, cóntase
(`contexto["avisos"]` -> `informe["avisos_formato"]`, só cantidades) e amósase: na web (resultado
automático, pantalla de revisión, confirmación e detalle dun `.zip`), na liña de comandos e nos avisos do
Reductor (`follas_anonimizadas.textos_avisos`). Tamén se avisa de que hai contido agochado: anonimízase
e segue agochado no arquivo, pero na copia `.md` vai á vista.

**No Reductor anonimizando** (28/11/2026): o `.md` sae de `follas_anonimizadas.markdown` (todas as follas,
tamén as agochadas, xa anonimizadas). O `.csv` á parte das follas grandes **non se escribe**: a táboa vai
enteira no `.md`, cun aviso. Sen anonimizar, segue este lector (`formatos.follas`), sen cambios.

### O que está pero non se ve (.xlsx e .ods; achado N1, 29/11/2026)

`visibilidade.py` conta isto coma agochado nos dous modos. Sen anonimizar queda fóra do `.md`, con aviso;
anonimizando trátase coma o resto do agochado (anonimízase, segue sen verse no arquivo de saída, vai no
`.md` e súmase ao aviso «contido agochado»).

| Caso | Regra |
|---|---|
| Columnas | Ancho menor ca 0,5 caracteres (`.xlsx`) ou 3 pt, uns 0,1 cm (`.ods`): coma unha columna agochada. Se non levan nada, non se avisa |
| Filas | Alto menor ca 2 pt: coma unha fila agochada |
| Formato de número | A sección que lle toca ao valor non amosa nada (`;;;`, `""`, `;-0` nun positivo, `;;;@` nun número). Un formato sen sección de texto non agocha o texto |
| Cero agochado (`0;-0;;@`) | **Non conta**: é habitual en contabilidade e o 0 non leva datos |
| Letra da cor do fondo | Diferenza de ata 16 por canle: branco (ou case) sen recheo, negro sobre negro... Tamén a cor que impón o formato (`[White]`) |
| Letra branca sobre fondo doutra cor | Vese. Un recheo non liso (trama, degradado) cóntase coma visible |
| Cabeceira dunha táboa de Excel con estilo (e toda ela nos estilos «Dark») | Vese: o fondo ponno o estilo da táboa |
| Formato condicional | **Non se avalía**: míranse o estilo e o formato da cela |
| Comentario dunha cela que non se ve | **Entra**: o comentario si se ve |
| Texto ou comentario dunha cela tapada por unha combinación (achado N2) | `.ods`: coma o resto desta táboa (sen anonimizar, fóra e con aviso; anonimizando, no `.md` e no arquivo de saída, tapado, e súmase ao aviso). `.xlsx`: openpyxl descártao ao ler; non chega a ningunha saída |
| Non se detecta | Parte do texto dunha cela con outra cor, letra diminuta, ancho ou alto 0 posto só coma valor por defecto da folla, texto tapado por imaxes ou formas, celas protexidas coa fórmula agochada |

Un `.csv` non ten anchos, formatos nin cores: nada disto lle aplica.

## .ods

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Follas agochadas (estilo con `table:display="false"`) | Fóra, con aviso | Idem .xlsx |
| Filas e columnas agochadas ou filtradas (`table:visibility`) | Fóra, con aviso | Idem |
| O que está pero non se ve (a mesma táboa ca no `.xlsx`; o estilo pode vir da cela, da fila ou da columna) | Fóra, con aviso | Anonimizar e avisar |
| Anotacións das celas (`office:annotation`) | **Entran**, sen autor nin data | Anonimizar o texto; borrar `dc:creator` e `dc:date` |
| `meta.xml` (creador inicial, creador, datas, palabras clave, xerador) | Non se le | Borrar |
| Texto de formas e gráficos (`draw:*`, `chart`) | Non se le | Anonimizar |
| Ligazóns (`text:a`) | **Entran** as `http(s)` e `mailto:` coma `[texto](url)`; as internas non | Anonimizar o URL (ou deixar só o texto) |
| Rexistro de cambios (`text:tracked-changes`) | Non se le | Borrar / aceptar cambios, como no .docx |
| Imaxes incrustadas (`Pictures/`) e miniatura (`Thumbnails/thumbnail.png`: imaxe da primeira folla) | Non se len | Borrar a miniatura; OCR ou borrar as imaxes |
| Estilos con nomes, `settings.xml` (último cursor, impresora, usuario) | Non se len | Revisar |

**Feito no anonimizador** (`follas_anonimizadas.py`, 28/11/2026; tamén no Reductor anonimizando). Coma o
`.xlsx`: o `.ods` de saída **constrúese de novo** con odfpy e só leva o que se copia expresamente:

| Escondite | Que se fai |
|---|---|
| Follas agochadas | Anonimízanse e seguen agochadas (estilo de táboa xerado con `table:display="false"`); o nome da folla anonimízase |
| Filas e columnas agochadas ou filtradas | Anonimízanse; consérvase o estado agochado, ancho e alto |
| Celas combinadas (`number-columns/rows-spanned`) e o texto das celas cubertas | Consérvase a combinación; o texto das cubertas anonimízase coma calquera cela |
| Anotacións | Texto anonimizado; `dc:creator` e `dc:date` borrados |
| `meta.xml` | Borrado (queda só o xerador de odfpy) |
| `settings.xml`, `Thumbnails/`, `Configurations2/`, `manifest.rdf` | Non se escriben |
| Imaxes (`Pictures/`), gráficos e obxectos (`Object N/`), formas e caixas de texto (`draw:*`) | Borrados |
| Ligazóns (`text:a`) | Borradas: queda o texto, anonimizado |
| Rexistro de cambios (`table:tracked-changes`) | Borrado (o contido anterior das celas non pasa) |
| Nomes definidos, validacións, filtros (`database-ranges`), formato condicional | Borrados |
| Cabeceiras e pés (`styles.xml`) | Non se copian |
| Formatos de número (`number:*-style`: millares, decimais, moeda, porcentaxe, datas, horas, negativos en vermello con `style:map`) | Cópianse elemento a elemento (só os coñecidos), cun nome xerado (`N1`...), se o seu texto literal (`number:text`, símbolo da moeda) non ten máis de tres letras, coma no `.xlsx`; se non, a cela queda co formato xeral, cun aviso. Unha data sen formato copiable leva un formato de data xerado |
| Estilo das celas e estilos con nome | Só letra (grosor, cursiva, cor, tamaño, subliñado), fondo, bordos, axuste, aliñación e o formato de número: atributos coñecidos con valores curtos, nunca texto. Os estilos con nome apláñanse no estilo de cada cela, sen o nome (que pode ser calquera texto) |
| Fórmulas | Só quedan as de funcións, números e referencias da mesma folla (`[.A1]`); o resto, co valor gardado anonimizado; `CELL`/`INFO`, baleiras |
| Números | Pasan polo NER coma texto (canónico); se se tapan, a cela queda co código, coma texto |
| Protección, macros (`Basic/`, `Scripts/`) | Non se copian |
| Filas ou celas con contido repetidas máis de 10.000 veces | Erro (o documento non se garda): nunca se perde contido calado |

## .csv

Non ten escondites: é texto. Só a codificación (`utf-8`, `cp1252`, `latin-1`) e o delimitador, que
se detectan. Un `.csv` anonimizado debería escribirse de novo con delimitador e codificación coñecidos.

**Feito no anonimizador**: sae coma `.csv` co mesmo delimitador, fin de liña e codificación (UTF-8 con
BOM se o anonimizado xa non cabe nela), as mesmas filas e columnas, cela a cela. As columnas con
cabeceira de dato persoal ("Nombre", "Apellidos", "DNI/NIE"...) detéctanse coma nas táboas dos PDF.

## .pptx

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Notas do orador (`notesSlides`) | **Entran** | Anonimizar (é onde máis se esquece) |
| Diapositivas agochadas (`show="0"`) | Fóra, con aviso | Anonimizar ou borrar do arquivo de saída |
| Comentarios de revisión (`comments/`, `commentAuthors.xml`, `modernComments`) con nome e iniciais do autor | Non se len | Borrar autores; anonimizar o texto |
| Metadatos (`docProps/core.xml`, `app.xml`: autor, empresa, xestor, título) | Non se len | Borrar |
| Pés, data e número de diapositiva (placeholders) e os do patrón (`slideMasters`, `slideLayouts`: nome do despacho, do autor) | Fóra (os da diapositiva); os do patrón non se len | Anonimizar tamén o patrón e os layouts |
| Texto alternativo das imaxes (`descr`) | **Entra**, salvo que sexa un nome de arquivo | Anonimizar |
| Nomes de arquivo das imaxes (`Pictures/Imaxe_Ana_Pena.jpg`) e das formas (`name="..."`) | Non se len | Revisar: os nomes de forma poden levar texto |
| Imaxes incrustadas (fotos, DNI, capturas) | Marca `[imaxe]` | OCR ou borrar |
| Texto de SmartArt (`diagrams/data*.xml`) e de obxectos incrustados (`embeddings/`: un .xlsx dentro) | Marca `[obxecto non convertido]` | Anonimizar: os `embeddings/` son arquivos completos co seu propio contido e metadatos |
| Texto de gráficos (títulos, series, caches de datos, `charts/` con o seu .xlsx incrustado) | Marca `[gráfico]` | Anonimizar tamén o libro incrustado |
| Ligazóns (`hlinkClick` con URL, nos runs de texto e nas táboas) | **Entran** as `http(s)` e `mailto:` coma `[texto](url)`; a ligazón de toda unha forma non | Anonimizar o URL (ou deixar só o texto) |
| Miniatura (`docProps/thumbnail.jpeg`) | Non se le | Borrar |
| Texto fóra da diapositiva (formas colocadas fóra da área visible) | **Entra** (le todas as formas) | Anonimizar |
| Táboas con celas combinadas (o texto das celas absorbidas) | Entra o texto de cada cela | Anonimizar |

## .odp

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Notas do orador (`presentation:notes`) | **Entran** | Anonimizar |
| Diapositivas agochadas (estilo da páxina con `presentation:visibility="hidden"`) | Fóra, con aviso | Idem |
| Pés, data e cabeceira (`footer`, `date-time`, `header`, `page-number`) | Fóra | Anonimizar tamén o patrón (`styles.xml`) |
| Anotacións (`office:annotation`) | Non se len | Borrar `dc:creator`; anonimizar o texto |
| `meta.xml` | Non se le | Borrar |
| Imaxes, miniatura (`Thumbnails/thumbnail.png`: imaxe da primeira diapositiva) e obxectos incrustados (`Object N/`) | Marca `[imaxe]` / `[obxecto non convertido]` | Borrar a miniatura; OCR ou borrar |
| Rexistro de cambios | Non se le | Idem .odt |

## .html / .htm

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Comentarios HTML (`<!-- ... -->`) | Fóra | Borrar |
| `<head>`: `<title>`, `<meta name="author">`, `description`, `keywords`, Open Graph, JSON-LD (`<script type="application/ld+json">`) | Fóra (o `<title>` só entra como `# título` se a páxina non ten `<h1>`) | Anonimizar o título; borrar o resto |
| Scripts, estilos, `<noscript>`, `<template>`, `<iframe>`, `<svg>`, `<canvas>` | Fóra | Borrar |
| Elementos agochados (`hidden`, `style="display:none"`, `visibility:hidden`, `<input type=hidden>`) | Fóra | Borrar |
| Atributos: `title`, `alt`, `data-*`, `aria-label`, `value`, `placeholder`, `id`/`class` con texto | `alt` das imaxes entra (salvo nome de arquivo); o resto fóra | Anonimizar `alt`; borrar o resto |
| URL das ligazóns e das imaxes (poden levar nomes, correos, ids: `?nome=Ana`, `mailto:`) | As ligazóns `http(s)` e `mailto:` **entran** coma `[texto](url)`; as das imaxes non | Anonimizar o URL (ou deixar só o texto) |
| Imaxes en base64 (`data:image/...`) | Fóra | OCR ou borrar |
| Formularios (valores xa escritos en `<input>`, `<textarea>`, `<select>`) | Fóra | Idem (aquí poden estar os datos da persoa) |
| Menús, cabeceiras e pés (`nav`, `aside`, `header`, `footer`, `role=navigation/banner/contentinfo`) e contedores con clase `menu`, `sidebar`... | Fóra | Idem |
| Elementos concretos do BOE e do DOG: botón de audio (`rs_skip`/`rsbtn`), ligazón «Subir» (`linkSubir`), selector de apartados da lei consolidada (`marcadores`), menús e pés do sumario, buscador e ligazóns laterais da portada do DOG | Fóra | Idem |
| Codificación (`<meta charset>`) | Detéctase | — |

## .eml (correos gardados)

| Escondite | Modo sen anonimizar | Para o modo anonimizado |
|---|---|---|
| Cabeceiras técnicas: `Received` (IP e servidores), `Message-ID`, `Return-Path` (enderezo de rebote), `X-*` (`X-Originating-IP`, `X-Mailer`, `X-MS-*`), DKIM, `Thread-Topic` | Fóra | Borrar |
| Cabeceiras que ve a persoa: De, Para, Cc, Cco, Responder a, Data (nomes e correos) | **Entran** | Anonimizar nomes e correos |
| Asunto | **Entra** coma `# título` | Anonimizar |
| Versión HTML cando hai texto plano (`multipart/alternative`) | Fóra (pode dicir máis ca o texto plano: compróbase só o plano) | Anonimizar as dúas ou borrar a HTML |
| Corpo HTML: os mesmos escondites ca un `.html` (comentarios, elementos agochados, `<title>`...) | Polo lector de páxinas, sen o `<title>` | Idem .html |
| Historial citado da resposta (`> ...`, «Mensaje original») | **Entra** (é texto visible) | Anonimizar: adoita levar os datos doutras persoas |
| Anexos (nome, tamaño e contido) | Lístanse nome e tamaño, sen o contido; aviso para convertelos á parte | Anonimizar o nome; o contido, co seu propio lector, ou fóra |
| Mensaxes reenviadas coma anexo (`message/rfc822`) | Lístase o asunto, sen entrar nelas | Idem anexos, recursivamente |
| Imaxes incrustadas (`cid:`: sinaturas, logotipos, capturas) | Fóra, con aviso | OCR ou borrar |
| Formatos de Outlook `.msg` | Non se len (non son `.eml`) | — |

## Nota para o motor

- Todos entran sen anonimizar con `formatos.a_markdown(ruta)` / `formatos.convertir(ruta)`; os avisos
  (`Conversion.avisos`) hai que amosalos á persoa: neles vai o que se deixou fóra.
- O Anonimizador non usa estes lectores para `.csv`/`.xlsx`/`.ods`: `lectura.cargar_documento_estruturado`
  pásaos a `follas_anonimizadas.cargar` (cela a cela) e `pipeline.gardar_documento_estruturado` a
  `follas_anonimizadas.gardar`. Non están en `lectura.EXTENSIONS_SOPORTADAS` (senón o Reductor deixaría
  de convertelos en táboas sen anonimizar), senón en `pipeline.EXTENSIONS_ANONIMIZABLES`.
- O Reductor anonimizando tampouco: `conversor._converter_documento` manda as follas
  (`follas_anonimizadas.FORMATOS`) por `lectura.cargar_documento_estruturado` e o `.md` sae de
  `markdown_ia.xerar` -> `follas_anonimizadas.markdown`; os avisos, de `follas_anonimizadas.textos_avisos`.
- En modo anonimizado: rexeitar `formatos.EXTENSIONS_SO_SEN_ANONIMIZAR` (xa sen as follas) cun aviso,
  igual que o `.zip` deixa fóra o que non sabe revisar.
- Follas grandes: pasar `dir_csv` (cartafol de saída) se se quere o `.csv` á parte; sen el a táboa sae
  enteira e só se avisa.
  O conversor (`conversor.converter`, `csv_aparte=True` por defecto) pasa `dir_csv` ao lector de follas: o `.csv`
  queda canda o `.md`, no seu cartafol, e a súa ruta sae en `Resultado.csv` e nos avisos.
- O `.csv` á parte NON se escribe anonimizando (decisión 28/11/2026): habería que anonimizalo igual ca cada
  cela, e tamén o seu nome (leva o do ficheiro e o da folla). A folla grande vai enteira no `.md`, cun
  aviso sen nomes. `conversor._converter_documento` non pide `dir_csv` anonimizando e
  `tests/test_conversor.py` (`test_anonimizando_non_escribe_csv`) e `tests/test_fugas_follas_reductor.py`
  comproban que ningún `.csv` sae nese modo.
