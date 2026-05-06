"""Methodology constants for the МИСП index.

Source of truth: presentation slides 2, 8, 9 in `misp-dashboard/MIST_Uzbekiston_final.pptx`.
Anchor block scores per region come from `misp-dashboard/MISP_dashboard_view2_maps.html`
(the mockup is internally consistent with the slide-8 weights).
"""

# 7 analytical blocks with weights from PPTX slide 8 (sum = 1.00).
BLOCKS = [
    {"id": "I",   "name": "Иқтисодий фаоллик",          "short": "Иқтисод",   "weight": 0.22, "color": "#1B3A6B"},
    {"id": "II",  "name": "Меҳнат бозори",              "short": "Меҳнат",    "weight": 0.18, "color": "#028090"},
    {"id": "III", "name": "Тадбиркорлик ва инвестиция", "short": "Тадбирк.", "weight": 0.16, "color": "#7C3AED"},
    {"id": "IV",  "name": "Инсоний капитал",            "short": "Инсоний",  "weight": 0.15, "color": "#C8922A"},
    {"id": "V",   "name": "Инфратузилма",               "short": "Инфра",    "weight": 0.12, "color": "#EA580C"},
    {"id": "VI",  "name": "Молиявий инклюзия",          "short": "Молия",    "weight": 0.10, "color": "#0F766E"},
    {"id": "VII", "name": "Экологик барқарорлик",        "short": "Экология", "weight": 0.07, "color": "#16A34A"},
]

# 4 health tiers — also serve as Early-Warning levels (slides 8 & 9).
TIERS = [
    {"min": 70, "level": 1, "label": "Яхши",   "ews": "Мониторинг",     "bg": "#E6F1FB", "fg": "#0C447C"},
    {"min": 50, "level": 2, "label": "Ўрта",   "ews": "Диққат",         "bg": "#E1F5EE", "fg": "#085041"},
    {"min": 30, "level": 3, "label": "Хавф",   "ews": "Огоҳлантириш",   "bg": "#FAEEDA", "fg": "#633806"},
    {"min": 0,  "level": 4, "label": "Тангли", "ews": "Кризис",         "bg": "#FAECE7", "fg": "#712B13"},
]

# 14 regions.
#   `pop_mln`        — REAL data: 2024 permanent population from ЎзСТАТ
#                      (Demographic Yearbook of Uzbekistan, https://stat.uz/en/publications/3640).
#                      Confirmed against PPTX brief slide 2.
#   `anchor_blocks`  — synthetic anchors: target current-quarter scores for blocks I..VII,
#                      sourced from the View 2 mockup. The synthetic generator converges on
#                      these at 2025-09 so the dashboard reproduces the mockup state.
#   `grid`           — [col_start, col_end, row_start, row_end] for the 7×4 CSS scorecard heatmap.
# See DATA_SOURCES.md for the full real-vs-synthetic mapping per indicator family.
REGIONS = [
    {"code": "KK", "short": "Қорақалп.",  "name": "Қорақалпоғистон Р.", "pop_mln": 2.0, "grid": [1, 3, 1, 3], "anchor_blocks": [25, 30, 18, 32, 22, 25, 38]},
    {"code": "KH", "short": "Хоразм",     "name": "Хоразм вилояти",     "pop_mln": 1.9, "grid": [3, 4, 1, 2], "anchor_blocks": [48, 42, 38, 52, 55, 40, 58]},
    {"code": "BU", "short": "Бухоро",     "name": "Бухоро вилояти",     "pop_mln": 2.0, "grid": [3, 5, 2, 3], "anchor_blocks": [55, 48, 52, 58, 50, 46, 55]},
    {"code": "NV", "short": "Навоий",     "name": "Навоий вилояти",     "pop_mln": 1.1, "grid": [4, 6, 1, 2], "anchor_blocks": [70, 52, 55, 48, 60, 62, 55]},
    {"code": "JI", "short": "Жиззах",     "name": "Жиззах вилояти",     "pop_mln": 1.5, "grid": [5, 7, 2, 3], "anchor_blocks": [58, 48, 40, 55, 45, 42, 52]},
    {"code": "TS", "short": "Тошкент ш.", "name": "Тошкент шаҳри",       "pop_mln": 4.0, "grid": [6, 8, 1, 2], "anchor_blocks": [82, 71, 78, 80, 75, 68, 62]},
    {"code": "TV", "short": "Тошкент в.", "name": "Тошкент вилояти",    "pop_mln": 2.9, "grid": [7, 8, 2, 3], "anchor_blocks": [75, 66, 72, 70, 68, 60, 58]},
    {"code": "QA", "short": "Қашқадарё", "name": "Қашқадарё вилояти",  "pop_mln": 3.6, "grid": [1, 3, 3, 4], "anchor_blocks": [58, 45, 50, 52, 48, 42, 55]},
    {"code": "SU", "short": "Сурхон.",    "name": "Сурхондарё вилояти", "pop_mln": 2.8, "grid": [3, 5, 3, 4], "anchor_blocks": [40, 35, 30, 42, 38, 32, 48]},
    {"code": "SA", "short": "Самарқанд", "name": "Самарқанд вилояти",  "pop_mln": 4.1, "grid": [5, 6, 3, 4], "anchor_blocks": [61, 54, 48, 72, 55, 43, 66]},
    {"code": "SI", "short": "Сирдарё",    "name": "Сирдарё вилояти",    "pop_mln": 0.9, "grid": [6, 7, 3, 4], "anchor_blocks": [28, 32, 22, 35, 30, 28, 33]},
    {"code": "NA", "short": "Наманган",  "name": "Наманган вилояти",   "pop_mln": 3.1, "grid": [5, 7, 4, 5], "anchor_blocks": [52, 58, 55, 58, 50, 48, 60]},
    {"code": "AN", "short": "Андижон",   "name": "Андижон вилояти",    "pop_mln": 3.5, "grid": [7, 8, 3, 4], "anchor_blocks": [68, 60, 66, 64, 62, 55, 60]},
    {"code": "FA", "short": "Фарғона",    "name": "Фарғона вилояти",    "pop_mln": 4.0, "grid": [7, 8, 4, 5], "anchor_blocks": [66, 58, 64, 67, 55, 52, 56]},
]

