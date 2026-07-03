import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from datetime import datetime, date
import pytz

from curriculum import CURRICULUM  # kpss_konular.csv tabanlı konu takibi [file:146]

# ---- SABİT PARAMETRELER ----

# Türkiye saati
TR_TZ = pytz.timezone("Europe/Istanbul")

# KPSS 2026 Lisans sınav tarihi (6 Eylül 2026)
KPSS_DATE = date(2026, 9, 6)


# ---- VERİYİ YÜKLE (FTR ATAMALARI) ----
@st.cache_data
def load_data():
    base = Path(__file__).parent
    df_all = pd.read_csv(base / "ftr_kpss_all.csv")
    df_ankara = pd.read_csv(base / "ankara_ftr_kpss.csv")
    # Sayısal kolonları güvene alalım
    for col in ["taban_puan", "tavan_puan"]:
        if col in df_all.columns:
            df_all[col] = pd.to_numeric(df_all[col], errors="coerce")
        if col in df_ankara.columns:
            df_ankara[col] = pd.to_numeric(df_ankara[col], errors="coerce")
    df_all["il"] = df_all["il"].astype(str).str.upper()
    df_ankara["il"] = df_ankara["il"].astype(str).str.upper()
    return df_all, df_ankara


df_all, df_ankara = load_data()


# ---- YARDIMCI FONKSİYONLAR ----

def approximate_net_from_score(score: float):
    """
    KPSS lisans için yaklaşık net tahmini (P3).
    Heuristik: puan ≈ 60 + 0.35 * net  ->  net ≈ (puan - 60) / 0.35
    Dönen değer: (alt_sınır, üst_sınır)
    """
    approx_net = (score - 60) / 0.35
    return max(0, approx_net - 2), max(0, approx_net + 2)  # bandı biraz dar tuttuk


def classify_difficulty(row, target):
    """
    Kurumu hedef puana göre kategorize eder.
    row: min_taban, max_taban içeren satır
    """
    min_p = row["min_taban"]
    max_p = row["max_taban"]

    # Eşikler:
    # max_p <= target - 1  -> erişilebilir
    # target - 1 < max_p <= target + 1 -> sınırda
    # min_p > target + 1   -> zor
    if max_p <= target - 1:
        return "Erişilebilir"
    elif min_p > target + 1:
        return "Zor"
    else:
        return "Sınırda"


def compute_institution_targets(df_ank, kurum_adi: str):
    """
    Seçilen kurum için geçmiş dönem taban puanlarına göre
    minimum ve güvenli hedef puanı hesaplar.
    """
    df_k = df_ank[df_ank["kurum_adi"] == kurum_adi]
    if df_k.empty:
        return None

    min_taban = df_k["taban_puan"].min()
    max_taban = df_k["taban_puan"].max()

    # Son dönemi bulmak için dönemleri sıralayalım
    df_k_sorted = df_k.sort_values("donem")
    last_taban = df_k_sorted["taban_puan"].iloc[-1]

    # Minimum hedef: son atamadaki taban
    min_target = float(last_taban)

    # Güvenli hedef: son tabana +0.5, ama geçmiş maksimumu da dikkate al
    safe_target = max(last_taban + 0.5, max_taban)

    return {
        "min_taban": float(min_taban),
        "max_taban": float(max_taban),
        "last_taban": float(last_taban),
        "min_target": float(round(min_target, 2)),
        "safe_target": float(round(safe_target, 2)),
    }


def distribute_nets_by_subject(total_net: float):
    """
    Toplam hedef neti derslere dağıt.
    Varsayımlar:
    - GY (Türkçe + Mat): %55  -> GK: %45
    - GY içinde: Türkçe %55, Mat %45
    - GK içinde: Tarih %45, Coğ %25, Vat %20, Güncel %10
    """
    gy = total_net * 0.55
    gk = total_net * 0.45

    turkce = gy * 0.55
    matematik = gy * 0.45

    tarih = gk * 0.45
    cografya = gk * 0.25
    vatandaslik = gk * 0.20
    guncel = gk * 0.10

    return {
        "GY_toplam": gy,
        "GK_toplam": gk,
        "Türkçe": turkce,
        "Matematik": matematik,
        "Tarih": tarih,
        "Coğrafya": cografya,
        "Vatandaşlık": vatandaslik,
        "Güncel": guncel,
    }


