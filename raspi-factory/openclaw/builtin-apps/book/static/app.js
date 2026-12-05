/* Book — Sudo's built-in writing app. One page, routed by the #hash. All
   person-supplied text goes in with textContent. */
'use strict';

const WORDS = {
  en: {
    'app.name': 'Book', 'crumb.dashboard': 'Dashboard',
    'lib.title': 'Your books',
        'lib.empty': 'No books yet. Start one, or bring in a book you already have in Word.',
    'lib.newTitle': 'Book title', 'lib.start': 'Start a book',
    'lib.import': 'Bring in a Word file', 'lib.importHint': 'A Word (.docx) or text file. Chapters are found from its headings.',
    'lib.private': 'It all stays on this device.',
    'lib.stats': '{words} words in {chapters} chapters', 'lib.edited': 'Edited {when}',
    'book.back': 'All books', 'book.addChapter': 'Add a chapter', 'book.import': 'Bring in from Word',
    'book.importHint': 'A chapter with the same title as one here gets a new version. Other chapters are added at the end.',
    'book.download': 'Download', 'book.downloadWord': 'Word (.docx)', 'book.downloadText': 'Text (.txt)',
    'book.arrange': 'Arrange', 'book.done': 'Done', 'book.up': 'Move up', 'book.down': 'Move down',
    'book.rename': 'Rename', 'book.renamePrompt': 'Book title',
    'book.noChapters': 'No chapters yet. Add the first one, or bring in your book from Word.',
    'book.removed': 'Removed chapters ({n})', 'book.bringBack': 'Bring back',
    'ch.untitled': 'Chapter {n}', 'ch.titlePlaceholder': 'Chapter title', 'ch.placeholder': 'Start writing…',
    'ch.saved': 'Saved', 'ch.saving': 'Saving…',
    'ch.offline': 'Not saved yet. Check your connection. It will keep trying.',
    'ch.words': '{n} words', 'ch.versions': 'Versions ({n})', 'ch.back': 'Chapters',
    'ch.prev': 'Previous chapter', 'ch.next': 'Next chapter',
    'ch.remove': 'Remove chapter',
    'ch.removeConfirm': 'Remove "{title}" from the book? You can bring it back from Removed chapters.',
    'ch.removedNote': 'This chapter is not in the book right now.',
    'ch.wordsWhen': '{words} words. Edited {when}',
    'v.lede': 'A new version starts each time you sit down to write. Name one to find it easily later.',
    'v.current': 'Current', 'v.n': 'Version {n}',
    'v.read': 'Read', 'v.compare': 'Compare', 'v.restore': 'Restore', 'v.name': 'Name',
    'v.namePrompt': 'Name this version, for example "Sent to editor"',
    'v.restored': 'Restored as the newest version. Nothing was lost.',
    'v.alreadyCurrent': 'That is already the current text.',
    'v.fromRestore': 'Restored from version {n}', 'v.fromImport': 'Brought in from {file}',
    'v.fromImportNoFile': 'Brought in from a file', 'v.fromAgent': 'Changed by your agent',
    'v.backToWriting': 'Back to writing', 'v.restoreThis': 'Restore this version',
    'cmp.title': 'Compare versions', 'cmp.from': 'Older', 'cmp.to': 'Newer',
    'cmp.added': '{n} words added', 'cmp.removed': '{n} words taken out',
    'cmp.same': 'These two versions are the same.',
    'cmp.legend': 'Added text is underlined. Text taken out is crossed out.',
    'cmp.fold': 'Show {n} unchanged lines',
    'imp.title': 'Bring in your book', 'imp.reading': 'Reading the file…',
    'imp.found': '{chapters} chapters, {words} words.',
    'imp.one': 'No chapter headings were found, so it comes in as one chapter. You can add chapters after.',
    'imp.new': 'New', 'imp.changed': 'New version', 'imp.same': 'No change',
    'imp.go': 'Bring it in', 'imp.cancel': 'Cancel', 'imp.done': 'Brought in.',
    'imp.nothing': 'Every chapter is already the same here. Nothing to bring in.',
    'err.type': 'That file type can’t be read. Use a Word (.docx) or text (.txt) file.',
    'err.unreadable': 'That Word file couldn’t be read. Save it again from Word as .docx and try once more.',
    'err.empty': 'That file has no text in it.',
    'err.big': 'That file is too large. The limit is 24 MB.',
    'err.generic': 'Something went wrong. Try again.',
    'err.missing': 'That isn’t here any more.',
    "lib.lede": "Edit and polish your book with your agent. Every version is kept, so you can compare and go back.",
    "lib.startNew": "Start a new book from scratch",
    "found.title": "Your book is already on your Sudo",
    "found.lede": "You sent this to your agent. Open it here to edit and polish it.",
    "found.sent": "{words} words. Sent {when}",
    "found.saved": "{words} words. Saved {when}",
    "found.open": "Open it here",
    "pol.title": "Polish your book",
    "pol.lede": "Your agent goes through it chapter by chapter and suggests edits. You decide what to keep.",
    "pol.light": "Spelling and grammar only",
    "pol.lightSub": "Mistakes fixed. Every sentence stays yours.",
    "pol.smooth": "Make it read smoothly",
    "pol.smoothSub": "Also untangles awkward or repeated sentences, in your voice.",
    "pol.custom": "My own instructions",
    "pol.customSub": "Tell your agent what to look for.",
    "pol.notePlaceholder": "For example: keep my Arabic words, and make the dialogue sound more natural",
    "pol.whichAll": "The whole book",
    "pol.whichSome": "{n} chapters",
    "pol.start": "Start polishing",
    "pol.pickOne": "Choose at least one chapter.",
    "pol.needNote": "Write what your agent should do.",
    "pol.already": "Your agent is already polishing this book.",
    "pol.safe": "It runs on its own, so you can close this page. Your book only changes when you keep an edit.",
    "pol.running": "Polishing chapter {n} of {total}",
    "pol.runningNote": "You can close this page. The edits wait here for you to review.",
    "pol.stop": "Stop",
    "pol.someFailed": "{n} chapters could not be polished. You can try them again.",
    "pol.credit": "Polishing stopped: you are out of credit. Add more in Settings, then start again.",
    "pol.noAgent": "Polishing needs your agent connected to an AI model. Set one up in Settings first.",
    "pol.failed": "Polishing stopped because your agent did not answer. Try again in a little while.",
    "rev.ready": "Edits ready for {n} chapters",
    "rev.readyNote": "Look through what your agent changed and keep what you like.",
    "rev.open": "Review the edits",
    "rev.lede": "Review your agent’s edits",
    "rev.keepAll": "Keep all {n}",
    "rev.keepAllConfirm": "Keep the edits in all {n} chapters? You can still go back in Book history.",
    "rev.keptAll": "Kept. Your earlier book is in Book history.",
    "rev.count": "Left to review: {total}",
    "rev.editedSince": "You changed this chapter after your agent edited it. Keeping its edit replaces your later change; your change stays in the chapter’s history.",
    "rev.keep": "Keep these edits",
    "rev.leave": "Leave it as it was",
    "rev.kept": "Kept.",
    "rev.allDone": "All edits reviewed.",
    "rev.pill": "Edits to review",
    "whole.open": "Read and edit the whole book",
    "whole.jump": "Go to a chapter",
    "book.importNewer": "Bring in a newer copy",
    "book.chapters": "Chapters ({n})",
    "book.backToBook": "Back to the book",
    "ch.historyShort": "Versions of this chapter",
    "v.fromPolish": "Edits by your agent, kept by you",
    "hist.open": "Book history",
    "hist.lede": "The whole book at moments worth going back to.",
    "hist.save": "Save this version",
    "hist.savePrompt": "Name this version of the book, for example \"Sent to the publisher\"",
    "hist.saved": "Saved.",
    "hist.empty": "Nothing here yet.",
    "hist.import": "Brought in from {file}",
    "hist.importNoFile": "Brought in from a file",
    "hist.polish": "Before polishing",
    "hist.beforeKeep": "Before keeping all edits",
    "hist.beforeRestore": "Before going back",
    "hist.manual": "Saved by you",
    "hist.same": "The book is the same now as it was then.",
    "hist.changed": "{n} chapters changed since then",
    "hist.restore": "Go back to this version",
    "hist.restoreConfirm": "Put the whole book back the way it was then?",
    "hist.restored": "The book is back the way it was. Nothing was lost.",
    "hist.restoreNote": "The book as it is now is saved first, so you can come back to it.",
    "notes.foundTitle": "Your agent already wrote notes on this book",
    "notes.foundLede": "Bring them in to see each point next to the chapter it is about, and have your agent apply them.",
    "notes.inChat": "In your chat, {when}",
    "notes.inFile": "{name}, saved {when}",
    "notes.use": "Use these notes",
    "notes.notThese": "Not these",
    "notes.reading": "Your agent is sorting its notes by chapter…",
    "notes.readingNote": "This takes a minute or two. You can close this page.",
    "notes.title": "Your agent’s notes",
    "notes.summary": "{points} points, in {chapters} chapters and about the whole book.",
    "notes.none": "No points to change were found in these notes.",
    "notes.open": "See the notes",
    "notes.again": "Try again",
    "notes.lede": "From {source}",
    "notes.applyAll": "Apply the notes",
    "notes.applyOne": "Apply to this chapter",
    "notes.started": "Your agent is applying the notes. You’ll review each edit.",
    "notes.whole": "The whole book",
    "notes.full": "The full notes",
    "notes.kind.spelling": "Spelling",
    "notes.kind.grammar": "Grammar",
    "notes.kind.style": "Style",
    "notes.kind.structure": "Structure",
    "notes.kind.facts": "Facts",
    "notes.kind.other": "Note",
    "notes.applyNote": "Your agent can make the spelling, grammar and style changes for you, chapter by chapter. Points about facts and how the book is built are yours to decide, so it leaves those alone. Nothing changes until you keep each edit.",
    "notes.youDecide": "You decide",
    "found.inDocuments": "in Documents",
    "found.inDesktop": "on the Desktop",
  },
  es: {
    'app.name': 'Libro', 'crumb.dashboard': 'Panel',
    'lib.title': 'Tus libros',
        'lib.empty': 'Aún no hay libros. Empieza uno o trae un libro que ya tengas en Word.',
    'lib.newTitle': 'Título del libro', 'lib.start': 'Empezar un libro',
    'lib.import': 'Traer un archivo de Word', 'lib.importHint': 'Un archivo de Word (.docx) o de texto. Los capítulos salen de sus títulos.',
    'lib.private': 'Todo se queda en este dispositivo.',
    'lib.stats': '{words} palabras en {chapters} capítulos', 'lib.edited': 'Editado {when}',
    'book.back': 'Todos los libros', 'book.addChapter': 'Añadir capítulo', 'book.import': 'Traer desde Word',
    'book.importHint': 'Un capítulo con el mismo título que uno de aquí recibe una versión nueva. Los demás se añaden al final.',
    'book.download': 'Descargar', 'book.downloadWord': 'Word (.docx)', 'book.downloadText': 'Texto (.txt)',
    'book.arrange': 'Ordenar', 'book.done': 'Listo', 'book.up': 'Subir', 'book.down': 'Bajar',
    'book.rename': 'Renombrar', 'book.renamePrompt': 'Título del libro',
    'book.noChapters': 'Aún no hay capítulos. Añade el primero o trae tu libro desde Word.',
    'book.removed': 'Capítulos quitados ({n})', 'book.bringBack': 'Recuperar',
    'ch.untitled': 'Capítulo {n}', 'ch.titlePlaceholder': 'Título del capítulo', 'ch.placeholder': 'Empieza a escribir…',
    'ch.saved': 'Guardado', 'ch.saving': 'Guardando…',
    'ch.offline': 'Aún no se ha guardado. Revisa tu conexión. Seguirá intentándolo.',
    'ch.words': '{n} palabras', 'ch.versions': 'Versiones ({n})', 'ch.back': 'Capítulos',
    'ch.prev': 'Capítulo anterior', 'ch.next': 'Capítulo siguiente',
    'ch.remove': 'Quitar capítulo',
    'ch.removeConfirm': '¿Quitar «{title}» del libro? Puedes recuperarlo desde Capítulos quitados.',
    'ch.removedNote': 'Este capítulo no está en el libro ahora mismo.',
    'ch.wordsWhen': '{words} palabras. Editado {when}',
    'v.lede': 'Cada vez que te sientas a escribir empieza una versión nueva. Ponle nombre a una para encontrarla fácilmente.',
    'v.current': 'Actual', 'v.n': 'Versión {n}',
    'v.read': 'Leer', 'v.compare': 'Comparar', 'v.restore': 'Recuperar', 'v.name': 'Nombrar',
    'v.namePrompt': 'Nombre para esta versión, por ejemplo «Enviada a la editorial»',
    'v.restored': 'Recuperada como la versión más nueva. No se perdió nada.',
    'v.alreadyCurrent': 'Ese ya es el texto actual.',
    'v.fromRestore': 'Recuperada de la versión {n}', 'v.fromImport': 'Traída de {file}',
    'v.fromImportNoFile': 'Traída de un archivo', 'v.fromAgent': 'Cambiada por tu asistente',
    'v.backToWriting': 'Volver a escribir', 'v.restoreThis': 'Recuperar esta versión',
    'cmp.title': 'Comparar versiones', 'cmp.from': 'Anterior', 'cmp.to': 'Más nueva',
    'cmp.added': '{n} palabras añadidas', 'cmp.removed': '{n} palabras quitadas',
    'cmp.same': 'Estas dos versiones son iguales.',
    'cmp.legend': 'El texto añadido va subrayado. El texto quitado va tachado.',
    'cmp.fold': 'Ver {n} líneas sin cambios',
    'imp.title': 'Trae tu libro', 'imp.reading': 'Leyendo el archivo…',
    'imp.found': '{chapters} capítulos, {words} palabras.',
    'imp.one': 'No se encontraron títulos de capítulo, así que entra como un solo capítulo. Puedes añadir capítulos después.',
    'imp.new': 'Nuevo', 'imp.changed': 'Versión nueva', 'imp.same': 'Sin cambios',
    'imp.go': 'Traerlo', 'imp.cancel': 'Cancelar', 'imp.done': 'Listo, ya está aquí.',
    'imp.nothing': 'Todos los capítulos ya están igual aquí. No hay nada que traer.',
    'err.type': 'No se puede leer ese tipo de archivo. Usa un archivo de Word (.docx) o de texto (.txt).',
    'err.unreadable': 'No se pudo leer ese archivo de Word. Guárdalo de nuevo desde Word como .docx e inténtalo otra vez.',
    'err.empty': 'Ese archivo no tiene texto.',
    'err.big': 'Ese archivo es demasiado grande. El límite es 24 MB.',
    'err.generic': 'Algo salió mal. Inténtalo de nuevo.',
    'err.missing': 'Eso ya no está aquí.',
    "lib.lede": "Edita y pule tu libro con tu asistente. Se guarda cada versión, para comparar y volver atrás.",
    "lib.startNew": "Empezar un libro nuevo desde cero",
    "found.title": "Tu libro ya está en tu Sudo",
    "found.lede": "Se lo enviaste a tu asistente. Ábrelo aquí para editarlo y pulirlo.",
    "found.sent": "{words} palabras. Enviado {when}",
    "found.saved": "{words} palabras. Guardado {when}",
    "found.open": "Abrir aquí",
    "pol.title": "Pule tu libro",
    "pol.lede": "Tu asistente lo revisa capítulo a capítulo y te sugiere cambios. Tú decides qué quedarte.",
    "pol.light": "Solo ortografía y gramática",
    "pol.lightSub": "Corrige errores. Cada frase sigue siendo tuya.",
    "pol.smooth": "Que se lea con fluidez",
    "pol.smoothSub": "También aclara frases torpes o repetidas, con tu propia voz.",
    "pol.custom": "Mis propias instrucciones",
    "pol.customSub": "Dile a tu asistente qué buscar.",
    "pol.notePlaceholder": "Por ejemplo: respeta mis palabras en árabe y haz que los diálogos suenen más naturales",
    "pol.whichAll": "Todo el libro",
    "pol.whichSome": "{n} capítulos",
    "pol.start": "Empezar a pulir",
    "pol.pickOne": "Elige al menos un capítulo.",
    "pol.needNote": "Escribe qué debe hacer tu asistente.",
    "pol.already": "Tu asistente ya está puliendo este libro.",
    "pol.safe": "Funciona solo, así que puedes cerrar esta página. Tu libro solo cambia cuando aceptas un cambio.",
    "pol.running": "Puliendo el capítulo {n} de {total}",
    "pol.runningNote": "Puedes cerrar esta página. Los cambios te esperan aquí para revisarlos.",
    "pol.stop": "Detener",
    "pol.someFailed": "No se pudieron pulir {n} capítulos. Puedes intentarlo de nuevo.",
    "pol.credit": "Se detuvo: no te queda crédito. Añade más en Ajustes y vuelve a empezar.",
    "pol.noAgent": "Para pulir, tu asistente necesita un modelo de IA. Configúralo primero en Ajustes.",
    "pol.failed": "Se detuvo porque tu asistente no respondió. Inténtalo de nuevo dentro de un rato.",
    "rev.ready": "Cambios listos en {n} capítulos",
    "rev.readyNote": "Revisa lo que cambió tu asistente y quédate con lo que te guste.",
    "rev.open": "Revisar los cambios",
    "rev.lede": "Revisa los cambios de tu asistente",
    "rev.keepAll": "Aceptar los {n}",
    "rev.keepAllConfirm": "¿Aceptar los cambios de los {n} capítulos? Aún puedes volver atrás desde el Historial del libro.",
    "rev.keptAll": "Aceptados. Tu libro anterior está en el Historial del libro.",
    "rev.count": "Quedan por revisar: {total}",
    "rev.editedSince": "Cambiaste este capítulo después de que tu asistente lo editara. Aceptar su cambio reemplaza el tuyo; el tuyo queda en el historial del capítulo.",
    "rev.keep": "Aceptar estos cambios",
    "rev.leave": "Dejarlo como estaba",
    "rev.kept": "Aceptado.",
    "rev.allDone": "Todos los cambios revisados.",
    "rev.pill": "Cambios por revisar",
    "whole.open": "Leer y editar todo el libro",
    "whole.jump": "Ir a un capítulo",
    "book.importNewer": "Traer una copia más nueva",
    "book.chapters": "Capítulos ({n})",
    "book.backToBook": "Volver al libro",
    "ch.historyShort": "Versiones de este capítulo",
    "v.fromPolish": "Cambios de tu asistente, aceptados por ti",
    "hist.open": "Historial del libro",
    "hist.lede": "Todo el libro en momentos a los que vale la pena volver.",
    "hist.save": "Guardar esta versión",
    "hist.savePrompt": "Nombre para esta versión del libro, por ejemplo «Enviado a la editorial»",
    "hist.saved": "Guardado.",
    "hist.empty": "Aún no hay nada aquí.",
    "hist.import": "Traído de {file}",
    "hist.importNoFile": "Traído de un archivo",
    "hist.polish": "Antes de pulir",
    "hist.beforeKeep": "Antes de aceptar todos los cambios",
    "hist.beforeRestore": "Antes de volver atrás",
    "hist.manual": "Guardado por ti",
    "hist.same": "El libro está igual que entonces.",
    "hist.changed": "{n} capítulos cambiaron desde entonces",
    "hist.restore": "Volver a esta versión",
    "hist.restoreConfirm": "¿Dejar todo el libro como estaba entonces?",
    "hist.restored": "El libro volvió a como estaba. No se perdió nada.",
    "hist.restoreNote": "Primero se guarda el libro tal como está ahora, para que puedas volver a él.",
    "notes.foundTitle": "Tu asistente ya escribió notas sobre este libro",
    "notes.foundLede": "Tráelas para ver cada punto junto al capítulo al que se refiere y pedir a tu asistente que las aplique.",
    "notes.inChat": "En tu chat, {when}",
    "notes.inFile": "{name}, guardado {when}",
    "notes.use": "Usar estas notas",
    "notes.notThese": "Estas no",
    "notes.reading": "Tu asistente está ordenando sus notas por capítulo…",
    "notes.readingNote": "Tarda uno o dos minutos. Puedes cerrar esta página.",
    "notes.title": "Las notas de tu asistente",
    "notes.summary": "{points} puntos, en {chapters} capítulos y sobre todo el libro.",
    "notes.none": "En estas notas no hay puntos que cambiar.",
    "notes.open": "Ver las notas",
    "notes.again": "Intentar de nuevo",
    "notes.lede": "De {source}",
    "notes.applyAll": "Aplicar las notas",
    "notes.applyOne": "Aplicar a este capítulo",
    "notes.started": "Tu asistente está aplicando las notas. Revisarás cada cambio.",
    "notes.whole": "Todo el libro",
    "notes.full": "Las notas completas",
    "notes.kind.spelling": "Ortografía",
    "notes.kind.grammar": "Gramática",
    "notes.kind.style": "Estilo",
    "notes.kind.structure": "Estructura",
    "notes.kind.facts": "Datos",
    "notes.kind.other": "Nota",
    "notes.applyNote": "Tu asistente puede hacer los cambios de ortografía, gramática y estilo por ti, capítulo a capítulo. Los puntos sobre datos y la estructura del libro los decides tú, así que no los toca. Nada cambia hasta que aceptes cada cambio.",
    "notes.youDecide": "Decides tú",
    "found.inDocuments": "en Documentos",
    "found.inDesktop": "en el Escritorio",
  },
  zh: {
    'app.name': '书稿', 'crumb.dashboard': '控制台',
    'lib.title': '你的书',
        'lib.empty': '还没有书。新建一本，或者导入你已有的 Word 书稿。',
    'lib.newTitle': '书名', 'lib.start': '开始写一本书',
    'lib.import': '导入 Word 文件', 'lib.importHint': 'Word（.docx）或文本文件。会按标题分出章节。',
    'lib.private': '所有内容都只保存在这台设备上。',
    'lib.stats': '{chapters} 章，共 {words} 字', 'lib.edited': '{when}编辑',
    'book.back': '所有书', 'book.addChapter': '添加一章', 'book.import': '从 Word 导入',
    'book.importHint': '标题相同的章节会添加一个新版本，其他章节会加到最后。',
    'book.download': '下载', 'book.downloadWord': 'Word（.docx）', 'book.downloadText': '文本（.txt）',
    'book.arrange': '调整顺序', 'book.done': '完成', 'book.up': '上移', 'book.down': '下移',
    'book.rename': '改名', 'book.renamePrompt': '书名',
    'book.noChapters': '还没有章节。添加第一章，或者从 Word 导入书稿。',
    'book.removed': '已移除的章节（{n}）', 'book.bringBack': '放回书中',
    'ch.untitled': '第 {n} 章', 'ch.titlePlaceholder': '章节标题', 'ch.placeholder': '开始写作…',
    'ch.saved': '已保存', 'ch.saving': '正在保存…',
    'ch.offline': '还没有保存。请检查网络连接，会自动重试。',
    'ch.words': '{n} 字', 'ch.versions': '版本（{n}）', 'ch.back': '章节',
    'ch.prev': '上一章', 'ch.next': '下一章',
    'ch.remove': '移除本章',
    'ch.removeConfirm': '要把“{title}”从书中移除吗？之后可以在“已移除的章节”里放回来。',
    'ch.removedNote': '这一章目前不在书中。',
    'ch.wordsWhen': '{words} 字，{when}编辑',
    'v.lede': '每次坐下来写作都会开始一个新版本。给版本起个名字，以后更容易找到。',
    'v.current': '当前', 'v.n': '版本 {n}',
    'v.read': '阅读', 'v.compare': '比较', 'v.restore': '恢复', 'v.name': '命名',
    'v.namePrompt': '给这个版本起个名字，比如“已发给编辑”',
    'v.restored': '已恢复为最新版本，什么都没有丢。',
    'v.alreadyCurrent': '这已经是当前的文字了。',
    'v.fromRestore': '从版本 {n} 恢复', 'v.fromImport': '从 {file} 导入',
    'v.fromImportNoFile': '从文件导入', 'v.fromAgent': '由你的助手修改',
    'v.backToWriting': '回到写作', 'v.restoreThis': '恢复这个版本',
    'cmp.title': '比较版本', 'cmp.from': '较早', 'cmp.to': '较新',
    'cmp.added': '新增 {n} 字', 'cmp.removed': '删去 {n} 字',
    'cmp.same': '这两个版本完全相同。',
    'cmp.legend': '新增的文字带下划线，删去的文字带删除线。',
    'cmp.fold': '显示 {n} 行未改动的内容',
    'imp.title': '导入你的书', 'imp.reading': '正在读取文件…',
    'imp.found': '{chapters} 章，共 {words} 字。',
    'imp.one': '没有找到章节标题，所以会作为一章导入。之后可以再添加章节。',
    'imp.new': '新章节', 'imp.changed': '新版本', 'imp.same': '没有变化',
    'imp.go': '导入', 'imp.cancel': '取消', 'imp.done': '已导入。',
    'imp.nothing': '每一章都和这里的一样，没有需要导入的内容。',
    'err.type': '无法读取这种文件。请使用 Word（.docx）或文本（.txt）文件。',
    'err.unreadable': '无法读取这个 Word 文件。请在 Word 中重新另存为 .docx 后再试。',
    'err.empty': '这个文件里没有文字。',
    'err.big': '文件太大了，上限是 24 MB。',
    'err.generic': '出了点问题，请再试一次。',
    'err.missing': '这个内容已经不在了。',
    "lib.lede": "和你的助手一起编辑、润色你的书。每个版本都会保留，可以比较，也可以回到以前的版本。",
    "lib.startNew": "从头开始写一本新书",
    "found.title": "你的书已经在 Sudo 上了",
    "found.lede": "这是你发给助手的文件。在这里打开，就能编辑和润色。",
    "found.sent": "{words} 字，{when}发送",
    "found.saved": "{words} 字，{when}保存",
    "found.open": "在这里打开",
    "pol.title": "润色你的书",
    "pol.lede": "助手会一章一章地读，并给出修改建议。保留哪些由你决定。",
    "pol.light": "只改拼写和语法",
    "pol.lightSub": "只修正错误，每句话仍是你的原话。",
    "pol.smooth": "让文字更通顺",
    "pol.smoothSub": "同时理顺别扭或重复的句子，保留你的风格。",
    "pol.custom": "按我的要求",
    "pol.customSub": "告诉助手要注意什么。",
    "pol.notePlaceholder": "例如：保留我用的阿拉伯语词，让对话听起来更自然",
    "pol.whichAll": "整本书",
    "pol.whichSome": "{n} 章",
    "pol.start": "开始润色",
    "pol.pickOne": "请至少选择一章。",
    "pol.needNote": "请写下助手要做什么。",
    "pol.already": "助手已经在润色这本书了。",
    "pol.safe": "它会自己进行，你可以关掉这个页面。只有你保留修改时，书才会改变。",
    "pol.running": "正在润色第 {n} 章，共 {total} 章",
    "pol.runningNote": "你可以关掉这个页面。修改会在这里等你审阅。",
    "pol.stop": "停止",
    "pol.someFailed": "有 {n} 章没能润色，可以再试一次。",
    "pol.credit": "润色已停止：额度用完了。请在设置中充值后再开始。",
    "pol.noAgent": "润色需要助手连接一个 AI 模型。请先在设置中配置。",
    "pol.failed": "润色已停止，因为助手没有回应。请过一会儿再试。",
    "rev.ready": "{n} 章的修改已经好了",
    "rev.readyNote": "看看助手改了什么，保留你喜欢的。",
    "rev.open": "审阅修改",
    "rev.lede": "审阅助手的修改",
    "rev.keepAll": "全部保留（{n}）",
    "rev.keepAllConfirm": "保留全部 {n} 章的修改吗？之后仍可以在“书的历史”里回到以前。",
    "rev.keptAll": "已保留。之前的书在“书的历史”里。",
    "rev.count": "还有 {total} 章待审阅",
    "rev.editedSince": "助手修改之后，你又改过这一章。保留助手的修改会替换你之后的改动；你的改动仍保存在本章的历史里。",
    "rev.keep": "保留这些修改",
    "rev.leave": "保持原样",
    "rev.kept": "已保留。",
    "rev.allDone": "所有修改都审阅完了。",
    "rev.pill": "有待审阅的修改",
    "whole.open": "阅读和编辑整本书",
    "whole.jump": "跳到某一章",
    "book.importNewer": "导入更新的版本",
    "book.chapters": "章节（{n}）",
    "book.backToBook": "回到这本书",
    "ch.historyShort": "本章的版本",
    "v.fromPolish": "助手的修改，由你保留",
    "hist.open": "书的历史",
    "hist.lede": "整本书在值得回去的时刻的样子。",
    "hist.save": "保存这个版本",
    "hist.savePrompt": "给这一版书起个名字，比如“已交给出版社”",
    "hist.saved": "已保存。",
    "hist.empty": "这里还没有内容。",
    "hist.import": "从 {file} 导入",
    "hist.importNoFile": "从文件导入",
    "hist.polish": "润色之前",
    "hist.beforeKeep": "全部保留修改之前",
    "hist.beforeRestore": "回到以前之前",
    "hist.manual": "由你保存",
    "hist.same": "现在的书和当时一样。",
    "hist.changed": "从那以后有 {n} 章改动过",
    "hist.restore": "回到这个版本",
    "hist.restoreConfirm": "把整本书恢复成当时的样子吗？",
    "hist.restored": "书已恢复原样，什么都没有丢。",
    "hist.restoreNote": "会先保存现在的书，你随时可以再回来。",
    "notes.foundTitle": "你的助手已经为这本书写过笔记",
    "notes.foundLede": "导入后，每一条都会显示在对应的章节旁边，还可以让助手直接按笔记修改。",
    "notes.inChat": "在你的聊天里，{when}",
    "notes.inFile": "{name}，{when}保存",
    "notes.use": "使用这些笔记",
    "notes.notThese": "不是这些",
    "notes.reading": "助手正在按章节整理笔记…",
    "notes.readingNote": "需要一两分钟，你可以关掉这个页面。",
    "notes.title": "助手的笔记",
    "notes.summary": "共 {points} 条，涉及 {chapters} 章和整本书。",
    "notes.none": "这些笔记里没有需要修改的地方。",
    "notes.open": "查看笔记",
    "notes.again": "再试一次",
    "notes.lede": "来自{source}",
    "notes.applyAll": "按笔记修改",
    "notes.applyOne": "只改这一章",
    "notes.started": "助手正在按笔记修改，之后你会逐条审阅。",
    "notes.whole": "整本书",
    "notes.full": "完整笔记",
    "notes.kind.spelling": "拼写",
    "notes.kind.grammar": "语法",
    "notes.kind.style": "文风",
    "notes.kind.structure": "结构",
    "notes.kind.facts": "事实",
    "notes.kind.other": "备注",
    "notes.applyNote": "助手可以一章一章地替你改拼写、语法和文风。关于事实和全书结构的问题由你决定，助手不会改动。只有你保留每处修改，书才会改变。",
    "notes.youDecide": "由你决定",
    "found.inDocuments": "在“文档”里",
    "found.inDesktop": "在桌面上",
  },
  ar: {
    'app.name': 'الكتاب', 'crumb.dashboard': 'لوحة التحكم',
    'lib.title': 'كتبك',
        'lib.empty': 'لا توجد كتب بعد. ابدأ كتابًا، أو أحضر كتابًا لديك في ملف Word.',
    'lib.newTitle': 'عنوان الكتاب', 'lib.start': 'ابدأ كتابًا',
    'lib.import': 'أحضر ملف Word', 'lib.importHint': 'ملف ⁨Word (.docx)⁩ أو ملف نصي. تُستخرج الفصول من عناوينه.',
    'lib.private': 'كل شيء يبقى على هذا الجهاز.',
    'lib.stats': '{words} كلمة في {chapters} فصول', 'lib.edited': 'آخر تعديل {when}',
    'book.back': 'كل الكتب', 'book.addChapter': 'أضف فصلًا', 'book.import': 'أحضر من Word',
    'book.importHint': 'الفصل الذي يحمل نفس عنوان فصل موجود هنا يحصل على نسخة جديدة. وتُضاف الفصول الأخرى في النهاية.',
    'book.download': 'تنزيل', 'book.downloadWord': 'ملف Word', 'book.downloadText': 'ملف نصي',
    'book.arrange': 'ترتيب', 'book.done': 'تم', 'book.up': 'إلى الأعلى', 'book.down': 'إلى الأسفل',
    'book.rename': 'إعادة التسمية', 'book.renamePrompt': 'عنوان الكتاب',
    'book.noChapters': 'لا توجد فصول بعد. أضف الفصل الأول، أو أحضر كتابك من Word.',
    'book.removed': 'الفصول المحذوفة ({n})', 'book.bringBack': 'أعِده',
    'ch.untitled': 'الفصل {n}', 'ch.titlePlaceholder': 'عنوان الفصل', 'ch.placeholder': 'ابدأ الكتابة…',
    'ch.saved': 'تم الحفظ', 'ch.saving': 'جارٍ الحفظ…',
    'ch.offline': 'لم يُحفظ بعد. تحقق من الاتصال، وستستمر المحاولة.',
    'ch.words': '{n} كلمة', 'ch.versions': 'النسخ ({n})', 'ch.back': 'الفصول',
    'ch.prev': 'الفصل السابق', 'ch.next': 'الفصل التالي',
    'ch.remove': 'احذف الفصل',
    'ch.removeConfirm': 'هل تحذف «{title}» من الكتاب؟ يمكنك إعادته من الفصول المحذوفة.',
    'ch.removedNote': 'هذا الفصل ليس في الكتاب الآن.',
    'ch.wordsWhen': '{words} كلمة. آخر تعديل {when}',
    'v.lede': 'تبدأ نسخة جديدة في كل مرة تجلس فيها للكتابة. سمِّ نسخة لتجدها بسهولة لاحقًا.',
    'v.current': 'الحالية', 'v.n': 'النسخة {n}',
    'v.read': 'اقرأ', 'v.compare': 'قارن', 'v.restore': 'استرجع', 'v.name': 'سمِّ',
    'v.namePrompt': 'اسم لهذه النسخة، مثل «أُرسلت إلى المحرر»',
    'v.restored': 'استُرجعت كأحدث نسخة، ولم يضِع شيء.',
    'v.alreadyCurrent': 'هذا هو النص الحالي بالفعل.',
    'v.fromRestore': 'مسترجعة من النسخة {n}', 'v.fromImport': 'أُحضرت من {file}',
    'v.fromImportNoFile': 'أُحضرت من ملف', 'v.fromAgent': 'غيّرها مساعدك',
    'v.backToWriting': 'عودة إلى الكتابة', 'v.restoreThis': 'استرجع هذه النسخة',
    'cmp.title': 'قارن بين النسخ', 'cmp.from': 'الأقدم', 'cmp.to': 'الأحدث',
    'cmp.added': 'أُضيفت {n} كلمة', 'cmp.removed': 'حُذفت {n} كلمة',
    'cmp.same': 'هاتان النسختان متطابقتان.',
    'cmp.legend': 'تحت النص المضاف خط، والنص المحذوف مشطوب.',
    'cmp.fold': 'اعرض {n} سطرًا بلا تغيير',
    'imp.title': 'أحضر كتابك', 'imp.reading': 'جارٍ قراءة الملف…',
    'imp.found': '{chapters} فصول، {words} كلمة.',
    'imp.one': 'لم نجد عناوين فصول، لذا سيدخل كفصل واحد. يمكنك إضافة فصول بعد ذلك.',
    'imp.new': 'جديد', 'imp.changed': 'نسخة جديدة', 'imp.same': 'بلا تغيير',
    'imp.go': 'أحضره', 'imp.cancel': 'إلغاء', 'imp.done': 'تم الإحضار.',
    'imp.nothing': 'كل الفصول مطابقة لما هنا. لا يوجد ما يُحضَر.',
    'err.type': 'لا يمكن قراءة هذا النوع من الملفات. استخدم ملف ⁨Word (.docx)⁩ أو ملفًا نصيًا ⁨(.txt)⁩.',
    'err.unreadable': 'تعذّرت قراءة ملف Word هذا. احفظه من جديد في Word بصيغة ⁨.docx⁩ ثم حاول مرة أخرى.',
    'err.empty': 'لا يوجد نص في هذا الملف.',
    'err.big': 'الملف كبير جدًا. الحد الأقصى 24 ميغابايت.',
    'err.generic': 'حدث خطأ ما. حاول مرة أخرى.',
    'err.missing': 'لم يعد هذا موجودًا.',
    "lib.lede": "حرّر كتابك ونقّحه مع مساعدك. تُحفظ كل نسخة، فتستطيع المقارنة والرجوع.",
    "lib.startNew": "ابدأ كتابًا جديدًا من الصفر",
    "found.title": "كتابك موجود بالفعل على Sudo",
    "found.lede": "أرسلته إلى مساعدك. افتحه هنا لتحرّره وتنقّحه.",
    "found.sent": "{words} كلمة. أُرسل {when}",
    "found.saved": "{words} كلمة. حُفظ {when}",
    "found.open": "افتحه هنا",
    "pol.title": "نقّح كتابك",
    "pol.lede": "يمرّ مساعدك عليه فصلًا بعد فصل ويقترح تعديلات، وأنت تقرّر ما تحتفظ به.",
    "pol.light": "الإملاء والنحو فقط",
    "pol.lightSub": "تُصحَّح الأخطاء، وتبقى كل جملة كما كتبتها.",
    "pol.smooth": "اجعله سلسًا",
    "pol.smoothSub": "ويفكّ أيضًا الجمل الركيكة أو المكررة، بأسلوبك أنت.",
    "pol.custom": "تعليماتي الخاصة",
    "pol.customSub": "أخبر مساعدك بما يبحث عنه.",
    "pol.notePlaceholder": "مثلًا: احتفظ بكلماتي العامية، واجعل الحوار أكثر طبيعية",
    "pol.whichAll": "الكتاب كله",
    "pol.whichSome": "{n} فصول",
    "pol.start": "ابدأ التنقيح",
    "pol.pickOne": "اختر فصلًا واحدًا على الأقل.",
    "pol.needNote": "اكتب ما يجب أن يفعله مساعدك.",
    "pol.already": "مساعدك ينقّح هذا الكتاب بالفعل.",
    "pol.safe": "يعمل وحده، فيمكنك إغلاق هذه الصفحة. لا يتغيّر كتابك إلا حين تحتفظ بتعديل.",
    "pol.running": "جارٍ تنقيح الفصل {n} من {total}",
    "pol.runningNote": "يمكنك إغلاق هذه الصفحة. ستنتظرك التعديلات هنا لمراجعتها.",
    "pol.stop": "إيقاف",
    "pol.someFailed": "تعذّر تنقيح {n} فصول. يمكنك المحاولة مرة أخرى.",
    "pol.credit": "توقف التنقيح: نفد رصيدك. أضف المزيد من الإعدادات ثم ابدأ من جديد.",
    "pol.noAgent": "يحتاج التنقيح إلى ربط مساعدك بنموذج ذكاء اصطناعي. اضبطه أولًا من الإعدادات.",
    "pol.failed": "توقف التنقيح لأن مساعدك لم يرد. حاول مرة أخرى بعد قليل.",
    "rev.ready": "التعديلات جاهزة لـ{n} فصول",
    "rev.readyNote": "راجع ما غيّره مساعدك واحتفظ بما يعجبك.",
    "rev.open": "راجع التعديلات",
    "rev.lede": "راجع تعديلات مساعدك",
    "rev.keepAll": "احتفظ بها كلها ({n})",
    "rev.keepAllConfirm": "هل تحتفظ بتعديلات الفصول الـ{n} كلها؟ يمكنك الرجوع لاحقًا من سجل الكتاب.",
    "rev.keptAll": "تم. كتابك السابق محفوظ في سجل الكتاب.",
    "rev.count": "متبقٍّ للمراجعة: {total}",
    "rev.editedSince": "غيّرت هذا الفصل بعد أن عدّله مساعدك. الاحتفاظ بتعديله يحلّ محل تغييرك اللاحق، ويبقى تغييرك في سجل الفصل.",
    "rev.keep": "احتفظ بهذه التعديلات",
    "rev.leave": "اتركه كما كان",
    "rev.kept": "تم الاحتفاظ.",
    "rev.allDone": "روجعت كل التعديلات.",
    "rev.pill": "تعديلات للمراجعة",
    "whole.open": "اقرأ الكتاب كله وحرّره",
    "whole.jump": "انتقل إلى فصل",
    "book.importNewer": "أحضر نسخة أحدث",
    "book.chapters": "الفصول ({n})",
    "book.backToBook": "عودة إلى الكتاب",
    "ch.historyShort": "نسخ هذا الفصل",
    "v.fromPolish": "تعديلات مساعدك، احتفظت بها أنت",
    "hist.open": "سجل الكتاب",
    "hist.lede": "الكتاب كله في لحظات تستحق الرجوع إليها.",
    "hist.save": "احفظ هذه النسخة",
    "hist.savePrompt": "اسم لهذه النسخة من الكتاب، مثل «أُرسلت إلى الناشر»",
    "hist.saved": "تم الحفظ.",
    "hist.empty": "لا شيء هنا بعد.",
    "hist.import": "أُحضر من {file}",
    "hist.importNoFile": "أُحضر من ملف",
    "hist.polish": "قبل التنقيح",
    "hist.beforeKeep": "قبل الاحتفاظ بكل التعديلات",
    "hist.beforeRestore": "قبل الرجوع",
    "hist.manual": "حفظته أنت",
    "hist.same": "الكتاب الآن كما كان حينها.",
    "hist.changed": "تغيّر {n} فصول منذ ذلك الحين",
    "hist.restore": "ارجع إلى هذه النسخة",
    "hist.restoreConfirm": "هل تعيد الكتاب كله إلى ما كان عليه حينها؟",
    "hist.restored": "عاد الكتاب كما كان، ولم يضِع شيء.",
    "hist.restoreNote": "يُحفظ الكتاب بحالته الآن أولًا، لتستطيع الرجوع إليه.",
    "notes.foundTitle": "كتب مساعدك ملاحظات عن هذا الكتاب من قبل",
    "notes.foundLede": "أحضرها لترى كل نقطة بجانب الفصل الذي تخصه، ودع مساعدك يطبّقها.",
    "notes.inChat": "في محادثتك، {when}",
    "notes.inFile": "{name}، حُفظ {when}",
    "notes.use": "استخدم هذه الملاحظات",
    "notes.notThese": "ليست هذه",
    "notes.reading": "يرتّب مساعدك ملاحظاته حسب الفصول…",
    "notes.readingNote": "يستغرق ذلك دقيقة أو دقيقتين. يمكنك إغلاق هذه الصفحة.",
    "notes.title": "ملاحظات مساعدك",
    "notes.summary": "{points} نقطة، في {chapters} فصول وعن الكتاب كله.",
    "notes.none": "لم نجد في هذه الملاحظات نقاطًا تحتاج إلى تغيير.",
    "notes.open": "اعرض الملاحظات",
    "notes.again": "حاول مرة أخرى",
    "notes.lede": "من {source}",
    "notes.applyAll": "طبّق الملاحظات",
    "notes.applyOne": "طبّقها على هذا الفصل",
    "notes.started": "يطبّق مساعدك الملاحظات الآن، وستراجع كل تعديل.",
    "notes.whole": "الكتاب كله",
    "notes.full": "الملاحظات كاملة",
    "notes.kind.spelling": "إملاء",
    "notes.kind.grammar": "نحو",
    "notes.kind.style": "أسلوب",
    "notes.kind.structure": "بنية",
    "notes.kind.facts": "معلومات",
    "notes.kind.other": "ملاحظة",
    "notes.applyNote": "يستطيع مساعدك إجراء تعديلات الإملاء والنحو والأسلوب عنك، فصلًا بعد فصل. أما النقاط المتعلقة بالمعلومات وبنية الكتاب فالقرار فيها لك، فلا يلمسها. لا يتغيّر شيء حتى تحتفظ بكل تعديل.",
    "notes.youDecide": "القرار لك",
    "found.inDocuments": "في المستندات",
    "found.inDesktop": "على سطح المكتب",
  },
};

