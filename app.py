import os
import re
import streamlit as st
import streamlit.components.v1 as components

try:
    from fpdf import FPDF
    FPDF_MEVCUT = True
except ImportError:
    FPDF_MEVCUT = False

from src.config import APP_ICON, DEMO_PROFILE, get_api_key
from src.security import (
    metin_temizle,
    injection_analiz_et,
    pdf_dogrula,
    metin_anlamli_mi,
)
from src.extractors import github_projeleri_cek, dil_dagilimi_hesapla, pdf_cv_oku
from src.ai_engine import (
    ai_portfoy_ve_analiz_uret,
    mulakat_cevabi_degerlendir,
    is_ilani_ats_analizi,
)
from src.generator import (
    TEMALAR,
    html_sablon_olustur,
    kariyer_raporu_md_olustur,
    portfoy_zip_paketi_olustur,
)

SAYFA_BASLIGI = "AI Kariyer Koçu & Portföy Analizörü"

DEMO_CV_METNI = """Simagül Biçer
Marmara Üniversitesi | Yapay Zeka Operatörlüğü (2. Sınıf)
İstanbul, Türkiye | GitHub: github.com/simagulb

ÖZET
Python, SQL, C# ve üretken yapay zeka (Google Gemini API) üzerine uygulamalı projeler geliştiren Yapay Zeka Operatörlüğü öğrencisi. Güvenli LLM entegrasyonu, veri önişleme ve web tabanlı yapay zeka arayüzleri geliştirmeye odaklanmaktadır.

EĞİTİM
Marmara Üniversitesi — Ön Lisans, Yapay Zeka Operatörlüğü (2025 – Devam Ediyor)
İlgili Dersler: Makine Öğrenmesi, Derin Öğrenme, Algoritma ve Programlama, Veri Tabanı Yönetim Sistemleri (SQL), Nesne Yönelimli Programlama (C#), Yapay Zeka ile Programlama.

PROJELER
1. AI Kariyer Koçu & Portföy Analizörü (Python, Streamlit, Google Gemini API)
   - GitHub API ve PDF CV verilerini analiz ederek HTML portföy sayfası, kariyer yol haritası, mülakat simülatörü ve ATS uyum analizi üreten modüler uygulama.
   - XSS temizliği (bleach), Prompt Injection veri izolasyonu (<<< >>>), 5 MB PDF doğrulaması ve zero-retention bellek içi işleme.

2. Türkçe Finansal Haber Duygu Analizi (Python, Scikit-learn, NLP)
   - 8.431 kayıtlık Türkçe finansal haber veri setinde metin temizleme, stop-words kaldırma ve TF-IDF vektörleştirme.
   - Naive Bayes, Decision Tree ve Cosine KNN modellerinin karşılaştırılması ve web arayüzüyle sunulması.

3. Kütüphane ve Kitap Kulübü Uygulaması (C# Windows Forms, Gemini API)
   - Nesne yönelimli programlama prensipleriyle (kalıtım, polimorfizm, kapsülleme) geliştirilen kitap ve üye takip uygulaması.

4. Sinema Bilet Rezervasyon Sistemi Veritabanı (SQL)
   - 3NF normalizasyon kurallarına uygun ilişkisel veritabanı şeması tasarımı ve sorgulama.

TEKNİK YETKİNLİKLER
Diller: Python, SQL, C#, HTML/CSS
Yapay Zeka & Veri: Scikit-learn, TF-IDF, NLP, Google Gemini API, Streamlit
Araçlar: Git, GitHub, VS Code, Google Colab, SQLite, SolidWorks
"""


