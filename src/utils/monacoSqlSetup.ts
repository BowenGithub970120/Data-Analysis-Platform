import * as monaco from 'monaco-editor'
import { loader } from '@guolao/vue-monaco-editor'
import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import jsonWorker from 'monaco-editor/esm/vs/language/json/json.worker?worker'
import cssWorker from 'monaco-editor/esm/vs/language/css/css.worker?worker'
import htmlWorker from 'monaco-editor/esm/vs/language/html/html.worker?worker'
import tsWorker from 'monaco-editor/esm/vs/language/typescript/ts.worker?worker'
import PgSQLWorker from 'monaco-sql-languages/esm/languages/pgsql/pgsql.worker?worker'
import 'monaco-sql-languages/esm/languages/pgsql/pgsql.contribution'
import { LanguageIdEnum, setupLanguageFeatures } from 'monaco-sql-languages'

type SqlMetadata = Api.DataCenter.SqlConsole.DatabaseMetadata | null | undefined

loader.config({ monaco })

window.MonacoEnvironment = {
  getWorker(_: string, label: string) {
    if (label === 'json') return new jsonWorker()
    if (label === 'css' || label === 'scss' || label === 'less') return new cssWorker()
    if (label === 'html' || label === 'handlebars' || label === 'razor') return new htmlWorker()
    if (label === 'typescript' || label === 'javascript') return new tsWorker()
    if (label === 'pgsql' || label === 'sql') return new PgSQLWorker()
    return new editorWorker()
  }
}

let initialized = false

function ensureLanguageFeatures() {
  if (initialized) return
  setupLanguageFeatures(LanguageIdEnum.PG, {
    completionItems: {
      enable: true
    }
  })
  initialized = true
}

function buildDbSuggestionItems(
  metadata: SqlMetadata
): Array<Omit<monaco.languages.CompletionItem, 'range'>> {
  if (!metadata) return []

  const items: Array<Omit<monaco.languages.CompletionItem, 'range'>> = []
  const pushKeyword = (label: string) => {
    items.push({
      label,
      kind: monaco.languages.CompletionItemKind.Keyword,
      insertText: label,
      detail: 'keyword'
    })
  }

  ;[
    'SELECT',
    'FROM',
    'WHERE',
    'JOIN',
    'LEFT JOIN',
    'GROUP BY',
    'ORDER BY',
    'LIMIT',
    'INSERT',
    'UPDATE',
    'DELETE'
  ].forEach(pushKeyword)

  for (const schema of metadata.schemas || []) {
    items.push({
      label: schema,
      kind: monaco.languages.CompletionItemKind.Module,
      insertText: schema,
      detail: 'schema'
    })
  }

  for (const table of metadata.tables || []) {
    const fullName = `${table.tableSchema}.${table.tableName}`
    items.push({
      label: table.tableName,
      kind: monaco.languages.CompletionItemKind.Class,
      insertText: table.tableName,
      detail: `table (${table.tableSchema})`
    })
    items.push({
      label: fullName,
      kind: monaco.languages.CompletionItemKind.Class,
      insertText: fullName,
      detail: 'table'
    })

    for (const col of table.columns || []) {
      items.push({
        label: col.name,
        kind: monaco.languages.CompletionItemKind.Field,
        insertText: col.name,
        detail: `${table.tableName}.${col.name} (${col.dataType})`
      })
    }
  }

  for (const fn of metadata.functions || []) {
    items.push({
      label: fn.routineName,
      kind: monaco.languages.CompletionItemKind.Function,
      insertText: `${fn.routineName}($0)`,
      insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet,
      detail: `function (${fn.routineSchema})`
    })
  }

  return items
}

let disposeCompletionProvider: monaco.IDisposable | null = null

export function registerSqlMetadata(metadata: SqlMetadata) {
  ensureLanguageFeatures()

  if (disposeCompletionProvider) {
    disposeCompletionProvider.dispose()
    disposeCompletionProvider = null
  }

  const items = buildDbSuggestionItems(metadata)

  disposeCompletionProvider = monaco.languages.registerCompletionItemProvider('pgsql', {
    triggerCharacters: ['.', ' ', '('],
    provideCompletionItems(model, position) {
      const word = model.getWordUntilPosition(position)
      const range = {
        startLineNumber: position.lineNumber,
        endLineNumber: position.lineNumber,
        startColumn: word.startColumn,
        endColumn: word.endColumn
      }
      return {
        suggestions: items.map((item) => ({
          ...item,
          range
        }))
      }
    }
  })
}