let LANG = 'en';
let routing = 0;
const t = (k, vars) => {
  let s = (WORDS[LANG] && WORDS[LANG][k]) || WORDS.en[k] || k;
  if (vars) for (const [name, value] of Object.entries(vars)) s = s.split('{' + name + '}').join(String(value));
  return s;
};
const num = n => new Intl.NumberFormat(LANG).format(n || 0);
const $ = id => document.getElementById(id);
const main = $('main');

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text;
  return e;
}
const ICONS = {
  plus: 'M12 5v14M5 12h14',
  back: 'M15 18l-6-6 6-6',
  next: 'M9 18l6-6-6-6',
  up: 'M18 15l-6-6-6 6',
  down: 'M6 9l6 6 6-6',
  upload: 'M12 16V4M7 9l5-5 5 5M5 20h14',
  download: 'M12 4v12M7 11l5 5 5-5M5 20h14',
  history: 'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2',
  pen: 'M4 20h4L19 9l-4-4L4 16v4zM14 6l4 4',
};
function icon(name, flip) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'icon' + (flip ? ' flip' : ''));
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', ICONS[name]);
  svg.append(p);
  return svg;
}
function button(label, cls, onClick, iconName, flip) {
  const b = el('button', 'btn ' + (cls || ''));
  b.type = 'button';
  if (iconName) b.append(icon(iconName, flip));
  if (label) b.append(document.createTextNode(label));
  if (onClick) b.addEventListener('click', onClick);
  return b;
}
function link(label, cls, href, iconName, flip) {
  const a = el('a', 'btn ' + (cls || ''));
  a.href = href;
  if (iconName) a.append(icon(iconName, flip));
  a.append(document.createTextNode(label));
  return a;
}

