/**
 * Revisa que el código de TypeScript y JavaScript de Nova cumpla las reglas del proyecto.
 *
 * Las reglas:
 * - Cada clase, función y método con nombre tiene un comentario en español. Las de primer nivel y los
 *   métodos llevan TSDoc (`/** ... *\/`) con `@param` por cada parámetro y `@returns` si devuelven algo;
 *   las funciones internas basta con un comentario `//` encima.
 * - Ninguna función pasa de 50 líneas; un componente de React o un hook, de 120, porque el JSX ocupa
 *   espacio sin ser lógica. Ningún archivo pasa de 400.
 * - La única excepción al largo: una función cuyo TSDoc dice `frontera:` y por qué. Es para las que
 *   Chrome copia como texto a una pestaña, que no pueden llamar funciones de fuera; llegan a 80 líneas.
 * - En `frontend/src`, los imports usan el alias `@/` (apunta a `frontend/src`), nunca `./` ni `../`.
 *
 * Uso: `npm --prefix tools/code-rules install` una vez y luego `npm --prefix tools/code-rules run check`. Sale con código 1 si algo no cumple.
 */

import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import ts from 'typescript'

const ROOT = new URL('../../', import.meta.url).pathname
const MAX_FILE_LINES = 400
const MAX_FUNCTION_LINES = 50
const MAX_COMPONENT_LINES = 120
// Funciones marcadas con `frontera:` que no se pueden partir.
const MAX_BOUNDARY_LINES = 80
// Lo que se revisa: la interfaz, sus scripts, la app de escritorio y la extensión.
const FOLDERS = ['frontend/src', 'frontend/scripts', 'desktop', 'extension', 'tools/code-rules']
const SKIPPED = /node_modules|\/dist\/|\.d\.ts$/
const SOURCE = /\.(ts|tsx|mjs|cjs|js)$/
// Donde aplica el alias `@/`: solo la interfaz, que lo resuelven Vite y TypeScript.
const ALIASED_FOLDER = 'frontend/src/'
// Palabras muy frecuentes de cada idioma: bastan para saber en cuál está escrito un comentario.
const SPANISH_WORDS = new Set('de la el que en los las para con un una se por si lo su al del es no como más ya o y a'.split(' '))
const ENGLISH_WORDS = new Set('the and of to is for with an if this that it be are from or by on as'.split(' '))

/**
 * Busca los archivos de código de una carpeta, sin entrar a dependencias ni a lo compilado.
 *
 * @param folder - Carpeta, relativa a la raíz del proyecto.
 * @returns Las rutas completas.
 */
function sourceFiles(folder) {
  const path = join(ROOT, folder)
  return readdirSync(path).flatMap((name) => {
    const full = join(path, name)
    if (SKIPPED.test(full)) return []
    if (statSync(full).isDirectory()) return sourceFiles(relative(ROOT, full))
    return SOURCE.test(name) ? [full] : []
  })
}

/**
 * Decide si un comentario está en español, contando palabras frecuentes de cada idioma.
 *
 * @param text - El comentario.
 * @returns Si no parece estar en inglés.
 */
function isSpanish(text) {
  const words = text.toLowerCase().match(/[a-záéíóúñü]+/g) ?? []
  const spanish = words.filter((word) => SPANISH_WORDS.has(word)).length
  const english = words.filter((word) => ENGLISH_WORDS.has(word)).length
  return !(english >= 2 && english > spanish)
}

/**
 * Lee el comentario pegado justo encima de un nodo: TSDoc o líneas `//`.
 *
 * @param node - Declaración, o la sentencia que la contiene.
 * @param text - Código completo del archivo.
 * @returns El comentario y si es TSDoc, o `null` si no hay.
 */
function leadingComment(node, text) {
  const ranges = ts.getLeadingCommentRanges(text, node.getFullStart()) ?? []
  if (ranges.length === 0) return null
  const comments = ranges.map((range) => text.slice(range.pos, range.end))
  const last = comments.at(-1)
  return { text: comments.join('\n'), isDoc: last.startsWith('/**') }
}

/**
 * Describe una función: su nombre, dónde documentarla, su cuerpo y qué tan importante es.
 *
 * @param node - Nodo del árbol de sintaxis.
 * @returns La función, o `null` si el nodo no es una función o clase con nombre.
 */
function describeFunction(node) {
  if (ts.isFunctionDeclaration(node) || ts.isMethodDeclaration(node) || ts.isClassDeclaration(node)) {
    if (!node.name) return null
    return { name: node.name.getText(), target: node, fn: ts.isClassDeclaration(node) ? null : node }
  }
  // Si el valor asignado es una función: flecha o expresión.
  const isFunctionValue = (value) => value && (ts.isArrowFunction(value) || ts.isFunctionExpression(value))
  if (ts.isVariableDeclaration(node) && isFunctionValue(node.initializer) && ts.isIdentifier(node.name)) {
    return { name: node.name.text, target: node.parent.parent, fn: node.initializer }
  }
  if (ts.isPropertyDeclaration(node) && isFunctionValue(node.initializer)) {
    return { name: node.name.getText(), target: node, fn: node.initializer }
  }
  return null
}

/**
 * Dice si una función devuelve un valor en su propio cuerpo, sin contar funciones internas.
 *
 * @param fn - La función.
 * @returns Si tiene un `return` con valor, o es una flecha que devuelve una expresión.
 */