def weekly_question_plan(total_net: float, weeks_left: float, q_per_net: float = 5.0):
    """
    Hedef netleri soruya çevirip haftalara böler.
    q_per_net: 1 net için öngörülen soru sayısı (örn. 5 soru).
    """
    nets = distribute_nets_by_subject(total_net)
    plan = {}
    for ders, net in nets.items():
        if ders.endswith("toplam"):
            continue
        total_questions = net * q_per_net
        weekly = total_questions / max(1, weeks_left)
        plan[ders] = {
            "hedef_net": net,
            "toplam_soru": total_questions,
            "haftalik_soru": weekly,
        }
    return plan


# ---- SAYFA AYARLARI ----

st.set_page_config(
    page_title="Fizyoterapist KPSS 2026 Analiz ve Konu Takip",
    layout="wide"
)

now_tr = datetime.now(TR_TZ)
days_left = (KPSS_DATE - now_tr.date()).days
weeks_left = days_left / 7 if days_left > 0 else 0

col_time1, col_time2 = st.columns(2)
with col_time1:
    st.markdown(
        f"**Bugün (Türkiye saati)**: {now_tr.strftime('%d.%m.%Y %H:%M')}"
    )
with col_time2:
    if days_left >= 0:
        st.markdown(
            f"**KPSS 2026 Lisans (6 Eylül 2026)** sınavına yaklaşık **{days_left} gün (~{weeks_left:.1f} hafta)** kaldı."
        )
    else:
        st.markdown("KPSS 2026 tarihi geçti olarak görünüyor; tarihi gerekirse güncelle.")

st.title("Fizyoterapist KPSS 2026 – Ankara Odaklı Analiz ve Konu Takip Aracı")

st.markdown("---")

# ---- SEKME YAPISI ----

tab1, tab2 = st.tabs(["🎯 Puan / Kurum / Hedef Plan", "📚 KPSS Konu Takip (GY + GK)"])