let toastTimer;
function toast(msg) {
  const box = $('toast');
  box.textContent = msg;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 3600);
}

async function api(path, opts = {}) {
  // A page that was left while it loaded must not draw over the next one.
  const gen = routing;
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.json !== undefined) { init.body = JSON.stringify(opts.json); init.headers['Content-Type'] = 'application/json'; }
  if (opts.body !== undefined) init.body = opts.body;
  const r = await fetch('api/' + path, init);
  let data = {};
  try { data = await r.json(); } catch (_) {}
  if (!r.ok) { const e = new Error(data.error || 'failed'); e.code = r.status; e.key = data.error; throw e; }
  if (init.method === 'GET' && gen !== routing) throw Object.assign(new Error('stale'), { stale: true });
  return data;
}
function errorText(e) {
  if (!e) return t('err.generic');
  if (e.code === 404) return t('err.missing');
  if (e.code === 413) return t('err.big');
  return { type: t('err.type'), unreadable: t('err.unreadable'), empty: t('err.empty') }[e.key] || t('err.generic');
}

function when(ts) {
  if (!ts) return '';
  const diff = Math.round((ts * 1000 - Date.now()) / 1000);
  const rtf = new Intl.RelativeTimeFormat(LANG, { numeric: 'auto' });
  const a = Math.abs(diff);
  if (a < 60) return rtf.format(0, 'second');
  if (a < 3600) return rtf.format(Math.round(diff / 60), 'minute');
  if (a < 86400) return rtf.format(Math.round(diff / 3600), 'hour');
  if (a < 86400 * 7) return rtf.format(Math.round(diff / 86400), 'day');
  return new Intl.DateTimeFormat(LANG, { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(ts * 1000));
}
function stamp(ts) {
  return new Intl.DateTimeFormat(LANG, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
    .format(new Date(ts * 1000));
}

function setBand(title, lede) {
  $('band-title').textContent = title || '';
  $('band-lede').textContent = lede || '';
  document.title = title ? `${title} · ${t('app.name')}` : t('app.name');
}
function clear() { main.replaceChildren(); }

// ── Writing state (autosave) ─────────────────────────────────────────────────
const writer = { book: null, chapter: null, base: null, dirty: false, timer: null, saving: null, retry: null };

function writerPayload() {
  const ed = $('editor'), title = $('chapter-title');
  return { text: ed ? ed.value : '', title: title ? title.value : undefined, base: writer.base };
}
function setStatus(kind) {
  const s = $('save-status');
  if (!s) return;
  s.classList.toggle('bad', kind === 'offline');
  s.textContent = kind === 'saving' ? t('ch.saving') : kind === 'offline' ? t('ch.offline') : t('ch.saved');
}
function scheduleSave(delay = 1200) {
  writer.dirty = true;
  setStatus('saving');
  clearTimeout(writer.timer);
  writer.timer = setTimeout(saveNow, delay);
}
async function saveNow() {
  clearTimeout(writer.timer);
  if (!writer.chapter || !writer.dirty) return;
  if (writer.saving) { await writer.saving; if (!writer.dirty) return; }
  const body = writerPayload();
  writer.dirty = false;
  const run = (async () => {
    try {
      const out = await api(`books/${writer.book}/chapters/${writer.chapter}`, { method: 'PUT', json: body });
      if (out.version) {
        writer.base = out.version.n;
        const w = $('word-count');
        if (w) w.textContent = t('ch.words', { n: num(out.version.words) });
        const vb = $('versions-btn');
        if (vb && out.version.n) vb.lastChild.textContent = t('ch.versions', { n: num(out.version.n) });
      }
      clearTimeout(writer.retry);
      setStatus(writer.dirty ? 'saving' : 'saved');
    } catch (e) {
      writer.dirty = true;
      setStatus('offline');
      clearTimeout(writer.retry);
      writer.retry = setTimeout(saveNow, 5000);
    }
  })();
  writer.saving = run;
  await run;
  writer.saving = null;
  if (writer.dirty) scheduleSave(400);
}
function leaveWriter() {
  if (writer.chapter && writer.dirty) {
    const body = writerPayload();
    try {
      navigator.sendBeacon(`api/books/${writer.book}/chapters/${writer.chapter}`,
        new Blob([JSON.stringify(body)], { type: 'application/json' }));
      writer.dirty = false;
    } catch (_) {}
  }
}
window.addEventListener('pagehide', leaveWriter);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') leaveWriter(); });
window.addEventListener('beforeunload', e => { if (writer.dirty) { leaveWriter(); } });

// ── Views ────────────────────────────────────────────────────────────────────

async function foundDocuments(imported) {
  // Long documents the owner already sent their agent (the dashboard looks).
  try {
    const r = await fetch('../../api/documents/found', { credentials: 'same-origin' });
    if (!r.ok) return [];
    const { documents } = await r.json();
    return (documents || []).filter(d => !(imported || []).includes(d.id));
  } catch (_) { return []; }
}

async function openFound(doc, bookId) {
  clear();
  setBand(t('imp.title'), doc.name);
  main.append(el('section', 'card', t('imp.reading')));
  try {
    const r = await fetch('../../api/documents/raw?id=' + encodeURIComponent(doc.id), { credentials: 'same-origin' });
    if (!r.ok) throw Object.assign(new Error('missing'), { code: r.status });
    const name = decodeURIComponent(r.headers.get('X-File-Name') || doc.name);
    const blob = await r.blob();
    importFlow(new File([blob], name), bookId || null, doc.id);
  } catch (e) {
    clear();
    main.append(el('section', 'card', errorText(e)));
  }
}

async function viewLibrary() {
  setBand(t('lib.title'), t('lib.lede'));
  const { books, imported_documents } = await api('books');
  const found = await foundDocuments(imported_documents);
  clear();
  if (books.length === 1 && !found.length && !sessionStorage.getItem('book-stay-library') && !location.hash) {
    location.replace('#/b/' + books[0].id);
    return;
  }
  if (found.length) {
    const card = el('section', 'card found');
    card.append(el('h2', '', t('found.title')), el('p', '', t('found.lede')));
    const list = el('ul', 'list');
    list.style.marginTop = '12px';
    found.forEach(d => {
      const li = el('li', 'row');
      const m = el('span', 'main');
      m.append(el('span', 'title', d.name),
        el('span', 'sub', t(d.sent ? 'found.sent' : 'found.saved', { words: num(d.words), when: when(d.modified) })
          + (d.where === 'Documents' || d.where === 'Desktop' ? ' · ' + t('found.in' + d.where) : '')));
      li.append(m, button(t('found.open'), 'primary', () => openFound(d)));
      list.append(li);
    });
    card.append(list);
    main.append(card);
  }
  if (books.length) {
    const list = el('ul', 'list');
    if (found.length) list.style.marginTop = '14px';
    books.forEach(b => {
      const li = el('li');
      const a = el('a', 'row book-row');
      a.href = '#/b/' + b.id;
      const m = el('span', 'main');
      m.append(el('span', 'title', b.title),
        el('span', 'sub', t('lib.stats', { words: num(b.words), chapters: num(b.chapters) })));
      a.append(m, el('span', 'end', t('lib.edited', { when: when(b.updated) })));
      li.append(a);
      list.append(li);
    });
    main.append(list);
  }

  const imp = el('section', 'card');
  imp.style.marginTop = '14px';
  imp.append(el('h2', '', t('lib.import')), el('p', '', t('lib.importHint')));
  const row = el('div', 'toolbar');
  row.style.margin = '12px 0 0';
  row.append(filePicker(t('lib.import'), books.length || found.length ? '' : 'primary', null));
  imp.append(row, el('p', 'microcopy', t('lib.private')));
  main.append(imp);

  const start = el('details', 'removed');
  start.append(el('summary', '', t('lib.startNew')));
  const form = el('form', 'inline-form');
  form.style.marginTop = '8px';
  const input = el('input', 'input');
  input.placeholder = t('lib.newTitle');
  input.setAttribute('aria-label', t('lib.newTitle'));
  input.maxLength = 200;
  const go = button(t('lib.start'), '', null, 'plus');
  go.type = 'submit';
  form.append(input, go);
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const title = input.value.trim();
    if (!title) { input.focus(); return; }
    go.disabled = true;
    try {
      const b = await api('books', { method: 'POST', json: { title } });
      const c = await api(`books/${b.id}/chapters`, { method: 'POST', json: { title: t('ch.untitled', { n: 1 }) } });
      location.hash = `#/b/${b.id}/c/${c.id}`;
    } catch (err) { toast(errorText(err)); go.disabled = false; }
  });
  start.append(form);
  main.append(start);
}

