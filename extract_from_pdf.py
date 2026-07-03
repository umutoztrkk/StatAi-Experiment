import pdfplumber
import pandas as pd
from pathlib import Path

PDF_FILES = {
    "data/2023.5.pdf": "2023/5",
    "data/2024.5.pdf": "2024/5",
    "data/2025.4.pdf": "2025/4",
    "data/2025.5.pdf": "2025/5",
}

def extract_lines_text(pdf_path: str, donem: str):
    path = Path(pdf_path)
    records = []

    with pdfplumber.open(path) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            if not text:
                continue

            for line in text.split("\n"):
                # FİZYOTERAPİST geçen satırları al
                if "FİZYOTERAPİST" not in line:
                    continue

                # Örnek satır:
                # 305010178 T.C. SAĞLIK BAKANLIĞI ADANA 5 OCAK DEVLET HASTANESİ / ADANA / TAŞRA FİZYOTERAPİST 1 1 0 89,07454 89,07454
                parts = line.split()
                if len(parts) < 8:
                    continue

                kod = parts[0]

                # Son 5 token: kontenjan, yerleşen, boş, en küçük, en büyük puan
                kontenjan_s = parts[-5]
                yerlesen_s = parts[-4]
                bos_s = parts[-3]
                en_kucuk_s = parts[-2]
                en_buyuk_s = parts[-1]

                # Orta kısım: kurum adı + il/ilçe + unvan
                middle = parts[1:-5]
                middle_text = " ".join(middle)

                # Unvan "FİZYOTERAPİST"i orta kısımdan ayır
                # Kurum adı kısmını unvandan önceki bölüm olarak alacağız
                if "FİZYOTERAPİST" in middle_text:
                    kurum_adi_part = middle_text.split("FİZYOTERAPİST")[0].strip()
                    kadro_unvani = "FİZYOTERAPİST"
                else:
                    # Beklenmedik bir format; şimdilik atla
                    continue

                kurum_adi = kurum_adi_part

                # Kurum adından ili çekmeye çalış ( … / İL / … yapısı )
                il = None
                if " / " in kurum_adi:
                    parts_slash = kurum_adi.split(" / ")
                    if len(parts_slash) >= 2:
                        il = parts_slash[-2].strip()  # sondan ikinci parçayı il kabul ediyoruz

                # Sayısal dönüştürme yardımcıları
                def to_int(x):
                    try:
                        return int(str(x).strip())
                    except Exception:
                        return None

                def to_float(x):
                    s = str(x).strip()
                    if not s:
                        return None
                    if "," in s:
                        s = s.replace(".", "").replace(",", ".")
                    try:
                        return float(s)
                    except Exception:
                        return None

                record = {
                    "donem": donem,
                    "kod": kod,
                    "kurum_adi": kurum_adi,
                    "kadro_unvani": kadro_unvani,
                    "il": il,
                    "kontenjan": to_int(kontenjan_s),
                    "yerlesen": to_int(yerlesen_s),
                    "bos_kontenjan": to_int(bos_s),
                    "taban_puan": to_float(en_kucuk_s),
                    "tavan_puan": to_float(en_buyuk_s),
                    "page": page_idx,
                    "raw_line": line,
                }
                records.append(record)

    return records


def main():
    all_records = []

    for pdf_path, donem in PDF_FILES.items():
        print(f"[*] İşleniyor: {pdf_path} ({donem})")
        recs = extract_lines_text(pdf_path, donem)
        print(f"    -> {len(recs)} FİZYOTERAPİST satırı bulundu.")
        all_records.extend(recs)

    df = pd.DataFrame(all_records)

    if df.empty:
        print("[!] Hiç satır parse edilemedi. Satır formatını birlikte tekrar kontrol etmemiz gerekecek.")
        return

    # Tüm iller için CSV
    all_output = "ftr_kpss_all.csv"
    df.to_csv(all_output, index=False, encoding="utf-8-sig")
    print(f"[+] Tüm iller için CSV oluşturuldu: {all_output}")
    print(df.head(10))

    # Ankara alt kümesi
    df_ankara = df[df["il"] == "ANKARA"].copy()
    if not df_ankara.empty:
        ankara_output = "ankara_ftr_kpss.csv"
        df_ankara.to_csv(ankara_output, index=False, encoding="utf-8-sig")
        print(f"[+] Ankara için ayrı CSV oluşturuldu: {ankara_output}")
        print(df_ankara.head(10))
    else:
        print("[!] il == 'ANKARA' filtresiyle satır bulunamadı; bazı kurum adlarında il formatı farklı olabilir.")


if __name__ == "__main__":
    main()