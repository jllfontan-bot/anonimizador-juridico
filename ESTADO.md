# Estado dos dous programas (02/11/2026)

Este repositorio contén dous programas que comparten o mesmo motor:
o **Anonimizador xurídico** e o **Reductor de tokens** (antes «Conversor de arquivos para IA»).
Este ficheiro é un resumo curto. Non leva datos reais nin notas persoais.

## Anonimizador xurídico

- Microsoft Store: **publicado**, Store ID `9PK1J429MNN5`.
- Publicado na Store: **1.1.1.0**. Preparada, sen publicar: **1.1.2** (`VERSION`; paquete 1.1.2.0): correccións de fugas, explorador con carpetas reais de Windows e copia `.md` co mesmo motor ca o Reductor.
- Política de privacidade: `docs/store/politica-privacidad.md`; condicións de uso: `docs/store/condiciones-de-uso.md`.
- Só Windows 10/11 na Store. As versións de Mac e Linux quitáronse da oferta do Anonimizador;
  hai instaladores clásicos de Mac nas ramas `instalador-mac-*`.
- Pendente: nada urxente.

## Reductor de tokens (antes «Conversor de arquivos para IA»)

- Microsoft Store: **publicado**, Store ID `9NMM4DRL6FCC`, paquete 1.1.0.0. Preparada, sen publicar: **1.2.0** (`conversor.VERSION`; paquete 1.2.0.0).
- Política de privacidade: `docs/store/politica-privacidad-conversor.md`; ficha: `docs/store/ficha-store-conversor.md`.
- Instaladores clásicos sen asinar para Windows e Mac (`instalador/crear-paquetes.sh windows-conversor|mac-conversor`).
- Notas de deseño e límites en `src/anonimizador/formatos/ESCONDITES.md` e estudos previos en `docs/estudios/`.
- Rama `motor-md-unico` (inclúe `correcciones-fugas-reductor`; sen publicar): en automático nunca se detén e o resumo final lista os
  «Documentos con posibles fugas» cun botón «Revisar» (`conversor.substituir_revisado`); un `.zip` dentro dun
  cartafol ábrese en `<nome do zip>-md` (un `.zip` dentro dun `.zip`, non; límite de 2 GiB descomprimidos);
  subtítulo novo. Falta probar a xanela real (pywebview) con «Revisar» no portátil Windows.
- Pendente: formatos novos en modo anonimizado (con tests de fugas), adxuntos de `.eml` nun `.zip`,
  menú contextual de Windows, extensión para Claude Desktop.

## Compartido

- Motor: `pipeline`, `lectura`, `copia_md` (en `src/anonimizador/`). Suite de tests: uns 1.100
  (`python3 -m unittest discover -s tests`; tarda ata ~25 min).
- Empaquetado: `instalador/crear-paquetes.sh`. A caché de rodas pódese poñer noutra carpeta
  con `ANONIMIZADOR_BUILD=<carpeta local>`.
- Workflow «Paquete MSIX» (`.github/workflows/msix.yml`): só se lanza con etiquetas `msix-v*` /
  `msix-conversor-v*` ou á man (`app=anonimizador|conversor`). Subir ramas ou commits non xera paquetes.
- O rexistro de persoas gárdase en `Documentos\Anonimizador`.
- Non mover nin renomear `docs/store/*`: a Store e o código enlazan a esas rutas.

## Plan de publicación (15/11/2026)

Orde das fases; cada unha cabe nunha sesión curta e termina co seu criterio de «feito».

1. **Fase 0 · Explorador do Anonimizador** (esta sesión; Sonnet · medio): `explorador.py` usa as carpetas
   reais de Windows. Feito = suite en verde + commit en `correcciones-fugas-reductor`.
2. **Fase 1 · Valoración xurídica nova** (Opus · alto): modelo = a do Anonimizador (condicións de uso
   revisadas por un avogado o 15/10/2026, só esas). Feito = informe fóra do repositorio público, cos puntos ⚖️
   para o avogado e as propostas de texto sen aplicar ás condicións aprobadas.
3. **Fase 1b · Mesmo motor Markdown nos dous programas** (Opus · alto; cartafol de traballo propio): hoxe a copia
   `.md` do Anonimizador usa `copia_md.xerar`, pero NON aplica `titulos_pdf.marcar_titulos_md` nin `aforro_ia`
   (cabeceiras repetidas, liñas unidas) coma o Reductor. Feito = a mesma función serve aos dous camiños (con proba
   que o garanta), tests de fugas en verde e sen cambios na anonimización do texto.
4. **Fase 2 · Preparar versións** (Sonnet · medio): fusionar a rama en `main` (só local), subir versións,
   fichas, manuais e paquetes MSIX de ambos programas. Feito = tests en verde, paquetes montados e lista do
   que sube o usuario ao Partner Center. Sen push nin etiquetas `msix-v*` sen permiso do usuario.
   **Condición previa á entrega:** o usuario está probando no portátil Windows o Reductor e o Anonimizador
   (explorador, modo automático sen paradas, lista final con «Revisar», `.zip` en cartafoles). A fase 2 pode
   preparar todo, pero nada se dá por listo para publicar sen o resultado desas probas; calquera fallo que saia
   volve á fase 0/1b antes de montar os paquetes definitivos.
5. **Fase 3 · Limpeza dos rastros de proba** (Haiku · baixo): só o que creou Claude no portátil
   (rexistros temporais, scripts, instaladores e cartafoles de `C:\Users\Public\Documents`). Os cartafoles do
   escritorio decide o usuario cales quedan.

### Estado das fases (15/11/2026, tarde)

- Feitas: 0 (explorador), 1 (informe en `~/Documents/anonimizador-xuridico/VALORACION-JURIDICA-20261115.md`, fóra
  do repositorio), 1b (`markdown_ia.xerar`) e a parte de «versións e textos» da 2 (commits en `motor-md-unico`).
- Para enviar á Store (etiquetas, sen poñer): `msix-v1.1.2` (Anonimizador) e `msix-conversor-v1.2.0` (Reductor), sobre
  o commit final de `main`. Subir a `main` e etiquetar require permiso do usuario; as políticas e condicións enlazadas
  polas fichas tamén teñen que estar en `main` antes do envío.
- R1 do informe, feito (`535fd0f`, `93248fb`): en automático, os `.md` con posibles fugas levan `posibles_fugas: N`
  na cabeceira (co .md único, tamén na sección de cada documento), que se quita ao revisar; ficha e manual (PDF
  rexenerados) din o mesmo. Fóra: o aviso ao pechar a xanela con documentos sen revisar (só se o usuario o pide;
  hai que probalo en Windows).
- Decisión do usuario: probas en Windows (condición previa), agora tamén coa marca `posibles_fugas`.
- Textos ⚖️ do informe APROBADOS POLO USUARIO o 15/11/2026, sen revisión do avogado (que só revisou as condicións
  do Anonimizador do 15/10/2026), e aplicados (`ab69492`..`e8e1720`): diferenza A (condicións do Anonimizador),
  diferenza B (condicións propias do Reductor, `docs/store/condiciones-de-uso-reductor.md`, enlazadas na súa ficha),
  P1 das políticas (correos e datos de Microsoft), subtítulo e CLI («menos tokens», «O programa non envía nada fóra
  do equipo»), frase das marcas de Anthropic (fichas e «Acerca de») e artigo 5 da EUPL fóra de AVISOS e README.
  Quedan para o avogado, se se quere: confirmar eses textos e os puntos de só verificación do informe (L3 LGPL,
  L4 termos de Microsoft, D2 TXUE, D3 Regulamento de IA).
- Capturas rexeneradas (`4987588`, `237e2d2`, PDF en `e83944a`): todas as do manual do Reductor (o subtítulo sae en
  todas) e «Acerca de» do Anonimizador. Capturas da ficha do Reductor 1.2.0, fóra do repo:
  `~/Documents/anonimizador-xuridico/store-reductor-1.2.0/capturas/{gl,es}`. As da ficha do Anonimizador 1.1.2
  (`lenzos.py` do pendrive sobre as do manual), en `~/Documents/anonimizador-xuridico/store-anonimizador-1.1.2/capturas/`:
  non levan «Acerca de»; cinco son idénticas ás do 15/10 e cambia só a de inicio.
- Pendente menor: a copia `NOVEDADES`.

## Separar Anonimizador e Reductor (decidido 15/11/2026)

O usuario non quere que os dous programas se mesturen nin en GitHub nin na Microsoft Store. O repositorio propio
do Reductor faise **antes** de publicar o Reductor 1.2.0 (o Anonimizador 1.1.2 non depende disto).

**Fase A · Textos e ligazóns (feita):** `8222d5b`, `03fc30a`, `b701228`. Ficha, política, condicións, manual (e PDF)
e NOVEDADES do Reductor sen nomear o Anonimizador, e ficha do Anonimizador sen nomear o Reductor. O rexistro
compartido descríbese sen nomear o outro programa («outra aplicación do mesmo desenvolvedor pode compartilo»), para
que a política siga sendo exacta mentres o rexistro sexa compartido. Quedou sen tocar, para facelo cando remate a
sesión «escritura-incremental» (edita `src/`) ou na fase B:
- Textos da app: `conversor.cli.axuda_anonimizar`, `conversor.cli.axuda_rexistro`, `conversor.cli.axuda_chaveiro`,
  `conversor.cli.rexistro` e `pantalla_conversor.modo_revisar_axuda` (es e gl) nomean «o anonimizador»; despois,
  rexenerar as capturas do manual do Reductor e da súa ficha (a de inicio amosa `modo_revisar_axuda`).
- Instalador clásico do Reductor (`instalador/windows/instalador-conversor.nsi`, `TXT_UN_FIN` e `TXT_UN_BENVIDA`):
  «compartidos co anonimizador».

**Fase B · Repositorio propio do Reductor** (sesión nova, Opus · alto; despois de que remate «escritura-incremental»,
se integre en `motor-md-unico` e pase a suite completa):
1. Crear en local `~/proyectos/reductor-de-tokens` (repo `jllfontan-bot/reductor-de-tokens`) cun **commit inicial**
   co do Reductor e unha **copia do motor**, sen o historial nin o exclusivo do Anonimizador: README, política,
   condicións, ficha, manual, `AVISOS-TERCEIROS.md`, licenzas, workflow MSIX só do Reductor coa etiqueta `msix-v*`,
   `VERSION` propia.
2. **Rexistro cifrado propio** do Reductor: cartafol de datos propio e entrada propia no Administrador de credenciais;
   migración ou aviso para quen xa usou o rexistro compartido (copiar, non mover).
3. Quitar do repo do Anonimizador o exclusivo do Reductor, o seu workflow e as etiquetas `msix-conversor-v*`.
4. Pór na ficha do Reductor as URL do repo novo (política, condicións e sitio web).
5. Crear o repo en GitHub e subilo faino ou autorízao o usuario á parte (contido público).

**Fase C (decidida 15/11/2026, o usuario aceptou a versión curta):**
- **Valoración xurídica CURTA, non completa:** ninguén a esixe; case todo o texto do Reductor xa se valorou nesta rolda
  (condicións propias, políticas, ficha, marcas). Só comparar os textos do repo novo cos xa valorados e mirar o que
  cambie (URL, descrición do rexistro propio). Opcional, decisión do usuario: enviar ao avogado as condicións e a política
  do Reductor e os textos ⚖️ aprobados sen avogado (el só revisou as condicións do Anonimizador, versión AGPL do 15/10/2026).