function filePicker(label, cls, bookId) {
  const wrap = el('label', 'btn ' + (cls || ''));
  wrap.append(icon('upload'), document.createTextNode(label));
  const f = el('input');
  f.type = 'file';
  f.accept = '.docx,.txt,.md,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain';
  f.hidden = true;
  f.addEventListener('change', () => { if (f.files[0]) importFlow(f.files[0], bookId); f.value = ''; });
  wrap.append(f);
  return wrap;
}

async function importFlow(file, bookId, docId) {
  leaveWriter();
  clear();
  setBand(t('imp.title'), file.name);
  const card = el('section', 'card');
  card.append(el('p', '', t('imp.reading')));
  main.append(card);
  const q = `name=${encodeURIComponent(file.name)}&book=${encodeURIComponent(bookId || '')}` +
            `&untitled=${encodeURIComponent(t('ch.untitled'))}&doc=${encodeURIComponent(docId || '')}`;
  let preview;
  try {
    preview = await api('import?' + q, { method: 'POST', body: file });
  } catch (e) {
    card.replaceChildren(el('p', 'status bad', errorText(e)));
    const back = link(t('imp.cancel'), '', bookId ? '#/b/' + bookId : '#/');
    back.style.marginTop = '12px';
    card.append(back);
    return;
  }
  card.replaceChildren();
  const chapters = preview.chapters;
  card.append(el('h2', '', t('imp.found', { chapters: num(chapters.length), words: num(preview.words) })));
  if (chapters.length === 1 && !chapters[0].title) card.append(el('p', '', t('imp.one')));
  let titleInput = null;
  if (!bookId) {
    const field = el('label', 'field');
    field.style.marginTop = '12px';
    field.append(el('span', '', t('lib.newTitle')));
    titleInput = el('input', 'input');
    titleInput.value = preview.title || '';
    titleInput.maxLength = 200;
    field.append(titleInput);
    card.append(field);
  }
  const list = el('ul', 'list import-list');
  chapters.forEach((c, i) => {
    const li = el('li', 'row');
    const m = el('span', 'main');
    m.append(el('span', 'title', c.title || t('ch.untitled', { n: i + 1 })), el('span', 'sub', t('ch.words', { n: num(c.words) })));
    const pill = el('span', 'pill' + (c.status === 'new' ? ' blue' : c.status === 'changed' ? ' rust' : ''), t('imp.' + c.status));
    li.append(el('span', 'num', num(i + 1)), m, pill);
    list.append(li);
  });
  card.append(list);
  const nothing = chapters.every(c => c.status === 'same');
  if (nothing) card.append(el('p', '', t('imp.nothing')));
  const bar = el('div', 'toolbar');
  bar.style.margin = '0';
  const go = button(t('imp.go'), 'primary', async () => {
    go.disabled = true;
    try {
      const title = titleInput ? (titleInput.value.trim() || preview.title) : '';
      const out = await api(`import?${q}&commit=1&title=${encodeURIComponent(title)}`, { method: 'POST', body: file });
      toast(t('imp.done'));
      location.hash = '#/b/' + out.book;
    } catch (e) { toast(errorText(e)); go.disabled = false; }
  });
  go.disabled = nothing;
  bar.append(go, link(t('imp.cancel'), 'quiet', bookId ? '#/b/' + bookId : '#/'));
  card.append(bar);
}