# =========================================================
# TAB 1: PUAN / KURUM / HEDEF PLAN
# =========================================================
with tab1:
    st.markdown("""
Bu sekme, 2023–2025 KPSS Sağlık Bakanlığı **Fizyoterapist** atama verilerine dayanarak:  

- Tüm iller ve özellikle **Ankara** için kurum bazlı taban–tavan puanları görmeni,  
- Seçtiğin kurum için **otomatik hedef puan ve yaklaşık net** belirlemeni,  
- Bu hedefi 6 Eylül 2026 tarihine kadar olan süreye dağıtarak **ders bazlı çalışma hedefleri** çıkarmanı sağlar.
""")

    # ---- SIDEBAR: GENEL FİLTRELER ----
    st.sidebar.header("Genel Filtreler (Puan / Kurum Analizi)")

    # İl seçimi
    all_cities = sorted(df_all["il"].dropna().unique().tolist())
    city_options = ["ANKARA", "TÜM İLLER"] + [c for c in all_cities if c != "ANKARA"]
    selected_city = st.sidebar.selectbox("İl seç", city_options, index=0)

    # Dönem seçimi
    all_terms = sorted(df_all["donem"].unique().tolist())
    selected_terms = st.sidebar.multiselect(
        "Dönem seç (2023/5–2025/5)",
        options=all_terms,
        default=all_terms,
    )

    # Genel hedef puan slider (kurumdan bağımsız senaryolar için)
    target_score_global = st.sidebar.slider(
        "Genel Hedef KPSS Puanı (Lisans)",
        min_value=80.0,
        max_value=100.0,
        value=92.0,
        step=0.5
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown("Aşağıda Ankara için kurum bazlı hedef belirleme ayarları var.")

    # ---- ANA VERİ TABLOSU (FİLTRELİ) ----

    df_filtered = df_all.copy()

    if selected_city == "ANKARA":
        df_filtered = df_filtered[df_filtered["il"] == "ANKARA"]
    elif selected_city != "TÜM İLLER":
        df_filtered = df_filtered[df_filtered["il"] == selected_city]

    if selected_terms:
        df_filtered = df_filtered[df_filtered["donem"].isin(selected_terms)]

    st.subheader("Filtrelenmiş Fizyoterapist Atama Kayıtları")

    st.dataframe(
        df_filtered[["donem", "il", "kurum_adi", "kadro_unvani", "kontenjan", "taban_puan", "tavan_puan"]]
        .sort_values(["donem", "il", "taban_puan"], ascending=[True, True, True]),
        use_container_width=True,
        hide_index=True,
    )

    # ---- ANKARA İÇİN GRAFİK + ZORLUK TABLOSU ----

    if selected_city == "ANKARA" and not df_filtered.empty:
        st.subheader("Ankara Kurumları İçin Min–Maks Taban Puan Grafiği")

        df_ank_agg = (
            df_filtered.groupby("kurum_adi")
            .agg(
                min_taban=("taban_puan", "min"),
                max_taban=("taban_puan", "max"),
                ortalama_taban=("taban_puan", "mean"),
                toplam_kontenjan=("kontenjan", "sum"),
            )
            .reset_index()
        )

        df_plot = df_ank_agg.melt(
            id_vars=["kurum_adi"],
            value_vars=["min_taban", "max_taban"],
            var_name="tip",
            value_name="puan"
        )

        fig = px.bar(
            df_plot,
            x="kurum_adi",
            y="puan",
            color="tip",
            barmode="group",
            title="Ankara Fizyoterapist Kurumları: Min–Maks Taban Puanlar (2023–2025)",
            labels={"kurum_adi": "Kurum", "puan": "Puan"},
        )

        fig.add_hline(
            y=target_score_global,
            line_dash="dash",
            line_color="red",
            annotation_text=f"Genel Hedef: {target_score_global}",
            annotation_position="top left"
        )

        fig.update_layout(xaxis_tickangle=-45, height=600)
        st.plotly_chart(fig, use_container_width=True)

        # Zorluk sınıflaması
        df_ank_agg["zorluk"] = df_ank_agg.apply(lambda r: classify_difficulty(r, target_score_global), axis=1)

        st.subheader("Ankara Kurumlarının Genel Hedef Puanına Göre Zorluk Durumu")

        st.markdown("""
- **Erişilebilir**: Max taban puanı hedef puandan belirgin şekilde düşük kurumlar.  
- **Sınırda**: Hedef puana yaklaşık ±1 puan yakınında olan kurumlar.  
- **Zor**: Min taban puanı bile hedef puanın belirgin şekilde üzerinde olan kurumlar.
""")

        st.dataframe(
            df_ank_agg[["kurum_adi", "min_taban", "max_taban", "ortalama_taban", "toplam_kontenjan", "zorluk"]]
            .sort_values(["zorluk", "ortalama_taban"], ascending=[True, True]),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("---")

    # ---- GENEL HEDEF PUAN -> NET ve DERS BAZLI DAĞILIM ----

    st.subheader("Genel Hedef Puan İçin Yaklaşık Net ve Ders Bazlı Hedefler")

    net_min, net_max = approximate_net_from_score(target_score_global)
    avg_net = (net_min + net_max) / 2

    st.write(
        f"Genel hedef puanın: **{target_score_global:.1f}** ⇒ yaklaşık toplam net: "
        f"**{net_min:.1f} – {net_max:.1f}** (ortalama ~**{avg_net:.1f}** net, 120 soru üzerinden)."
    )
    st.caption("Bu değerler geçmiş yılların net–puan ilişkisine dayalı yaklaşık tahminlerdir; gerçek sınavda ±2–3 net sapma olabilir.")

    nets_global = distribute_nets_by_subject(avg_net)

    st.markdown(f"""
**Genel Yetenek (60 soru – Türkçe + Matematik)**  
- Türkçe: ~**{nets_global['Türkçe']:.1f} net**  
- Matematik: ~**{nets_global['Matematik']:.1f} net**

**Genel Kültür (60 soru – Tarih + Coğrafya + Vatandaşlık + Güncel)**  
- Tarih: ~**{nets_global['Tarih']:.1f} net**  
- Coğrafya: ~**{nets_global['Coğrafya']:.1f} net**  
- Vatandaşlık: ~**{nets_global['Vatandaşlık']:.1f} net**  
- Güncel Bilgiler: ~**{nets_global['Güncel']:.1f} net**
""")

    st.info("Bu dağılım, güçlü/zayıf olduğun derslere göre özelleştirilebilir; katsayıları fonksiyonda değiştirebilirsin.")

    st.markdown("---")

    # ---- ANKARA ÖZEL: KURUM SEÇEREK OTOMATİK HEDEF ----

    st.subheader("Ankara Özel: Kurum Seçerek Otomatik Hedef Puan ve Çalışma Planı")

    if not df_ankara.empty:
        kurum_list = sorted(df_ankara["kurum_adi"].unique().tolist())
        selected_institution = st.selectbox(
            "Hedeflediğin Ankara kurumunu seç",
            options=kurum_list,
        )

        strategy = st.radio(
            "Hedef stratejisi",
            options=["Güvenli kazanmak istiyorum", "Sınırda olsa da yeter"],
            index=0,
            horizontal=True,
        )

        metrics = compute_institution_targets(df_ankara, selected_institution)

        if metrics:
            st.markdown(f"**Seçili kurum:** `{selected_institution}`")
            st.markdown(
                f"- Geçmiş taban puan aralığı (2023–2025): **{metrics['min_taban']:.2f} – {metrics['max_taban']:.2f}**"
            )
            st.markdown(
                f"- Son atama taban puanı: **{metrics['last_taban']:.2f}**"
            )

            if strategy == "Güvenli kazanmak istiyorum":
                inst_target_score = metrics["safe_target"]
                st.markdown(
                    f"**Güvenli hedef puan:** ~**{inst_target_score:.2f}**"
                )
            else:
                inst_target_score = metrics["min_target"]
                st.markdown(
                    f"**Minimum hedef puan (sınırda):** ~**{inst_target_score:.2f}**"
                )

            inst_net_min, inst_net_max = approximate_net_from_score(inst_target_score)
            inst_avg_net = (inst_net_min + inst_net_max) / 2

            st.markdown(
                f"Bu kurum için hedef puan **{inst_target_score:.2f}** ⇒ "
                f"yaklaşık toplam net: **{inst_net_min:.1f} – {inst_net_max:.1f}** "
                f"(ortalama ~**{inst_avg_net:.1f}** net)."
            )

            inst_nets = distribute_nets_by_subject(inst_avg_net)

            st.markdown(f"""
**Ders bazlı net hedefleri (bu kurum için):**

**Genel Yetenek (60 soru – Türkçe + Matematik)**  
- Türkçe: ~**{inst_nets['Türkçe']:.1f} net**  
- Matematik: ~**{inst_nets['Matematik']:.1f} net**

**Genel Kültür (60 soru – Tarih + Coğrafya + Vatandaşlık + Güncel)**  
- Tarih: ~**{inst_nets['Tarih']:.1f} net**  
- Coğrafya: ~**{inst_nets['Coğrafya']:.1f} net**  
- Vatandaşlık: ~**{inst_nets['Vatandaşlık']:.1f} net**  
- Güncel Bilgiler: ~**{inst_nets['Güncel']:.1f} net**
""")

            if days_left > 0:
                st.markdown("### Kalan Süreye Göre Haftalık Soru Planı (Kabaca)")

                q_per_net = 5.0
                plan = weekly_question_plan(inst_avg_net, weeks_left, q_per_net=q_per_net)

                st.caption(
                    f"Varsayım: 1 net ≈ {q_per_net:.0f} kaliteli soru. "
                    f"Kalan ~{weeks_left:.1f} haftaya göre kaba bir soru planı:"
                )

                plan_rows = []
                for ders_ad, vals in plan.items():
                    plan_rows.append(
                        {
                            "Ders": ders_ad,
                            "Hedef Net": round(vals["hedef_net"], 1),
                            "Toplam Soru (tüm süre)": int(vals["toplam_soru"]),
                            "Haftalık Soru": int(vals["haftalik_soru"]),
                        }
                    )
                df_plan = pd.DataFrame(plan_rows)
                st.dataframe(df_plan, use_container_width=True, hide_index=True)

                st.info(
                    "Bu plan kaba bir çerçevedir. Güçlü olduğun derslerde haftalık soru sayısını "
                    "azaltıp zayıf olduğun derslere kaydırabilirsin."
                )
            else:
                st.warning("KPSS 2026 tarihi geçti olarak göründüğü için haftalık plan hesaplanmadı. KPSS_DATE sabitini kontrol et.")
        else:
            st.warning("Seçili kurum için metrikler hesaplanamadı. Veri setini kontrol etmen gerekebilir.")
    else:
        st.info("Ankara verisi bulunamadı veya CSV boş. `ankara_ftr_kpss.csv` dosyasını kontrol et.")


# =========================================================
# TAB 2: KPSS KONU TAKİP (kpss_konular.csv)
# =========================================================
with tab2:
    st.subheader("KPSS Konu Takip – Çıkmış Sorulara Göre Ağırlıklı İlerleme")
    st.caption("Veri kaynağı: data/kpss_konular.csv (2015–2024 çıkmış soru dağılımı).")

    # KPSS sırası
    KPSS_SIRASI = [
        "Türkçe",
        "Matematik",
        "Geometri",
        "Tarih",
        "Coğrafya",
        "Vatandaşlık",      # CSV'ye eklediğinde otomatik dolacak
        "Güncel Bilgiler",  # CSV'ye eklediğinde otomatik dolacak
    ]

    mevcut_dersler = [d for d in KPSS_SIRASI if d in CURRICULUM]
    for d in CURRICULUM.keys():
        if d not in mevcut_dersler:
            mevcut_dersler.append(d)

    ders = st.selectbox("Ders seç", mevcut_dersler, index=0)
    st.header(ders)

    konular = CURRICULUM.get(ders, {})

    if not konular:
        st.warning("Bu ders için kpss_konular.csv içinde veri yok.")
    else:
        st.markdown("**Konular:** 2015–2024 arası toplam soru sayısına göre ağırlıklandırılmıştır.")

        tamamlanan_konular = []
        toplam_agirlik = 0.0
        tamamlanan_agirlik = 0.0

        col1, col2 = st.columns(2)
        cols = [col1, col2]
        i = 0

        for konu_adi, meta in konular.items():
            weight = float(meta.get("weight", 1.0))
            col = cols[i % 2]
            with col:
                done = st.checkbox(konu_adi, key=f"konu_{ders}_{konu_adi}")
            toplam_agirlik += weight
            if done:
                tamamlanan_konular.append(konu_adi)
                tamamlanan_agirlik += weight
            i += 1

        if toplam_agirlik > 0:
            progress = tamamlanan_agirlik / toplam_agirlik
        else:
            progress = 0.0

        st.markdown("---")
        st.subheader("İlerleme Özeti")
        st.write(f"Tamamlanan konu sayısı: **{len(tamamlanan_konular)}/{len(konular)}**")
        st.write(f"Ağırlık bazlı ilerleme: **%{progress*100:.1f}**")
        st.progress(progress)

        with st.expander("Konu başına toplam soru (2015–2024)"):
            for konu_adi, meta in konular.items():
                raw_total = meta.get("raw_total", 0)
                st.write(f"- **{konu_adi}**: {raw_total} soru")

        st.info(
            "Ağırlıklar, 2015–2024 çıkmış soru toplamlarına göredir. İstersen "
            "curriculum.py içinde normalize_to=30 yaparak her dersi 30 soruluk "
            "bir ölçeğe çekebilirsin."
        )