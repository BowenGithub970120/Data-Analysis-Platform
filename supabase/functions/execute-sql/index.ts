// execute-sql Edge Function
// 通过 exec_sql() RPC 函数执行只读 SELECT 查询
// 安全加固: CORS 限定域名 + JWT 验证 + SQL 注释剥离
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
    'Access-Control-Allow-Methods': 'POST, OPTIONS'
  }
}

// --- SQL validation -------------------------------------------------------

const BANNED_SQL_PATTERNS = [
  /\bDROP\b/i,
  /\bDELETE\b/i,
  /\bINSERT\b/i,
  /\bUPDATE\b/i,
  /\bALTER\b/i,
  /\bCREATE\b/i,
  /\bTRUNCATE\b/i,
  /\bGRANT\b/i,
  /\bREVOKE\b/i,
  /\bEXECUTE\b/i,
  /\bCALL\b/i,
  /\bCOPY\b/i
]

function stripComments(sql: string): string {
  // 移除单行注释 (-- ...)
  // 移除多行注释 (/* ... */)
  return sql.replace(/--[^\n]*/g, '').replace(/\/\*[\s\S]*?\*\//g, '')
}

function isReadOnlySQL(sql: string): boolean {
  const stripped = stripComments(sql).trim()

  // 拒绝多语句 (分号分隔)
  if (stripped.includes(';')) {
    const parts = stripped.split(';').filter((p) => p.trim().length > 0)
    if (parts.length > 1) return false
  }

  // 必须以 SELECT 或 EXPLAIN 开头（忽略前导空白和注释后）
  const upper = stripped.toUpperCase()
  if (!upper.startsWith('SELECT') && !upper.startsWith('EXPLAIN')) {
    return false
  }

  // 禁用关键字检测
  for (const pattern of BANNED_SQL_PATTERNS) {
    if (pattern.test(stripped)) {
      return false
    }
  }

  return true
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

    // 2. 解析并校验 SQL
    const body = await req.json()
    const { sql } = body

    if (!sql || typeof sql !== 'string') {
      return new Response(JSON.stringify({ error: 'Missing sql parameter' }), {
        status: 400,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      })
    }

    if (!isReadOnlySQL(sql)) {
      return new Response(
        JSON.stringify({ error: 'Only SELECT and EXPLAIN queries are allowed' }),
        {
          status: 403,
          headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
        }
      )
    }

    // 3. 执行 SQL（service_role required for security-definer exec_sql RPC）
    const { data, error } = await supabaseAdmin.rpc('exec_sql', { query_text: sql })

    if (error) {
      return new Response(JSON.stringify({ error: error.message }), {
        status: 400,
        headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
      })
    }

    return new Response(JSON.stringify({ data, rowCount: Array.isArray(data) ? data.length : 0 }), {
      headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
    })
  } catch (error) {
    return new Response(JSON.stringify({ error: String(error) }), {
      status: 500,
      headers: { ...corsHeaders(origin), 'Content-Type': 'application/json' }
    })
  }
})