let arranging = false;
let polishTimer = null;

function polishProblem(reason) {
  const r = (reason || '').toLowerCase();
  if (r.includes('credit')) return t('pol.credit');
  if (r.includes('no-agent') || r.includes('not configured')) return t('pol.noAgent');
  return t('pol.failed');
}

function polishCard(bid, book) {
  const p = book.polish;
  if (p && p.state === 'running') {
    const card = el('section', 'card polish running');
    const n = Math.min(p.done + p.failed + 1, p.total);
    card.append(el('h2', '', t('pol.running', { n: num(n), total: num(p.total) })));
    const bar = el('div', 'progress');
    const fill = el('span');
    fill.style.width = Math.round(100 * (p.done + p.failed) / Math.max(1, p.total)) + '%';
    bar.append(fill);
    card.append(bar, el('p', '', t('pol.runningNote')));
    const stop = button(t('pol.stop'), 'quiet', async () => {
      await api(`books/${bid}/polish/stop`, { method: 'POST' }); route();
    });
    stop.style.marginTop = '8px';
    card.append(stop);
    clearTimeout(polishTimer);
    polishTimer = setTimeout(() => { if (location.hash === '#/b/' + bid) route(); }, 6000);
    return card;
  }
  const card = el('section', 'card polish');
  if (p && p.state === 'stopped' && p.stop_reason) card.append(el('p', 'status bad', polishProblem(p.stop_reason)));
  else if (p && p.failed && p.state === 'done') card.append(el('p', 'status bad', t('pol.someFailed', { n: num(p.failed) })));
  card.append(el('h2', '', t('pol.title')), el('p', '', t('pol.lede')));
  const opts = el('div', 'choices');
  let how = 'light';
  const note = el('textarea', 'input note');
  note.placeholder = t('pol.notePlaceholder');
  note.rows = 3;
  note.maxLength = 1200;
  note.hidden = true;
  [['light', 'pol.light', 'pol.lightSub'], ['smooth', 'pol.smooth', 'pol.smoothSub'], ['custom', 'pol.custom', 'pol.customSub']].forEach(([v, k, sub], i) => {
    const lab = el('label', 'choice');
    const r = el('input');
    r.type = 'radio'; r.name = 'how'; r.value = v; r.checked = i === 0;
    r.addEventListener('change', () => { how = v; note.hidden = v !== 'custom'; if (v === 'custom') note.focus(); });
    const txt = el('span');
    txt.append(el('strong', '', t(k)), el('small', '', t(sub)));
    lab.append(r, txt);
    opts.append(lab);
  });
  card.append(opts, note);

  // Which chapters: the whole book unless they pick.
  const pick = el('details', 'pick');
  const summary = el('summary', '', t('pol.whichAll'));
  pick.append(summary);
  const boxes = [];
  const list = el('div', 'pick-list');
  book.chapters.forEach(c => {
    const lab = el('label', 'pick-row');
    const cb = el('input');
    cb.type = 'checkbox'; cb.checked = true; cb.value = c.id;
    cb.addEventListener('change', () => {
      const n = boxes.filter(b => b.checked).length;
      summary.textContent = n === boxes.length ? t('pol.whichAll') : t('pol.whichSome', { n: num(n) });
    });
    boxes.push(cb);
    lab.append(cb, el('span', '', c.title));
    list.append(lab);
  });
  pick.append(list);
  card.append(pick);

  const go = button(t('pol.start'), 'primary', async () => {
    const chosen = boxes.filter(b => b.checked).map(b => b.value);
    if (!chosen.length) { toast(t('pol.pickOne')); return; }
    if (how === 'custom' && !note.value.trim()) { note.focus(); toast(t('pol.needNote')); return; }
    go.disabled = true;
    try {
      await api(`books/${bid}/polish`, { method: 'POST', json: {
        how, note: note.value.trim(), chapters: chosen.length === boxes.length ? null : chosen } });
      route();
    } catch (e) { toast(e.key === 'running' ? t('pol.already') : errorText(e)); go.disabled = false; }
  }, 'pen');
  go.style.marginTop = '12px';
  card.append(go, el('p', 'microcopy', t('pol.safe')));
  return card;
}

