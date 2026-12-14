# Stage 3 Brief — OLAP & Architecture (Gift-Galore BIDM)

> **الغرض:** مُدخل مختصر لبناء العرض التقديمي. كل رقم مذكور بجانبه مسار الملف المصدر داخل المشروع. لم يُختلق أي رقم؛ وما لم يُوجد مُصرَّح به.
> **الأصل المرجعي:** عقد Stage 1 v3.1؛ مستودع Stage 2 (Star Schema) — `docs/Stage_01_Business_Problem_and_Context.md`.

---

## 1. هدف المرحلة وعلاقتها بأسئلة Stage 1

Stage 3 يختبر مستودع Stage 2 بخمس عمليات OLAP ويُعيد إنتاج مؤشرات Stage 1 (K1–K10) للتأكد من صحّة المعمارية والحُبيبية.

| سؤال Stage 1 (وصفي) | كيف يجيب Stage 3 |
|---|---|
| Q1: أي الأسواق الدولية تمتلك طلباً واسع القاعدة؟ | Roll-Up Geography + K10 concentration |
| Q2: كيف تؤثر إلغاءات السلع وإشعارات الدائن على الإيراد؟ | Roll-Up Time + K2/K3 (تسرّب شهري) |
| Q3: كيف تتفاوت أنماط التكرار وسلال الشراء؟ | Slice (Registered/Unidentified) + Pivot Cohort + Drill-Down |

**المرجع:** `docs/Stage_01_Business_Problem_and_Context.md` (K1–K10, D13).

---

## 2. ما نُفذ، والأدوات، والملفات