- **Probas en Windows OBRIGATORIAS** (non se poden verificar no Mac: escritura incremental, rexistro propio e migración,
  paquete MSIX sen abrir aínda). Eu preparo a instalación no portátil e comprobo hashes; o usuario fai unha pasada curta:
  abrir; converter un cartafol cun `.zip` sen anonimizar; converter anonimizando; comprobar que se crea o rexistro novo
  e que sae o aviso de migración. Mesma comprobación co Anonimizador despois de quitar o exclusivo do Reductor.

**Conflito asumido (decisión do usuario):** deixa de cumprirse «o motor .md do Anonimizador = o do Reductor» coma un
único código (fase 1b, `markdown_ia.xerar`): quedan dúas copias coa mesma versión inicial, que evolucionan por
separado. Unha corrección de fugas nunha non chega soa á outra.

**Riscos:** migración do rexistro (os códigos deixarán de coincidir entre programas; non perder as correspondencias
de quen xa anonimizou co Reductor); URL da ficha (publicar primeiro no repo novo e cambiar a ficha despois, sen
ligazóns rotas); política e condicións cambian, así que a fase C vai antes de enviar á Store; dúas copias do motor
que poden separarse en calidade.

## Para a seguinte versión: anonimizar os formatos novos do Reductor (decidido 15/11/2026)

Decisión de José Luis: a **1.2.0 sae como está** (as follas, presentacións, `.html` e `.eml`
seguen convertíndose só SEN anonimizar; a ficha, as condicións e a valoración xurídica xa o din).
Traballo apuntado para a versión seguinte, non para esta (**follas feitas** na rama
`claude/exciting-vaughan-4f1da1`, 28/11/2026; quedan presentacións, `.html` e `.eml`):

- **Que**: facer que o motor anonimice `.xlsx/.ods/.csv`, `.pptx/.odp`, `.html` e `.eml`. Hoxe
  `conversor.py` (~167-173) omíteos con `sen_proba_de_fugas` e `formatos.EXTENSIONS_SO_SEN_ANONIMIZAR`
  inclúe todos.
- **Mapa**: `src/anonimizador/formatos/ESCONDITES.md` (columna «que hai que facer»). Entra no `.md`
  e hai que anonimizalo: comentarios e notas de cela, notas do orador, URL de ligazóns http(s)/mailto,
  nomes de follas e diapositivas, cabeceiras de correo (De/Para/Asunto), o `.csv` á parte das follas
  grandes e os nomes de arquivo e cartafol. O que hoxe non se le (metadatos, comentarios con fíos,
  embeddings) debe seguir fóra.
- **Como**: formato a formato (ou por familia: follas / presentacións / web+correo), cada un cos seus
  tests de fugas (datos inventados en cada escondite -> ningún no `.md` nin no `.csv`). Un formato
  só sae de `EXTENSIONS_SO_SEN_ANONIMIZAR` cando os seus tests pasan.
- **Sesións**: Opus / esforzo alto (risco de fugas), unha por familia, en rama propia desde `main`.
- **Ao publicalo cambian**: `docs/store/ficha-store-conversor.md` (es ~76, gl ~148: «só se convirten
  sen anonimizar»), a diferenza B das condicións do Reductor, a sección 4.1 da valoración xurídica
  (`~/Documents/anonimizador-xuridico/VALORACION-JURIDICA-20261115.md`), e unha **valoración xurídica
  nova** antes de enviar á Store.

## Escritura incremental do Reductor (rama `escritura-incremental`, 15/11/2026)

Motivo: no portátil de probas un lote longo (.zip e centos de folios) non gardou nada porque os `.md` se
escribían todos ao final (`conversor._converter`); un fallo tardío deixou a carpeta de saída baleira.

Deseño (sen tocar detectores, `markdown_ia` nin o texto anonimizado):
1. Cada documento escríbese en canto se converte (con e sen anonimizar); un documento roto, ou que non se pode
   escribir (`erro_escritura`), vai a `omitidos`/`erros` e o lote segue; tres erros de escritura seguidos páranlo.
   Escritura atómica: primeiro todos os `.tmp` (tamén as partes) e despois `os.replace`, con reintentos en Windows e
   escritura directa como último recurso; o `.tmp` non queda nunca. Un fallo a metade non borra partes anteriores.
2. Destino por documento (`usadas`, `usados_csv`, `-2`, `_colocar_csv`, partes), no mesmo orde ca antes; o nome e o
   cartafol de cada documento fíxanse ao anonimizalo. Un `.csv` á parte non queda se o seu `.md` non se garda.
3. Anonimizando, o nome do `.zip` (cartafol `-md` ou `.md` único) e o dun cartafol co `.md` único anonimízanse AO
   PECHAR, con `nome_ficheiro_anonimizado` sen persoas, coma antes (facelo antes rexistraba a persoa do nome antes
   do documento que a nomeaba: outro código e un «posible homónimo» falso). Ata pechar, o `.parcial` e o cartafol
   `-md` levan un nome neutro `conversion-en-curso-<data>` (`NOME_PROVISIONAL`); ao pechar renoméanse (ou, se o
   final xa existe, fúndense sen perder ficheiros alleos). Os nomes de cada documento e dos seus cartafoles non cambian.
4. `un_so_md`: as seccións engádense a `<nome>.md.parcial` (sen índice, `conversión: incompleta`); ao rematar
   constrúese `<nome>.md` e bórrase o `.parcial`. Se o lote para (cancelar, erro), o convertido vai a
   `<nome>.incompleto.md` (`conversión: incompleta`): o nome de sempre só o leva unha conversión completa e unha
   anterior non se pisa. Se o proceso morre (kill, apagado), queda só o `.parcial`. Se falla o peche dun lote
   rematado, queda o `.parcial` (non se marca incompleto); se só falla borrar o `.parcial`, o lote remata ben.
5. `Cancelado` e calquera excepción levan `resultado_parcial`; a pantalla suma o gardado ao resumo e mantén «Revisar».
6. Modo manual: igual; cada documento escríbese ao devolver `revisar`. `substituir_revisado` reescribe os `.md` xa
   escritos, quita `posibles_fugas`, escribe o novo antes de borrar o vello e, se falla, o documento queda coma estaba.

Estado: FEITO na rama `escritura-incremental` (sen mergear en `motor-md-unico`; decide o usuario). Revisión
independente aplicada (1 nome do .zip, 2 incompleto, 3 Windows, 4 partes, 5 peche, 7 .csv). Suite completa: 1239 tests
OK (1 omitido). `tests/test_escritura_incremental.py`: 52 tests.
- Non feito: a cabeceira do `.parcial` non leva o total de `posibles_fugas` (cada sección leva o seu; o total
  obrigaría a reescribir o ficheiro en cada documento, e o `.parcial` non é un produto final).
- Sen probar en Windows nin na xanela real (pywebview): reintentos de `os.replace`, renomeado do cartafol `-md` con
  ficheiros abertos (se non se pode, as saídas quedan no provisional, coas rutas reais no resumo).
- Riscos menores: un `.csv` á parte que substituíra outro do mesmo nome e despois se retira (fallou o seu `.md`) non
  recupera o anterior; nun cartafol sen `.md` único xa non se anonimiza o nome da carpeta de entrada (non se usaba);
  cada documento dunha carpeta anonimiza o seu cartafol cos seus códigos (xa era así). Manual e fichas non din aínda
  «cada .md gárdase ao converterse».

## Anonimizador: `.zip` dentro dun cartafol (rama `anon-zip-en-carpetas`, 15/11/2026, feito sen probar en Windows)

Deseño (o cartafol procesábase sen os `.zip`; e a xanela tampouco abría un `.zip` dado directamente: só a CLI):
- Un `.zip` (directo ou dentro do cartafol) sae coma `<nome anonimizado>.anonimizado.zip` onde saen os demais ficheiros, coa mesma estrutura de subcartafoles e a copia `.md` de cada documento se está activada. Tamén en modo «revisar»: un zip non ten revisión documento a documento, así que se anonimiza en automático e a pantalla dio.
- Dúas fases: (1) no seu sitio da orde do cartafol anonimízase o CONTIDO de cada documento do zip a un temporal; (2) ao rematar o lote (tamén se se cancela) ponse nome ás entradas, aos cartafoles internos e ao propio zip, coas persoas de todos os documentos dese zip, e escríbese o zip de saída. Así un nome no nome do zip ou dun cartafol interno nunca crea antes un código no rexistro: os códigos e o aviso de posible homónimo dos documentos saen igual ca sen o zip.
- Seguridade coma no Reductor (código propio en `pipeline.py`, sen importar `conversor.py`): rutas sen `..`/raíz/unidade; 2 GiB descomprimidos por lote como máximo (cabeceiras e conta real ao descomprimir: zip bomb); `.zip` dentro de `.zip` non se abre; zip con contrasinal, danado ou demasiado grande omítese enteiro, listado, sen escribir nada e sen parar o lote; `__MACOSX`/`._*` omitidos; nomes repetidos tras anonimizar levan contador.
- O que non se pode analizar nunca entra no zip de saída: a pantalla de resultado e a CLI listan, por zip, os omitidos co motivo. Un `.anonimizado.zip` anterior non se volve procesar.
- Mesmo rexistro para cartafol e zips (os códigos dunha persoa con DNI coinciden).

Feito (commits na rama `anon-zip-en-carpetas`, sen mergear en `motor-md-unico`):
- Código: `pipeline.preparar_zip`/`gardar_zip_preparado` (e `anonimizar_zip` coma as dúas seguidas), `web._ZipsDoLote` (barra de progreso e `/procesar`, modos automático e revisar), CLI con motivos, explorador marca os `.zip` coma soportados. Plantilla nova `templates/_zip.html`; textos `zip.*` en `es.json`/`gl.json`.
- Escritura: o `.anonimizado.zip` vai a un temporal neutro (`.anonimizando-*.zip.tmp`) e só substitúe ao rematar (reintentos por PermissionError); se falla, bórrase o temporal e un zip anterior non se pisa. A CLI calcula o nome final antes de escribir (sen provisional co nome real).
- Revisión independente (15/11, tarde), arranxados con test que fallaba antes: M1 (entradas repetidas no zip perdían o informe e o aviso de fugas: `documentos` por entrada), M2 (CLI con `--saida` igual á entrada substituía o orixinal, tamén con documentos soltos: agora erro 2), B1 (`C:nota.txt`, `a:b`, `<>"|?*` e punto/espazo final saneados; cada entrada escríbese cun ZipInfo propio), B4 (extracción dun orixinal a vez tras comprobar o zip sen escribir; temporais con prefixo e PID; limpeza de órfos), B3 (test do límite axustado), B5 (sen «0 documentos procesados») e B6 (a barra amosa cada zip ao escribilo). Tests novos tamén para «revisar» e zip directo polo traballo en segundo plano.
- Defecto real en Windows (proba no portátil coa versión 1630440, 15/11): un zip cun PDF («Justificante presentacion demanda») fallaba enteiro con `PermissionError: [WinError 32] ... documento.pdf` ao borrar o orixinal extraído (PyMuPDF tíñao aberto). Arranxado (55009f9 + 90f4f83): o PDF pécase, o borrado vai con reintentos e nunca lanza, e se o cartafol temporal non se pode borrar a pantalla e a CLI avisan con onde está e o zip vale; o seguinte zip bórrao (tamén no mesmo proceso). PENDENTE: volver probalo no portátil.
- Suite completa: 1223 tests OK (1 omitido), en Mac.
- Tests: `tests/test_zip_en_cartafol.py` (38: nada sen anonimizar en nomes, cartafoles, contido, metadatos docx/pdf e copias .md; `__MACOSX`; danado, CRC mal, contrasinal; zip dentro de zip; `..`/raíz/unidade; límite compartido e cabeceira mentirosa; nome do zip cunha persoa que aparece despois → mesmo texto e mesmos avisos ca sen o zip; `.anonimizado.zip` non se reprocesa; modo revisar; zip directo na xanela; cancelar; erro ao escribir sen pisar o anterior; PermissionError ao substituír e ao borrar o temporal; persoa no 2.º documento do zip (k>1); CLI). Os dous de orde fallan co código antigo / pechando o zip xusto despois do seu contido (comprobado).
- Textos: ficha 1.1.2 (es e gl) e manual (gl e es, sección 12 e explorador), PDF do manual rexenerados.

