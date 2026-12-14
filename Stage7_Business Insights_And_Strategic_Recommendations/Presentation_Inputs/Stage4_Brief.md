# Stage 4 Brief — Python EDA & Statistical Analysis (Gift-Galore BIDM)

> **الغرض:** مُدخل مختصر للعرض. كل رقم بجانبه مسار الملف المصدر. لم يُختلق أي رقم؛ ما لم يُوجد مُصرَّح به.
> **الأداة:** Python standard library فقط (لا مكتبات خارجية) — `stage4_python_analytics\outputs\RESULTS_SUMMARY.md:5`.

---

## 1. هدف المرحلة وعلاقتها بأسئلة Stage 1

Stage 4 يفحص بيانات المستودع استكشافياً وإحصائياً (على مستوى العميل) قبل النمذجة، ويُجهّز ملفات التسليم لـ Stage 5.

| سؤال Stage 1 | كيف يجيب Stage 4 |
|---|---|
| Q1: أي الأسواق الدولية واسعة القاعدة؟ | جداول الجغرافيا (country/region) — `tables\geography_country.csv`, `geography_region.csv` |
| Q2: أثر الإلغاءات وإشعارات الدائن؟ | الاتجاه الشهري للتسرّب — `tables\monthly_trends.csv` |
| Q3: تفاوت التكرار والسلال؟ | Friedman/Wilcoxon للموسمية + Mann–Whitney لعدم العودة + توزيع السلال |

**المرجع:** `docs\Stage_01_Business_Problem_and_Context.md`؛ `docs\Stage_04_Analytical_Design_and_Data_Contract.md`.

---

## 2. ما نُفذ، والأدوات، والملفات

