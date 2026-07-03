# curriculum.py
from pathlib import Path
import csv
from collections import defaultdict
from typing import Dict, Any, Optional

# CSV dosyasının yolu
DATA_PATH = Path("data") / "kpss_konular.csv"

# Yıl sütunları (dosyandaki başlıklarla bire bir aynı)
YEAR_COLUMNS = [
    "2015", "2016", "2017", "2018", "2019",
    "2020", "2021", "2022", "2023", "2024"
]

# TOPLAM satırlarını konu olarak saymak istemiyoruz
EXCLUDE_TOPICS = {"TOPLAM SORU SAYISI"}


def load_kpss_curriculum(csv_path: Path,
                         normalize_to: Optional[float] = None) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    csv_path: data/kpss_konular.csv
    normalize_to:
        None -> weight = 2015-2024 toplam soru (ham değer)
        30   -> her ders için 2015-2024 toplamı 30'a ölçeklenir (istersen)

    Dönen örnek yapı:
        {
          "Türkçe": {
              "Sözcükte Anlam": {"weight": 11.0, "raw_total": 11},
              ...
          },
          "Matematik": {...},
          ...
        }
    """
    curriculum: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)

    with csv_path.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)

        # Ders bazında toplam soru yükünü bulalım
        per_ders_totals: Dict[str, int] = defaultdict(int)
        raw_data = []  # (ders, konu, toplam_soru)

        for row in reader:
            ders = row["Ders"].strip()
            konu = row["Konu"].strip()

            if konu in EXCLUDE_TOPICS:
                continue

            toplam_soru = 0
            for year in YEAR_COLUMNS:
                val = row.get(year, "").strip()
                if not val or val == "0":
                    continue
                try:
                    toplam_soru += int(val)
                except ValueError:
                    continue

            raw_data.append((ders, konu, toplam_soru))
            per_ders_totals[ders] += toplam_soru

        # Weight değerlerini üretelim
        for ders, konu, toplam_soru in raw_data:
            ders_total = per_ders_totals[ders] or 1  # sıfıra bölme önlemi

            if normalize_to is None:
                # Ham toplam soru sayısını ağırlık olarak kullan
                weight = float(toplam_soru)
            else:
                # Örnek: her ders kendi içinde toplam normalize_to (30) soruya ölçeklensin
                weight = (toplam_soru / ders_total) * float(normalize_to)

            curriculum[ders][konu] = {
                "weight": weight,
                "raw_total": toplam_soru,
            }

    return dict(curriculum)


# Dışarıya açacağımız ana sözlük
# Şimdilik ham toplamları weight olarak kullanalım:
CURRICULUM = load_kpss_curriculum(DATA_PATH, normalize_to=None)

# Eğer her ders için toplamı 30'a ölçeklemek istersen, yukarıdaki satırı şöyle yaparsın:
# CURRICULUM = load_kpss_curriculum(DATA_PATH, normalize_to=30)