/* Book — Sudo's built-in writing app. One page, routed by the #hash. All
   person-supplied text goes in with textContent. */
'use strict';

const WORDS = {
  en: {
    'app.name': 'Book', 'crumb.dashboard': 'Dashboard',
    'lib.title': 'Your books',
    'lib.lede': 'Write chapter by chapter. Every version is kept, so you can compare and go back.',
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
  },
  es: {
    'app.name': 'Libro', 'crumb.dashboard': 'Panel',
    'lib.title': 'Tus libros',
    'lib.lede': 'Escribe capítulo a capítulo. Se guarda cada versión, para comparar y volver atrás.',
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
  },
  zh: {
    'app.name': '书稿', 'crumb.dashboard': '控制台',
    'lib.title': '你的书',
    'lib.lede': '一章一章地写。每个版本都会保留，可以比较，也可以回到以前的版本。',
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
  },
  ar: {
    'app.name': 'الكتاب', 'crumb.dashboard': 'لوحة التحكم',
    'lib.title': 'كتبك',
    'lib.lede': 'اكتب فصلًا بعد فصل. تُحفظ كل نسخة، فتستطيع المقارنة والرجوع إلى ما سبق.',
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
  },
};

let LANG = 'en';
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
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.json !== undefined) { init.body = JSON.stringify(opts.json); init.headers['Content-Type'] = 'application/json'; }
  if (opts.body !== undefined) init.body = opts.body;
  const r = await fetch('api/' + path, init);
  let data = {};
  try { data = await r.json(); } catch (_) {}
  if (!r.ok) { const e = new Error(data.error || 'failed'); e.code = r.status; e.key = data.error; throw e; }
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

async function viewLibrary() {
  setBand(t('lib.title'), t('lib.lede'));
  const { books } = await api('books');
  clear();
  if (books.length === 1 && !sessionStorage.getItem('book-stay-library') && !location.hash) {
    location.replace('#/b/' + books[0].id);
    return;
  }
  if (books.length) {
    const list = el('ul', 'list');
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

  const start = el('section', 'card' + (books.length ? '' : ' empty'));
  if (!books.length) start.append(el('p', '', t('lib.empty')));
  const form = el('form', 'inline-form');
  form.style.marginTop = books.length ? '0' : '14px';
  const input = el('input', 'input');
  input.placeholder = t('lib.newTitle');
  input.setAttribute('aria-label', t('lib.newTitle'));
  input.maxLength = 200;
  const go = button(t('lib.start'), 'primary', null, 'plus');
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

  const imp = el('section', 'card');
  imp.append(el('h2', '', t('lib.import')), el('p', '', t('lib.importHint')));
  const row = el('div', 'toolbar');
  row.style.margin = '12px 0 0';
  row.append(filePicker(t('lib.import'), '', null));
  imp.append(row, el('p', 'microcopy', t('lib.private')));
  main.append(imp);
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

async function importFlow(file, bookId) {
  leaveWriter();
  clear();
  setBand(t('imp.title'), file.name);
  const card = el('section', 'card');
  card.append(el('p', '', t('imp.reading')));
  main.append(card);
  const q = `name=${encodeURIComponent(file.name)}&book=${encodeURIComponent(bookId || '')}` +
            `&untitled=${encodeURIComponent(t('ch.untitled'))}`;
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
async function viewBook(bid) {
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

  const actions = el('div', 'toolbar');
  actions.append(button(t('book.addChapter'), 'primary', async () => {
    try {
      const c = await api(`books/${bid}/chapters`, { method: 'POST',
        json: { title: t('ch.untitled', { n: book.chapters.length + 1 }) } });
      location.hash = `#/b/${bid}/c/${c.id}`;
    } catch (e) { toast(errorText(e)); }
  }, 'plus'));
  actions.append(filePicker(t('book.import'), '', bid));
  if (book.chapters.length) {
    actions.append(link(t('book.downloadWord'), '', `api/books/${bid}/export/docx`, 'download'));
    actions.append(link(t('book.downloadText'), 'quiet', `api/books/${bid}/export/txt`));
  }
  main.append(actions);

  if (!book.chapters.length) {
    const empty = el('section', 'card empty');
    empty.append(el('p', '', t('book.noChapters')));
    main.append(empty);
  } else {
    const head = el('div', 'toolbar');
    head.style.margin = '22px 0 10px';
    head.append(el('h2', 'section-title grow', t('ch.back')));
    head.lastChild.style.margin = '0';
    if (book.chapters.length > 1) {
      head.append(button(arranging ? t('book.done') : t('book.arrange'), 'quiet', () => { arranging = !arranging; route(); }));
    }
    main.append(head);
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
    main.append(list);
    main.append(el('p', 'microcopy', t('lib.private')));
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
  if (v.source === 'agent') return t('v.fromAgent');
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
  const r = el('div', 'reader');
  r.dir = 'auto';
  d.segments.forEach(([op, text], i) => {
    if (op === '+') { r.append(el('ins', '', text)); return; }
    if (op === '-') { r.append(el('del', '', text)); return; }
    const lines = text.split('\n');
    const first = i === 0, last = i === d.segments.length - 1;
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
  main.append(r);
  main.append(el('p', 'microcopy', t('cmp.legend')));
  const actions = el('div', 'toolbar');
  actions.style.marginTop = '14px';
  if (ch.version && older !== ch.version.n) actions.append(button(t('v.restoreThis') + ` (${num(older)})`, '', () => restore(bid, cid, older)));
  main.append(actions);
}

// ── Router ───────────────────────────────────────────────────────────────────
let routing = 0;
async function route() {
  const my = ++routing;
  if (writer.dirty) await saveNow();
  writer.chapter = null;
  const h = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
  try {
    if (h[0] === 'library') { sessionStorage.setItem('book-stay-library', '1'); await viewLibrary(); }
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
