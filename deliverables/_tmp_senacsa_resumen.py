import asyncio
import aiohttp

PROXY = "http://127.0.0.1:17891"

SHEETS = {
    "2025_resumen": "1vj_xC-Tpqr_aqFhDJWxKgy-6lEq5uTDb",
    "2025_historico": "1v6EKNqbZqO-RXpPZ7gmphUSq2jLWmGXd",
    "2026_resumen": "1_emHmYCAxx5VZTFSdPcQadmZw7Ail1Dg",
}


async def main():
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, sid in SHEETS.items():
            url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"
            try:
                async with session.get(url, proxy=PROXY) as resp:
                    text = await resp.text(errors="ignore")
                print(f"\n===== {name} HTTP {resp.status} len={len(text)} =====")
                print(text[:2500])
            except Exception as e:
                print(f"\n===== {name} EXC {type(e).__name__}: {e} =====")
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