async function viewBook(bid) {
  clearTimeout(polishTimer);
  const book = await api('books/' + bid);
  setBand(book.title, t('lib.stats', { words: num(book.words), chapters: num(book.chapters.length) }));
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('book.back'), 'quiet', '#/library', 'back', true));
  bar.append(el('span', 'grow'));
  bar.append(button(t('book.rename'), 'quiet', async () => {
    const title = prompt(t('book.renamePrompt'), book.title);
    if (title && title.trim() && title.trim() !== book.title) {
      try { await api('books/' + bid, { method: 'PATCH', json: { title } }); route(); } catch (e) { toast(errorText(e)); }
    }
  }, 'pen'));
  main.append(bar);

  if (book.suggestions) {
    const ready = el('section', 'card review-ready');
    ready.append(el('h2', '', t('rev.ready', { n: num(book.suggestions) })), el('p', '', t('rev.readyNote')));
    const go = link(t('rev.open'), 'primary', `#/b/${bid}/review`);
    go.style.marginTop = '12px';
    ready.append(go);
    main.append(ready);
  }

  if (book.chapters.length) {
    const slot = el('div');
    main.append(slot);
    notesCard(bid, book).then(card => { if (card && slot.isConnected) slot.replaceWith(card); });
    main.append(polishCard(bid, book));
  }

  const actions = el('div', 'toolbar');
  actions.style.marginTop = '14px';
  if (book.chapters.length) {
    actions.append(link(t('whole.open'), '', `#/b/${bid}/all`, 'pen'));
    actions.append(link(t('book.downloadWord'), '', `api/books/${bid}/export/docx`, 'download'));
  }
  actions.append(filePicker(t('book.importNewer'), '', bid));
  actions.append(link(t('hist.open'), 'quiet', `#/b/${bid}/history`, 'history'));
  main.append(actions);

  if (!book.chapters.length) {
    const empty = el('section', 'card empty');
    empty.append(el('p', '', t('book.noChapters')));
    main.append(empty);
  } else {
    const chapters = el('details', 'chapters');
    if (sessionStorage.getItem('book-chapters-open') === '1' || arranging) chapters.open = true;
    chapters.addEventListener('toggle', () => sessionStorage.setItem('book-chapters-open', chapters.open ? '1' : '0'));
    chapters.append(el('summary', 'section-title', t('book.chapters', { n: num(book.chapters.length) })));
    const head = el('div', 'toolbar');
    head.style.margin = '0 0 10px';
    head.append(button(t('book.addChapter'), '', async () => {
      try {
        const c = await api(`books/${bid}/chapters`, { method: 'POST',
          json: { title: t('ch.untitled', { n: book.chapters.length + 1 }) } });
        location.hash = `#/b/${bid}/c/${c.id}`;
      } catch (e) { toast(errorText(e)); }
    }, 'plus'));
    head.append(el('span', 'grow'));
    if (book.chapters.length > 1) {
      head.append(button(arranging ? t('book.done') : t('book.arrange'), 'quiet', () => { arranging = !arranging; route(); }));
    }
    chapters.append(head);
    const list = el('ul', 'list');
    const order = book.chapters.map(c => c.id);
    book.chapters.forEach((c, i) => {
      const li = el('li');
      const row = el(arranging ? 'div' : 'a', 'row');
      if (!arranging) row.href = `#/b/${bid}/c/${c.id}`;
      const m = el('span', 'main');
      m.append(el('span', 'title', c.title),
        el('span', 'sub', t('ch.wordsWhen', { words: num(c.words), when: when(c.updated) })));
      row.append(el('span', 'num', num(i + 1)), m);
      if (arranging) {
        const ar = el('span', 'arrange');
        const move = async d => {
          const j = i + d;
          if (j < 0 || j >= order.length) return;
          [order[i], order[j]] = [order[j], order[i]];
          try { await api(`books/${bid}/order`, { method: 'POST', json: { chapters: order } }); } catch (e) { toast(errorText(e)); }
          route();
        };
        const up = button('', 'quiet icon-btn', () => move(-1), 'up');
        up.setAttribute('aria-label', t('book.up')); up.disabled = i === 0;
        const down = button('', 'quiet icon-btn', () => move(1), 'down');
        down.setAttribute('aria-label', t('book.down')); down.disabled = i === order.length - 1;
        ar.append(up, down);
        row.append(ar);
      } else {
        row.append(el('span', 'end', t('ch.versions', { n: num(c.versions) })));
      }
      li.append(row);
      list.append(li);
    });
    chapters.append(list);
    main.append(chapters);
  }

  if (book.removed && book.removed.length) {
    const d = el('details', 'removed');
    d.append(el('summary', '', t('book.removed', { n: num(book.removed.length) })));
    const list = el('ul', 'list');
    book.removed.forEach(c => {
      const li = el('li', 'row');
      const m = el('span', 'main');
      m.append(el('span', 'title', c.title), el('span', 'sub', t('ch.words', { n: num(c.words) })));
      li.append(m, button(t('book.bringBack'), '', async () => {
        try { await api(`books/${bid}/chapters/${c.id}/bring-back`, { method: 'POST' }); route(); } catch (e) { toast(errorText(e)); }
      }));
      list.append(li);
    });
    d.append(list);
    main.append(d);
  }
  main.append(el('p', 'microcopy', t('lib.private')));
}

// ── Notes the agent already wrote about the book ─────────────────────────────
async function foundNotes(book) {
  // The dashboard looks through files the agent saved and its longer chat
  // replies for ones about this book.
  try {
    const r = await fetch('../../api/documents/notes', { method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: book.title, words: book.words, chapters: book.chapters.map(c => c.title) }) });
    if (!r.ok) return [];
    const { notes } = await r.json();
    return (notes || []).filter(n => !(book.notes_dismissed || []).includes(n.id));
  } catch (_) { return []; }
}

function notesSource(n) {
  return n.kind === 'chat' ? t('notes.inChat', { when: when(n.when) }) : t('notes.inFile', { name: n.name, when: when(n.when) });
}

async function notesCard(bid, book) {
  const n = book.notes;
  if (n) {
    const card = el('section', 'card notes-card');
    if (n.state === 'reading') {
      card.append(el('h2', '', t('notes.reading')), el('p', '', t('notes.readingNote')));
      clearTimeout(polishTimer);
      polishTimer = setTimeout(() => { if (location.hash === '#/b/' + bid) route(); }, 6000);
      return card;
    }
    if (n.state === 'failed') {
      card.append(el('h2', '', t('notes.title')), el('p', 'status bad', polishProblem(n.error)));
      card.append(button(t('notes.again'), '', async () => {
        await api(`books/${bid}/notes/again`, { method: 'POST' }); route();
      }));
      return card;
    }
    card.append(el('h2', '', t('notes.title')),
      el('p', '', n.points ? t('notes.summary', { points: num(n.points), chapters: num(n.chapters) }) : t('notes.none')));
    const go = link(t('notes.open'), 'primary', `#/b/${bid}/notes`);
    go.style.marginTop = '12px';
    card.append(go);
    return card;
  }
  const found = await foundNotes(book);
  if (!found.length) return null;
  const card = el('section', 'card notes-card');
  card.append(el('h2', '', t('notes.foundTitle')), el('p', '', t('notes.foundLede')));
  found.slice(0, 3).forEach(f => {
    const box = el('div', 'note-found');
    box.append(el('strong', '', notesSource(f)), el('small', '', t('ch.words', { n: num(f.words) })));
    const quote = el('p', 'note-preview', f.text.replace(/\s+/g, ' ').slice(0, 220) + (f.text.length > 220 ? '…' : ''));
    quote.dir = 'auto';
    const bar = el('div', 'toolbar');
    bar.style.margin = '10px 0 0';
    const use = button(t('notes.use'), 'primary', async () => {
      use.disabled = true;
      try {
        await api(`books/${bid}/notes`, { method: 'POST', json: { text: f.text, name: f.name, kind: f.kind, when: f.when, id: f.id } });
        route();
      } catch (e) { toast(errorText(e)); use.disabled = false; }
    });
    bar.append(use, button(t('notes.notThese'), 'quiet', async () => {
      await api(`books/${bid}/notes/dismiss`, { method: 'POST', json: { id: f.id } }); route();
    }));
    box.append(quote, bar);
    card.append(box);
  });
  return card;
}

async function viewNotes(bid) {
  const [book, data] = await Promise.all([api('books/' + bid), api(`books/${bid}/notes`)]);
  const notes = data.notes;
  setBand(book.title, notes ? notesSource(notes) : '');
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('book.backToBook'), 'quiet', '#/b/' + bid, 'back', true));
  main.append(bar);
  if (!notes || !(notes.items || []).length) {
    main.append(el('section', 'card', notes && notes.state === 'reading' ? t('notes.reading') : t('notes.none')));
    return;
  }
  const running = book.polish && book.polish.state === 'running';
  const applyAll = button(t('notes.applyAll'), 'primary', () => startNotes(bid, null), 'pen');
  applyAll.disabled = running;
  const top = el('section', 'card');
  top.append(el('p', '', t('notes.applyNote')));
  const tb = el('div', 'toolbar');
  tb.style.margin = '12px 0 0';
  tb.append(applyAll);
  top.append(tb);
  if (running) top.append(el('p', 'microcopy', t('pol.already')));
  main.append(top);

  const groups = new Map([[null, []]]);
  book.chapters.forEach(c => groups.set(c.id, []));
  notes.items.forEach(it => {
    const k = groups.has(it.chapter_id) ? it.chapter_id : null;
    groups.get(k).push(it);
  });
  const titles = new Map(book.chapters.map((c, i) => [c.id, `${num(i + 1)}. ${c.title}`]));
  for (const [cid, items] of groups) {
    if (!items.length) continue;
    const sec = el('section', 'note-group');
    const head = el('div', 'toolbar');
    head.style.margin = '0 0 8px';
    const h = el('h2', 'section-title grow', cid ? titles.get(cid) : t('notes.whole'));
    h.style.margin = '0';
    head.append(h);
    if (cid) {
      const one = button(t('notes.applyOne'), 'quiet', () => startNotes(bid, [cid]));
      one.disabled = running;
      head.append(one);
    }
    sec.append(head);
    const list = el('ul', 'list');
    items.forEach(it => {
      const li = el('li', 'note-item');
      const tags = el('div', 'note-tags');
      tags.append(el('span', 'pill', t('notes.kind.' + (it.kind || 'other'))));
      if (it.kind === 'facts' || it.kind === 'structure') tags.append(el('span', 'pill rust', t('notes.youDecide')));
      li.append(tags);
      const p = el('p', '', it.point);
      p.dir = 'auto';
      li.append(p);
      if (it.quote) { const q = el('q', '', it.quote); q.dir = 'auto'; li.append(q); }
      list.append(li);
    });
    sec.append(list);
    main.append(sec);
  }
  const full = el('details', 'removed');
  full.append(el('summary', '', t('notes.full')));
  const raw = el('div', 'reader', notes.text);
  raw.dir = 'auto';
  full.append(raw);
  main.append(full);
}