Queda:
- PROBAR NO PORTÁTIL WINDOWS e na xanela real (pywebview): cartafol con 2 `.zip` e PDF soltos, en automático e en revisar; un `.zip` directo; ver a pantalla de resultado. Nada disto está probado en Windows.
- Decidir co usuario: en modo «revisar» o zip anonimízase en automático (non hai revisión documento a documento dun zip); alternativa: omitilo nese modo.
- Limitación previa do motor (non nova): nun nome de cartafol «Cliente Xosé Carballo Portela» detecta a persoa con «Cliente» incluído e dálle código propio (sen fuga).
- Temporais (B4): se o programa morre a medias (pechar a xanela), no temporal do sistema queda como moito UN orixinal do zip (o que se procesaba, nome neutro) e os anonimizados á espera dos nomes; na saída, un `.anonimizando-<pid>-*.zip.tmp` (xa anonimizado). Bórranse ao empezar o seguinte zip noutra execución (só os propios, co PID dun proceso morto). NON cobre: se o programa non volve arrancar, quedan ata que Windows limpe o temporal. Valorar se a política de privacidade o debe dicir. A rama de Windows de `_proceso_vivo` (ctypes) está sen probar.
- B2, comportamento coñecido (decisión: mantense a lóxica A17): unha persoa do nome do zip que só aparece nun documento SOLTO do cartafol (non dentro do zip) recibe no nome do zip un código novo distinto do do documento solto, e queda unha segunda entrada no rexistro (pode dar avisos de homónimo en lotes posteriores). Igual ca co nome dun documento solto.
- B7: os tracebacks de documentos que fallan van ao `anonimizador.log` (texto plano); os vistos levan rutas temporais neutras, pero un PermissionError ao escribir leva a ruta de saída (cartafol real + nome xa anonimizado), coma cos documentos soltos.
- Non tratado: nomes reservados de Windows (`CON`, `NUL`...) dentro do zip (non é fuga: só fallaría ao descomprimir en Windows).

## Progreso e rendemento da fase final (rama `progreso-fase-final`, 15-16/11/2026)

Caso real (Windows, 4 núcleos): PDF de 351 páxinas anonimizado, ~11 min (4-5 min despois do contador de páxinas, sen
indicador); perfil real do usuario (847 s con perfilador): copia_md/`find_tables` 32 %, lectura e OCR 37 %, NER 26 %.

Feito (un commit por cambio; cada optimización con test de equivalencia coa versión anterior e saídas de referencia
byte a byte idénticas no Anonimizador, incluída a súa copia .md, e no Reductor; mesmos códigos de persoa):
- Indicador (`etapas.py`, `converter(progreso_etapa=...)`): pantalla (es/gl) e CLI (stderr) din a etapa despois das
  páxinas: detectar (avance por anacos), axustar, agrupar (avance por mención), codigos, riscos, markdown, gardar.
- `resolution._emparellar`: distancia antes da busca do ANEXO (era cúbico).
- `copia_md`: non chama a `find_tables` en páxinas sen `get_drawings()` (coa estratexia «lines» non pode haber
  táboa); só con PyMuPDF 1.26/1.28 (lido o código; os paquetes levan 1.26.0) e sen `pymupdf.layout`.
- `ner._detectar`: `doc.text`/`doc.ents` unha vez por doc (spaCy reconstrúeos en cada acceso; era cuadrático).
- CLI (`consola.saida_utf8`, en `cli_conversor` e `cli`): stdout/stderr en UTF-8 con `errors=replace` (en Windows, con
  saída redirixida en cp1252, «⚠» facía saír cun erro despois de escribir o .md).

Medicións (Mac, PDF sintéticos con texto inventado, anonimizando, s):

| documento | NER | `resolution.agrupar` | copia_md | total: inicio → agora |
|---|---|---|---|---|
| escrito 50 páx.  | 37 → 7    | ~51 → 0,1  | 3 → 0,03 | 104 → 17 |
| escrito 100 páx. | 102 → 16  | ~416 → 0,3 | 6 → 0,05 | 557 → 35 |
| táboas 100 páx. (filetes e táboas) | 104 → 14 | 0,8 | 4,3 → 2,4 | 123 → 32 |

- Sen tocar (só documentado): o OCR (Tesseract, proceso aparte) e a lectura de PyMuPDF; `find_tables` de
  `taboas_pdf` na lectura (camiño de detección; só nas páxinas con pista de cabeceira); `mosaic.analizar` (~linear,
  7-11 s/100 páx.); spaCy (linear).
- Planos: sen texto vectorizado, A1 = A4. Con rótulos vectorizados, o OCR das zonas de trazos densos a 300 ppp crece
  coa área (A4 2,5 s/páx. e ~315 MB; A1 8,6 s/páx. e ~1 GB); vai na lectura. Un tope de ppp cambiaría o texto lido: non se
  puxo. Paralelizar o OCR (pool de procesos): non; risco alto en Windows (spawn, pythonw, MSIX) e non é o que pesa despois.
- Sen probar en Windows nin na xanela real: tempos do Mac; no PDF real o aforro de copia_md depende de cantas páxinas
  non teñen ningún debuxo (filetes e logotipos vectoriais contan coma debuxo).
- Tests novos: `test_progreso_etapas`, `test_resolucion_emparellar`, `test_copia_md_sen_debuxos`, `test_ner_texto_do_doc`,
  `test_consola`. Suite completa (16/11/2026): 1264 tests OK (1 omitido), en 6 min (antes ~24 min: a propia suite
  vaise máis rápida co NER).

## Ramas vivas

- `follas-csv-aparte`: traballo en curso.
- `instalador-mac-1.1.0`, `instalador-mac-1.1.1`: instaladores de Mac do Anonimizador.

## Onde está o arquivo

O historial de decisións e medicións de 09–10/2026 e os datos reais viven nun repositorio privado
(non público). Para consultalo, contactar co titular.

## INVARIANTE: onde vive o rexistro cifrado (fixado o 16/11/2026) — MOI IMPORTANTE
O rexistro de correspondencias (código ↔ nome real) vive **sempre** en `Documentos\Anonimizador\datos_rexistro`, na Store e no instalador clásico (o lanzador clásico usa agora
`anonimizador.arranque_windows`, a mesma entrada ca a Store). As actualizacións e desinstalacións **non o moven nin o borran**: o desinstalador clásico non toca Documentos e só pregunta polos datos
ANTIGOS de `%LOCALAPPDATA%\Anonimizador`; a Store non borra Documentos. Se o rexistro cambia de sitio, as persoas reciben códigos distintos e non se pode reverter nin manter a coherencia.
Protexido por `tests/test_rexistro_ubicacion_estable.py` (nome do cartafol, lanzador clásico, entrada MSIX, desinstalador) e un comentario en `arranque_windows.py`.
Se algún día cambia (fase B: rexistro propio do Reductor) fágase con migración que COPIE (nunca mova) e aviso, e cámbiense eses tests deliberadamente no mesmo commit. Caso real que o motivou: o `.exe` clásico
traballaba en `%LOCALAPPDATA%\Anonimizador` (rexistro distinto, `PERSONA_000001` de novo) mentres a Store usaba Documentos.

## Regra de ouro

Non engadir nunca ao repositorio datos reais (nomes, DNI, expedientes). Ver `docs/estudios/` e `medicion/README.md`.

## Probas en Windows (portátil Windows 11, 15/11/2026) — resultados

Feitas polo usuario co meu apoio por SSH (só lectura e copia de ficheiros comprobada con hash):
- **Reductor 1.2.0 (instalación clásica, sen escritura incremental), RT7**: 2 `.zip` + 6 PDF, automático e anonimizando: 12 `.md`,
  carpetas `<zip>-md`, nomes anonimizados; o PDF que daba WinError 32 (`Justificante presentacion demanda`) convértese. Arranxo
  de `temporales.py` CONFIRMADO en Windows.
- **Anonimizador 1.1.2, carpeta con PDF**: explorador (atallos Escritorio/Documentos a `D:`) ben; 6 PDF anonimizados + 6 `.md`
  co mesmo motor (tamaños case iguais aos do Reductor); códigos de persoa coincidentes co Reductor. Os `.zip` dentro da carpeta
  ignoráronse (entón non se abrían: ver a rama `anon-zip-en-carpetas`).
- **Reductor con escritura incremental (rama `escritura-incremental`, HEAD 7d29f6a), RT8**: os `.md` aparecen un a un; cancelar
  conserva o feito e a xanela final mantén os pendentes de «Revisar»; execución completa con 3 `.zip` (15 `.md`, 0 `.tmp`/`.parcial`);
  `posibles_fugas: N` na cabeceira. Sen fugas reseñables segundo o usuario; os avisos de persoa posible homónima son esperables
  por traballar repetidamente cos mesmos documentos (rexistro compartido con persoas de execucións anteriores).
- Lentitude medida: PDF de 351 páxinas ~11 min (fase posterior ao OCR ~4-5 min); planos (22 páxinas) varios minutos cada un.
  Rama `progreso-fase-final` (indicador de progreso + optimización de `resolution._emparellar`) en curso.
- **Reductor con escritura incremental + correccións da revisión (rama `escritura-incremental`, HEAD 7d29f6a; xa unida en `motor-md-unico`)**:
  - RT9 (`.md` único, anonimizando): `.parcial` durante o traballo, `RT9.anonimizado.md` ao lado da carpeta (non dentro), 6 arquivos,
    `posibles_fugas: 16` (suma das seccións), sen `.parcial` ao rematar.
  - RT9 cancelado co `.md` único: sae `RT9.incompleto.anonimizado.md` (`conversión: incompleta`, 2 arquivos) SEN pisar o completo anterior.
  - `.md` bloqueado (CLI no portátil, sen anonimizar, ficheiro aberto en exclusiva): os outros documentos gárdanse, o bloqueado sae como
    «convertido, pero non se puido gardar o .md» co PermissionError, queda intacto e non hai `.tmp`/`.parcial` orfos. NON probado co bloqueo en modo anonimizado.
  - Rastro do usuario/meu no portátil a limpar ao final: RT7, RT8, RT9, AN3 (Escritorio), `C:\Users\Public\Documents\prueba-final` (copia
    da instalación + RT10), `copia-antes-arreglo-20261115`, `Iniciar-Anonimizador-prueba.vbs`, carpeta de nome estragado «Demanda rǧa…» (10:06).
- **Anonimizador con `.zip` dentro dun cartafol (rama `anon-zip-en-carpetas`, xa unida), probado pola API web real do programa aberto no portátil**:
  - AN4 (código anterior ao arranxo): 4 de 5 ben; `demandapresentada.zip` fallou con `PermissionError WinError 32` ao borrar o PDF temporal
    (mesmo fallo que o do Reductor; o código novo dos zips non usaba `temporales.DirectorioTemporal`). Reproducido illado en AN5.
  - Arranxo (90f4f83) e proba de novo en AN6: **5 de 5**, dous `.anonimizado.zip` ben formados (estrutura e `.md` dentro, comentario baleiro),
    sen `.tmp` en AN6. Os 3 PDF soltos coa copia `.md`; mesmos códigos.
  - NON probado en Windows: modo revisar manual con zips; limpeza ao pechar a xanela a mitad de lote.