NATIONAL_LAST_UPDATE = "2025-09-15"
SOURCES = "ЎзСТАТ · Марказий банк · МДА Меҳнат · Ўзэнерго"

# Generic district names used by the View 2 mockup as a proxy until per-region
# admin lists are wired in. 14 entries × 14 regions = 196 districts (≈ Uzbekistan's 215+).
DISTRICT_NAMES = [
    "Марказ", "Шимол", "Жануб", "Шарқ", "Ғарб", "Тоғ", "Дашт",
    "Қишлоқ-1", "Қишлоқ-2", "Қишлоқ-3", "Сан.зона", "ЭИЗ", "Чегара", "Янги",
]

# Policy recommendation templates per block. The recs module picks the three
# weakest blocks (largest negative gap to national average) and emits one card
# per block using these templates. Owner / budget / deadline are illustrative —
# real values would come from the responsible ministry's planning cycle.
RECOMMENDATIONS = {
    "I": {
        "title": "Минтақавий ишлаб чиқариш кластерларини рағбатлантириш",
        "description": "Маҳаллий саноат зонаси ва кластерлари учун солиқ имтиёзлари; ТИИ жалб қилиш дастури; экспорт логистикаси.",
        "owner": "МДА Иқтисодиёт + МДА Инвестиция",
        "budget": "12–18 млн USD",
        "deadline": "2027 Q1",
    },
    "II": {
        "title": "Ёшлар бандлик ва малакаларни ошириш",
        "description": "Туман даражасида касб-ҳунар марказлари; дуал таълим модели; ишга жойлаштириш квотаси.",
        "owner": "МДА Меҳнат",
        "budget": "6–10 млн USD",
        "deadline": "2026 Q4",
    },
    "III": {
        "title": "Маҳаллий тадбиркорликни жонлантириш",
        "description": "Янги корхона рўйхатдан ўтиш бир дераза тизими; стартап грантлари; ҳудудий бизнес-инкубаторлар.",
        "owner": "МДА Тадбиркорлик + ЎзСТАТ",
        "budget": "8–12 млн USD",
        "deadline": "2026 Q3",
    },
    "IV": {
        "title": "Инсоний капитал инвестицияси",
        "description": "Мактабгача таълим қамрови; малакали ўқитувчилар жалб этиш; рақамли саводхонлик.",
        "owner": "МДА Халқ таълими + МДА Олий таълим",
        "budget": "15–22 млн USD",
        "deadline": "2027 Q4",
    },
    "V": {
        "title": "Инфратузилма янгиланиши",
        "description": "Автомобил йўллари, интернет қамрови, сув таъминоти лойиҳалари; қишлоқ хўжалиги логистикаси.",
        "owner": "МДА Транспорт + МДА Рақ. технологиялар",
        "budget": "25–35 млн USD",
        "deadline": "2028 Q1",
    },
    "VI": {
        "title": "НПЛ камайтириш ва молиявий инклюзия",
        "description": "Реструктурлаштириш меморандуми; рақамли тўловлар экспансияси; микрокредит дастурлари.",
        "owner": "Марказий банк + МДА Молия",
        "budget": "Ажратма йўқ — институциявий ислоҳот",
        "deadline": "2026 Q2",
    },
    "VII": {
        "title": "Сув ва энергия самарадорлиги",
        "description": "Томчилатиб суғориш; қайта тикланувчи энергия имтиёзлари; экологик мониторинг тармоғи.",
        "owner": "МДА Сув хўж. + Ўзэнерго",
        "budget": "18–25 млн USD",
        "deadline": "2027 Q2",
    },
}

# Generic mahalla names (level 3 admin unit, below district/туман).
# 12 entries × 14 districts × 14 regions ≈ 2 350 mahallas — coarser than Uzbekistan's
# real ~10 000 but enough to demonstrate the third drill-down level.
MAHALLA_NAMES = [
    "Марказий маҳалла", "Янги маҳалла", "Эски маҳалла",
    "Олтин даргоҳ", "Ёшлик", "Дўстлик",
    "Истиқлол", "Озодлик", "Тинчлик",
    "Боғистон", "Чорсу", "Гулзор",
]


def tier_of(score: float) -> dict:
    """Map a 0–100 composite score to its tier dict (≥70 / 50–69 / 30–49 / <30)."""
    if score >= 70:
        return TIERS[0]
    if score >= 50:
        return TIERS[1]
    if score >= 30:
        return TIERS[2]
    return TIERS[3]
