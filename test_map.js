// Test normalizePartName against real API data
const http = require("http")

function squashKey(raw) {
  return raw.replace(/\s+/g, "").toLowerCase()
}

// Build index from PART_NAME_MAP data
function buildIndex(mapEntries) {
  const map = new Map()
  for (const [raw, standard] of mapEntries) {
    const key = squashKey(raw)
    if (!map.has(key)) map.set(key, standard)
  }
  return map
}

function normalizePartName(raw, index) {
  if (!raw) return raw
  const trimmed = raw.trim()
  if (!trimmed) return trimmed
  const key = squashKey(trimmed)
  const direct = index.get(key)
  if (direct) return direct
  return trimmed
}

// Fetch distinct product names from API
const url = "http://127.0.0.1:8002/api/v1/market-data/prices/distinct-all"
http.get(url, (res) => {
  let data = ""
  res.on("data", (chunk) => { data += chunk })
  res.on("end", () => {
    const json = JSON.parse(data)
    const names = json.product_name || []
    console.log(`Total distinct product_names in DB: ${names.length}`)
    
    // Import the mapping (minimal subset from usePartNameMap logic)
    // We need the full PART_NAME_MAP, but it's TypeScript. 
    // Let's just test a sample
    console.log("First 10 names:")
    names.slice(0, 10).forEach((n) => console.log(`  [${n}]`))
    
    // Check for "现货" in supply_type
    console.log("\nSupply types:", json.supply_type || [])
    console.log("Origins:", (json.origin || []).slice(0, 5))
  })
}).on("error", (e) => {
  console.error("ERROR:", e.message)
})