- **المحرّك:** SQLite 3 (ROLAP فوق المخطط النجمي العلائقي في `Stage2_ETL_&Warehouse\gift_galore_dw.db`).
- **القاعدة الحاكمة:** D13 — SQLite لا يدعم `ROLLUP`/`CUBE` أصلاً، فتُحاكى الهرميات بـ `GROUP BY + UNION ALL`، والمحاور (Pivot) بـ conditional aggregation.
- **النطاق القياسي:** `f.Is_In_Window = 1 AND f.Is_Merchandise = 1 AND f.TransactionType IN ('Valid Sale','Cancellation')` (تُستثنى سطور Adjustment).
- **الملفات الرئيسية:**
  - الاستعلامات: `stage3_olap_output\stage3_olap_queries.sql` (9 استعلامات مستقلّة).
  - الجداول: `stage3_olap_output\tables\01..09*.csv` (7 مخرجات OLAP + KPI reconciliation + K10).
  - الرسوم: `stage3_olap_output\charts\` (5 PNG @ 300 DPI).
  - التحقق: `stage3_olap_output\QA_Validation.txt` + `stage3_olap_output\README.txt`.
- **حجم النطاق:** **508,544** سطر حقيقة داخل النافذة (`QA_Validation.txt:3`)، و**15** فئة سلعية (+Non-Merch = 16) (`QA_Validation.txt:4`).
- **حالة المؤشرات:** **23/23** سطر إثبات «Reconciled» (`QA_Validation.txt:14, 36–58`).

---

## 3. أهم النتائج بالأرقام (معنى كل نتيجة)

| # | النتيجة | الرقم | المصدر | المعنى للعمل |
|---|---|---|---|---|
| N1 | صافي إيراد السوق المعروف يتوزّع 84.53% محلي / 15.47% دولي | UK £7,883,043.82 / International £1,443,133.84 / Grand Total £9,330,918.60 | `stage3_olap_output\tables\01_olap_rollup_geography.csv:2,63,65` | السوق محلي المنشأ؛ الدولي هامش نمو لكنه صغير (K9=15.47%) |
| N2 | ذروة زمنية واضحة في الخريف، وأعلى شهر نوفمبر 2011 | Nov 2011 net £1,427,124.54؛ Autumn net £3,500,165.50 | `...\tables\02_olap_rollup_time.csv:13,14` | تخطيط مخزون/حملات ما قبل الخريف |
| N3 | ذروة تسرّب يناير 2011 (13.65%) والفرق بين K2 وK3 | Jan 2011 credit-note rate 22.85% / AOV £620.15؛ K3 merch 3.13% (ex-bulk 2.35%)؛ K2 17.33% | `...\tables\02_olap_rollup_time.csv:3`؛ `...\tables\01...csv:65`؛ `...\README.txt:19–22` | K2 أساس عدد فواتير، K3 أساس قيمي → لا يُقارنان مباشرة؛ الذروة حدث لا سلوك |
| N4 | غير المعرّفين سلالهم أكبر وأعلى AOV | Registered AOV £466.64 (4,293 عميل) مقابل Unidentified £1,057.65 (1,331 فاتورة) | `...\tables\04_olap_slice_buyer_type.csv:2,3` | فرصة حكم بيانات؛ الفرق قد يكون تركيبياً (جملة) لا سلوكياً |
| N5 | تركيز السوق الدولي شديد | NL Top1 98.3% (£271,751.52)؛ AU Top1 90.3%؛ EIRE Top3 95.1%؛ DE Top1 7.4%؛ FR Top1 10.6% | `...\tables\09_olap_k10_market_concentration.csv:2–7` | مخاطر اعتماد عالية (أسواق عميل واحد)؛ DE/FR الأقرب لـ«واسع القاعدة» |

**نتيجة إضافية (Pivot Cohort):** العائدون 1,866 (56.31%) بمتوسط إنفاق £2,225.74 و4.67 طلب، مقابل غير العائدين 1,448 (43.69%) بـ £686.57 و1.81 طلب (`...\tables\07_olap_pivot_cohort_retention.csv`).

---

## 4. جدول مقارن للعمليات الخمس + SQL مختصر

| العملية | السؤال التجاري | جزء SQL مختصر | جدول النتيجة |
|---|---|---|---|
| **Roll-Up (Geography)** | كيف يتجمّع الإيراد من Country إلى MarketScope؟ | `GROUP BY s.MarketScope, s.Continent, s.Region, s.Country` … `UNION ALL` بمستويات أعلى | UK £7,883,043.82 (84.53%)؛ Intl £1,443,133.84 (15.47%) |
| **Roll-Up (Time)** | كيف يتجمّع الإيراد من YearMonth إلى Season/Year؟ | `GROUP BY d.YearMonth` … هرمية Season→Quarter→Year | Nov £1,427,124.54؛ Autumn £3,500,165.50؛ Grand Total AOV £508.14 |
| **Drill-Down** | في أي يوم/ساعة يتركّز الطلب داخل الموسم؟ | `GROUP BY d.Season, d.DayName, d.IsWeekend, f.HourOfDay` (6..20) | جدول Season×Day×Hour (`03_olap_drilldown_peak_hours.csv`) |
| **Slice** | كيف يختلف المسجّل عن غير المعرّف؟ | `WHERE cus.IdentificationStatus ...` + `GROUP BY cus.IdentificationStatus` | Registered net £7,927,324.91 / Unidentified £1,403,593.69 |
| **Dice** | ما الفئات الخمس الأولى دوليّاً في الخريف/الشتاء؟ | `WHERE g.MarketScope='International' AND d.Season IN ('Autumn','Winter')` + Top5 cats | 261 صفاً (`05_olap_dice_intl_seasonal.csv`؛ `QA:6`) |
| **Pivot** | الفئة × الموسم كمصفوفة؟ | `SUM(CASE WHEN d.Season='Autumn' THEN f.LineTotal ELSE 0 END) AS Autumn_GBP` | K&D £2,287,275.86؛ Home Décor £1,353,223.00؛ Seasonal&Party خريف 50.49% |

**مرجع SQL الحرفي:** `stage3_olap_output\stage3_olap_queries.sql` — Roll-Up geo (سطور 13–127)، Time (133–227)، Drill-Down (233–263)، Slice (269–303)، Dice (309–346)، Pivot فئة×موسم (352–388)، Pivot cohort (394–435)، K10 (441–480).

---

## 5. مبرّر اختيار ROLAP مقارنةً بالبدائل

| البديل | الوصف | لماذا لم يُختر في هذا المشروع |
|---|---|---|
| **ROLAP (المُختار)** | يعمل مباشرة على المخطط النجمي العلائقي في SQLite | يُعيد استخدام مستودع Stage 2 دون Cube أو خادم جديد؛ قابلة للتتبع والتحقق؛ 23/23 KPI مُعاد إنتاجها (`README.txt:29`) |
| MOLAP | Cube متعدّد الأبعاد مُخزَّن مسبقاً | كلفة تخزين وتحميل مسبق بلا حاجة؛ الحجم (508,544 سطر) لا يستلزم Cube |
| HOLAP | هجين تفصيل علائقي + تجميعات Cube | تعقيد معماري إضافي دون عائد مبرَّر على نافذة سنة واحدة |
| Specialized SQL | دوال/امتدادات SQL متخصّصة | لا تتوفر أصلاً في SQLite القياسي؛ تُخالف حدّ D13 (GROUP BY + UNION ALL) |

**الاقتباس الحرفي (ثلاث نقاط):** «SQLite ROLAP is used over the Stage 2 relational Star Schema… Roll-ups use GROUP BY with UNION ALL because SQLite has no native ROLLUP/CUBE; pivots use conditional aggregation. No cube or new server is introduced.» — `stage3_olap_output\README.txt:32`.

---

## 6. أفضل 2–4 رسوم للعرض
1. `charts\stage3_monthly_revenue_return_trend.png` — الاتجاه الشهري والعوائد.
2. `charts\stage3_category_by_season_stacked.png` — الفئة × الموسم (يُبرز ذروة Seasonal & Party).
3. `charts\stage3_international_pareto.png` — Pareto للدول (يُبرز التركيز).
4. `charts\stage3_bulk_pair_sensitivity.png` — حساسية الزوج الكبير D9.

*(نسخ PNG في `Presentation_Inputs\charts`؛ الأصل في `stage3_olap_output\charts\`.)*

---

## 7. القيود وما لا يجوز استنتاجه

- **لا سببية:** OLAP وصفية فقط؛ الإلغاءات ارتباطية.
- **K2 ≠ K3:** K2 أساس عدد الفواتير وK3 أساس قيمي → لا يُقارنان مباشرة (`README.txt:19–22`).
- **D9 يفسّر جزءاً من يناير فقط:** ذروة شهرية لا تعني تسرّباً سلوكياً واسعاً (القاعدة D9 تحصر زوجين فقط).
- **سنة واحدة:** لا إثبات موسمية متكرّرة (D7).
- **لا حدود مالية:** لا COGS/هامش (D12) → لا ادّعاء ربح.
- **موسمية خريف واحدة:** موسم واحد مرصود فقط (`02_olap_rollup_time.csv`).

---

## 8. خمس أسئلة متوقعة من لجنة المناقشة

1. **لماذا ROLAP لا MOLAP؟** يُعيد استخدام Star Schema في Stage 2 دون Cube/خادم جديد، والحجم لا يستلزم Cube؛ و23/23 KPI مُعاد إنتاجها (`README.txt:29,32`).
2. **كيف حاكيتم ROLLUP/CUBE في SQLite؟** بـ `GROUP BY + UNION ALL` على مستويات الهرمية، والمحاور بـ `SUM(CASE WHEN … THEN … END)` (D13).
3. **هل K2 وK3 متناقضان (17.33% مقابل 3.13%)؟** لا؛ K2 أساس عدد الفواتير وK3 أساس قيمي (القاعدة مختلفة، `README.txt`).
4. **هل 15.47% دولي «واسع القاعدة»؟** لا؛ الإيراد الدولي شديد التركيز (NL 98.3%، AU 90.3%، EIRE Top3 95.1%) بحسب `09_olap_k10...csv`.
5. **ما أثر الزوج الكبير D9؟** K3 السلعي 3.13% ينخفض إلى 2.35% باستبعاد D9 (`README.txt:20–21`) → تسرّب سنوي منخفض أساسه حدث فردي.