- **`progreso-fase-final`** (a944329, sen integrar): medido no portátil co doc real de 351 páxinas: 738 s sen o cambio e 734 s con el,
  `.md` idéntico (SHA-256 igual) → `_emparellar` non acelera ese documento (si o PDF sintético de 100 páxinas: 557→129 s). Perfil cProfile
  do doc real en curso no portátil (prueba-final\perfil.txt) para achar o cuello real.
- **Non probado aínda en Windows**: `progreso-fase-final`, o paquete MSIX, o rexistro propio do Reductor (fase B).

## Suite sobre o resultado integrado (15/11/2026, noite)
`motor-md-unico` fda1f53 (escritura incremental + `.zip` dentro de cartafoles + textos da valoración xurídica): **1277 tests, OK (skipped=1)**, 24 min.
Probado en Windows: ver «Probas en Windows» (AN6: `.zip` en cartafol 5/5; RT8/RT9 escritura incremental). `progreso-fase-final` (a944329) NON integrada.

## Perfil real del doc de 351 páxinas en Windows (16/11/2026, cProfile, anonimizando, prueba-prog = progreso-fase-final a944329)
859 s con profiler (734 s sen el). Reparto acumulado: **copia_md (crear o .md) ~278 s (32 %)**, case todo `pymupdf find_tables` (351 páxinas, 0,77 s/páx); lectura de páxinas ~315 s (37 %) con OCR Tesseract 146 s (384 chamadas);
**NER `_detectar` 227 s (26 %)**, 84,6 s de tempo propio + spaCy 60 s. `resolution._emparellar` xa non pesa. Pedido á sesión de rendemento (Opus): propoñer arranxos SÓ se son seguros (saída idéntica byte a byte,
sen cambiar detección): reutilizar/saltar `find_tables`, o bucle propio de `ner._detectar`; o demais documentar. Fallo atopado: a CLI do Reductor rebenta en consolas cp1252 de Windows ao imprimir «⚠» (`cli_conversor.py:123`,
despois de escribir o .md); arranxo pedido (stdout/stderr a utf-8 con errors=replace) con test. Non integrado nada.

## Medición final de `progreso-fase-final` (ac49dc9) co doc real de 351 páxinas en Windows (16/11/2026)
Anonimizando, mesmo PDF e mesma máquina: **483 s** (antes 738 s: −35 %). `.md` de 22960 liñas **idéntico ao anterior agás a data da cabeceira** (liña 7, `convertido: 2026-11-15` → `2026-11-16`); 121 persoas (48 marcadas), igual.
O hash SHA-256 difire só por esa data. Probado só neste documento; a suite do Mac (1264 OK) e os tests de equivalencia da rama cubren o resto. Rama NON integrada (decide o usuario).

## Suite sobre motor-md-unico con progreso-fase-final integrado (16/11/2026)
`motor-md-unico` 442b29c (escritura incremental + `.zip` en cartafoles + progreso-fase-final): **1302 tests, OK (skipped=1)**, 6 min. Conflicto resolto en `cli.py` (imports: `consola, copia_md, idioma` + `ZipRexeitado, gardar_zip_preparado, preparar_zip`).
Pendente en Windows: reprobar co código integrado (copia en prueba-prog xa leva progreso a44329+4 commits; prueba-zip leva a rama .zip). Fase B e decisións do usuario seguen abertas (ver RETOMA-20261115.md).

## Probas do .exe clásico co aviso (16/11/2026, tarde)
- Suite completa tras o aviso de dous rexistros: **1315 OK** (1 omitida). `.exe` reconstruído (`Anonimizador-Xuridico-Instalador-20261116-de262bb.exe`, sha256 e1ea7125…da83d), copiado ao portátil con hash igual e instalado en silencio.
- No portátil: o lanzador usa `anonimizador.arranque_windows`; a pantalla inicial mostra o aviso «dous rexistros cifrados distintos» (hai un rexistro de proba en `%LOCALAPPDATA%\Anonimizador`) e crea o ficheiro de aviso en Documentos. Captura para o manual: `~/Documents/anonimizador-xuridico/capturas-manual/`.
- Pendente: comparar os `posibles_fugas` do Reductor co Anonimizador (copia a `.md`) sobre os mesmos documentos (petición do usuario; só se comparaban tamaños e códigos).

## Comparación de `posibles_fugas` Reductor vs Anonimizador (16/11/2026, portátil Windows)
5 PDF pequenos (>30 KB) do Escritorio real (copiados; nada tocado), mesma máquina, rexistros de proba novos, borrados despois.
| doc | Reductor `posibles_fugas` | Anonimizador (resultado web, risco alto) | códigos de persoa (R / A) | tamaño .md R / A |
|---|---|---|---|---|
| 01 | 1 | 1 | 11 / 11 | 3984 / 3840 |
| 02 | 0 (sen liña) | 0 | 4 / 4 | 3084 / 2959 |
| 03 | 1 | 1 | 7 / 7 | 18255 / 18111 |
| 04 | 2 | 2 | 7 / 7 | 14422 / 14278 |
| 05 | 1 | 1 | 10 / 10 | 4038 / 3894 |
Coinciden os avisos (total 5), os códigos e o corpo. **Diferenza: o `.md` da copia do Anonimizador NON leva cabeceira** (nin `posibles_fugas`, nin `paginas`, nin `anonimizado`): 144 bytes menos en 4 de 5 docs (e 125 no doc02); `copia_md.xerar` só devolve o corpo e a cabeceira (`conversor._cabeceira`) escríbena só o Reductor.
O aviso de fugas do Anonimizador vive só na páxina de resultado (`n_risco_alto`), así que quen lea o `.md` solto non o ve. Non é un fallo de detección; si unha laguna de deseño: se se quere paridade, engadir cabeceira ou liña `posibles_fugas` á copia (decide o usuario; non tocado).
Detalle: a CLI do Reductor lanzada á man (fóra do lanzador) non atopa Tesseract (`TesseractNonInstalado`) se non se fixan `PATH` e `TESSDATA_PREFIX`; o lanzador real xa o fai. Tempos: Reductor 28 s, Anonimizador 45 s.

## Para a seguinte versión (1.1.3): `posibles_fugas` na copia `.md` do Anonimizador
- Decisión do usuario (16/11/2026): déixase para a seguinte versión; non se toca código agora.
- Que falta: a copia `.md` do Anonimizador (`copia_md.escribir`, `markdown_ia.copia_do_anonimizador`) non leva cabeceira nin a liña `posibles_fugas: N`; o aviso só sae na páxina de resultado (`n_risco_alto` en `web.py`). O Reductor si a leva (`conversor._cabeceira`, `_liña_fugas`).
- Proposta: engadir só a liña `posibles_fugas: N` (cando N > 0) á copia, co mesmo texto do Reductor; non cambia a detección. Ir co resto de cambios da 1.1.3, sen versión propia.

## DECISIÓN (16/11/2026): publicar xa e deixar a Fase B para unha nova versión
- O usuario decide publicar xa: Anonimizador 1.1.2 e Reductor 1.2.0 (MSIX das etiquetas `msix-v1.1.2` e `msix-conversor-v1.2.0`, en `~/Documents/anonimizador-xuridico/msix-20261116/*/store/`; os sobe o usuario ao Partner Center).
- A **Fase B** (repo `jllfontan-bot/reductor-de-tokens` con historial limpo e rexistro cifrado propio; ~5-6 h, brief en `~/Documents/anonimizador-xuridico/FASE-B-brief.md`) vai nunha versión posterior. Ata entón o Reductor 1.2.0 comparte repositorio e rexistro co Anonimizador (o usuario aceptouno ao decidir publicar).
- Os MSIX NON levan os commits posteriores a `6a09af6` (lanzador clásico, aviso de dous rexistros, nota ESTADO): isto só afecta ao `.exe` clásico e á seguinte versión.
- Para a seguinte versión: Fase B; anonimizar xlsx/pptx/html/eml; `posibles_fugas` na copia `.md` do Anonimizador; modo revisión manual con zips; peche de xanela a metade de lote.

## Cierre da sesión (16/11/2026, tarde)
- Rama `motor-md-unico` subida a `origin` (sen merge a `main`; `main` e etiquetas `msix-*` seguen en 6a09af6). Recomendado: merge a `main` ao pechar a actualización de Joinup ou ao preparar a 1.1.3.
- Joinup: as tres solucións (Reductor, Anonimizador, conector BOE) están validadas dende o 03/11/2026; hai que ACTUALIZAR as dúas primeiras. Sesión «Proyectos validados en portal» (local_6bccb267-50d0-47c7-bd2f-3e43572d50f9) ten os datos (versións 1.1.2/1.2.0, repo, fichas en `docs/store/`, capturas, licenza dobre EUPL-1.2 OU AGPL-3.0); amosará cada cambio ao usuario antes de gardar. Falta a data de publicación na Store e, se Joinup o pide, texto en inglés.
- Pendente: subir MSIX ao Partner Center (usuario), Fase B, mellora 1.1.3 (`posibles_fugas` na copia `.md`), limpeza do portátil (só rastros propios, con permiso).

## Store: Anonimizador 1.1.2 enviado a certificación (16/11/2026, tarde)
- Submission 5 (9PK1J429MNN5): paquete `Anonimizador-juridico-1.1.2.0-x64.msix` (o 1.1.1.0 quitado do borrador), novidades 1.1.2 en es-ES e gl-ES, enviado polo usuario; estado «In certification / Pre-processing». Aviso `runFullTrust` (restricted capability), sen erro.
- A Store segue a servir o Submission 4 (31/10/2026) ata pasar a certificación (horas a 3 días hábiles).
- Pendente: Reductor 1.2.0 (9NMM4DRL6FCC, `Conversor-archivos-IA-1.2.0.0-x64.msix`) e, cando se publiquen, a data para Joinup.

## Store: Reductor 1.2.0 en borrador e Anonimizador 1.1.2 reaberto (16/11/2026, noite)
- Reductor (9NMM4DRL6FCC), envío 3 en borrador: MSIX 1.2.0.0 validado (1.1.0.0 quitado), novidades 1.2.0 e as 7 capturas novas en es e gl (comprobadas por hash contra `store-reductor-1.2.0/capturas`), pés de foto conservados. Palabras clave do es-ES baleiras (non tocado; revisar). Aínda NON enviado a certificación: decide o usuario.
- Anonimizador (9PK1J429MNN5): a certificación do envío 5 cancelouse co OK do usuario (estaba en «Certification»). Motivo: a ficha da Store tiña a captura 01 vella (sen a copia .md) e as capturas 2-6 do es-ES eran as de galego. Substituídas as 6 de es-ES e as 6 de gl-ES polas de `store-anonimizador-1.1.2/capturas` (comprobadas por hash) e escritos os pés (es e gl) porque se perderon ao substituír. Envío 5 en borrador e gardado; hai que reenviar a certificación (usuario).
- Pendente: o usuario envía os dous a certificación; despois, data de publicación para Joinup e merge a `main`.