function returnsValue(fn) {
  if (fn.body && !ts.isBlock(fn.body)) return true
  let found = false
  // Recorre el cuerpo buscando un return con valor, sin entrar a funciones internas.
  const visit = (node) => {
    if (found || (node !== fn && ts.isFunctionLike(node))) return
    if (ts.isReturnStatement(node) && node.expression) found = true
    ts.forEachChild(node, visit)
  }
  if (fn.body) ts.forEachChild(fn.body, visit)
  return found
}

/**
 * Revisa la documentación y el tamaño de una función o clase.
 *
 * @param found - La función descrita por `describeFunction`.
 * @param context - Archivo, código y si la función es de primer nivel.
 * @returns Las reglas que no cumple.
 */
function checkFunction(found, context) {
  const { sourceFile, text, path, topLevel } = context
  const line = sourceFile.getLineAndCharacterOfPosition(found.target.getStart(sourceFile)).line + 1
  const where = `${path}:${line}`
  const problems = []
  const comment = leadingComment(found.target, text)
  const needsDoc = topLevel || ts.isMethodDeclaration(found.target) || ts.isClassDeclaration(found.target)
  if (!comment || (needsDoc && !comment.isDoc)) {
    problems.push(`${where} \`${found.name}\` no tiene ${needsDoc ? 'TSDoc' : 'comentario'}`)
  } else if (!isSpanish(comment.text)) {
    problems.push(`${where} el comentario de \`${found.name}\` no está en español`)
  }

  const fn = found.fn
  if (!fn || !fn.body) return problems
  const lines = sourceFile.getLineAndCharacterOfPosition(fn.body.end).line - sourceFile.getLineAndCharacterOfPosition(fn.body.getStart(sourceFile)).line - 1
  const isComponent = /^(use[A-Z]|[A-Z])/.test(found.name)
  const isBoundary = Boolean(comment?.isDoc && comment.text.includes('frontera:'))
  const limit = isBoundary ? MAX_BOUNDARY_LINES : isComponent ? MAX_COMPONENT_LINES : MAX_FUNCTION_LINES
  if (lines > limit) problems.push(`${where} \`${found.name}\` pasa de ${limit} líneas`)

  // TSDoc completo en lo de primer nivel y los métodos; en JavaScript, `@param {tipo} nombre` también vale.
  if (!needsDoc || !comment?.isDoc) return problems
  for (const parameter of fn.parameters) {
    const documented = ts.isIdentifier(parameter.name)
      ? new RegExp(`@param\\s+(\\{[^}]*\\}\\s+)?${parameter.name.text}\\b`).test(comment.text)
      : /@param\s+(\{[^}]*\}\s+)?\w+/.test(comment.text)
    if (!documented) problems.push(`${where} \`${found.name}\` no documenta \`${parameter.name.getText()}\` con @param`)
  }
  const isReactComponent = /^[A-Z]/.test(found.name) && path.endsWith('.tsx')
  if (!isReactComponent && returnsValue(fn) && !/@returns/.test(comment.text)) {
    problems.push(`${where} \`${found.name}\` no tiene @returns`)
  }
  return problems
}

/**
 * Busca los imports con ruta relativa, que en la interfaz deben usar el alias `@/`.
 *
 * Cubre `import ... from`, `export ... from` e `import()`.
 *
 * @param sourceFile - Árbol de sintaxis del archivo.
 * @param path - Ruta del archivo, relativa a la raíz del proyecto.
 * @returns Un incumplimiento por cada import relativo.
 */
function checkImports(sourceFile, path) {
  if (!path.startsWith(ALIASED_FOLDER)) return []
  const problems = []
  // Revisa el texto de cada ruta importada, en cualquier parte del archivo.
  const visit = (node) => {
    const isDynamicImport = ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword
    const specifier = isDynamicImport ? node.arguments[0] : node.moduleSpecifier
    const isModuleNode = isDynamicImport || ts.isImportDeclaration(node) || ts.isExportDeclaration(node)
    if (isModuleNode && specifier && ts.isStringLiteral(specifier) && specifier.text.startsWith('.')) {
      const line = sourceFile.getLineAndCharacterOfPosition(specifier.getStart(sourceFile)).line + 1
      problems.push(`${path}:${line} el import '${specifier.text}' es relativo; usa '@/'`)
    }
    ts.forEachChild(node, visit)
  }
  visit(sourceFile)
  return problems
}

/**
 * Revisa todas las reglas en un archivo.
 *
 * @param file - Ruta completa del archivo.
 * @returns Las reglas que no cumple.
 */
function checkFile(file) {
  const text = readFileSync(file, 'utf8')
  const path = relative(ROOT, file)
  const sourceFile = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true)
  const problems = []
  if (text.split('\n').length > MAX_FILE_LINES) problems.push(`${path}:1 el archivo pasa de ${MAX_FILE_LINES} líneas`)
  // Recorre el árbol revisando cada función, y cuenta qué tan adentro está.
  const visit = (node, depth) => {
    const found = describeFunction(node)
    if (found) problems.push(...checkFunction(found, { sourceFile, text, path, topLevel: depth === 0 }))
    const inside = ts.isFunctionLike(node) || ts.isClassDeclaration(node) ? depth + 1 : depth
    ts.forEachChild(node, (child) => visit(child, inside))
  }
  ts.forEachChild(sourceFile, (child) => visit(child, 0))
  problems.push(...checkImports(sourceFile, path))
  return problems
}

const problems = FOLDERS.flatMap(sourceFiles).flatMap(checkFile)
for (const problem of problems) console.log(problem)
console.log(problems.length ? `${problems.length} incumplimientos en TypeScript y JavaScript.` : 'Todo el TypeScript y JavaScript cumple las reglas.')
process.exit(problems.length ? 1 : 0)