def _pdf_font_yollari():
    """Türkçe karakter destekleyen sistem fontunu bulur."""
    adaylar = [
        ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("C:/Windows/Fonts/calibri.ttf", "C:/Windows/Fonts/calibrib.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for normal, kalin in adaylar:
        if os.path.exists(normal):
            return normal, (kalin if os.path.exists(kalin) else normal)
    return None, None


def _turkce_ascii(metin: str) -> str:
    """TTF font bulunamazsa çökme olmaması için güvenli ASCII dönüşümü."""
    ceviri = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return metin.translate(ceviri).encode("latin-1", "replace").decode("latin-1")


def kariyer_raporu_pdf_olustur(
    ad: str,
    hedef_pozisyon: str,
    ai_veri: dict,
    mulakat_gecmisi: list = None,
    ats_sonuc: dict = None,
) -> bytes:
    """Kariyer eksik analizi, mülakat ve ATS sonuçlarını şık bir PDF olarak üretir."""
    normal_font, kalin_font = _pdf_font_yollari()
    unicode_aktif = normal_font is not None

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    if unicode_aktif:
        pdf.add_font("TRFont", "", normal_font)
        pdf.add_font("TRFont", "B", kalin_font)
        font_adi = "TRFont"
    else:
        font_adi = "Helvetica"

    def temizle(val):
        t = str(val or "").replace("`", "")
        return t if unicode_aktif else _turkce_ascii(t)

    def bolum_basligi(baslik: str, r: int = 217, g: int = 119, b: int = 87):
        pdf.ln(4)
        pdf.set_fill_color(r, g, b)
        pdf.rect(12, pdf.get_y(), 3, 7, style="F")
        pdf.set_xy(18, pdf.get_y())
        pdf.set_font(font_adi, "B", 12)
        pdf.set_text_color(28, 28, 34)
        pdf.cell(0, 7, temizle(baslik), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    def madde_listesi(maddeler: list):
        pdf.set_font(font_adi, "", 10)
        pdf.set_text_color(55, 55, 62)
        for m in maddeler or []:
            pdf.set_x(16)
            pdf.multi_cell(0, 6, f"- {temizle(m)}", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)

    # Üst koyu başlık şeridi
    pdf.set_fill_color(20, 20, 24)
    pdf.rect(0, 0, 210, 38, style="F")
    pdf.set_fill_color(217, 119, 87)
    pdf.rect(0, 38, 210, 1.5, style="F")

    pdf.set_xy(12, 10)
    pdf.set_font(font_adi, "B", 18)
    pdf.set_text_color(247, 245, 242)
    pdf.cell(0, 9, temizle(ad or "Aday Kariyer Raporu"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(12)
    pdf.set_font(font_adi, "", 11)
    pdf.set_text_color(224, 141, 112)
    skor = ai_veri.get("hazirlik_skoru", 70)
    pdf.cell(
        0,
        7,
        temizle(f"Hedef Pozisyon: {hedef_pozisyon}   |   Hazırlık Skoru: %{skor}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_y(46)

    # Profesyonel Özet
    if ai_veri.get("hakkimda"):
        bolum_basligi("Profesyonel Özet", 78, 168, 152)
        pdf.set_font(font_adi, "", 10)
        pdf.set_text_color(55, 55, 62)
        pdf.set_x(14)
        pdf.multi_cell(0, 6, temizle(ai_veri.get("hakkimda", "")), new_x="LMARGIN", new_y="NEXT")

    # 1. Portföyde Ne Var?
    bolum_basligi("Portföyde Ne Var?", 78, 168, 152)
    madde_listesi(ai_veri.get("ne_var_ozeti", []))

    # 2. Portföyde Ne Olmalı?
    bolum_basligi("Portföyde Ne Olmalı? (Eksik Analizi)", 217, 119, 87)
    madde_listesi(ai_veri.get("ne_olmali_onerileri", []))

    # 3. 4 Haftalık Yol Haritası
    bolum_basligi("4 Haftalık Gelişim Yol Haritası", 180, 145, 90)
    madde_listesi(ai_veri.get("haftalik_yol_haritasi", []))

    # 4. Mülakat Simülasyonu Özeti (tamamlandıysa)
    if mulakat_gecmisi:
        ort_skor = round(
            sum(m["degerlendirme"].get("puan", 0) for m in mulakat_gecmisi) / max(1, len(mulakat_gecmisi))
        )
        bolum_basligi(f"Mülakat Simülasyonu Sonuçları (Ortalama: {ort_skor} / 100)", 78, 168, 152)
        for idx, kayit in enumerate(mulakat_gecmisi, start=1):
            deg = kayit.get("degerlendirme", {})
            pdf.set_font(font_adi, "B", 10)
            pdf.set_text_color(28, 28, 34)
            pdf.set_x(14)
            pdf.multi_cell(
                0,
                6,
                temizle(f"Soru {idx} (Skor: {deg.get('puan', 0)}/100): {kayit.get('soru', '')}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_font(font_adi, "", 9.5)
            pdf.set_text_color(60, 60, 68)
            pdf.set_x(16)
            pdf.multi_cell(
                0,
                5.5,
                temizle(f"Güçlü Yön: {deg.get('guclu_yon', '')}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_x(16)
            pdf.multi_cell(
                0,
                5.5,
                temizle(f"Geliştirme Önerisi: {deg.get('gelistirme_onerisi', '')}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.ln(2)

    # 5. ATS İş İlanı Uyum Analizi (yapıldıysa)
    if ats_sonuc:
        bolum_basligi(f"ATS İş İlanı Uyum Analizi (Skor: %{ats_sonuc.get('ats_skoru', 0)})", 217, 119, 87)
        eslesen = ", ".join(ats_sonuc.get("eslesen_anahtar_kelimeler", [])) or "Yok"
        eksik = ", ".join(ats_sonuc.get("eksik_anahtar_kelimeler", [])) or "Yok"
        pdf.set_font(font_adi, "", 10)
        pdf.set_text_color(55, 55, 62)
        pdf.set_x(14)
        pdf.multi_cell(0, 6, temizle(f"Eşleşen Anahtar Kelimeler: {eslesen}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(14)
        pdf.multi_cell(0, 6, temizle(f"Eksik Anahtar Kelimeler: {eksik}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(14)
        pdf.multi_cell(
            0,
            6,
            temizle(f"Başvuru Tavsiyesi: {ats_sonuc.get('basvuru_tavsiyesi', '')}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    return bytes(pdf.output())


st.set_page_config(page_title=SAYFA_BASLIGI, page_icon=APP_ICON, layout="wide")

# --- WARM OBSIDIAN & SOFT COPPER (GÖZ YORMAYAN KOYU STÜDYO TASARIMI) ---
st.markdown(
    """<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: radial-gradient(circle at 12% 0%, rgba(217, 119, 87, 0.08) 0%, #111113 38%, #0E0E10 100%);
    color: #ECEAE6;
}

.block-container {
    padding-top: 4.5rem;
    padding-bottom: 3.5rem;
    max-width: 1120px;
}

header[data-testid="stHeader"] {
    background-color: rgba(17, 17, 19, 0.82);
    backdrop-filter: blur(10px);
}

section[data-testid="stSidebar"] {
    background-color: #141416;
    border-right: 1px solid rgba(255, 255, 255, 0.07);
    width: 288px !important;
}
section[data-testid="stSidebar"] > div {
    padding: 1.4rem 1.1rem !important;
}
.sidebar-brand {
    font-size: 0.96rem;
    font-weight: 700;
    color: #F5F3EF;
    letter-spacing: -0.01em;
    margin-bottom: 0.75rem;
}
.status-pill-ok {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    background: rgba(78, 168, 152, 0.12);
    border: 1px solid rgba(78, 168, 152, 0.3);
    color: #82D1C2;
    padding: 0.48rem 0.8rem;
    border-radius: 9px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 0.9rem;
}
.status-pill-err {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    background: rgba(224, 93, 93, 0.12);
    border: 1px solid rgba(224, 93, 93, 0.32);
    color: #F2A3A3;
    padding: 0.48rem 0.8rem;
    border-radius: 9px;
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 0.9rem;
}
.sec-item {
    font-size: 0.8rem;
    color: #B8B5AE;
    line-height: 1.48;
    padding: 0.4rem 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}
.sec-item:last-child { border-bottom: none; }
.sec-item b { color: #F5F3EF; }
.sec-item code, .bubble-eval code {
    font-family: 'JetBrains Mono', monospace;
    background: rgba(217, 119, 87, 0.16);
    color: #F0B19B;
    padding: 0.08rem 0.32rem;
    border-radius: 4px;
    font-size: 0.8em;
}

.hero-banner {
    padding: 0.4rem 0 1.25rem 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    margin-bottom: 1.35rem;
}
.hero-tag {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #E08D70;
    background: rgba(217, 119, 87, 0.12);
    border: 1px solid rgba(217, 119, 87, 0.28);
    padding: 0.22rem 0.62rem;
    border-radius: 999px;
    margin-bottom: 0.6rem;
}
.hero-title {
    font-size: 1.95rem;
    font-weight: 700;
    color: #F7F5F2;
    margin: 0 0 0.35rem 0;
    letter-spacing: -0.025em;
    line-height: 1.2;
}
.hero-sub {
    color: #9E9B95;
    font-size: 0.93rem;
    line-height: 1.55;
    margin: 0;
    max-width: 74ch;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #17171A !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 16px !important;
    padding: 0.55rem 0.7rem !important;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25);
}

.section-header-inline {
    display: flex;
    align-items: center;
    gap: 0.65rem;
}
.step-badge {
    font-family: 'JetBrains Mono', monospace;
    background: rgba(217, 119, 87, 0.15);
    border: 1px solid rgba(217, 119, 87, 0.35);
    color: #E89D82;
    font-weight: 600;
    font-size: 0.72rem;
    padding: 0.22rem 0.58rem;
    border-radius: 6px;
}
.section-title {
    font-size: 1.15rem;
    font-weight: 700;
    color: #F5F3EF;
    margin: 0;
}
.subtle-divider {
    height: 1px;
    background: rgba(255, 255, 255, 0.07);
    margin: 0.55rem 0 0.95rem 0;
}

label, .stTextInput label, .stTextArea label, .stSelectbox label {
    color: #D4D1CB !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
}
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div {
    background-color: #111113 !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    border-radius: 10px !important;
    color: #F5F3EF !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: #D97757 !important;
    box-shadow: 0 0 0 2px rgba(217, 119, 87, 0.18) !important;
}
div[data-testid="stFileUploader"] section {
    background-color: #111113 !important;
    border: 1px dashed rgba(255, 255, 255, 0.16) !important;
    border-radius: 10px !important;
    padding: 0.75rem 1rem !important;
}

.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    border: 1px solid rgba(255, 255, 255, 0.12) !important;
    background-color: #202024 !important;
    color: #ECEAE6 !important;
    transition: all 0.16s ease !important;
}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
    border-color: rgba(217, 119, 87, 0.55) !important;
    background-color: #27272C !important;
}
button[kind="primary"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {
    background: linear-gradient(135deg, #D97757 0%, #C26142 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.12) !important;
    color: #FFFFFF !important;
    padding: 0.62rem 1.25rem !important;
    font-size: 0.93rem !important;
    box-shadow: 0 6px 18px rgba(217, 119, 87, 0.22) !important;
}
button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: linear-gradient(135deg, #E28363 0%, #CC6B4B 100%) !important;
    box-shadow: 0 8px 22px rgba(217, 119, 87, 0.34) !important;
}

div[data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace !important;
    color: #F7F5F2 !important;
}
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #D97757, #E8A87C) !important;
}
.stProgress > div > div > div {
    background-color: rgba(255, 255, 255, 0.08) !important;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 0.35rem;
    background-color: #161619;
    padding: 0.35rem;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    padding: 0.5rem 1.1rem;
    color: #9E9B95;
    font-weight: 600;
    border: none !important;
}
.stTabs [aria-selected="true"] {
    background-color: #25252A !important;
    color: #F7F5F2 !important;
    box-shadow: inset 0 -2px 0 #D97757;
}

.analysis-card {
    background: #17171A;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 1.2rem 1.3rem;
    height: 100%;
}
.analysis-card h4 {
    margin: 0 0 0.72rem 0;
    font-size: 0.96rem;
    font-weight: 700;
}
.analysis-card ul {
    margin: 0;
    padding-left: 1.1rem;
    color: #C7C4BD;
    font-size: 0.88rem;
    line-height: 1.58;
}
.analysis-card li { margin-bottom: 0.45rem; }
.card-teal { border-top: 3px solid #4EA898; }
.card-copper { border-top: 3px solid #D97757; }
.card-sand { border-top: 3px solid #C9B086; }

.pill-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 0.48rem;
    margin-top: 0.35rem;
}
.kw-pill-match {
    display: inline-block;
    background: rgba(78, 168, 152, 0.14);
    border: 1px solid rgba(78, 168, 152, 0.38);
    color: #8CD9CB;
    padding: 0.32rem 0.72rem;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 600;
}
.kw-pill-miss {
    display: inline-block;
    background: rgba(217, 119, 87, 0.14);
    border: 1px solid rgba(217, 119, 87, 0.38);
    color: #F0A98F;
    padding: 0.32rem 0.72rem;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 600;
}

.chat-container {
    background: #141417;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 16px;
    padding: 1.35rem;
    margin: 0.75rem 0 1.1rem 0;
    display: flex;
    flex-direction: column;
    gap: 1.05rem;
}
.chat-row {
    display: flex;
    align-items: flex-end;
    gap: 0.7rem;
    width: 100%;
}
.chat-row.ai { justify-content: flex-start; }
.chat-row.user { justify-content: flex-end; }
.chat-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.76rem;
    font-weight: 600;
    flex-shrink: 0;
}
.avatar-ai {
    background: #202025;
    border: 1px solid rgba(255, 255, 255, 0.12);
    color: #E89D82;
}
.avatar-user {
    background: #D97757;
    color: #FFFFFF;
}
.bubble {
    max-width: 78%;
    padding: 0.9rem 1.15rem;
    font-size: 0.92rem;
    line-height: 1.56;
    word-wrap: break-word;
}
.bubble-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    margin-bottom: 0.28rem;
    opacity: 0.7;
}
.bubble-ai {
    background: #1C1C21;
    border: 1px solid rgba(255, 255, 255, 0.08);
    color: #ECEAE6;
    border-radius: 16px 16px 16px 4px;
}
.bubble-user {
    background: #2B201C;
    border: 1px solid rgba(217, 119, 87, 0.4);
    color: #F7F5F2;
    border-radius: 16px 16px 4px 16px;
}
.bubble-eval {
    background: rgba(78, 168, 152, 0.09);
    border: 1px solid rgba(78, 168, 152, 0.3);
    color: #E6ECEA;
    border-radius: 16px 16px 16px 4px;
    max-width: 82%;
}
.score-badge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    background: rgba(78, 168, 152, 0.2);
    color: #82D1C2;
    border: 1px solid rgba(78, 168, 152, 0.42);
    font-weight: 600;
    font-size: 0.76rem;
    padding: 0.18rem 0.62rem;
    border-radius: 999px;
    margin-bottom: 0.48rem;
}
.interview-summary {
    background: linear-gradient(135deg, rgba(78, 168, 152, 0.12), rgba(217, 119, 87, 0.08));
    border: 1px solid rgba(78, 168, 152, 0.35);
    border-radius: 14px;
    padding: 1.25rem 1.4rem;
    margin-top: 0.5rem;
}
.interview-summary h4 {
    margin: 0 0 0.35rem 0;
    color: #82D1C2;
    font-size: 1.05rem;
}
.interview-summary p {
    margin: 0;
    color: #D4D1CB;
    font-size: 0.9rem;
}
</style>""",
    unsafe_allow_html=True,
)

# --- OTURUM DURUMLARI ---
if "guvenlik_loglari" not in st.session_state:
    st.session_state["guvenlik_loglari"] = []
if "github_repolar" not in st.session_state:
    st.session_state["github_repolar"] = []
if "sonuc_veri" not in st.session_state:
    st.session_state["sonuc_veri"] = None
if "mulakat_degerlendirme" not in st.session_state:
    st.session_state["mulakat_degerlendirme"] = None
if "son_mulakat_sorusu" not in st.session_state:
    st.session_state["son_mulakat_sorusu"] = ""
if "mulakat_gecmisi" not in st.session_state:
    st.session_state["mulakat_gecmisi"] = []
if "ats_sonuc" not in st.session_state:
    st.session_state["ats_sonuc"] = None
if "ats_ilan_input" not in st.session_state:
    st.session_state["ats_ilan_input"] = ""
if "mulakat_cevap_input" not in st.session_state:
    st.session_state["mulakat_cevap_input"] = ""
if "mulakat_temizle_flag" not in st.session_state:
    st.session_state["mulakat_temizle_flag"] = False
if "demo_cv_metni" not in st.session_state:
    st.session_state["demo_cv_metni"] = ""
if "demo_cv_kaynak" not in st.session_state:
    st.session_state["demo_cv_kaynak"] = ""


def log_ekle(mesaj: str):
    st.session_state["guvenlik_loglari"].append(mesaj)


def _html_kod_formatla(metin: str) -> str:
    """Metni XSS'ten temizler ve `kod` biçimindeki backtick parçalarını <code> etiketine çevirir."""
    temiz = metin_temizle(metin)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", temiz)


def _demo_cv_yukle():
    """Klasörde ornek_cv_simagul_bicer.pdf varsa RAM'de okur, yoksa yerleşik örnek CV metnini yükler."""
    dosya_yolu = "ornek_cv_simagul_bicer.pdf"
    if os.path.exists(dosya_yolu):
        try:
            with open(dosya_yolu, "rb") as f:
                okunan, hata = pdf_cv_oku(f)
            if not hata and okunan:
                st.session_state["demo_cv_metni"] = okunan
                st.session_state["demo_cv_kaynak"] = dosya_yolu
                log_ekle(f"Demo CV dosyadan yüklendi ({dosya_yolu}).")
                return
        except Exception:
            pass

    st.session_state["demo_cv_metni"] = DEMO_CV_METNI
    st.session_state["demo_cv_kaynak"] = "yerleşik örnek CV"
    log_ekle("Örnek CV metni demo olarak yüklendi.")


def _demo_cv_kaldir():
    st.session_state["demo_cv_metni"] = ""
    st.session_state["demo_cv_kaynak"] = ""


def _soruya_uygun_ornek_cevap(soru: str) -> str:
    """Sorunun konusunu ağırlıklı anahtar kelime puanlamasıyla ayırıp doğru örnek cevabı döndürür."""
    s = soru.lower()

    kategoriler = [
        (
            "oop_csharp",
            {
                "kalıtım": 4,
                "inheritance": 4,
                "polimorfizm": 4,
                "polymorphism": 4,
                "nesne yönelimli": 4,
                "oop": 4,
                "kapsülleme": 3,
                "encapsulation": 3,
                "soyutlama": 3,
                "abstraction": 3,
                "interface": 3,
                "virtual": 3,
                "override": 3,
                "windows forms": 2,
                "winforms": 2,
                "c#": 2,
                "sınıf": 2,
                "class": 2,
            },
            (
                "C# Windows Forms projemde ortak özellikleri (Id, Ad, OlusturmaTarihi gibi) temel bir soyut sınıfta "
                "(abstract class) toplayarak kalıtım (inheritance) uyguladım; örneğin Kitap ve Uye sınıflarını bu temel "
                "yapıdan türettim. Polimorfizm (polymorphism) için temel sınıfta virtual tanımladığım bilgi gösterme ve "
                "doğrulama metotlarını alt sınıflarda override ederek her nesnenin kendi davranışını sergilemesini sağladım. "
                "Ayrıca veri alanlarını private tutup property'ler üzerinden kontrollü erişimle kapsülleme (encapsulation) "
                "kullandım ve ortak servis davranışlarını interface'lerle soyutladım."
            ),
        ),
        (
            "streamlit_perf",
            {
                "performans": 4,
                "optimizasyon": 4,
                "büyük veri": 4,
                "buyuk veri": 4,
                "cache": 4,
                "önbellek": 4,
                "bellek": 3,
                "hız": 3,
                "ölçek": 3,
                "session_state": 3,
                "rerun": 3,
                "streamlit": 2,
            },
            (
                "Streamlit uygulamalarında her kullanıcı etkileşiminde betik yeniden çalıştığı için veri yükleme ve "
                "dönüşüm adımlarını @st.cache_data, model ve veritabanı bağlantısı gibi ağır kaynakları ise "
                "@st.cache_resource ile önbelleğe alıyorum. Büyük veri setlerini tek seferde belleğe almak yerine "
                "sorgu aşamasında filtreleme ve sayfalama (pagination) uyguluyor, CSV yerine Parquet formatı ve Pandas "
                "vektörel işlemleriyle bellek tüketimini azaltıyorum. Gereksiz yeniden çizimleri engellemek için de "
                "st.form ve st.session_state yapılarını kullanıyorum."
            ),
        ),
        (
            "api_security",
            {
                "prompt injection": 5,
                "injection": 4,
                "güvenlik": 4,
                "guvenlik": 4,
                "maliyet": 4,
                "token": 4,
                "rate": 4,
                "xss": 4,
                "bleach": 4,
                "api": 3,
                "gemini": 3,
                "llm": 3,
                "prompt": 3,
                "env": 3,
                "anahtar": 2,
                "backoff": 3,
                "zero-retention": 4,
            },
            (
                "API anahtarlarını kesinlikle kod içine gömmeden .env ortam değişkenlerinde tutuyorum ve .gitignore ile "
                "sürüm kontrolünden hariç bırakıyorum. Maliyet ve token kontrolü için gönderilen CV ve metin boyutlarını "
                "sınırlandırıyor, anlamsız girdileri API'ye gitmeden yerel doğrulamayla eliyor ve 429/503 hatalarına karşı "
                "exponential backoff uyguluyorum. Güvenlik tarafında ise bleach ile XSS temizliği, PDF boyut/MIME doğrulaması, "
                "bellek içi (zero-retention) okuma ve Prompt Injection saldırılarına karşı <<< >>> veri izolasyonu kullanıyorum."
            ),
        ),
        (
            "nlp_ml",
            {
                "duygu": 4,
                "nlp": 4,
                "ön işleme": 4,
                "onişleme": 4,
                "önişleme": 4,
                "preprocessing": 4,
                "tf-idf": 4,
                "tfidf": 4,
                "naive bayes": 4,
                "naive": 3,
                "knn": 4,
                "decision tree": 4,
                "karar ağacı": 4,
                "overfitting": 4,
                "sınıflandırma": 3,
                "makine öğrenmesi": 3,
                "metin": 3,
                "f1": 3,
                "doğruluk": 2,
                "accuracy": 3,
                "veri seti": 2,
                "model": 2,
            },
            (
                "Öncelikle veri setindeki eksik ve tekrar eden kayıtları temizledim. Ardından metinleri küçük harfe çevirip "
                "noktalama işaretlerini, sayıları, HTML/URL kalıntılarını ve Türkçe etkisiz kelimeleri (stop-words) kaldırdım. "
                "Metinleri sayısal vektörlere dönüştürmek için TF-IDF kullandım; veriyi eğitim ve test olarak ayırdıktan sonra "
                "Naive Bayes, Decision Tree ve Cosine KNN modellerini doğruluk ve F1-skoru metrikleri üzerinden karşılaştırdım."
            ),
        ),
        (
            "sql_db",
            {
                "sql": 4,
                "veritabanı": 4,
                "veri tabanı": 4,
                "normalizasyon": 4,
                "3nf": 4,
                "primary key": 4,
                "foreign key": 4,
                "indeks": 4,
                "index": 3,
                "join": 4,
                "ilişkisel": 4,
                "sorgu": 3,
                "tablo": 3,
                "sqlite": 3,
            },
            (
                "Veri tekrarını önlemek ve veri bütünlüğünü korumak için tabloları üçüncü normal forma (3NF) uygun "
                "tasarlayıp primary key ve foreign key ilişkilerini tanımladım. Sık filtrelenen ve JOIN yapılan sütunlarda "
                "indeksleme kullanarak sorgu performansını artırdım; kullanıcı girdilerini doğrudan birleştirmek yerine "
                "parametreli sorgularla SQL Injection riskini engelledim."
            ),
        ),
        (
            "architecture_test",
            {
                "mimari": 4,
                "modüler": 4,
                "modül": 3,
                "birim test": 4,
                "unit test": 4,
                "test": 3,
                "git": 3,
                "github": 3,
                "versiyon": 3,
                "temiz kod": 4,
                "clean code": 4,
                "hata yönetimi": 3,
                "bakım": 2,
            },
            (
                "Uygulamayı tek bir uzun dosya yerine sorumluluk ayrımına göre config, security, extractors, ai_engine ve "
                "generator modüllerine ayırdım. Bu sayede her katman bağımsız geliştirilebiliyor ve tests/test_security.py "
                "ile XSS temizliği, URL doğrulama ve anlamsız girdi filtreleri otomatik birim testleriyle doğrulanabiliyor. "
                "Git tarafında ise anlamlı commit mesajları ve .gitignore kurallarıyla temiz bir sürüm geçmişi tutuyorum."
            ),
        ),
    ]

    en_iyi_skor = 0
    en_iyi_cevap = (
        "Bu problemde önce veriyi ve kullanıcı girdilerini doğrulayıp temizliyor, ardından modüler bir mimariyle "
        "işleme katmanına aktarıyorum. Performans ve güvenilirlik için kenar durumlarını (edge-case) birim testleriyle "
        "doğrulayıp hata yönetimini kullanıcıya anlaşılır geri bildirim verecek şekilde kurguluyorum."
    )

    for _, anahtarlar, cevap in kategoriler:
        skor = sum(agirlik for kelime, agirlik in anahtarlar.items() if kelime in s)
        if skor > en_iyi_skor:
            en_iyi_skor = skor
            en_iyi_cevap = cevap

    return en_iyi_cevap


def _mulakat_ornek_doldur(ornek_metin: str):
    st.session_state["mulakat_cevap_input"] = ornek_metin


def _mulakat_sifirla():
    st.session_state["mulakat_gecmisi"] = []
    st.session_state["mulakat_degerlendirme"] = None
    st.session_state["son_mulakat_sorusu"] = ""
    st.session_state["mulakat_cevap_input"] = ""
    st.session_state["mulakat_temizle_flag"] = False


def _ats_ornek_doldur():
    st.session_state["ats_ilan_input"] = (
        "Pozisyon: Junior Yapay Zeka & Python Geliştirici\n"
        "Lokasyon: İstanbul / Hibrit\n\n"
        "İş Tanımı:\n"
        "Veri analizi, doğal dil işleme (NLP) ve üretken yapay zeka (LLM) tabanlı uygulamalar "
        "geliştiren ekibimize Junior Yapay Zeka Geliştirici arıyoruz.\n\n"
        "Aranan Nitelikler:\n"
        "- Python programlama dilinde ve SQL veritabanı sorgulamasında güçlü temel bilgi\n"
        "- Makine öğrenmesi algoritmaları (Scikit-learn, Naive Bayes, Decision Tree, KNN vb.) deneyimi\n"
        "- Google Gemini API veya benzeri LLM API'leri ile entegrasyon ve prompt mühendisliği bilgisi\n"
        "- Streamlit, Flask veya FastAPI kullanarak web arayüzü / REST API geliştirmiş olmak\n"
        "- Git ve GitHub iş akışlarına hakimiyet\n"
        "- Docker, CI/CD süreçleri ve bulut platformları (AWS / GCP) hakkında temel bilgi (tercih sebebi)\n"
        "- Temiz, modüler kod yazma ve temel uygulama güvenliği (XSS, girdi doğrulama vb.) farkındalığı"
    )


def _ats_temizle():
    st.session_state["ats_sonuc"] = None
    st.session_state["ats_ilan_input"] = ""


def _demo_doldur():
    st.session_state["ad"] = DEMO_PROFILE["ad"]
    st.session_state["email"] = DEMO_PROFILE["email"]
    st.session_state["linkedin"] = DEMO_PROFILE["linkedin"]
    st.session_state["github_user"] = DEMO_PROFILE["github_user"]
    st.session_state["hedef_pozisyon"] = DEMO_PROFILE["hedef_pozisyon"]
    st.session_state["kullanici_notu"] = DEMO_PROFILE["kullanici_notu"]
    _demo_cv_yukle()
    log_ekle("Demo profil verileri yüklendi.")


# --- YAN MENÜ (SIDEBAR) ---
with st.sidebar:
    st.markdown('<div class="sidebar-brand">Sistem & Güvenlik</div>', unsafe_allow_html=True)
    api_hazir = bool(get_api_key())
    if api_hazir:
        st.markdown(
            '<div class="status-pill-ok">● GEMINI_API_KEY aktif</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="status-pill-err">● API anahtarı eksik (.env)</div>',
            unsafe_allow_html=True,
        )

    with st.expander("5 Katmanlı Güvenlik", expanded=False):
        st.markdown(
            '<div class="sec-item"><b>1. Ortam İzolasyonu:</b> API anahtarı <code>.env</code> içinde tutulur.</div>'
            '<div class="sec-item"><b>2. XSS Temizliği:</b> <code>bleach</code> ile HTML/JS etiketleri ayıklanır.</div>'
            '<div class="sec-item"><b>3. Prompt Kalkanı:</b> <code>&lt;&lt;&lt; &gt;&gt;&gt;</code> veri izolasyonu uygulanır.</div>'
            '<div class="sec-item"><b>4. Girdi Doğrulama:</b> Maks. 5 MB PDF + anlamsız metin filtresi.</div>'
            '<div class="sec-item"><b>5. Zero-Retention:</b> CV diske kaydedilmez, RAM\'de işlenir.</div>',
            unsafe_allow_html=True,
        )

    with st.expander("Canlı Denetim Günlüğü", expanded=True):
        if st.session_state["guvenlik_loglari"]:
            for kayit in reversed(st.session_state["guvenlik_loglari"][-6:]):
                st.caption(kayit)
        else:
            st.caption("Henüz güvenlik olayı kaydedilmedi.")


# --- ÜST BAŞLIK ---
st.markdown(
    f'<div class="hero-banner">'
    f'<div class="hero-tag">Kariyer Analizi · Mülakat Koçu · ATS</div>'
    f'<div class="hero-title">{SAYFA_BASLIGI}</div>'
    f'<p class="hero-sub">GitHub projelerinizi ve PDF CV\'nizi analiz ederek hedef pozisyonunuza özel indirilebilir '
    f'HTML portföy sayfası, PDF kariyer raporu, sohbet tabanlı mülakat simülasyonu ve ATS uyum analizi üretir.</p>'
    f'</div>',
    unsafe_allow_html=True,
)

# --- 1. ADAY BİLGİLERİ VE VERİ ÇEKME ---
with st.container(border=True):
    col_head, col_demo = st.columns([4.3, 1.2], vertical_alignment="center")
    with col_head:
        st.markdown(
            '<div class="section-header-inline"><span class="step-badge">01</span><h3 class="section-title">Aday Bilgileri & Otomatik Veri Çekme</h3></div>',
            unsafe_allow_html=True,
        )
    with col_demo:
        st.button("Demo Veri Doldur", on_click=_demo_doldur, use_container_width=True)

    st.markdown('<div class="subtle-divider"></div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        ad = st.text_input("Ad Soyad *", key="ad", placeholder="Örn: Simagül Biçer")
        email = st.text_input("E-posta", key="email", placeholder="ornek@mail.com")
    with c2:
        hedef_pozisyon = st.text_input(
            "Hedef Pozisyon *",
            key="hedef_pozisyon",
            placeholder="Örn: Junior Yapay Zeka Geliştirici",
        )
        linkedin = st.text_input("LinkedIn URL", key="linkedin", placeholder="https://linkedin.com/in/...")
    with c3:
        github_user = st.text_input("GitHub Kullanıcı Adı", key="github_user", placeholder="Örn: simagulb")
        tema_adi = st.selectbox("Portföy Sayfası Teması", list(TEMALAR.keys()))

    st.write("")
    col_gh, col_pdf = st.columns(2)

    with col_gh:
        st.markdown("**GitHub API Veri Çekici**")
        if st.button("GitHub Repolarını Çek", use_container_width=True):
            if not github_user.strip():
                st.warning("Lütfen önce GitHub kullanıcı adını girin.")
            else:
                with st.spinner("GitHub API üzerinden repolar çekiliyor..."):
                    repolar, hata = github_projeleri_cek(github_user)
                    if hata:
                        st.error(hata)
                        log_ekle(f"GitHub API uyarısı: {hata}")
                    else:
                        st.session_state["github_repolar"] = repolar
                        st.success(f"{len(repolar)} adet herkese açık repo çekildi.")
                        log_ekle(f"GitHub API: {len(repolar)} repo doğrulandı.")

        secili_repolar = []
        if st.session_state["github_repolar"]:
            repo_adlari = [r["ad"] for r in st.session_state["github_repolar"]]
            secilen_adlar = st.multiselect(
                "Portföye dahil edilecek projeleri seçin:",
                options=repo_adlari,
                default=repo_adlari[:6],
            )
            secili_repolar = [
                r for r in st.session_state["github_repolar"] if r["ad"] in secilen_adlar
            ]

            dil_sayilari = dil_dagilimi_hesapla(secili_repolar)
            if dil_sayilari:
                with st.expander("Seçili Projelerin Dil Dağılımı", expanded=False):
                    st.bar_chart(dil_sayilari, height=170, color="#D97757")

    with col_pdf:
        col_pdf_lbl, col_pdf_demo = st.columns([2.4, 1.3], vertical_alignment="center")
        with col_pdf_lbl:
            st.markdown("**PDF CV Yükleyici (Maks. 5 MB · Zero-Retention)**")
        with col_pdf_demo:
            st.button(
                "Örnek CV Yükle",
                key="demo_cv_btn",
                on_click=_demo_cv_yukle,
                use_container_width=True,
            )

        yuklenen_pdf = st.file_uploader("Özgeçmişinizi yükleyin (.pdf)", type=["pdf"], label_visibility="collapsed")
        cv_metni = ""
        if yuklenen_pdf is not None:
            gecerli, mesaj = pdf_dogrula(yuklenen_pdf)
            if not gecerli:
                st.error(mesaj)
                log_ekle(f"Uyarı: {mesaj}")
            else:
                st.success(mesaj)
                log_ekle("PDF güvenlik kontrolünden geçti (RAM üzerinde okundu).")
                cv_metni, pdf_hata = pdf_cv_oku(yuklenen_pdf)
                if pdf_hata:
                    st.error(pdf_hata)
                elif cv_metni:
                    with st.expander("Çıkarılan CV Metnini Önizle"):
                        st.text(cv_metni[:1200] + ("..." if len(cv_metni) > 1200 else ""))
        elif st.session_state["demo_cv_metni"]:
            cv_metni = st.session_state["demo_cv_metni"]
            col_dcv_ok, col_dcv_rm = st.columns([3.2, 1.1], vertical_alignment="center")
            with col_dcv_ok:
                st.success(f"Demo CV aktif ({st.session_state['demo_cv_kaynak']}).")
            with col_dcv_rm:
                st.button("Kaldır", key="demo_cv_rm_btn", on_click=_demo_cv_kaldir, use_container_width=True)
            with st.expander("Yüklenen Demo CV Metnini Önizle"):
                st.text(cv_metni[:1200] + ("..." if len(cv_metni) > 1200 else ""))

    kullanici_notu = st.text_area(
        "Kendiniz, projeleriniz ve hedefleriniz hakkında ek notlar:",
        key="kullanici_notu",
        height=95,
        placeholder="Bildiğiniz teknolojileri, aldığınız eğitimleri ve hedeflediğiniz alanı kısaca yazın...",
    )

    if st.button("Analiz Et ve Portföy Sayfasını Oluştur", type="primary", use_container_width=True):
        if not ad.strip() or not hedef_pozisyon.strip():
            st.warning("Lütfen en azından **Ad Soyad** ve **Hedef Pozisyon** alanlarını doldurun.")
        elif not api_hazir:
            st.error("API anahtarı eksik olduğu için üretim başlatılamadı.")
        else:
            birlesik_girdi = f"{ad}\n{hedef_pozisyon}\n{kullanici_notu}\n{cv_metni}"
            supheli, kaliplar = injection_analiz_et(birlesik_girdi)
            if supheli:
                log_ekle(f"Prompt Injection girişimi izole edildi ({len(kaliplar)} kalıp).")
                st.warning(
                    "Güvenlik Bildirimi: Girdide şüpheli komut kalıpları algılandı ve <<< >>> veri izolasyonu ile etkisizleştirildi."
                )
            else:
                log_ekle("Girdi güvenlik taraması temiz.")

            with st.spinner("Gemini hedeflerinizi analiz ediyor ve portföy sayfanızı oluşturuyor..."):
                try:
                    ai_sonuc = ai_portfoy_ve_analiz_uret(
                        ad=ad,
                        hedef_pozisyon=hedef_pozisyon,
                        kullanici_notu=kullanici_notu,
                        github_projeleri=secili_repolar,
                        cv_metni=cv_metni,
                    )
                    st.session_state["sonuc_veri"] = {
                        "ad": metin_temizle(ad),
                        "hedef": metin_temizle(hedef_pozisyon),
                        "email": email,
                        "github_user": github_user,
                        "linkedin": linkedin,
                        "tema": tema_adi,
                        "ai": ai_sonuc,
                    }
                    st.session_state.pop("edit_unvan", None)
                    st.session_state.pop("edit_hakkimda", None)
                    st.session_state["mulakat_degerlendirme"] = None
                    st.session_state["son_mulakat_sorusu"] = ""
                    st.session_state["mulakat_gecmisi"] = []
                    st.session_state["mulakat_temizle_flag"] = True
                    st.session_state["ats_sonuc"] = None
                    log_ekle("HTML portföy sayfası, PDF kariyer raporu ve mülakat soruları üretildi.")
                except Exception as hata:
                    st.error(f"AI üretim sırasında hata oluştu: {hata}")

# --- 3. SONUÇLAR (SEKMELİ GÖRÜNÜM) ---
if st.session_state["sonuc_veri"]:
    kayit = st.session_state["sonuc_veri"]
    ai_veri = kayit["ai"]

    st.write("")
    tab_analiz, tab_portfoy, tab_mulakat, tab_ats = st.tabs(
        [
            "Hedef Analizi",
            "Portföy Sayfası & İndirme",
            "Mülakat Simülatörü",
            "ATS İlan Uyumu",
        ]
    )

    # --- SEKME 1: HEDEF ANALİZİ ---
    with tab_analiz:
        skor = ai_veri.get("hazirlik_skoru", 70)
        st.metric(label=f"'{kayit['hedef']}' Hedefi Hazırlık Skoru", value=f"%{skor}")
        st.progress(skor / 100)
        st.write("")

        col_var, col_olmali, col_plan = st.columns(3)
        with col_var:
            maddeler = "".join(f"<li>{metin_temizle(m)}</li>" for m in ai_veri.get("ne_var_ozeti", []))
            st.markdown(
                f'<div class="analysis-card card-teal"><h4 style="color:#82D1C2;">Portföyde Ne Var?</h4><ul>{maddeler}</ul></div>',
                unsafe_allow_html=True,
            )
        with col_olmali:
            maddeler = "".join(f"<li>{metin_temizle(m)}</li>" for m in ai_veri.get("ne_olmali_onerileri", []))
            st.markdown(
                f'<div class="analysis-card card-copper"><h4 style="color:#E89D82;">Portföyde Ne Olmalı?</h4><ul>{maddeler}</ul></div>',
                unsafe_allow_html=True,
            )
        with col_plan:
            maddeler = "".join(f"<li>{metin_temizle(a)}</li>" for a in ai_veri.get("haftalik_yol_haritasi", []))
            st.markdown(
                f'<div class="analysis-card card-sand"><h4 style="color:#DFC8A0;">4 Haftalık Yol Haritası</h4><ul>{maddeler}</ul></div>',
                unsafe_allow_html=True,
            )

    # --- SEKME 2: CANLI PORTFÖY SAYFASI & İNDİRME ---
    with tab_portfoy:
        with st.expander("Başlık ve Hakkımda Metnini Canlı Düzenle"):
            duzenli_unvan = st.text_input(
                "Profesyonel Unvan",
                value=ai_veri.get("unvan", ""),
                key="edit_unvan",
            )
            duzenli_hakkimda = st.text_area(
                "Hakkımda Özeti",
                value=ai_veri.get("hakkimda", ""),
                height=90,
                key="edit_hakkimda",
            )
            ai_veri["unvan"] = metin_temizle(duzenli_unvan)
            ai_veri["hakkimda"] = metin_temizle(duzenli_hakkimda)

        html_cikti = html_sablon_olustur(
            ad=kayit["ad"],
            ai_veri=ai_veri,
            tema_adi=tema_adi,
            email=kayit["email"],
            github_user=kayit["github_user"],
            linkedin_url=kayit["linkedin"],
        )
        md_rapor = kariyer_raporu_md_olustur(
            ad=kayit["ad"],
            hedef_pozisyon=kayit["hedef"],
            ai_veri=ai_veri,
            mulakat_degerlendirme=st.session_state["mulakat_degerlendirme"],
            mulakat_sorusu=st.session_state["son_mulakat_sorusu"],
            ats_sonuc=st.session_state["ats_sonuc"],
        )
        zip_paketi = portfoy_zip_paketi_olustur(
            html_icerik=html_cikti,
            md_icerik=md_rapor,
            ad=kayit["ad"],
        )

        dl1, dl2, dl3 = st.columns(3)
        with dl1:
            st.download_button(
                label="Portföy Sayfası (index.html)",
                data=html_cikti,
                file_name="index.html",
                mime="text/html",
                use_container_width=True,
            )
        with dl2:
            if FPDF_MEVCUT:
                pdf_rapor = kariyer_raporu_pdf_olustur(
                    ad=kayit["ad"],
                    hedef_pozisyon=kayit["hedef"],
                    ai_veri=ai_veri,
                    mulakat_gecmisi=st.session_state["mulakat_gecmisi"],
                    ats_sonuc=st.session_state["ats_sonuc"],
                )
                st.download_button(
                    label="Kariyer Raporu (.pdf)",
                    data=pdf_rapor,
                    file_name="kariyer_eksik_analizi.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            else:
                st.warning("PDF için terminalde: `pip install fpdf2`")
        with dl3:
            st.download_button(
                label="Tüm Yayın Paketi (.zip)",
                data=zip_paketi,
                file_name="portfoy_yayin_paketi.zip",
                mime="application/zip",
                use_container_width=True,
            )

        components.html(html_cikti, height=660, scrolling=True)

    # --- SEKME 3: OTOMATİK İLERLEYEN KONUŞMA BALONLU MÜLAKAT ---
    with tab_mulakat:
        if st.session_state.get("mulakat_temizle_flag", False):
            st.session_state["mulakat_cevap_input"] = ""
            st.session_state["mulakat_temizle_flag"] = False

        sorular = ai_veri.get("mulakat_sorulari", [])
        if not sorular:
            st.info("Mülakat sorusu üretilmedi.")
        else:
            cevaplananlar = {m["soru"] for m in st.session_state["mulakat_gecmisi"]}
            kalan_sorular = [s for s in sorular if s not in cevaplananlar]
            tamamlanan_sayi = len(cevaplananlar)
            toplam_sayi = len(sorular)

            col_prog, col_clr = st.columns([4.1, 1.1], vertical_alignment="center")
            with col_prog:
                st.caption(f"Mülakat İlerlemesi: **{tamamlanan_sayi} / {toplam_sayi}** soru tamamlandı")
                st.progress(tamamlanan_sayi / toplam_sayi if toplam_sayi else 0)
            with col_clr:
                st.button("Baştan Başlat", on_click=_mulakat_sifirla, use_container_width=True)

            balonlar_html = []
            for idx, mesaj in enumerate(st.session_state["mulakat_gecmisi"], start=1):
                s_temiz = _html_kod_formatla(mesaj["soru"])
                c_temiz = _html_kod_formatla(mesaj["cevap"])
                deg = mesaj["degerlendirme"]
                puan = deg.get("puan", 0)
                guclu = _html_kod_formatla(deg.get("guclu_yon", ""))
                oneri = _html_kod_formatla(deg.get("gelistirme_onerisi", ""))

                balonlar_html.append(
                    f'<div class="chat-row ai">'
                    f'<div class="chat-avatar avatar-ai">AI</div>'
                    f'<div class="bubble bubble-ai"><div class="bubble-label">Mülakatçı · Soru {idx}/{toplam_sayi}</div>{s_temiz}</div>'
                    f'</div>'
                    f'<div class="chat-row user">'
                    f'<div class="bubble bubble-user"><div class="bubble-label">Sen</div>{c_temiz}</div>'
                    f'<div class="chat-avatar avatar-user">S</div>'
                    f'</div>'
                    f'<div class="chat-row ai">'
                    f'<div class="chat-avatar avatar-ai">✓</div>'
                    f'<div class="bubble bubble-eval">'
                    f'<span class="score-badge">Skor: {puan} / 100</span><br/>'
                    f'<b>Güçlü Yön:</b> {guclu}<br/>'
                    f'<b>Geliştirme Önerisi:</b> {oneri}'
                    f'</div>'
                    f'</div>'
                )

            if kalan_sorular:
                aktif_soru = kalan_sorular[0]
                siradaki_no = tamamlanan_sayi + 1
                balonlar_html.append(
                    f'<div class="chat-row ai">'
                    f'<div class="chat-avatar avatar-ai">AI</div>'
                    f'<div class="bubble bubble-ai"><div class="bubble-label">Mülakatçı · Soru {siradaki_no}/{toplam_sayi}</div>{_html_kod_formatla(aktif_soru)}</div>'
                    f'</div>'
                )

            st.markdown(
                f'<div class="chat-container">{"".join(balonlar_html)}</div>',
                unsafe_allow_html=True,
            )

            if kalan_sorular:
                aktif_soru = kalan_sorular[0]
                secili_ornek = _soruya_uygun_ornek_cevap(aktif_soru)

                col_m_info, col_m_demo = st.columns([3.8, 1.3], vertical_alignment="center")
                with col_m_info:
                    st.caption(f"Soru {tamamlanan_sayi + 1} / {toplam_sayi} yanıtlanmayı bekliyor.")
                with col_m_demo:
                    st.button(
                        "Örnek Cevap Doldur",
                        key="mulakat_demo_btn",
                        on_click=_mulakat_ornek_doldur,
                        args=(secili_ornek,),
                        use_container_width=True,
                    )

                aday_cevabi = st.text_area(
                    f"Soru {tamamlanan_sayi + 1} için cevabınız:",
                    key="mulakat_cevap_input",
                    height=95,
                    placeholder="Teknik yaklaşımınızı, kullandığınız yöntemleri ve nedenlerini kısaca açıklayın...",
                )
                gonderildi = st.button(
                    "Cevabı Gönder & Değerlendir",
                    key="mulakat_gonder_btn",
                    type="primary",
                )

                if gonderildi:
                    gecerli_c, mesaj_c = metin_anlamli_mi(aday_cevabi, min_karakter=15, min_kelime=3)
                    if not gecerli_c:
                        st.warning(mesaj_c)
                        log_ekle("Geçersiz/anlamsız mülakat cevabı engellendi.")
                    else:
                        supheli_m, _ = injection_analiz_et(aday_cevabi)
                        if supheli_m:
                            log_ekle("Mülakat cevabında şüpheli kalıp izole edildi.")
                        with st.spinner("Mülakatçı cevabınızı değerlendiriyor..."):
                            try:
                                deg = mulakat_cevabi_degerlendir(
                                    hedef_pozisyon=kayit["hedef"],
                                    soru=aktif_soru,
                                    aday_cevabi=aday_cevabi,
                                )
                                st.session_state["mulakat_gecmisi"].append(
                                    {
                                        "soru": aktif_soru,
                                        "cevap": metin_temizle(aday_cevabi),
                                        "degerlendirme": deg,
                                    }
                                )
                                st.session_state["mulakat_degerlendirme"] = deg
                                st.session_state["son_mulakat_sorusu"] = aktif_soru
                                st.session_state["mulakat_temizle_flag"] = True
                                log_ekle(f"Mülakat cevabı değerlendirildi (Puan: {deg.get('puan')}/100).")
                                st.rerun()
                            except Exception as hata:
                                st.error(f"Değerlendirme hatası: {hata}")
            else:
                ort_skor = round(
                    sum(m["degerlendirme"].get("puan", 0) for m in st.session_state["mulakat_gecmisi"])
                    / max(1, len(st.session_state["mulakat_gecmisi"]))
                )
                st.markdown(
                    f'<div class="interview-summary">'
                    f'<h4>Mülakat Simülasyonu Tamamlandı · Ortalama Skor: {ort_skor} / 100</h4>'
                    f'<p>Tüm teknik soruları yanıtladınız. Değerlendirme sonuçlarınız indirilebilir '
                    f'<b>Kariyer Raporu (.pdf)</b> ve <b>Yayın Paketi (.zip)</b> içine otomatik olarak eklendi. '
                    f'Tekrar pratik yapmak isterseniz sağ üstten <b>Baştan Başlat</b> butonuna tıklayabilirsiniz.</p>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # --- SEKME 4: GERÇEK İŞ İLANI ATS UYUM ANALİZÖRÜ ---
    with tab_ats:
        st.caption(
            "Başvurmayı düşündüğünüz gerçek bir iş ilanının metnini yapıştırın; "
            "portföyünüzün o ilana uyum skorunu ve eksik anahtar kelimeleri görün."
        )
        ilan_metni = st.text_area(
            "İş İlanı Metni:",
            key="ats_ilan_input",
            height=130,
            placeholder="LinkedIn veya Kariyer.net'ten kopyaladığınız iş ilanı metnini buraya yapıştırın...",
        )

        col_ats_btn, col_ats_demo, col_ats_clr = st.columns([3.0, 1.3, 0.9])
        with col_ats_btn:
            ats_tiklandi = st.button(
                "İlan Uyumunu & Eksik Anahtar Kelimeleri Analiz Et",
                type="primary",
                use_container_width=True,
            )
        with col_ats_demo:
            st.button(
                "Örnek İlan Doldur",
                key="ats_demo_btn",
                on_click=_ats_ornek_doldur,
                use_container_width=True,
            )
        with col_ats_clr:
            st.button(
                "Temizle",
                key="ats_temizle_btn",
                on_click=_ats_temizle,
                use_container_width=True,
            )

        if ats_tiklandi:
            gecerli_i, mesaj_i = metin_anlamli_mi(ilan_metni, min_karakter=30, min_kelime=5)
            if not gecerli_i:
                st.warning(mesaj_i)
                log_ekle("Geçersiz/anlamsız iş ilanı metni engellendi.")
            else:
                supheli_i, _ = injection_analiz_et(ilan_metni)
                if supheli_i:
                    log_ekle("İş ilanı metninde şüpheli kalıp izole edildi.")
                with st.spinner("Portföyünüz iş ilanı kriterleriyle karşılaştırılıyor..."):
                    try:
                        ats = is_ilani_ats_analizi(ai_veri=ai_veri, ilan_metni=ilan_metni)
                        st.session_state["ats_sonuc"] = ats
                        log_ekle(f"ATS ilan uyumu analiz edildi (Skor: %{ats.get('ats_skoru')}).")
                    except Exception as hata:
                        st.error(f"ATS analiz hatası: {hata}")

        if st.session_state["ats_sonuc"]:
            ats = st.session_state["ats_sonuc"]
            ats_skor = ats.get("ats_skoru", 70)
            st.write("")
            st.metric("İş İlanı ATS Uyum Skoru", f"%{ats_skor}")
            st.progress(ats_skor / 100)
            st.write("")

            col_eslesen, col_eksik = st.columns(2)
            with col_eslesen:
                eslesen_rozetler = "".join(
                    f'<span class="kw-pill-match">✓ {metin_temizle(k)}</span>'
                    for k in ats.get("eslesen_anahtar_kelimeler", [])
                ) or '<span style="color:#9E9B95;font-size:0.86rem;">Eşleşen anahtar kelime bulunamadı.</span>'
                st.markdown(
                    f'<div class="analysis-card card-teal"><h4 style="color:#82D1C2;">Eşleşen Anahtar Kelimeler</h4><div class="pill-wrap">{eslesen_rozetler}</div></div>',
                    unsafe_allow_html=True,
                )
            with col_eksik:
                eksik_rozetler = "".join(
                    f'<span class="kw-pill-miss">+ {metin_temizle(k)}</span>'
                    for k in ats.get("eksik_anahtar_kelimeler", [])
                ) or '<span style="color:#9E9B95;font-size:0.86rem;">Belirtilen eksik anahtar kelime yok.</span>'
                st.markdown(
                    f'<div class="analysis-card card-copper"><h4 style="color:#E89D82;">İlanda Geçip Portföyde Eksik Olanlar</h4><div class="pill-wrap">{eksik_rozetler}</div></div>',
                    unsafe_allow_html=True,
                )

            st.write("")
            st.info(f"**Başvuru Öncesi Kritik Tavsiye:** {metin_temizle(ats.get('basvuru_tavsiyesi', ''))}")