## Store: ambos enviados a certificación (16/11/2026, noite)
- Anonimizador 1.1.2 (9PK1J429MNN5), envío 5 reenviado con capturas e pés corrixidos: «In certification / Pre-processing». Reductor 1.2.0 (9NMM4DRL6FCC), envío 3: «In certification» (enviado polo usuario antes).
- A Store segue a servir os envíos anteriores (4 e 2) ata pasar a certificación (horas a 3 días hábiles).
- Pendente: cando se publiquen, pasar a data a Joinup (sesión «Proyectos validados en portal») e merge a `main`; palabras clave do es-ES do Reductor baleiras (revisar na seguinte versión).

## 1.1.3: fuga nas notas ao pé dos `.docx` (rama `claude/fuga-notas-docx-a41547`, dende `main` 0ae0cec, 27/11/2026)
Achado (cun `.docx` sintético): unha nota ao pé cun nome e DNI quedou INTACTA en `word/footnotes.xml`; nin a revisión
(`risco_residual`) nin a copia `.md` a viron, e a chamada `w:footnoteReference` desapareceu do corpo. Afecta á 1.1.2
publicada (`msix-v1.1.2`). Causa da chamada perdida: ao reescribir cada run, `CT_R.text = …` (python-docx) borra todo
o que non é texto (chamadas a notas, cadros de texto, debuxos, campos).
Plan (Modelo: Opus · Esfuerzo: alto; unha sesión):
1. Tests que fallan agora (datos inventados): notas ao pé e finais, cadros de texto VML e DrawingML, `.docx` e `.odt`.
2. Ler e anonimizar esas partes; conservar a chamada; incluílas na copia `.md`; revisión e reescritura aliñadas.
3. O que non se poida tratar con seguridade bórrase ou avísase; nunca queda intacto sen aviso.
4. Inventario doutras partes con texto do `.docx`/`.odt`: corrixir as fugas claras e listar o resto aquí.
5. Efecto no Reductor (`conversor.py`, `copia_md.py`).
Feito cando: tests novos e suite completa OK, este apartado actualizado e commit local. Sen push, sen etiquetas, sen subir `VERSION`.
Feito (27/11/2026, `lectura.py`, `pipeline.py`, `copia_md.py`; tests en `tests/test_fugas_notas_cadros.py`, 15, fallaban antes):
- `.docx`: notas ao pé e finais lense, anonimízanse e van á copia `.md` (apartado «notas ao pé, notas finais e cadros
  de texto»); consérvanse a chamada e a marca. Cadros de texto VML e DrawingML: lense e anonimízanse; quítase a
  copia VML (`mc:Fallback`) que leva texto. Reescribir un run xa non borra o que non é texto (antes perdíanse chamadas
  a notas, cadros, IMAXES no mesmo parágrafo ca un nome, campos e saltos de páxina).
- `.docx`, outras fugas corrixidas: controis de contido (`w:sdt`, en liña e de bloque) e `smartTag`/`customXml`
  desenvólvense (antes o seu texto non se lía e quedaba intacto); campos con instrución non segura (`HYPERLINK
  "mailto:…"`, `AUTHOR`, `MERGEFIELD`, formularios…) quedan só co resultado, que se anonimiza (`PAGE`, `REF`, `TOC`,
  ligazóns internas… seguen sendo campo); quítanse `people.xml`, glosario, datos XML personalizados e miniatura;
  baléiranse `docProps/custom.xml`, o título en `app.xml` (`TitlesOfParts`) e o texto alternativo (`descr`, `title`);
  quítanse de `settings.xml` as variables do documento, o modelo adxunto (ruta co usuario) e a combinación de correspondencia.
- `.odt`: a nota e o cadro de texto xa non se len dúas veces nin se converten en texto solto ao reescribir (antes
  tamén se borraban as imaxes dun parágrafo con cambios); baléiranse os autores de cambios rexistrados
  (`dc:creator` fóra das anotacións), os destinos `mailto:`, `svg:title`/`svg:desc` e quítase a miniatura.
- Reductor: mesmo motor; as notas e cadros entran no `.md` nos dous modos (anonimizando, anonimizadas).
- Suite completa (27/11/2026, `.venv` do repo público; o da carpeta privada non ten `bs4`): 1336 tests OK (1 omitido), 6 min.
- Comprobado en LibreOffice (conversión a HTML): as saídas abren, coas notas, a súa chamada e os cadros. Sen probar en Word.
Decisión do usuario (27/11/2026), feito na mesma rama:
- Obxectos OLE e controis ActiveX do `.docx`: quítase o ficheiro incrustado (`word/embeddings`) e queda a súa imaxe,
  que pasa polo detector de QR e códigos de barras (PNG/JPEG; unha vista previa EMF/WMF non se analiza).
- Gráficos e SmartArt do `.docx` e obxectos incrustados do `.odt` (`Object N/`): non se borran; avísase na revisión
  e no resumo coma posible fuga (`risco_residual`, tipo `contido_non_anonimizado`, confianza alta). No Reductor non
  conta (o seu `.md` non leva ese contido). Pendente para outra versión: ler e anonimizar o seu texto.
Pendente (inventario, NON corrixido; sen aviso hoxe):
- `.docx`: nomes de marcadores (`w:bookmarkStart w:name`), nomes de imaxes/formas (`wp:docPr name`), ecuacións
  (`m:t`), texto fonético (`w:ruby`), símbolos (`w:sym`).
- `.odt`: valores de variables e campos de usuario
  (`office:string-value`), nomes de marcadores, seccións, táboas e marcos, `settings.xml`.
- Os dous: OCR das imaxes (só se redactan QR e códigos de barras). Os controis de contido pérdense ao desenvolvelos.
- `VERSION` segue en 1.1.2: subir a 1.1.3, notas da versión e paquete, cando o decida o usuario.

## Anonimizador: `.csv` e `.xlsx` conservan o formato (rama `claude/musing-gauss-b6bd22`, 27/11/2026)
- Erro: un `.csv` saía coma `.anonimizado.txt` (entraba polo `read_text` de texto plano; cun `.csv` en cp1252, erro) e un `.xlsx` daba `UnicodeDecodeError`. Non estaban en `FORMATOS_CON_ESTRUTURA` nin tiñan lector propio. Ademais, nun `.csv` con columnas «Primer apellido | Nombre» os nomes quedaban á vista.
- Feito: módulo novo `follas_anonimizadas.py` (sen NER). Cada cela é un tramo do texto (fila = liña, celas separadas por tabulador); as substitucións pártense por cela; as columnas con cabeceira de dato persoal van ao NER coma nas táboas dos PDF (`celas_datos_persoais`).
  - `.csv` -> `.anonimizado.csv`: mesmo delimitador, fin de liña e codificación, mesmas filas e columnas.
  - `.xlsx` -> `.anonimizado.xlsx` reconstruído desde cero (lista branca): valores, estilos, follas agochadas (co nome anonimizado), filas/columnas agochadas, celas combinadas e comentarios sen autor; borra metadatos, `threadedComments`/`persons`, nomes definidos, gráficos, imaxes, ligazóns, validacións, formato condicional, filtros, cabeceiras/pés e ligazóns externas. Fórmulas: só quedan as que non levan texto literal nin outras follas/libros/nomes; as demais, co valor gardado anonimizado; `CELL`/`INFO`, baleiras. Detalle en `formatos/ESCONDITES.md`.
  - Tamén en cartafoles (`pipeline.EXTENSIONS_ANONIMIZABLES`), dentro de `.zip`, na web (automático e revisión) e na copia `.md` (táboa).
  - `ner._CELAS_NON_NOME`: «Total», «Subtotal»... xa non se toman por nomes nunha columna «Nombre».
  - `pipeline._clamp_substitucions_a_limites` busca con `bisect` (antes percorría todos os límites por substitución).
- Non cambia: o Reductor segue lendo `.csv`/`.xlsx` con `formatos.follas` e, anonimizando, omíteos (`sen_proba_de_fugas`). `.ods` segue sen anonimizarse.
- Probas: `tests/test_fugas_follas.py` (14; buscan os datos inventados en todo o paquete de saída). Fallan en `main`.
- Para a seguinte versión: (1) recoñecer rutas con usuario (`C:\Users\AnaPena\...`) en calquera texto (o NER non as ve; nas follas só se evitou en `CELL`/`INFO`); (2) o Reductor anonimizando `.csv`/`.xlsx` con este módulo; (3) `.ods`; (4) un aviso na pantalla do que se borrou do `.xlsx` (hoxe bórrase sen aviso). Un `.csv` de 3.000 filas tarda ~40 s, case todo en `resolution` e spaCy (motor común). **Os catro, feitos na sección seguinte.**
- Sen subir `VERSION`, sen push nin etiquetas.

