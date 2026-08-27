"""Explore INAC weekly PDF: dump text + tables per page to understand structure."""

import pdfplumber

PDF = "C:/Users/Scarcity/Desktop/Data-analysis/tmp_inac/weekly.pdf"
OUT = "C:/Users/Scarcity/Desktop/Data-analysis/tmp_inac/pdf_dump.txt"

with open(OUT, "w", encoding="utf-8") as fout:
    with pdfplumber.open(PDF) as pdf:
        fout.write(f"PAGES: {len(pdf.pages)}\n\n")
        for i, page in enumerate(pdf.pages):
            fout.write(f"========== PAGE {i + 1} ==========\n")
            text = page.extract_text() or ""
            fout.write("--- TEXT ---\n")
            fout.write(text)
            fout.write("\n\n--- TABLES ---\n")
            tables = page.extract_tables()
            for ti, tbl in enumerate(tables):
                fout.write(f"[table {ti}] rows={len(tbl)}\n")
                for row in tbl:
                    # trim cells
                    cells = [("" if c is None else str(c).replace("\n", " ")) for c in row]
                    fout.write(" | ".join(cells) + "\n")
                fout.write("\n")
            fout.write("\n")

print("done", OUT)