- **التحقق:** SQLite integrity `['ok']`؛ خرق مفاتيح أجنبية **0** (`RESULTS_SUMMARY.md:9`).
- **أسطر الحقيقة:** Valid Sale **524,877** | Cancellation **9,251** | Adjustment **2,513**؛ أسطر سلعية داخل النافذة **508,544** (`RESULTS_SUMMARY.md:10`).
- **سلامة النسخ:** SHA-256 متطابق `29a6844b…28b88` (`RESULTS_SUMMARY.md:11`).
- **معادلة المؤشرات:** **23/23** PASS (`RESULTS_SUMMARY.md:17, 21–43`؛ وملف تقاطع مع Stage 3: `tables\stage3_reconciliation_comparison.csv` — كل الصفوف PASS).
- **أهم الملفات:** `tables\monthly_trends.csv`, `season_summary.csv`, `basket_size_distribution.csv`, `statistical_tests.csv`, `category_performance.csv`, `registered_vs_unidentified.csv`؛ والتسليم: `outputs\stage5_handoff\` (customer_rfm.csv 4,293×24؛ nonreturn_model.csv 3,314×23؛ basket_invoice_sku.csv 492,911×19؛ data_dictionary.csv 66×3).
- **الرسوم الأصلية:** 6 ملفات SVG في `outputs\figures\` (لا PNG).

---

## 3. أهم النتائج بالأرقام (معنى كل نتيجة)

| # | النتيجة | الرقم | المصدر | المعنى للعمل |
|---|---|---|---|---|
| N1 | نافذة سنة كاملة مع 68 يوماً فارغاً | 365 يوماً / 53 أسبوعاً / 18,957 فاتورة سلعية؛ صافي £9,330,918.60؛ إجمالي £9,632,728.40 | `RESULTS_SUMMARY.md:49–51` | أساس سليم للمقارنة الموسمية |
| N2 | الأثر الموسمي على مستوى العميل معنوي إحصائياً لكن حجم الأثر صغير | Friedman χ²=875.9536، df=3، p=1.4546e-189، Kendall W=0.068 | `tables\statistical_tests.csv:2` | الموسم يغيّر السلوك لكن التفسير محدود (سنة واحدة) |
| N3 | غير العائدين أكثر حداثة (recency) وأقل إنفاقاً/نشاطاً | Recency 111 مقابل 47 (Cliff's δ=0.368)؛ صافي الإنفاق £330.95 مقابل £842.575 (δ=−0.436) | `statistical_tests.csv:9,11` | إشارات مبكّرة قابلة للاستخدام في استهداف الاحتفاظ |
| N4 | تسرّب الإلغاء ليس موحّداً شهرياً | Jan 2011 تسرّب 13.65%؛ Apr 6.46%؛ Nov 1.72%؛ Dec 2.26% | `tables\monthly_trends.csv:3,6,13,2` | مراقبة شهرية لا متوسّط سنوي واحد |
| N5 | ذروة الخريف حاضرة كمياً | Autumn £3,500,165.50؛ Summer £2,101,947.15؛ Spring £1,892,395.91؛ Winter £1,836,410.04 | `tables\season_summary.csv:2–5` | تحضير موسمي مبكّر |

---

## 4. التوزيعات، والاتجاهات، والعلاقات، وتجهيز الـ features

### 4.1 التوزيعات
- **السلال (K8):** المتوسط **26.00** SKU، الوسيط **15**، **21.99%** من الفواتير ≤5 SKU، **7.61%** أحادية SKU (`RESULTS_SUMMARY.md:31–34`).
- **توزيع أحجام السلال:** 1 SKU = **1,442** فاتورة (7.6067%)، 2 = 777 (4.0987%)، 3 = 665، 4 = 647… وذيل طويل حتى **1,106** SKU (`tables\basket_size_distribution.csv:2–5,357`).
- **توزيع إنفاق العملاء (K6):** الوسيط £**632.04**؛ P95 £**5,536.46**؛ P99 £**16,668.93** (`RESULTS_SUMMARY.md:27–29`) → توزيع ملتوٍ بشدة جهة الذيل الأيمن.

### 4.2 الاتجاه الشهري والموسمي
- **شهرياً:** أعلى شهر **Nov 2011** بصافي £1,427,124.54، وأدنى **Apr 2011** £482,061.93 (`monthly_trends.csv:13,6`).
- **موسمياً:** Autumn الأعلى £3,500,165.50 في **91 يوماً** (كثافة يومية مرتفعة) مقابل Winter £1,836,410.04 في 90 يوماً (`season_summary.csv`).

### 4.3 العلاقات (Relationships)
- **غير موجود** في مخرجات Stage 4 أي جدول ارتباط (Pearson/Spearman) ولا اختبار skewness/normality. صرّح التقرير بأن التحويل والقياس مؤجّلان إلى Stage 5 (`RESULTS_SUMMARY.md:83–84`).
- **للإشارة (ليست من Stage 4):** مصفوفة Spearman موجودة لاحقاً في Stage 5 EDA فقط — `Stage5_Data_Mining\01_RFM_Clustering\eda_outputs\spearman_correlation.csv` (مثال: Frequency×Monetary = 0.8019).

### 4.4 الاختبارات الإحصائية (مع تفسير مبسّط)
- **p-value:** احتمال رؤية فرق بهذا الحجم أو أكبر لو لم يكن هناك فرق حقيقي. صِغَرها (مثل 1.45e-189) يعني أن الفرق **ليس مصادفة** — لكنها **لا تقيس حجم الأثر** ولا تُثبت السببية.
- **حجم الأثر:** يقيس **قوة** الفرق: Kendall W (0.068 ضعيف)، rank-biserial (Winter↔Autumn −0.508 متوسط/كبير)، Cliff's delta (0.147 ضعيف إلى 0.451 متوسط).
- **جدول مختصر:**

| الاختبار | المقارنة | الأثر | القيمة | p (مصحّح Holm) | الدلالة |
|---|---|---|---|---|---|
| Friedman | الموسمية داخل العميل | Kendall W | 0.068 | 1.45e-189 | معنوي، أثر صغير |
| Wilcoxon | Winter vs Autumn | rank-biserial | −0.5079 | 3.094e-140 | معنوي، أثر متوسط/كبير |
| Wilcoxon | Spring vs Summer | rank-biserial | 0.00388 | 0.8642 | **غير معنوي** |
| Mann-Whitney | Recency (غير عائد−عائد) | Cliff's δ | 0.3684 | 7.36e-74 | معنوي، متوسط |
| Mann-Whitney | صافي الإنفاق | Cliff's δ | −0.4363 | 9.18e-103 | معنوي، متوسط |
| Mann-Whitney | أشهر النشاط | Cliff's δ | −0.4515 | 4.30e-122 | معنوي، متوسط |
| Mann-Whitney | متوسط SKU السلة | Cliff's δ | −0.1473 | 3.25e-13 | معنوي، صغير |
| Mann-Whitney | معدل فواتير الإلغاء (proxy) | Cliff's δ | 0.0801 | 0.0188 | معنوي حدّياً |

*(المصدر: `tables\statistical_tests.csv` — ملاحظة: Wilcoxon Spring vs Summer هي الحالة الوحيدة غير المعنوية.)*

### 4.5 تجهيز الـ features (Stage 5 handoff)
- أنتجت Stage 4 ملفات خام بصيغة handoff: **customer_rfm.csv (4,293×24)**، **nonreturn_model.csv (3,314×23)** مع label (1=1,448، 0=1,866)، **basket_invoice_sku.csv (492,911×19)** (`RESULTS_SUMMARY.md:12, 81–84`).
- **قيد صريح:** لا يُنفَّذ أي تحويل/scaler في Stage 4؛ على Stage 5 أن يُلائم التحويل على بيانات التدريب فقط ويُطبّقه كما هو على التحقق (`RESULTS_SUMMARY.md:83`).
- قاموس الأعمدة: `outputs\stage5_handoff\data_dictionary.csv` (66 صفاً).

---

## 5. أفضل 3–4 رسوم للعرض
1. `charts\stage4_monthly_net_revenue.png` — الاتجاه الشهري (مُعاد إنشاؤه من CSV؛ الأصل SVG).
2. `charts\stage4_season_summary.png` — المقارنة الموسمية.
3. `charts\stage4_basket_size_distribution.png` — توزيع أحجام السلال.
4. `charts\stage4_nonreturn_cohort.png` — عائد/غير عائد.

> **ملاحظة إنشاء:** رسوم Stage 4 الأصلية ملفات **SVG** فقط (`outputs\figures\*.svg`)، لذلك **أُعيد إنشاؤها كـ PNG من ملفات CSV** (monthly_trends، season_summary، basket_size_distribution، category_performance، K10 concentration) في `Presentation_Inputs\charts`. هذا مُصرَّح به صراحةً.

---

## 6. القيود وما لا يجوز استنتاجه

- **لا سببية:** النتائج **استكشافية** وتصف سنة/مجموعة واحدة (`RESULTS_SUMMARY.md:58`).
- **لا موسمية متكرّرة:** سنة مرصودة واحدة فقط (D7).
- **لا Pearson/Spearman في Stage 4:** غير موجودة (متاحة في Stage 5 EDA فقط).
- **لا COGS/هامش/تسويق:** لا ادّعاء ربح (`RESULTS_SUMMARY.md:86`).
- **لا نموذج في Stage 4:** النمذجة في Stage 5؛ لا transform/scaler هنا.
- **K5 ≠ K7:** مجموعتان مختلفتان (4,293 مقابل 3,314) ولا تُدمجان.

---

## 7. خمس أسئلة متوقعة من لجنة المناقشة

1. **لماذا اختبارات غير معلمية (Friedman/Wilcoxon/Mann-Whitney)؟** لتجنّب افتراض التوزيع الطبيعي على إنفاق ملتوٍ، وملاحظات على مستوى العميل لا سطر الحقيقة.
2. **ماذا يعني p=1.45e-189؟** فرق معنوي إحصائياً، لكن حجم الأثر (Kendall W=0.068) **صغير**؛ الدلالة لا تعني الأهمية العملية.
3. **هل الموسمية مثبتة؟** لا؛ سنة واحدة مرصودة فقط، والنتيجة وصفية (D7).
4. **أين تجهيز الـ features؟** في `outputs\stage5_handoff\`؛ التحويل/القاس مؤجّل إلى Stage 5 لتجنّب التسريب.
5. **هل تحقق Stage 4 من Stage 3؟** نعم، **23/23** PASS عبر `tables\stage3_reconciliation_comparison.csv` (تطابق كامل، لا تعارض).