## Follas de cálculo: rutas con usuario, Reductor anonimizando, `.ods` e avisos (rama `claude/exciting-vaughan-4f1da1`, 28/11/2026)
Parte de `claude/musing-gauss-b6bd22` (4728857) e lévaa dentro: fusionar esta no seu lugar. Catro commits, un por punto.
- **Rutas co usuario do equipo** (motor común): recoñecedor novo `USUARIO` en `recognizers` (`_RUTA_USUARIO`) para `C:\Users\<u>\`, `C:\Documents and Settings\<u>`, `C:\Usuarios\<u>`, `file:///C:/Users/<u>/`, `/Users/<u>/`, `/home/<u>/` e `\\servidor\usuarios|users|home|perfiles\<u>` (tamén `smb://`). Tápase só o segmento do usuario (`[USUARIO]`), en calquera formato (`.txt`, `.docx`, `.pdf`, celas, nomes de ficheiro). Non casa dentro dun URL (`example.com/home/...`) nin con `Public`/`Default`. Decisión: as follas seguen baleirando `CELL`/`INFO` (a ruta leva tamén cartafoles e nome do arquivo, que poden ser nomes), agora comprobado antes da fórmula segura (`=CELL(A1)`).
- **Avisos do que se borra**: `follas_anonimizadas` conta o que o arquivo de saída xa non leva (gráficos, imaxes, formas, obxectos, ligazóns, ligazóns externas, fórmulas cambiadas polo valor ou baleiradas, nomes definidos, validacións, formato condicional, filtros, cabeceiras/pés, configuración de impresión, protección, metadatos, autor de comentarios/anotacións, fíos de comentarios, cambios rexistrados, miniatura, formatos de número con texto literal, contido agochado) en `contexto["avisos"]` -> `informe["avisos_formato"]` (só cantidades, nunca contido). Amósase na web (resultado automático, revisión, confirmación, detalle do `.zip`; `templates/_avisos_formato.html`), na liña de comandos e nos avisos do Reductor. Textos `follas.aviso.*` en `gl.json`/`es.json`.
- **Reductor anonimizando `.csv`/`.xlsx`/`.ods`**: xa non se omiten (`sen_proba_de_fugas`): `conversor._converter_documento` mándaas por `lectura.cargar_documento_estruturado` -> `follas_anonimizadas` e o `.md` sae de `follas_anonimizadas.markdown`. Saen de `formatos.EXTENSIONS_SO_SEN_ANONIMIZAR` (quedan `.pptx`, `.odp`, `.html`, `.htm`, `.eml`). Decisión: o `.csv` á parte das follas grandes NON se escribe anonimizando (a táboa vai enteira no `.md`, cun aviso sen nomes). O `.md` anonimizado leva tamén as follas/filas/columnas agochadas (anonimizadas; avísase); sen anonimizar segue `formatos.follas` sen cambios (agochadas fóra).
- **`.ods`** (Anonimizador e Reductor): lista branca coma o `.xlsx`, reconstruído con odfpy: valores e tipos, nomes de folla anonimizados, follas/filas/columnas agochadas, anchos e altos, celas combinadas (o texto das cubertas, anonimizado), anotacións sen `dc:creator`/`dc:date`, estilo de cela reducido (letra, cor, fondo, bordos, aliñación) e fórmulas seguras (`_formula_ods_segura`). Os formatos de número (millares, moeda, porcentaxe, datas, negativos en vermello) cópianse por lista branca se o seu texto literal non ten máis de tres letras (coma no `.xlsx`; se non, formato xeral e aviso), e os estilos con nome apláñanse sen o nome; comprobado con LibreOffice que a saída se ve igual. Non copia `meta.xml`, `settings.xml`, `Thumbnails/`, `Pictures/`, `Object N/`, formas, `text:a`, cambios rexistrados, nomes definidos, validacións, filtros, formato condicional nin cabeceiras/pés. Probado tamén cun `.ods` xerado por LibreOffice (sen fugas) e o `.ods` de saída ábreo LibreOffice. Detalle en `formatos/ESCONDITES.md`.
- Probas novas: `tests/test_rutas_usuario.py` (recoñecedor e `.txt`/`.docx`/`.pdf`/`.csv`/`.xlsx`), `tests/test_fugas_follas.py::TestAvisos` (tamén web e zip), `tests/test_fugas_follas_reductor.py`, `tests/test_fugas_ods.py`. Axustadas porque o comportamento cambia de verdade: `test_conversor.py` (`test_anonimizando_non_escribe_csv`: agora converte, sen `.csv`; `test_anonimizando_rexeitanse`; o lector de proba pasa a `.html`) e `test_formatos_init.py`.
- Batería completa: 1363 tests, OK (1 omitido), ~6 min (tras os formatos de número do `.ods`).
- **`docs/store/*` corrixido (28/11/2026, a petición de José Luis), pendente de valoración xurídica antes de enviar á Store**: `ficha-store-conversor.md` e `condiciones-de-uso-reductor.md` (es/gl): as follas convértense tamén anonimizando, coas agochadas no `.md` xa anonimizadas e aviso do que non vai; presentacións, web e correos seguen só sen anonimizar. `ficha-store.md` do Anonimizador: follas de cálculo nos formatos que le e garda (sen gráficos, imaxes, ligazóns nin metadatos, con aviso) e o usuario do equipo nas rutas. Sen cambios: condicións e política do Anonimizador (non nomean formatos) e `politica-privacidad-conversor.md` (o cartafol temporal dos `.csv` das follas grandes segue valendo, só sen anonimizar). Sección 4.1 da valoración xurídica do 15/11 (`~/Documents/anonimizador-xuridico/VALORACION-JURIDICA-20261115.md`, fóra do repo) actualizada o 28/11 co permiso de José Luis: achado novo **F6** (follas no modo anonimizado: agochadas no `.md`, sen `.csv` á parte, o que se quita e avisa, rutas co usuario) e a frase «só sen anonimizar» xa sen as follas. Segue pendente a revisión xurídica destes textos (modifican a diferenza B dada por boa o 15/11; as liñas 322 e 398 do informe conservan a redacción antiga).
- **Revisión xurídica dos textos da Store (28/11/2026, rama `claude/valoracion-follas-86c9b0`)**: valoración do 15/11 posta ao día fóra da 4.1 (resumo, apartado 1, apartado 6, diferenza B es/gl marcada **[28/11]** coma cambio sobre o texto dado por bo o 15/11, táboas 8 e 9) e apartado novo **4.3** (H1-H7). Sen achados altos. Corrixido no commit `3160c2c` (es e gl): as follas conservan «a maior parte do formato» e o aviso cobre «o principal» (táboas dinámicas e o que openpyxl non entende pérdese sen aviso); «o nome de usuario nas rutas» no canto de «o usuario do equipo»; o `.csv` á parte só sen anonimizar; data das condicións do Reductor 28/11. Pendente: ⚖️ H5 (o agochado vai á vista no `.md`; o Anonimizador non o di na ficha nin nas condicións: ¿abonda con informar ou debe preguntar?); H6 (levar `docs/store` a `main` xusto co envío do paquete coas follas e escribir as novidades da versión seguinte nas dúas fichas, proposta na 4.3); H7 (avisos `follas.aviso.agochado`/`filtros` confusos no Reductor, con test); docstring de `conversor.convertir` (l. 649-650) desfasado.
- Documentación: `ESCONDITES.md`, `docs/TECNICO.gl.md`, manuais do Reductor (táboa de formatos) e do Anonimizador (explorador, cartafoles, gardar, sección 11 con parágrafo novo sobre follas, `.zip`, figura do resultado) e características técnicas (gl/es), cos PDF rexenerados (`xerar_pdfs.py 01 03 10 01es 03es 10es`). `datos_exemplo.py`: a folla omitida pasa a ser `orzamento.numbers` (as `.xlsx` xa se anonimizan); a captura do resultado automático segue valendo (non nomea os omitidos). `img/explorador.png` e `img/es/explorador.png` rexeneradas con `capturar_pantallas.py` (Playwright xa está no `.venv` do repo principal e usa o Chrome instalado: `ANONIMIZADOR_PYTHON=<.venv>/bin/python <.venv>/bin/python docs/fonte/capturar_pantallas.py gl|es`, co cartafol por defecto `/tmp/Despacho` para que a ruta non leve o usuario); só se gardaron esas dúas (as demais saían iguais salvo píxeles) e rexeneráronse os PDF 03 e 03es.
- Ao fusionar con `claude/fuga-notas-docx-a41547` (1.1.3): aquí só se tocou en `pipeline.py` `_ETIQUETA_REDACCION`, o `informe` (`avisos_formato`) e docstrings; en `lectura.py`, un comentario. Sen cambios nas funcións de `.docx`/`.odt`.
- Sen subir `VERSION`, sen push nin etiquetas.

## Próximo envío a Partner Center coas follas (preparado o 28/11/2026, rama `claude/envio-partner-center-91ddbe`)
- H6 b, feito: novidades escritas nas dúas fichas (es e gl). Versións **confirmadas polo usuario** (28/11): Anonimizador **1.2.0**, Reductor **1.3.0**, xa en `VERSION`, `conversor.VERSION` e os dous `.nsi`.
- Fusionada `claude/fuga-notas-docx-a41547` (`a3db7ac`); as novidades dino. No Reductor 1.2.0 comprobouse que notas ao pé, cadros de texto e controis de contido non entraban no `.md` (sen fuga).
- A separación do repositorio (Fase B) prepárase noutra sesión; este envío sae do repositorio actual. Sen push, merge a `main` nin etiquetas.
- Batería completa sobre a fusión (28/11): 1384 tests OK (1 omitido), ~6 min. Lanzada sen `PYTHONPATH`, `test_aforro_ia` non se importa: os seus 60 tests pasáronse á parte con `PYTHONPATH=src`.
- Batería completa tras H7 (28/11, con `PYTHONPATH=src`): 1385 tests OK (1 omitido), ~6 min.

### Antes de montar (decide o usuario)
1. [x] Confirmar en Partner Center que os envíos do 16/11 están publicados. **29/11: si** (Anonimizador, envío 5, «In Microsoft Store»; Reductor, envío 3). O Reductor ten un borrador, o **envío 4** (aberto o 24/11, todo «Unchanged», paquete 1.2.0.0): úsase para este envío. (28/11: o portátil ten o Reductor 1.2.0.0 instalado dende a Store; o do Anonimizador sen comprobar.)
2. [x] Versións: 1.2.0 e 1.3.0.
3. [x] Fuga das notas ao pé dos `.docx`: corrección fusionada.
4. [x] ⚖️ **H5** — decidido polo usuario o 29/11: **informar** agora na ficha do Anonimizador (frase da 4.3 engadida na descrición, l. 54 es e l. 141 gl: «de las hojas de cálculo, también lo que está oculto» / «das follas de cálculo, tamén o que está agochado»; non vai no paquete); que o programa pregunte ou marque no `.md` o agochado, para a seguinte versión. Texto orixinal do punto: o agochado dunha folla vai á vista no `.md`. ¿Abonda con informar, debe preguntar o programa ou marcar no `.md` o que estaba agochado? A ficha e as condicións do Anonimizador non o din (frase proposta, sen aplicar, na 4.3 da valoración).
5. [x] ⚖️ **Diferenza B** — decidido polo usuario o 29/11: **envíase así** (o texto do 15/11 xa non sería certo coa 1.3.0); se o avogado pide retoques, publícanse en `main` sen esperar a outra versión. Texto orixinal do punto:, cambio **[28/11]** (apartado 3 das condicións do Reductor): o texto aprobouno o usuario o 15/11, pero este cambio **sen revisión de avogado**. Decidir se se envía así.
6. [x] **H7** (28/11): o Reductor amosa textos propios (`follas.aviso_md.agochado` e `.filtros`: no `.md` o agochado vese), con test; o Anonimizador non cambia. Corrixido tamén o docstring de `conversor.convertir`. **Falta levalo ao repositorio novo do Reductor**, copiado desde `1fd87f3`.

### Pasos do envío
1. [x] (Claude, local) Versións subidas, corrección fusionada, batería completa e commit. O paquete levará tamén o posterior ás etiquetas do 16/11 que xa está en `main` (aviso de dous rexistros, `de262bb`).
2. [x] (Co **si** do usuario, 28/11) Probar antes de etiquetar: subir **só a rama** (sen etiquetas nin `main`) e lanzar á man o workflow «Paquete MSIX (Microsoft Store)» dende `claude/envio-partner-center-91ddbe`, unha vez con `app=anonimizador` e outra con `app=conversor`.
3. [x] Montados o 28/11 dende `15fe78f` (execucións `46161473326` e `46161475682`, en verde). Artefactos da Store 14 días; copias de proba **ata o 01/12**:
   - `paquete-msix-store-anonimizador` → `Anonimizador-juridico-1.2.0.0-x64.msix`
   - `paquete-msix-store-conversor` → `Conversor-archivos-IA-1.3.0.0-x64.msix`
   - `paquete-msix-proba-asinado-anonimizador` e `-conversor` (só para probar).
