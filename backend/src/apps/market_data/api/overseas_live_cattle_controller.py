import logging
from datetime import datetime

import xlrd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from backend.core.auth import get_current_user
from backend.services.market import overseas_live_cattle_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/market-data/overseas/cepea",
    tags=["overseas-market-data"],
    dependencies=[Depends(get_current_user)]
)

@router.post("/upload")
async def upload_cepea_data(file: UploadFile = File(...)):
    """
    上传并解析 CEPEA 巴西活牛价格 Excel 文件
    """
    if not file.filename.endswith(('.xls', '.xlsx')):
        raise HTTPException(status_code=400, detail="只支持 .xls 或 .xlsx 格式的 Excel 文件")

    try:
        content = await file.read()
        
        records = []
        
        if file.filename.endswith('.xls'):
            # 使用 xlrd 解析，开启 ignore_workbook_corruption 以兼容损坏的 xls 文件头
            book = xlrd.open_workbook(file_contents=content, ignore_workbook_corruption=True)
            
            # 尝试获取名为 'CEPEA活牛' 或 'Plan 1' 的 sheet，如果不存在则默认取第一个
            try:
                sheet = book.sheet_by_name('CEPEA活牛')
            except xlrd.biffh.XLRDError:
                try:
                    sheet = book.sheet_by_name('Plan 1')
                except xlrd.biffh.XLRDError:
                    sheet = book.sheet_by_index(0)
                    
            # 从第 5 行开始读取数据 (索引为 4)
            for row_idx in range(4, sheet.nrows):
                row = sheet.row_values(row_idx)
                if len(row) >= 3:
                    date_val = row[0]
                    
                    # xlrd 读取的日期可能是 float (Excel date) 或 string
                    if isinstance(date_val, float):
                        try:
                            dt_tuple = xlrd.xldate_as_tuple(date_val, book.datemode)
                            parsed_date = datetime(*dt_tuple).strftime("%Y-%m-%d")
                        except Exception:
                            continue
                    else:
                        date_str = str(date_val).strip()
                        if not date_str or date_str.lower() in ['data', 'fonte: cepea']:
                            continue
                        try:
                            parsed_date = datetime.strptime(date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
                        except ValueError:
                            continue
                    
                    # 解析价格
                    try:
                        price_brl = float(row[1]) if row[1] != '' else None
                        price_usd = float(row[2]) if row[2] != '' else None
                    except ValueError:
                        continue
                        
                    if price_brl is not None or price_usd is not None:
                        records.append({
                            "date": parsed_date,
                            "price_brl": price_brl,
                            "price_usd": price_usd
                        })
        else:
            # .xlsx 文件，使用 pandas
            import io

            import pandas as pd
            
            try:
                df = pd.read_excel(io.BytesIO(content), sheet_name='CEPEA活牛')
            except ValueError:
                try:
                    df = pd.read_excel(io.BytesIO(content), sheet_name='Plan 1')
                except ValueError:
                    df = pd.read_excel(io.BytesIO(content), sheet_name=0)
                    
            for index, row in df.iterrows():
                if len(row) < 3:
                    continue
                    
                date_val = row.iloc[0]
                if pd.isna(date_val):
                    continue
                    
                if isinstance(date_val, datetime):
                    parsed_date = date_val.strftime("%Y-%m-%d")
                else:
                    date_str = str(date_val).strip()
                    if not date_str or date_str.lower() in ['data', 'fonte: cepea']:
                        continue
                    try:
                        parsed_date = datetime.strptime(date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
                    except ValueError:
                        continue
                
                try:
                    price_brl = float(row.iloc[1]) if not pd.isna(row.iloc[1]) else None
                    price_usd = float(row.iloc[2]) if not pd.isna(row.iloc[2]) else None
                except ValueError:
                    continue
                    
                if price_brl is not None or price_usd is not None:
                    records.append({
                        "date": parsed_date,
                        "price_brl": price_brl,
                        "price_usd": price_usd
                    })
        
        if not records:
            return {"data": {"rowCount": 0}, "error": "未解析到有效数据"}
            
        # 写入数据库
        row_count = overseas_live_cattle_service.insert_or_update_cepea_prices(records)
        
        return {"data": {"rowCount": row_count}, "error": None}
        
    except Exception as e:
        logger.exception("Failed to parse CEPEA excel file")
        return {"data": None, "error": f"解析文件失败: {str(e)}"}

@router.get("/prices")
async def get_cepea_prices(
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD")
):
    """
    查询 CEPEA 巴西活牛价格数据
    """
    try:
        data = overseas_live_cattle_service.query_cepea_prices(start_date, end_date)
        return {"data": data, "error": None}
    except Exception as e:
        logger.exception("Failed to query CEPEA prices")
        return {"data": None, "error": str(e)}

@router.post("/cme/upload")
async def upload_cme_data(file: UploadFile = File(...)):
    """
    上传并解析 CME 活牛期货价格 Excel 文件
    """
    if not file.filename.endswith(('.xls', '.xlsx')):
        raise HTTPException(status_code=400, detail="只支持 .xls 或 .xlsx 格式的 Excel 文件")

    try:
        content = await file.read()
        records = []
        
        import io

        import pandas as pd
        
        try:
            df = pd.read_excel(io.BytesIO(content), sheet_name='CME活牛')
        except ValueError:
            return {"data": None, "error": "未找到名为 'CME活牛' 的 Sheet"}
                
        for index, row in df.iterrows():
            if len(row) < 3:
                continue
                
            date_val = row.iloc[0]
            if pd.isna(date_val):
                continue
                
            if isinstance(date_val, (datetime, pd.Timestamp)):
                parsed_date = date_val.strftime("%Y-%m-%d")
            else:
                date_str = str(date_val).strip()
                if not date_str or date_str.lower() in ['指标名称', '频率', '单位']:
                    continue
                try:
                    # 尝试解析 YYYY-MM-DD HH:MM:SS
                    parsed_date = datetime.strptime(date_str.split(' ')[0], "%Y-%m-%d").strftime("%Y-%m-%d")
                except ValueError:
                    continue
            
            try:
                price = float(row.iloc[1]) if not pd.isna(row.iloc[1]) else None
                volume = int(row.iloc[2]) if not pd.isna(row.iloc[2]) else None
            except ValueError:
                continue
                
            if price is not None:
                records.append({
                    "date": parsed_date,
                    "price": price,
                    "volume": volume
                })
        
        if not records:
            return {"data": {"rowCount": 0}, "error": "未解析到有效数据"}
            
        # 写入数据库
        row_count = overseas_live_cattle_service.insert_or_update_cme_prices(records)
        
        return {"data": {"rowCount": row_count}, "error": None}
        
    except Exception as e:
        logger.exception("Failed to parse CME excel file")
        return {"data": None, "error": f"解析文件失败: {str(e)}"}

@router.get("/cme/prices")
async def get_cme_prices(
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD")
):
    """
    查询 CME 活牛期货价格数据
    """
    try:
        data = overseas_live_cattle_service.query_cme_prices(start_date, end_date)
        return {"data": data, "error": None}
    except Exception as e:
        logger.exception("Failed to query CME prices")
        return {"data": None, "error": str(e)}
