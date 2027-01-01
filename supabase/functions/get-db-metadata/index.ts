// get-db-metadata Edge Function
// 获取 PostgreSQL 元数据（用于 SQL 控制台自动补全）
// 安全加固: CORS 限定域名 + JWT 验证
//
// 配置 (supabase secrets set):
//   ALLOWED_ORIGIN=http://localhost:5173,https://your-app.com
//   (若无该 secret，默认仅允许 http://localhost:5173)

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

// --- CORS -----------------------------------------------------------------

const ALLOWED_ORIGIN = Deno.env.get('ALLOWED_ORIGIN') || 'http://localhost:5173'

const ALLOWED_ORIGINS = ALLOWED_ORIGIN.split(',').map((s) => s.trim())

const corsHeaders = (origin: string) => {
  const allowOrigin = ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0]
  return {
    'Access-Control-Allow-Origin': allowOrigin,
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
    'Access-Control-Allow-Methods': 'POST, GET, OPTIONS'
  }
}

// --- Metadata row shapes (exec_sql 返回行) --------------------------------

interface RawTableRow {
  table_schema: string
  table_name: string
}

interface RawColumnRow {
  table_schema: string
  table_name: string
  column_name: string
  data_type: string
  is_nullable: string
  ordinal_position: number
}

interface RawFunctionRow {
  routine_schema: string
  routine_name: string
  return_type: string
}

interface ColumnMetadata {
  name: string
  dataType: string
  isNullable: boolean
}

interface TableMetadata {
  tableSchema: string
  tableName: string
  columns: ColumnMetadata[]
}

// --- Main handler ---------------------------------------------------------

Deno.serve(async (req) => {
  const origin = req.headers.get('origin') || ''

  if (req.method === 'OPTIONS') {
    return new Response('ok', { headers: corsHeaders(origin) })
  }

  try {
    // 1. 验证调用方 JWT（不允许匿名调用）
    const authHeader = req.headers.get('Authorization')
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      return new Response(JSON.stringify({ error: 'Authentication required' }), {
        status: 401,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      })
    }

    const supabaseUrl = Deno.env.get('SUPABASE_URL')!
    const serviceKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!
    const supabaseAdmin = createClient(supabaseUrl, serviceKey)

    const jwt = authHeader.replace('Bearer ', '')
    const {
      data: { user },
      error: authError
    } = await supabaseAdmin.auth.getUser(jwt)

    if (authError || !user) {
      return new Response(JSON.stringify({ error: 'Invalid or expired token' }), {
        status: 401,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      })
    }

    // 2. 获取元数据
    const [tablesRes, columnsRes, functionsRes] = await Promise.all([
      supabaseAdmin.rpc('exec_sql', {
        query_text:
          "select table_schema, table_name from information_schema.tables where table_schema = 'public' and table_type = 'BASE TABLE' order by table_schema, table_name"
      }),
      supabaseAdmin.rpc('exec_sql', {
        query_text:
          "select table_schema, table_name, column_name, data_type, is_nullable, ordinal_position from information_schema.columns where table_schema = 'public' order by table_schema, table_name, ordinal_position"
      }),
      supabaseAdmin.rpc('exec_sql', {
        query_text:
          "select routine_schema, routine_name, coalesce(data_type, 'void') as return_type from information_schema.routines where routine_schema = 'public' order by routine_schema, routine_name"
      })
    ])

    if (tablesRes.error || columnsRes.error || functionsRes.error) {
      const detail = {
        tables: tablesRes.error?.message,
        columns: columnsRes.error?.message,
        functions: functionsRes.error?.message
      }
      return new Response(JSON.stringify({ error: 'Failed to fetch metadata', detail }), {
        status: 500,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      })
    }

    const tables = (tablesRes.data || []) as RawTableRow[]
    const columns = (columnsRes.data || []) as RawColumnRow[]
    const functions = (functionsRes.data || []) as RawFunctionRow[]

    const schemaSet = new Set<string>()
    const tableMap = new Map<string, TableMetadata>()
    const columnMap = new Map<string, ColumnMetadata[]>()

    for (const col of columns) {
      const key = `${col.table_schema}.${col.table_name}`
      if (!columnMap.has(key)) columnMap.set(key, [])
      columnMap.get(key)!.push({
        name: col.column_name,
        dataType: col.data_type,
        isNullable: col.is_nullable === 'YES'
      })
      schemaSet.add(col.table_schema)
    }

    for (const t of tables) {
      const key = `${t.table_schema}.${t.table_name}`
      schemaSet.add(t.table_schema)
      tableMap.set(key, {
        tableSchema: t.table_schema,
        tableName: t.table_name,
        columns: columnMap.get(key) || []
      })
    }

    const metadata = {
      schemas: Array.from(schemaSet).sort(),
      tables: Array.from(tableMap.values()),
      columns: columns.map((c) => ({
        tableSchema: c.table_schema,
        tableName: c.table_name,
        columnName: c.column_name,
        dataType: c.data_type,
        isNullable: c.is_nullable,
        ordinalPosition: c.ordinal_position
      })),
      functions: functions.map((f) => ({
        routineSchema: f.routine_schema,
        routineName: f.routine_name,
        returnType: f.return_type
      }))
    }

    return new Response(JSON.stringify(metadata), {
      headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
    })
  } catch (error) {
    return new Response(
      JSON.stringify({ error: error instanceof Error ? error.message : String(error) }),
      {
        status: 500,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      }
    )
  }
})