4. [ ] Probas en Windows:
   - [x] **Feitas o 28/11 por SSH, sen instalar** (contido dos dous `.msix` da Store desempaquetado, co seu propio Python e rexistro de proba á parte): hashes comprobados (`e30ae8bd…` Anonimizador 1.2.0.0, `3cba8fd3…` Reductor 1.3.0.0). 132 de 133 tests de follas, `.docx`, rutas e conversor OK en cada paquete; proba de punta a punta pola liña de comandos sen fallos (`.csv`, `.xlsx`, `.ods`, `.docx` con nota e cadro, `.zip`, avisos propios do Reductor, ningún dato inventado nas saídas); LibreOffice abre as saídas do Anonimizador.
   - Fallou só o test do PDF: o Control intelixente de aplicacións de Windows (activado) bloqueou `tesseract.exe` executado dende o cartafol solto. Na segunda rolda non se repetiu (OCR ben); causa sen aclarar: probar un PDF escaneado coa aplicación instalada.
   - [x] **Segunda rolda, 28/11** (o usuario pediu instalar un `.exe`): os dous instaladores clásicos, montados no Mac dende o contido dos `.msix` (`20261128-15fe78f`), **bloqueounos o Control de aplicacións de Windows** (sen asinar); non se esquivou. Instalacións do 16/11 e rexistro de Documentos sen cambios (hashes iguais).
   - [x] Batería no portátil co Python do paquete, módulo a módulo (~21 min): 1383 de 1385 tests, **30 fallos**; quedan fóra 2 que non rematan (`test_desktop`: abre un cadro de diálogo real que por SSH ninguén pecha; `test_ner` do documento longuísimo: máis de 7 min). Os 12 módulos con fallos fallan igual co código publicado (`msix-v1.1.2`), salvo un test de PDF no que o comportamento é o mesmo nos dous e o resultado depende do recolledor de lixo. Causas: 21 polo PDF que segue aberto (WinError 32), 6 por rutas ou raíz esperadas ao estilo Mac/Linux, 3 outras (unha, falta `git`; dúas sen analizar).
   - [x] Interface web do Anonimizador servida dende o portátil (rexistro de proba): revisión e confirmación dun `.xlsx`; cartafol de 7 ficheiros en automático con `.md`, cun PDF escaneado (OCR ben); 15 saídas revisadas, sen datos inventados.
   - [ ] Pendente: xanela (pywebview) dos dous programas, instalación do MSIX e abrir en **Word** un `.docx` anonimizado (o portátil non ten Word).
   - [x] **PDF orixinal aberto en Windows** (xa pasaba na publicada; corrixido o 28/11, **despois das etiquetas**): `cargar_pdf_estruturado` le o PDF enteiro en memoria. Dúas probas novas que fallaban antes (a de mover o orixinal, só en Windows); no portátil desaparecen os 21 fallos por WinError 32; batería no Mac 1387 tests OK (1 omitido). **O usuario decide (28/11) que entra neste envío**: subir a rama, paquetes novos, probas no portátil e, só se van ben, mover as dúas etiquetas. Falta levalo ao repositorio novo do Reductor.
   - [x] **Reversión de códigos do Reductor 1.4.0 (D3)**: o usuario decide (28/11) que entra neste envío, co Anonimizador **1.2.0** (`e571d71`, copia de `de00e9f` da fase B3): le a liña `Servizo:` do marcador da clave, só da lista pechada; un marcador sen a liña segue no mesmo servizo ca antes. Batería no Mac 1397 tests OK (1 omitido). Sen probar co Administrador de credenciais real de Windows. Os textos do Anonimizador non o mencionan: miralo na valoración da 1.4.0 (C1). Anotalo no plan da separación (xa non queda pendente levar `de00e9f` nin escoller versión).
   - [x] **Número de formato do rexistro (D7), 29/11**: o usuario decide metelo xa nesta versión (Anonimizador 1.2.0 e Reductor 1.3.0), non na seguinte. Rama `claude/envio-formato-rexistro` (dende `1583a16`). Campo `formato` dentro de `rexistro.enc` (`FORMATO_REXISTRO = 1`); un rexistro cun formato máis novo **non se abre** (nin ler nin escribir; o ficheiro queda intacto) e pide actualizar (`msx.rexistro_formato_novo`, es e gl); un sen o campo é do formato 1. Comprobado co código publicado (`0ae0cec`): conserva o campo ao gardar. `registry.py` idéntico no repo do Reductor (SHA-256 `7819cf9d…`, anotado no seu `MOTOR.md` e en `tests/test_contrato_rexistro.py`); `tests/test_formato_rexistro.py` igual nos dous. Os paquetes de `1583a16` quedan substituídos: hai que montalos de novo e repetir as probas no portátil. Baterías no Mac (29/11, `HOME` temporal, chaveiro desactivado): Anonimizador 1405 OK (1 omitida), Reductor 1207 OK.
   - [x] **Paquetes de `6f1437b`** (29/11): execucións `46191976113` (Anonimizador) e `46191978468` (Reductor), en verde; artefactos da Store ata o 12/12. Probados no portátil co Python de cada paquete e un rexistro de proba aparte con `clave.key`: Anonimizador 1403 tests, 9 fallos xa coñecidos; Reductor 461, 2 (deses 9); e2e sen fallos; compatibilidade co publicado e número de formato OK (novo ↔ 1.1.2, formato 2 rexeitado sen tocar o ficheiro, código do Reductor revertido no Anonimizador); interface web OK. Rexistro real sen cambios. Sen probar: xanelas, instalación MSIX, Word, Administrador de credenciais real; documento longo non repetido (con `1583a16`: OK, 757 s).
   - Para outra versión (decide o usuario, 29/11; xa pasaba no Reductor 1.2.0): na pantalla do Reductor en castelán os erros do rexistro saen en galego e con «RuntimeError:» diante, porque `pantalla_conversor.py` (liñas 337 e 425) traduce a mensaxe co nome da excepción pegado; facer coma `web.py` (`f"{type(e).__name__}: {traducir_mensaxe(str(e))}"`). Na CLI saen coma traza.
   - Contrato do rexistro (D6, 28/11, na rama `claude/b3-prima-rexistro-7b693a`): un só rexistro (`Documentos\Anonimizador`) para os dous programas; `registry.py` idéntico nos dous repos; número de formato (D7, o de arriba); consérvanse os campos descoñecidos; mesmo `rexistro.lock` e mesma entrada do chaveiro. Por iso `e571d71` queda (é o `registry.py` común).
   - Para outra versión (xa pasaba na publicada): unha imaxe PNG renomeada coma `.pdf` pecha o programa (fallo de segmento en PyMuPDF, dende `_redactar_fora_do_cropbox`); e adaptar a Windows os tests que aínda fallan.
   - [ ] Limpeza no portátil (co permiso do usuario): `C:\Users\Public\Documents\proba-envio-28-11` (2,3 GB, cunha unión en `repo\src`) e os cartafoles `tmp*` do 28/11 en `%TEMP%` (comprobar antes que son das probas).
   - Se algo falla: corrixir, novo commit, subir a rama e volver lanzar o workflow.
4 bis. [x] (Co **si** do usuario, 28/11) `msix-v1.2.0` e `msix-conversor-v1.3.0` postas en `15fe78f` e subidas; `main` sen cambios. Á Store súbense os paquetes **probados** (execucións `46161473326` e `46161475682`, dispoñibles ata o 12/12), non os da montaxe que lanzaron as etiquetas (`46169787517` e `46169787528`).
4 ter. [x] (Co **si** do usuario, 29/11) `msix-v1.2.0` e `msix-conversor-v1.3.0` **movidas a `6f1437b`** (o commit probado; antes en `15fe78f`) e subidas; rama de envío en `ef7609d`; `main` sen cambios (`0ae0cec`). As montaxes que lanzaron as etiquetas **non se soben**. Paquetes probados descargados en `~/Documents/anonimizador-xuridico/msix-20261129/`: `anonimizador/Anonimizador-juridico-1.2.0.0-x64.msix` (SHA-256 `22db5af5…`, execución `46191976113`) e `conversor/Conversor-archivos-IA-1.3.0.0-x64.msix` (`bd9e4e01…`, `46191978468`); versións 1.2.0.0 e 1.3.0.0 e `registry.py` `7819cf9d…` comprobados dentro. **Seguinte (30/11):** paso 5, guiado de un en un; antes, punto 1 de «Antes de montar» e decidir ⚖️ H5 e a diferenza B.
5. [ ] Partner Center, en cada aplicación (Anonimizador `9PK1J429MNN5`, Reductor `9NMM4DRL6FCC`): crear a actualización, subir o `.msix` novo, quitar o vello do borrador e pegar en **es-ES** e **gl-ES** (liñas a 28/11; sen o título en negra):

   | Campo | `ficha-store.md` es / gl | `ficha-store-conversor.md` es / gl |
   |---|---|---|
   | Descrición (cambiou; enteira, ata o final do texto) | 46-75 / 133-162 | 60-83 / 134-157 |
   | Novidades desta versión (só o parágrafo novo) | 78 / 165 | 86 / 160 |
   | Características (unha por caixa; cambia unha) | 93-110 (a 94) / 180-197 (a 181) | 92-107 (a 99) / 166-181 (a 173) |
   | Palabras clave (comprobar) | 112 / 199 | 109 / 183 (o 16/11 as de es-ES estaban baleiras) |

   Sen cambios: nome, descrición curta, prezo, propiedades e URL, clasificación por idade, termos de licenza, capturas e pés, xustificación de `runFullTrust` e notas de certificación. A captura «Acerca de» do Reductor amosa a versión 1.2.0 (rexenerala é opcional). O apartado «Antes de enviar» da ficha do Reductor está desfasado (fala da 1.1.0): non seguilo. Gardar **sen enviar**.
5 bis. [x] **Borradores en Partner Center (29/11, feitos por Claude no Chrome do usuario; o usuario subiu os `.msix`)**, gardados **sen enviar**:
   - Anonimizador, **envío 6**: `Anonimizador-juridico-1.2.0.0-x64.msix` «Validated» (o 1.1.2.0 quitado); fichas es-ES e gl-ES coa descrición, novidades e características do repo (comprobadas ao reabrir: lonxitudes iguais ás da ficha); palabras clave xa correctas. **Achado:** a descrición es-ES publicada o 16/11 era só unha frase («Avisos de posibles fugas…»); este envío corríxea.
   - Reductor, **envío 4** (o borrador aberto o 24/11): `Conversor-archivos-IA-1.3.0.0-x64.msix` «Validated» (o 1.2.0.0 quitado); fichas es-ES e gl-ES do repo (as características publicadas aínda nomeaban o Anonimizador); **palabras clave es-ES postas** (estaban baleiras).
   - Aviso `runFullTrust` coma sempre. Capturas sen cambios (a «Acerca de» do Reductor amosa a 1.2.0; opcional).
6. [x] (29/11, co si do usuario) `main` levado a `d383cb4` (avance directo dende `0ae0cec`); comprobado en GitHub que as condicións do Reductor levan a data 28/11/2026 e o parágrafo das follas (es e gl). **H6 a**, só afecta ao Reductor (é o único texto enlazado pola Store que cambia: as súas condicións): o mesmo día e xusto antes de premer «Enviar» (co **si** do usuario), levar a `main` o commit etiquetado (`git push origin <commit-final>:main`). Abrir en GitHub as condicións do Reductor e comprobar a data 28/11/2026 e o parágrafo das follas. Se o Anonimizador se envía antes, non subir aínda a `main`.
7. [x] **Enviados a certificación o 29/11** (premeu Claude, a petición expresa do usuario): Anonimizador envío 6 e Reductor envío 4; estado na lista: «Update waiting to be released». (Usuario) Enviar a certificación (os dous ou de un en un). Se se rexeita, corrixir e reenviar axiña.
8. [ ] Despois: anotar aquí o envío e, ao publicarse, a data para Joinup.

## Anonimizador 1.2.3: caídas do lector de imaxes (rama `claude/anonimizador-1-2-3-tesseract-f27278`, 23/12/2026)

Rama subida e levada a `main` o 23/12, co si do usuario; sen etiquetas e sen enviar á Store. Parte de `5932478`.

Por que: peches inesperados que recolle Partner Center. O máis probable, **sen confirmar nun equipo afectado**, é que caia `tesseract.exe`.
- `lector_imaxes.py`: único punto que chama a Tesseract. Dous intentos; despois `OcrFallido`, e o ficheiro rexéitase enteiro. Tamén ao
  pedir a lista de idiomas: antes, se caía aí, seguía en inglés sen avisar (podía deixar nomes á vista).
