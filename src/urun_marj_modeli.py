# -*- coding: utf-8 -*-
"""Ürün bazlı dinamik hedef brüt kâr marjı modeli (Antalya Hal Taze Gıda)."""

from typing import Tuple

# (hedef_brut_marj_orani, risk_sinifi, gerekce)
URUN_MARJ_MODELI = {
    "Patates": (0.12, "Dayanıklı", "Uzun raf ömrü, düşük fire, yüksek devir hızı"),
    "Soğan (Kuru)": (0.13, "Dayanıklı", "Uzun raf ömrü, temel tüketim ürünü"),
    "Lahana (Beyaz)": (0.14, "Dayanıklı", "Düşük fire, serin ortamda dayanıklı"),
    "Kabak (Bal)": (0.15, "Dayanıklı", "Kalın kabuk, düşük bozulma riski"),
    "Havuç": (0.16, "Dayanıklı", "Kök sebze, orta-uzun raf ömrü"),
    "Limon": (0.16, "Dayanıklı", "Narenciye, yüksek dayanıklılık"),
    "Mandalina": (0.17, "Orta-Dayanıklı", "Narenciye, orta hassasiyet"),
    "Domates": (0.18, "Standart", "Günlük yüksek talep, orta fire riski"),
    "Salatalık": (0.19, "Standart", "Standart taze sebze, orta fire"),
    "Kabak (Sakız)": (0.19, "Standart", "Taze sebze, orta fire"),
    "Biber (Çarliston)": (0.20, "Standart", "Standart taze sebze"),
    "Biber (Sivri)": (0.20, "Standart", "Standart taze sebze"),
    "Muz (Yerli)": (0.21, "Orta-Hassas", "Olgunlaşma ve kararma hassasiyeti"),
    "Biber (Dolma)": (0.21, "Orta-Hassas", "Hacimli, ezilme riski"),
    "Biber (Kapya)": (0.22, "Orta-Hassas", "Yüksek birim maliyet, orta-yüksek risk"),
    "Karnabahar": (0.23, "Hassas", "Hacimli, yüzey kararması riski"),
    "Brokoli": (0.24, "Hassas", "Çabuk sararma, soğuk zincir ihtiyacı"),
    "Ispanak": (0.26, "Yüksek Fire", "Yapraklı, yüksek su kaybı ve fire riski"),
    "Çilek": (0.28, "Yüksek Fire", "Çok kısa raf ömrü, yüksek ezilme/fire riski"),
}

VARSAYILAN_HEDEF_MARJ = 0.20


def urun_hedef_marj_bilgisi(urun_adi: str) -> Tuple[float, str, str]:
    """Ürün adına göre (hedef_oran, risk_sinifi, gerekce) döndürür."""
    return URUN_MARJ_MODELI.get(
        urun_adi, (VARSAYILAN_HEDEF_MARJ, "Standart", "Varsayılan taze gıda marjı")
    )