async function startNotes(bid, chapters) {
  try {
    await api(`books/${bid}/polish`, { method: 'POST', json: { how: 'notes', chapters } });
    toast(t('notes.started'));
    location.hash = '#/b/' + bid;
  } catch (e) { toast(e.key === 'running' ? t('pol.already') : errorText(e)); }
}

// ── The whole book on one page ───────────────────────────────────────────────
const whole = { book: null, parts: new Map() };

function wholeStatus() {
  const s = $('save-status');
  if (!s) return;
  const parts = [...whole.parts.values()];
  const bad = parts.some(p => p.failed), busy = parts.some(p => p.dirty || p.saving);
  s.classList.toggle('bad', bad);
  s.textContent = bad ? t('ch.offline') : busy ? t('ch.saving') : t('ch.saved');
}

async function saveWholePart(cid) {
  const p = whole.parts.get(cid);
  if (!p || !p.dirty || p.saving) return;
  clearTimeout(p.timer);
  p.dirty = false; p.saving = true; wholeStatus();
  try {
    const out = await api(`books/${whole.book}/chapters/${cid}`, { method: 'PUT',
      json: { text: p.ed.value, title: p.title.value, base: p.base } });
    if (out.version) p.base = out.version.n;
    p.failed = false;
  } catch (_) {
    p.dirty = true; p.failed = true;
    p.timer = setTimeout(() => saveWholePart(cid), 5000);
  }
  p.saving = false;
  wholeStatus();
  if (p.dirty && !p.failed) p.timer = setTimeout(() => saveWholePart(cid), 400);
}

async function flushWhole() {
  for (const cid of whole.parts.keys()) await saveWholePart(cid);
}

function leaveWhole() {
  for (const [cid, p] of whole.parts) {
    if (!p.dirty) continue;
    try {
      navigator.sendBeacon(`api/books/${whole.book}/chapters/${cid}`,
        new Blob([JSON.stringify({ text: p.ed.value, title: p.title.value, base: p.base })], { type: 'application/json' }));
      p.dirty = false;
    } catch (_) {}
  }
}
window.addEventListener('pagehide', leaveWhole);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') leaveWhole(); });

async function viewWhole(bid) {
  const data = await api(`books/${bid}/text`);
  setBand(data.title, '');
  clear();
  whole.book = bid; whole.parts = new Map();
  const bar = el('div', 'toolbar sticky');
  const back = link('', 'quiet icon-btn', '#/b/' + bid, 'back', true);
  back.lastChild.remove();
  back.setAttribute('aria-label', t('book.backToBook'));
  const st = el('span', 'status', t('ch.saved'));
  st.id = 'save-status';
  const jump = el('select', 'input jump');
  jump.setAttribute('aria-label', t('whole.jump'));
  const first = el('option', '', t('whole.jump'));
  first.value = '';
  jump.append(first);
  data.chapters.forEach((c, i) => {
    const o = el('option', '', `${num(i + 1)}. ${c.title}`);
    o.value = c.id;
    jump.append(o);
  });
  jump.addEventListener('change', () => {
    const target = document.getElementById('part-' + jump.value);
    if (target) target.scrollIntoView({ block: 'start' });
    jump.value = '';
  });
  bar.append(back, st, el('span', 'grow'), jump);
  main.append(bar);

  const doc = el('article', 'manuscript');
  data.chapters.forEach((c, i) => {
    const part = el('section', 'part');
    part.id = 'part-' + c.id;
    const head = el('div', 'part-head');
    const title = el('input', 'chapter-title');
    title.value = c.title; title.dir = 'auto'; title.maxLength = 200;
    title.setAttribute('aria-label', t('ch.titlePlaceholder'));
    head.append(el('span', 'num', num(i + 1)), title);
    if (c.suggestion) head.append(link(t('rev.pill'), 'pill-link', `#/b/${bid}/review/${c.id}`));
    const hist = link('', 'quiet icon-btn', `#/b/${bid}/c/${c.id}/versions`, 'history');
    hist.lastChild.remove();
    hist.setAttribute('aria-label', t('ch.historyShort'));
    hist.title = t('ch.historyShort');
    head.append(hist);
    const ed = el('textarea', 'editor');
    ed.value = c.text; ed.dir = 'auto'; ed.spellcheck = true;
    ed.setAttribute('aria-label', c.title);
    const state = { ed, title, base: c.version, dirty: false, saving: false, failed: false, timer: null };
    whole.parts.set(c.id, state);
    const fit = () => { ed.style.height = 'auto'; ed.style.height = ed.scrollHeight + 'px'; };
    const changed = () => {
      state.dirty = true; wholeStatus();
      clearTimeout(state.timer);
      state.timer = setTimeout(() => saveWholePart(c.id), 1500);
    };
    ed.addEventListener('input', () => { const y = window.scrollY; fit(); window.scrollTo(0, y); changed(); });
    title.addEventListener('input', changed);
    part.append(head, ed);
    doc.append(part);
    requestAnimationFrame(fit);
  });
  main.append(doc);
}

// ── Reviewing the agent's polish ─────────────────────────────────────────────
function renderDiff(segments) {
  const r = el('div', 'reader');
  r.dir = 'auto';
  segments.forEach(([op, text], i) => {
    if (op === '+') { r.append(el('ins', '', text)); return; }
    if (op === '-') { r.append(el('del', '', text)); return; }
    const lines = text.split('\n');
    const first = i === 0, last = i === segments.length - 1;
    const keepHead = first ? 0 : 3, keepTail = last ? 0 : 3;
    if (lines.length <= keepHead + keepTail + 4) { r.append(document.createTextNode(text)); return; }
    const head = lines.slice(0, keepHead).join('\n'), tail = lines.slice(lines.length - keepTail).join('\n');
    const middle = lines.slice(keepHead, lines.length - keepTail).join('\n');
    if (keepHead) r.append(document.createTextNode(head + '\n'));
    const hidden = lines.length - keepHead - keepTail;
    const fold = button(t('cmp.fold', { n: num(hidden) }), 'quiet fold', () => fold.replaceWith(document.createTextNode(middle + (keepTail ? '\n' : ''))));
    r.append(fold);
    if (keepTail) r.append(document.createTextNode(tail));
  });
  return r;
}

async function viewReview(bid, cid) {
  const [book, { suggestions }] = await Promise.all([api('books/' + bid), api(`books/${bid}/suggestions`)]);
  if (!suggestions.length) { toast(t('rev.allDone')); location.replace('#/b/' + bid); return; }
  const idx = Math.max(0, suggestions.findIndex(s => s.id === cid));
  const s = suggestions[idx];
  const d = await api(`books/${bid}/chapters/${s.id}/suggestion`);
  setBand(book.title, t('rev.lede'));
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('book.backToBook'), 'quiet', '#/b/' + bid, 'back', true), el('span', 'grow'));
  if (suggestions.length > 1) {
    bar.append(button(t('rev.keepAll', { n: num(suggestions.length) }), 'quiet', async () => {
      if (!confirm(t('rev.keepAllConfirm', { n: num(suggestions.length) }))) return;
      try { await api(`books/${bid}/suggestions/keep-all`, { method: 'POST' }); toast(t('rev.keptAll')); location.hash = '#/b/' + bid; }
      catch (e) { toast(errorText(e)); }
    }));
  }
  main.append(bar);

  const head = el('div', 'review-head');
  head.append(el('span', 'status', t('rev.count', { n: num(idx + 1), total: num(suggestions.length) })));
  head.append(el('h2', 'review-title', `${num(s.position)}. ${d.title}`));
  const sum = el('div', 'compare-sum');
  sum.append(el('span', 'pill blue', t('cmp.added', { n: num(d.added) })), el('span', 'pill rust', t('cmp.removed', { n: num(d.removed) })));
  head.append(sum);
  main.append(head);
  if (d.edited_since) main.append(el('div', 'notice', t('rev.editedSince')));
  main.append(renderDiff(d.segments));
  main.append(el('p', 'microcopy', t('cmp.legend')));

  const next = () => {
    const rest = suggestions.filter(x => x.id !== s.id);
    if (!rest.length) { toast(t('rev.allDone')); location.hash = '#/b/' + bid; return; }
    location.hash = `#/b/${bid}/review/${rest[Math.min(idx, rest.length - 1)].id}`;
  };
  const actions = el('div', 'toolbar review-actions');
  actions.append(button(t('rev.keep'), 'primary', async () => {
    try { await api(`books/${bid}/chapters/${s.id}/suggestion/keep`, { method: 'POST' }); toast(t('rev.kept')); next(); }
    catch (e) { toast(errorText(e)); }
  }));
  actions.append(button(t('rev.leave'), '', async () => {
    try { await api(`books/${bid}/chapters/${s.id}/suggestion/leave`, { method: 'POST' }); next(); }
    catch (e) { toast(errorText(e)); }
  }));
  main.append(actions);
}

// ── The whole book over time ─────────────────────────────────────────────────
function checkpointName(c) {
  if (c.kind === 'import') return c.label ? t('hist.import', { file: c.label }) : t('hist.importNoFile');
  if (c.kind === 'polish') return t('hist.polish');
  if (c.kind === 'before-keep') return t('hist.beforeKeep');
  if (c.kind === 'before-restore') return t('hist.beforeRestore');
  return c.label || t('hist.manual');
}

async function viewHistory(bid) {
  const [book, { checkpoints }] = await Promise.all([api('books/' + bid), api(`books/${bid}/checkpoints`)]);
  setBand(book.title, t('hist.lede'));
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('book.backToBook'), 'quiet', '#/b/' + bid, 'back', true), el('span', 'grow'));
  bar.append(button(t('hist.save'), '', async () => {
    const label = prompt(t('hist.savePrompt'), '');
    if (label === null) return;
    try { await api(`books/${bid}/checkpoints`, { method: 'POST', json: { label } }); toast(t('hist.saved')); route(); }
    catch (e) { toast(errorText(e)); }
  }, 'plus'));
  main.append(bar);
  if (!checkpoints.length) { main.append(el('section', 'card', t('hist.empty'))); return; }
  const list = el('ul', 'list');
  checkpoints.forEach(c => {
    const li = el('li');
    const a = el('a', 'row');
    a.href = `#/b/${bid}/history/${c.id}`;
    const m = el('span', 'main');
    m.append(el('span', 'title', checkpointName(c)), el('span', 'sub', `${stamp(c.created)}. ${t('ch.words', { n: num(c.words) })}`));
    a.append(m, icon('next', true));
    li.append(a);
    list.append(li);
  });
  main.append(list);
}

async function viewHistoryPoint(bid, id) {
  const [book, data] = await Promise.all([api('books/' + bid), api(`books/${bid}/checkpoints/${id}`)]);
  const c = data.checkpoint;
  setBand(book.title, `${checkpointName(c)}. ${stamp(c.created)}`);
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('hist.open'), 'quiet', `#/b/${bid}/history`, 'back', true));
  main.append(bar);
  if (!data.changes.length) { main.append(el('section', 'card', t('hist.same'))); return; }
  main.append(el('h2', 'section-title', t('hist.changed', { n: num(data.changes.length) })));
  const list = el('ul', 'list');
  data.changes.forEach(ch => {
    const li = el('li');
    const a = el('a', 'row');
    a.href = ch.then ? `#/b/${bid}/c/${ch.id}/compare/${ch.then}/${ch.now}` : `#/b/${bid}/c/${ch.id}`;
    const m = el('span', 'main');
    m.append(el('span', 'title', ch.title),
      el('span', 'sub', `${t('cmp.added', { n: num(ch.added) })}. ${t('cmp.removed', { n: num(ch.removed) })}`));
    a.append(m, icon('next', true));
    li.append(a);
    list.append(li);
  });
  main.append(list);
  const go = button(t('hist.restore'), 'primary', async () => {
    if (!confirm(t('hist.restoreConfirm'))) return;
    try { await api(`books/${bid}/checkpoints/${id}/restore`, { method: 'POST' }); toast(t('hist.restored')); location.hash = '#/b/' + bid; }
    catch (e) { toast(errorText(e)); }
  });
  go.style.marginTop = '14px';
  main.append(go, el('p', 'microcopy', t('hist.restoreNote')));
}

