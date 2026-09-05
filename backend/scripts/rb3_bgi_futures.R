#!/usr/bin/env Rscript
# ─────────────────────────────────────────────────────────────────────────────
# rb3_bgi_futures.R — 通过 rb3 的 B3 数据源（Pesquisa Pregão / BVBG-086）抓取
# 活牛期货（BGI）12 个逐月合约的逐日 OHLCV，输出 CSV 供 Python 落库。
#
# 设计要点（性能）：
#   rb3 的 template_dataset("b3-bvbg-086") 会把整个 ~149MB 的当日市场 XML 全量
#   解析为 data.table —— 单日即 2~3 分钟，无法用于回补。本脚本仍使用 rb3 所定义
#   的同一官方数据源（URL 取自 rb3 模板 b3-bvbg-086.yaml），但只用「快速文本提取」
#   方式抓取含 <TckrSymb>BGI 的 PricRpt 块，单日 ~3.5 秒。
#
# 依赖：base R（download.file/libcurl + utils::unzip）。无需 jsonlite。
#
# 用法：
#   Rscript rb3_bgi_futures.R <start YYYY-MM-DD> <end YYYY-MM-DD> <out.csv>
# ─────────────────────────────────────────────────────────────────────────────
args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 3) {
  cat("usage: Rscript rb3_bgi_futures.R <start> <end> <out.csv>\n", file = stderr())
  quit(status = 1)
}
start_s <- args[1]
end_s   <- args[2]
out_csv <- args[3]

start_d <- as.Date(start_s)
end_d   <- as.Date(end_s)
if (is.na(start_d) || is.na(end_d) || start_d > end_d) {
  cat("invalid date range\n", file = stderr())
  quit(status = 1)
}

# B3 Pesquisa Pregão 日度行情文件（与 rb3 模板 b3-bvbg-086 同一 URL）
url_fmt <- "https://www.b3.com.br/pesquisapregao/download?filelist=PR%s.zip"
month_letters <- c("F","G","H","J","K","M","N","Q","U","V","X","Z")

numf <- function(block, tag) {
  pat <- sprintf("<%s(?:\\s[^>]*)?>([^<]+)</%s>", tag, tag)
  mm <- regexec(pat, block, perl = TRUE)
  if (mm[[1]][1] < 0) return(NA_real_)
  as.numeric(regmatches(block, mm)[[1]][2])
}

rows <- list()
ndays <- 0
ndl  <- 0
s <- seq(start_d, end_d, by = "day")
for (i in seq_along(s)) {
  day <- s[i]   # 保留 Date 类（for 遍历 Date 向量会丢失类属性）
  iso <- format(day, "%Y-%m-%d")
  ymd <- paste0(substr(iso, 3, 4), substr(iso, 6, 7), substr(iso, 9, 10))
  url <- sprintf(url_fmt, ymd)
  td <- tempdir()
  tmp <- tempfile(tmpdir = td, fileext = ".zip")
  ok <- tryCatch({
    download.file(url, tmp, method = "libcurl", mode = "wb", quiet = TRUE)
    file.exists(tmp) && file.size(tmp) > 5000
  }, error = function(e) FALSE, warning = function(w) FALSE)
  if (!ok) next   # 非交易日 / 无数据 / 下载失败 → 跳过
  ndays <- ndays + 1

  # 解压：外层 PR zip → 内层 BVBG zip → XML（两层嵌套）。
  # Windows 上 R 内部 unzip 解嵌套 zip 偶发 "error 1" 告警但能解出，包 suppressWarnings 并显式校验。
  xml_path <- tryCatch({
    outer_files <- suppressWarnings(utils::unzip(tmp, exdir = td, overwrite = TRUE))
    if (!length(outer_files) || !file.exists(outer_files[1])) stop("outer unzip failed")
    outer1 <- outer_files[1]
    if (tolower(substr(outer1, nchar(outer1) - 3, nchar(outer1))) == ".zip") {
      inner_files <- suppressWarnings(utils::unzip(outer1, exdir = td, overwrite = TRUE))
      if (!length(inner_files) || !file.exists(inner_files[1])) stop("inner unzip failed")
      inner_files[1]
    } else {
      outer1
    }
  }, error = function(e) NULL)
  if (is.null(xml_path) || !file.exists(xml_path)) next

  sz <- file.info(xml_path)$size
  if (is.na(sz) || sz < 1000) next
  xml <- tryCatch(readChar(xml_path, sz), error = function(e) NULL)
  if (is.null(xml) || nchar(xml) < 1000) next

  sidx <- gregexpr("<PricRpt>", xml, fixed = TRUE)[[1]]
  eidx <- gregexpr("</PricRpt>", xml, fixed = TRUE)[[1]] + nchar("</PricRpt>") - 1
  pos  <- gregexpr("<TckrSymb>BGI", xml, fixed = TRUE)[[1]]
  if (length(pos) == 1 && pos[1] < 0) next

  for (p in pos) {
    k <- max(which(sidx <= p))
    j <- min(which(eidx >= p))
    block <- substring(xml, sidx[k], eidx[j])
    sm <- regexec("<TckrSymb>(BGI[FGHJKMNQUVXZ][0-9]{2})", block)
    if (sm[[1]][1] < 0) next
    sym <- regmatches(block, sm)[[1]][2]
    open  <- numf(block, "FrstPric")
    high  <- numf(block, "MaxPric")
    low   <- numf(block, "MinPric")
    close <- numf(block, "LastPric")
    vol   <- numf(block, "FinInstrmQty")      # 成交合约数
    oi    <- numf(block, "OpnIntrst")         # 未平仓
    sett  <- numf(block, "AdjstdQt")          # 结算价（期货）
    # 过滤 B3 的占位价（未实质交易的合约 LastPric=1 等哨兵值）
    if (is.na(close) || close <= 50) next
    ndl <- ndl + 1
    rows[[length(rows) + 1]] <- list(
      refdate = format(day, "%Y-%m-%d"),
      symbol = sym,
      open = if (is.na(open)) close else open,
      high = if (is.na(high)) close else high,
      low  = if (is.na(low)) close else low,
      close = close,
      volume = if (is.na(vol)) 0 else vol,
      traded_contracts = if (is.na(vol)) 0 else vol,
      open_interest = if (is.na(oi)) 0 else oi,
      settlement_price = if (is.na(sett)) close else sett
    )
  }
}

if (length(rows) > 0) {
  df <- do.call(rbind, lapply(rows, as.data.frame))
  # B3 同一合约在多个行情流（MktDataStrmId）下各报一条 PricRpt；
  # 按 (refdate, symbol) 去重，保留成交量最大的主盘记录。
  df$key <- paste(df$refdate, df$symbol)
  df <- df[order(df$key, -df$traded_contracts, -df$open_interest), ]
  df <- df[!duplicated(df$key), ]
  df$key <- NULL
  df <- df[order(df$refdate, df$symbol), ]
  write.csv(df, out_csv, row.names = FALSE, na = "")
} else {
  # 写空表头，避免 Python 端读空失败
  writeLines(
    "refdate,symbol,open,high,low,close,volume,traded_contracts,open_interest,settlement_price",
    out_csv
  )
}
cat(sprintf("days_with_data=%d rows=%d\n", ndays, length(rows)), file = stderr())