- Lotes e `.zip`: paran tras 3 documentos seguidos co lector caído (`Vixia`); un `.zip` que para non se crea.
- `diagnostico.py` e botón «Copiar informe»: código, tamaño da imaxe, modo, memoria e puntos do código; sen nomes, rutas nin mensaxes.
- `anonimizador-peches.log` (`faulthandler`) e liña «saída normal» en `anonimizador.log`: para distinguir un peche da propia xanela.
- Paquete: `msvcp140.dll` (coas dúas `vcruntime`) canda `python.exe`; Tesseract de Windows fixado en `bundle/tesseract-win-64.txt`
  (45 de 45 ficheiros idénticos aos do paquete 1.2.2).
- Probas: `tests/test_lector_caido.py`, cun Tesseract falso que morre cun sinal.
- Probado en Windows 11 26H2 (portátil de probas, código solto e Python dun paquete anterior, non o `.msix` da 1.2.3):
  - Tesseract real sen memoria abonda (≤30 MB): dous intentos, ficheiro rexeitado e lote parado en 3 de 6; sen límite, 6 de 6 ben.
  - `msvcp140.dll`: antes cargábase a de System32 (14.44); agora, a do paquete.
  - Xanela real: 8 peches (5 cun lote en marcha), todos con saída 0 e sen nada en `anonimizador-peches.log`.
  - O Tesseract do paquete 1.2.2, solto, bloquéao o Control intelixente de aplicacións (`OCR-SO4551`): non se esquivou.
- **Paquete `1.2.3.0` montado** dende `42b0982` (execución `51394790239`, en verde), en `~/Documents/anonimizador-xuridico/msix-20261223-1.2.3/`;
  o da Store, SHA-256 `5d1d6302…`. Tesseract idéntico ao da 1.2.2 (45 de 45). Dez bibliotecas indirectas de Python, sen fixar, subiron
  de versión menor (idna, langcodes, preshed...). Co Python do propio paquete, sen instalar: 344 probas en Windows, 2 fallos que non son
  desta versión (un `.csv` ancho, que xa fallaba en novembro, e unha proba só para Mac e Linux).
- Sen probar: un Windows que de verdade non teña Visual C++; o paquete instalado nun PC x64 (no portátil bloquéao o Control
  intelixente de aplicacións).
- **Máquina virtual (Windows 11 ARM 26H2, Control intelixente desactivado), 23/12, co paquete 1.2.3 sen instalar:** OCR co seu propio
  Tesseract; sen memoria, rexeita e para en 3 de 6 (`OCR-1`, `OCR-C000009A`); sen límite, 6 de 6; 4 peches da xanela real, saída 0.
  O `msvcp140.dll` do sistema alí é o 14.24: a 1.2.2 usa ese, a 1.2.3 o seu. Ningunha biblioteca do paquete 1.2.2 ten o fallo coñecido
  dos `std::mutex` cun `msvcp140` vello, así que esa DLL **non** explica os peches de Partner Center.
- **Paquete 1.2.3 INSTALADO na máquina virtual (23/12, co si do usuario), enriba da 1.2.2 da Store:** arrinca; 3 de 3 ficheiros ben;
  facendo caer `tesseract.exe` con `0xC00000FD`, o informe di `OCR-C00000FD` e o lote para en 3 de 6; pechar cun lote en marcha e
  reabrir, sen procesos soltos e con «saída normal». Rexistro de correspondencias sen cambios. Volveuse á instantánea (1.2.2 da Store,
  sen certificado) e borráronse a instantánea e os ficheiros de proba.
- Pendente: o Reductor de tokens (outro repo) chama a Tesseract igual e precisa o mesmo arranxo; os manuais en PDF non falan do informe.
- **Enviada a certificación o 23/12/2026 (envío 9), co si do usuario:** `Anonimizador-juridico-1.2.3.0-x64.msix`, para todos os
  usuarios (sen despregue gradual: con tan poucos equipos afectados, o 10 % atrasaría o arranxo e diría pouco). Publícase soa ao
  aprobar. Novidades es-ES e gl-ES iguais ás do repo; prezo, propiedades, idades e opcións sen cambios.
- **Publicada na Microsoft Store o 23/12/2026** (Partner Center: envío 9 en vivo, visto ás 20:31). Os datos de peches tardan uns días.
- Etiqueta `msix-v1.2.3` posta en `42b0982` o 23/12, co si do usuario; a montaxe que lanzou non se sobe á Store.
- [x] **Release 1.2.3 publicada en Joinup o 24/12/2026** (…/solution/anonimizador-juridico/release/123, comprobada sen sesión: «Latest release»). **Seguinte: cara ao 07/01/2027, comparar en Partner Center os peches da 1.2.3 e da 1.2.2.** Nota publicada:
  Alta en `https://interoperable-europe.ec.europa.eu/collection/it-ai-justice-toolbox/solution/anonimizador-juridico/release/add`;
  nome sen a versión, «Authored on» 23/12/2026, sen tocar a ficha da solución. Nota:

  > More stable reading of images, scans and screenshots. If the image reader (Tesseract) fails, the program tries a second time. If it fails again, the result for that file is not saved and an error code is shown, so that nothing is left uncovered by mistake. In a folder or a .zip, processing stops after three documents in a row with this failure. Files already finished are kept, but an incomplete .zip is not created.
  >
  > When something fails, the "Copy report" button copies a technical summary with no file names or document data. The program does not send it: you choose whether to share it. The program also now includes a Visual C++ component that it previously took from Windows.
  >
  > Always review the result: no automatic detection finds everything.
  >
  > Microsoft Store: https://apps.microsoft.com/detail/9PK1J429MNN5
  > Source code (tag msix-v1.2.3): https://github.com/jllfontan-bot/anonimizador-juridico/tree/msix-v1.2.3

- Cara ao 7/01/2027: comparar en Partner Center os peches da 1.2.3 cos da 1.2.2.
  Modelo: Sonnet · Esforzo: medio.
- Batería completa no Mac (en 8 partes): 1541 tests OK (1 omitido).

## Fugas en táboas e en escaneos xirados (rama local `fugas-taboas`, 24/12/2026)

Subida a `main` o 25/12/2026, co si do usuario, e etiqueta `msix-v1.2.4` en `676f3f6`; enviada á Store o mesmo día. **Versión 1.2.4 preparada** (`7062196`: `VERSION`, `instalador.nsi` e novidades en es/gl na ficha). Parte de `a1b08e8`. Atopadas ao probar o Reductor; a 1.2.3 publicada téñenas. Antes de subila cambiáronse nas probas os nomes tomados de boletíns oficiais por outros inventados.
- **Táboas normais de .docx/.odt** («Nombre | Apellidos | DNI»): non pasaban pola detección por columnas e quedaban nomes á vista,
  sen aviso. **Táboas xiradas** (rótulos na primeira columna, unha persoa por columna): nomes á vista ou co código doutra persoa.
- Arranxo no motor, igual ca no Reductor (`192ef09` e `e44cbf5` do seu repo): `taboas_pdf.celas_xiradas` e `celas_por_filas`; `lectura`,
  `follas_anonimizadas`, `pdf_estrutura`, `ner`, `resolution` e `recognizers`. O nome repartido en celas vai enteiro ao rexistro, co seu DNI.
- Medido con 221 táboas reais do BOE e do DOG pasadas a Word (10.939 celas): en 455 tapa máis ou igual ca antes e en 159 menos (case
  todas, provincias que saían coma persoas). De aí saíron máis correccións (tamén no Reductor): apelidos que parecen un cargo
  («EL HADRI BENSALEM, SALMINA», nome inventado), titular partido en liñas, e xa non se tapan confrarías, cooperativas, ríos nin rótulos en branco.
- Probas: `test_taboas_xiradas.py` (31) e `test_taboas_saida.py` (5: o documento entregado en .docx, .odt, .xlsx, .csv e .pdf, a revisión,
  o .zip e a reversión).
- **Escaneos xirados ou do revés (`258b076`): a fuga máis grave das tres.** Se a primeira lectura daba 12 letras "fiables" (o lixo dunha páxina
  do revés xa as dá), non se probaba a xirar e o PDF saía SEN TAPAR. Agora o fiable ten que ser polo menos a metade do lido. 14 páxinas
  reais xiradas 90, 180 e 270 graos: antes dábanse por boas sen endereitar 39 de 42; agora lense as 42 igual ca dereitas.
- Batería completa no Mac: 1.578, todas ben (1 omitida, a de sempre). Probas adaptadas a Windows (as 10 que
  fallaban alí e `test_lector_caido`, que se omitía enteiro). En Windows 11 (Lenovo, sen
  instalar): 1.578, ningún fallo, 18 omitidas (15 polo corpus, que no Mac si pasan). Ubuntu 24.04: só fallaba a que precisa git, que agora se omite.
- As **imaxes soltas** xiradas tiñan a mesma fuga: cunha páxina chea de texto, a 1.2.3 deixaba á vista os 10 nomes; agora, ningún.
- **Instalado de verdade na máquina virtual** (Windows 11 ARM, 24/12, co si do usuario; volveuse á instantánea): `.exe` enriba do da 1.2.2 co
  programa aberto e `.msix` (certificado de proba) enriba da 1.2.2 da Store; abre, pecha, conserva rexistro e códigos, desinstálase. Tamén sen
  as bibliotecas de Visual C++ en Windows: usa as súas. Sen probar: instalado nun PC x64 e o instalador comprimido.
- Límite atopado o 25/12: nunha cela «Titular» partida en liñas, un apelido só na última liña que non estea na lista do INE («Teixo») queda á vista.
- Límites: táboas dun PDF sen liñas, escaneos e táboas xiradas dentro dun .txt/.md con máis texto seguen dependendo do NER.
- **Paquete `1.2.4.0` de GitHub** (execución `51750308303`), en `~/Documents/anonimizador-xuridico/msix-20261225-1.2.4/`; o da Store, SHA-256
  `98212daa…`. Código idéntico ao da etiqueta; fóra dos `.pyc`, só cambian respecto da 1.2.3 a versión e 7 ficheiros do motor.
  **Instalado na máquina virtual o 25/12** (co si do usuario; volveuse á instantánea) enriba da 1.2.2 da Store: abre, pecha, conserva rexistro
  e códigos, e tapa todo en 9 documentos inventados, tamén un PDF e unha imaxe do revés e un PDF de lado.
- **Enviada a certificación o 25/12/2026 (envío 10), co si do usuario:** `Anonimizador-juridico-1.2.4.0-x64.msix`, para todos os usuarios;
  publícase soa ao aprobar. Novidades es-ES e gl-ES iguais ás do repo; o resto da ficha, prezo, propiedades e opcións, sen cambios.
- **Publicada na Microsoft Store o 25/12/2026** (correo de Partner Center e ficha pública coas novidades da 1.2.4).
- **Publicación en GitHub** feita o 25/12/2026, co si do usuario (`msix-v1.2.4`, «Latest»).
- **Release 1.2.4 publicada en Joinup o 25/12/2026**, co si do usuario (…/solution/anonimizador-juridico/release/124, «Latest release»). Textos no
  repo do Reductor, `docs/store/textos-joinup-github-1.2.4-1.5.1.md`.
- **Nomes de exemplo repasados o 25/12/2026** (a petición do usuario): cruzados todos os do código, probas e documentación cos 1.770 boletíns do corpus
  e coa versión privada. Quedaban uns 20 de persoas reais do BOE e do DOG, algúns con parte do DNI; cambiados por inventados aquí e no Reductor, e
  rexenerados os PDF 01, 06 e 07. Seguen no historial de Git e nos comentarios dos paquetes xa publicados. Ao engadir probas de boletíns reais: nome inventado.
- Pendente: cara ao 07/01/2027, comparar os peches en Partner Center.
  Sen probar con documentos reais (o usuario non ten). Modelo: Sonnet · Esforzo: medio.