async function viewChapter(bid, cid) {
  const [book, ch] = await Promise.all([api('books/' + bid), api(`books/${bid}/chapters/${cid}`)]);
  setBand(book.title, '');
  clear();
  writer.book = bid; writer.chapter = cid; writer.base = ch.version ? ch.version.n : null; writer.dirty = false;

  // Stays at the top while writing, so "Saved" is always in sight.
  const bar = el('div', 'toolbar sticky');
  const st = el('span', 'status', t('ch.saved'));
  st.id = 'save-status';
  bar.append(link(t('ch.back'), 'quiet icon-btn', '#/b/' + bid, 'back', true), st, el('span', 'grow'));
  bar.firstChild.setAttribute('aria-label', t('ch.back'));
  bar.firstChild.lastChild.remove();
  const vb = link('', '', `#/b/${bid}/c/${cid}/versions`, 'history');
  vb.id = 'versions-btn';
  vb.lastChild.textContent = t('ch.versions', { n: num(ch.versions.length) });
  bar.append(vb);
  main.append(bar);

  if (ch.removed) {
    const n = el('div', 'notice');
    n.append(el('span', '', t('ch.removedNote')), button(t('book.bringBack'), '', async () => {
      await api(`books/${bid}/chapters/${cid}/bring-back`, { method: 'POST' }); route();
    }));
    main.append(n);
  }

  const box = el('section', 'writing');
  const head = el('div', 'writing-head');
  const title = el('input', 'chapter-title');
  title.id = 'chapter-title';
  title.value = ch.title;
  title.placeholder = t('ch.titlePlaceholder');
  title.setAttribute('aria-label', t('ch.titlePlaceholder'));
  title.maxLength = 200;
  title.dir = 'auto';
  title.addEventListener('input', () => scheduleSave());
  head.append(title);
  const ed = el('textarea', 'editor');
  ed.id = 'editor';
  ed.value = ch.text;
  ed.placeholder = t('ch.placeholder');
  ed.dir = 'auto';
  ed.spellcheck = true;
  // The page scrolls, not the box: grow the box with the writing.
  const fit = () => { const y = window.scrollY; ed.style.height = 'auto'; ed.style.height = ed.scrollHeight + 'px'; window.scrollTo(0, y); };
  ed.addEventListener('input', () => { fit(); scheduleSave(); });
  box.append(head, ed);
  main.append(box);
  requestAnimationFrame(fit);
  window.addEventListener('resize', fit, { once: true });

  const foot = el('div', 'writing-foot');
  const wc = el('span', 'status', t('ch.words', { n: num(ch.version ? ch.version.words : 0) }));
  wc.id = 'word-count';
  foot.append(wc);
  const nav = el('span', 'toolbar');
  nav.style.margin = '0';
  const ids = book.chapters.map(c => c.id);
  const i = ids.indexOf(cid);
  if (i > 0) nav.append(link(t('ch.prev'), 'quiet', `#/b/${bid}/c/${ids[i - 1]}`, 'back', true));
  if (i >= 0 && i < ids.length - 1) nav.append(link(t('ch.next'), 'quiet', `#/b/${bid}/c/${ids[i + 1]}`, 'next', true));
  foot.append(nav);
  main.append(foot);

  if (!ch.removed) {
    const rm = button(t('ch.remove'), 'quiet danger', async () => {
      if (!confirm(t('ch.removeConfirm', { title: title.value || ch.title }))) return;
      await saveNow();
      try { await api(`books/${bid}/chapters/${cid}/remove`, { method: 'POST' }); location.hash = '#/b/' + bid; }
      catch (e) { toast(errorText(e)); }
    });
    rm.style.marginTop = '18px';
    main.append(rm);
  }
  if (!ch.text) ed.focus();
}

function versionSource(v) {
  if (v.source === 'restore') return t('v.fromRestore', { n: num(v.restored_from) });
  if (v.source === 'import') return v.file ? t('v.fromImport', { file: v.file }) : t('v.fromImportNoFile');
  if (v.source === 'agent') return v.polish ? t('v.fromPolish') : t('v.fromAgent');
  return '';
}

async function viewVersions(bid, cid) {
  const ch = await api(`books/${bid}/chapters/${cid}`);
  setBand(ch.title, t('v.lede'));
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('v.backToWriting'), 'quiet', `#/b/${bid}/c/${cid}`, 'back', true));
  main.append(bar);
  const list = el('ul', 'list');
  const versions = ch.versions.slice().reverse();
  const current = ch.version && ch.version.n;
  versions.forEach((v, idx) => {
    const li = el('li', 'row version' + (v.n === current ? ' current' : ''));
    const m = el('span', 'main');
    const top = el('span', 'title', v.label || t('v.n', { n: num(v.n) }));
    if (v.n === current) { top.append(' '); top.append(el('span', 'pill blue', t('v.current'))); }
    m.append(top);
    const bits = [stamp(v.updated), t('ch.words', { n: num(v.words) })];
    const src = versionSource(v);
    if (src) bits.push(src);
    if (v.label) bits.unshift(t('v.n', { n: num(v.n) }));
    m.append(el('span', 'sub', bits.join('. ')));
    const actions = el('span', 'actions');
    actions.append(link(t('v.read'), 'quiet', `#/b/${bid}/c/${cid}/v/${v.n}`));
    if (v.n !== current) {
      actions.append(link(t('v.compare'), 'quiet', `#/b/${bid}/c/${cid}/compare/${v.n}/${current}`));
      actions.append(button(t('v.restore'), '', () => restore(bid, cid, v.n)));
    } else if (versions.length > 1) {
      actions.append(link(t('v.compare'), 'quiet', `#/b/${bid}/c/${cid}/compare/${versions[1].n}/${current}`));
    }
    actions.append(button(t('v.name'), 'quiet', async () => {
      const label = prompt(t('v.namePrompt'), v.label || '');
      if (label === null) return;
      try { await api(`books/${bid}/chapters/${cid}/versions/${v.n}/label`, { method: 'POST', json: { label } }); route(); }
      catch (e) { toast(errorText(e)); }
    }));
    li.append(el('span', 'num', num(v.n)), m, actions);
    list.append(li);
  });
  main.append(list);
}

async function restore(bid, cid, n) {
  try {
    const out = await api(`books/${bid}/chapters/${cid}/versions/${n}/restore`, { method: 'POST' });
    toast(out.same ? t('v.alreadyCurrent') : t('v.restored'));
    location.hash = `#/b/${bid}/c/${cid}`;
  } catch (e) { toast(errorText(e)); }
}

async function viewVersion(bid, cid, n) {
  const [ch, v] = await Promise.all([api(`books/${bid}/chapters/${cid}`), api(`books/${bid}/chapters/${cid}/versions/${n}`)]);
  setBand(ch.title, `${v.version.label || t('v.n', { n: num(v.version.n) })}. ${stamp(v.version.updated)}`);
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('ch.versions', { n: num(ch.versions.length) }), 'quiet', `#/b/${bid}/c/${cid}/versions`, 'back', true), el('span', 'grow'));
  if (ch.version && v.version.n !== ch.version.n) {
    bar.append(link(t('v.compare'), '', `#/b/${bid}/c/${cid}/compare/${v.version.n}/${ch.version.n}`));
    bar.append(button(t('v.restoreThis'), 'primary', () => restore(bid, cid, v.version.n)));
  }
  main.append(bar);
  const r = el('div', 'reader', v.text);
  r.dir = 'auto';
  main.append(r);
}

async function viewCompare(bid, cid, a, b) {
  const ch = await api(`books/${bid}/chapters/${cid}`);
  let older = Math.min(+a, +b), newer = Math.max(+a, +b);
  const d = await api(`books/${bid}/chapters/${cid}/diff?a=${older}&b=${newer}`);
  setBand(ch.title, t('cmp.title'));
  clear();
  const bar = el('div', 'toolbar');
  bar.append(link(t('ch.versions', { n: num(ch.versions.length) }), 'quiet', `#/b/${bid}/c/${cid}/versions`, 'back', true));
  main.append(bar);

  const pick = el('div', 'compare-pick');
  const mk = (label, value, other, isFrom) => {
    const f = el('label', 'field');
    f.append(el('span', '', label));
    const s = el('select', 'input');
    ch.versions.slice().reverse().forEach(v => {
      const o = el('option', '', `${v.label || t('v.n', { n: num(v.n) })}. ${stamp(v.updated)}`);
      o.value = v.n;
      if (v.n === value) o.selected = true;
      s.append(o);
    });
    s.addEventListener('change', () => {
      const x = +s.value;
      location.hash = isFrom ? `#/b/${bid}/c/${cid}/compare/${x}/${other}` : `#/b/${bid}/c/${cid}/compare/${other}/${x}`;
    });
    f.append(s);
    return f;
  };
  pick.append(mk(t('cmp.from'), older, newer, true), mk(t('cmp.to'), newer, older, false));
  main.append(pick);

  const sum = el('div', 'compare-sum');
  if (!d.added && !d.removed) sum.append(el('span', 'pill', t('cmp.same')));
  else {
    sum.append(el('span', 'pill blue', t('cmp.added', { n: num(d.added) })),
      el('span', 'pill rust', t('cmp.removed', { n: num(d.removed) })));
    if (newer !== (ch.version && ch.version.n)) {} // nothing extra
  }
  main.append(sum);
  const r = renderDiff(d.segments);
  main.append(r);
  main.append(el('p', 'microcopy', t('cmp.legend')));
  const actions = el('div', 'toolbar');
  actions.style.marginTop = '14px';
  if (ch.version && older !== ch.version.n) actions.append(button(t('v.restoreThis') + ` (${num(older)})`, '', () => restore(bid, cid, older)));
  main.append(actions);
}

// ── Router ───────────────────────────────────────────────────────────────────
async function route() {
  const my = ++routing;
  if (writer.dirty) await saveNow();
  writer.chapter = null;
  if (whole.parts.size) { await flushWhole(); whole.parts = new Map(); }
  const h = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
  try {
    if (h[0] === 'library') { sessionStorage.setItem('book-stay-library', '1'); await viewLibrary(); }
    else if (h[0] === 'b' && h[1] && h[2] === 'all') await viewWhole(h[1]);
    else if (h[0] === 'b' && h[1] && h[2] === 'review') await viewReview(h[1], h[3]);
    else if (h[0] === 'b' && h[1] && h[2] === 'notes') await viewNotes(h[1]);
    else if (h[0] === 'b' && h[1] && h[2] === 'history') { if (h[3]) await viewHistoryPoint(h[1], h[3]); else await viewHistory(h[1]); }
    else if (h[0] === 'b' && h[1] && h[2] === 'c' && h[3]) {
      if (h[4] === 'versions') await viewVersions(h[1], h[3]);
      else if (h[4] === 'v' && h[5]) await viewVersion(h[1], h[3], h[5]);
      else if (h[4] === 'compare' && h[5] && h[6]) await viewCompare(h[1], h[3], h[5], h[6]);
      else await viewChapter(h[1], h[3]);
    } else if (h[0] === 'b' && h[1]) await viewBook(h[1]);
    else await viewLibrary();
  } catch (e) {
    if (my !== routing) return;
    clear();
    const c = el('section', 'card');
    c.append(el('p', '', errorText(e)));
    const back = link(t('book.back'), '', '#/library');
    back.style.marginTop = '12px';
    c.append(back);
    main.append(c);
  }
  window.scrollTo(0, 0);
}

async function boot() {
  let status = {};
  try {
    const r = await fetch('../../api/status', { credentials: 'same-origin' });
    if (r.ok) status = await r.json();
  } catch (_) {}
  const nav = (navigator.language || 'en').slice(0, 2);
  LANG = WORDS[status.ui_language] ? status.ui_language : (WORDS[nav] ? nav : 'en');
  document.documentElement.lang = LANG;
  document.documentElement.dir = LANG === 'ar' ? 'rtl' : 'ltr';
  if (status.theme && status.theme !== 'default') document.documentElement.setAttribute('data-theme', status.theme);
  $('brand-name').textContent = t('app.name');
  $('to-dashboard').textContent = t('crumb.dashboard');
  window.addEventListener('hashchange', route);
  route();
}
boot();
