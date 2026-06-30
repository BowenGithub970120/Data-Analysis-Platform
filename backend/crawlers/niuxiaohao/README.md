# cokuai-crawler

mini.cokuai.com 牛肉报盘数据爬虫

## 原理

1. 以**游客身份登录**（手机号 `18800000000` / 密码 `123456`）
2. 调用 API `POST /app/bussiness/offer/page` 分页拉取全部报盘
3. 解析字段，价格从 **元/公斤 → 元/吨**（×1000）
4. 按日期分组输出为 CSV 文件

## 用法

```bash
pip install -r requirements.txt
python crawler.py
```

## 输出

- `data/MM月DD日.csv` — 按日期分组的报盘明细
- `data/all_offers.json` — 全量 JSON
- `data/summary.txt` — 汇总统计

## 提取字段

| 字段          | 来源          | 说明      |
| ------------- | ------------- | --------- |
| 日期          | releaseTime   | MM月DD日  |
| 厂号          | factoryNumber | 如 SIF791 |
| 产品名称      | category      | 如 牛腩   |
| 产地          | country       | 如 巴西   |
| 仓库(靠港)    | city          | 如 天津   |
| 数量          | amount        | 如 12吨   |
| 价格(元/公斤) | price         | 原始值    |
| 价格(元/吨)   | price × 1000  | 换算后    |
| 类型          | businessType  | 报盘/求购 |
| 联系人        | nickName      |           |
| 电话          | phone         |           |

## 架构参考

参照 `C:\Users\Scarcity\Desktop\Data-analysis\src\views\system\crawler-console\` 的设计模式：

- 独立项目，不混入 Data-analysis
- Python requests 直连 API（无需浏览器自动化）
- 按日期存储结果
