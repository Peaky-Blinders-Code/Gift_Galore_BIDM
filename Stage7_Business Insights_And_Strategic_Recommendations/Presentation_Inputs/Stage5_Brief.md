# Stage 5 Brief — Data Mining Models (Gift-Galore BIDM)

> **الغرض:** مُدخل مختصر للعرض. كل رقم بجانبه مسار الملف المصدر. لم يُختلق أي رقم؛ ما لم يُوجد مُصرَّح به.
> **المصدر الرئيسي:** `Stage5_Data_Mining\Documentation\Stage5_Unified_Report.md`.

---

## 1. هدف المرحلة وعلاقتها بأسئلة Stage 1

Stage 5 يبني ثلاثة نماذج تنقيب تكميلية فوق features التي جهّزها Stage 4.

| سؤال Stage 1 | وحدة Stage 5 المرتبطة |
|---|---|
| Q1: أسواق دولية واسعة القاعدة؟ | (غير مباشر) شرائح العملاء RFM / تركيز القيمة |
| Q2: أثر الإلغاءات وإشعارات الدائن؟ | Classification (عدم العودة) + feature إلغاء |
| Q3: تفاوت التكرار والسلال؟ | RFM Clustering + Association Rules |

**المدخلات (Stage 4 handoff):** `stage4_python_analytics\outputs\stage5_handoff\` (customer_rfm 4,293؛ nonreturn_model 3,314؛ basket_invoice_sku 492,911).

---

## 2. ما نُفذ (تحليل EDA قبل النمذجة)

- **EDA للـ RFM:** مصفوفة ارتباط Spearman + تقرير الالتواء (skewness) — `01_RFM_Clustering\eda_outputs\spearman_correlation.csv`, `skewness_report.csv`.
  - أقوى العلاقات: Frequency×Monetary = **0.8019**؛ Monetary×GrossSales = **0.9933**؛ Recency×Frequency = **−0.5267** (`spearman_correlation.csv`).
- **تحضير الميزات:** تحويلات log1p + قاس قياسي، مع فصل train/validation — `01_RFM_Clustering\preparation_outputs\`.

---

## 3. الوحدات الثلاث (لكل وحدة: السبب/البيانات/البدائل/المقاييس/النتيجة/القيود)

### 3.1 Clustering — K-Means / RFM

- **سبب الاختيار:** لا يوجد تصنيف عملاء مُعنون؛ التجميع غير المُوجَّه يكشف مجموعات سلوكية للاحتفاظ والقيمة (`Stage5_Unified_Report.md` §2.4). K-Means بسيط وتفسيري ويدعم `predict()` لنقاط جديدة.
- **البيانات المدخلة:** Core RFM — `RecencyDays | FrequencyInvoices_log1p | MonetaryNetGBP_signed_log1p`؛ **4,293** عميلاً (تدريب 3,434 / تحقق 859) (`rfm_final_deliverables\03_evaluation\rfm_final_evaluation.csv`).
- **البدائل التي قُورنت (K=3):**

| البديل | Validation Silhouette | Davies-Bouldin | Calinski-Harabasz |
|---|---|---|---|
| **K-Means (مُختار)** | 0.4146 | **0.8359** | **3270.49** |
| Agglomerative (Ward) | **0.4150** | 0.8800 | 2891.60 |
| Gaussian Mixture | 0.1728 | — | — |
| DBSCAN (eps=0.35) | 0.1809–0.2016 (بدون noise) | — | — |

*(المصدر: `Stage5_Unified_Report.md` §2.3؛ DBSCAN أنتج 3 عناقيد مع 5.30%–20.50% noise.)*

- **مقاييس الجودة:** Validation Silhouette **0.414622**؛ Training Silhouette (sampled) **0.410904**؛ Davies-Bouldin **0.835853**؛ Calinski-Harabasz **3270.4877**؛ ثبات: Bulk ARI **0.999231**، Standard-vs-Robust ARI **0.981155**؛ Mismatches **0** (`rfm_final_evaluation.csv`).
- **النتيجة (الشرائح):**

| Cluster | الاسم | العدد | الحصة | وسيط Recency | وسيط Frequency | وسيط Monetary | مساهمة الصافي |
|---|---|---|---|---|---|---|---|
| 0 | Regular / Moderate-value Active | 2,052 | 47.80% | 42 يوماً | 2 | £504.67 | 15.96% |
| 1 | High-value Frequent Active | 1,234 | 28.74% | 17 يوماً | 7 | £2,506.69 | **79.34%** |
| 2 | Long-lapsed / Low-frequency | 1,007 | 23.46% | 245 يوماً | 1 | £265.85 | 4.71% |

*(المصدر: `Stage5_Unified_Report.md` §2.2؛ `rfm_final_deliverables\02_data\customer_cluster_profile.csv`.)*

- **القيود:** Silhouette ≈0.41 = بنية **معتدلة**؛ بيانات RFM متّصلة لا مجموعات مفصولة؛ Validation استُخدم أيضاً للاختيار (فهو مقياس اختيار لا اختبار مستقل)؛ 79.34% نسبة **تركيب** وصفية داخل 4,293 عميلاً فقط.

### 3.2 Classification — التنبؤ بعدم العودة

- **سبب الاختيار:** عدم العودة (K7=43.69%) ناتج **مُعنون** → تصنيف مُوجَّه يُقدّر أي العملاء مُعرَّضون (`Stage5_Unified_Report.md` §1.5).
- **البيانات المدخلة:** 3,314 عميلاً (label 1=1,448، 0=1,866) بـ **15** مُتنبّئاً رقمياً كامل بلا قيم مفقودة؛ StandardScaler داخل pipeline على التدريب فقط (`nonreturn_model.csv`؛ §1.4).
- **البدائل التي قُورنت:**

| الموديل | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|
| **LogisticRegression (مُختار)** | 0.6908 | 0.6324 | 0.7000 | **0.6645** | **0.7564** | **0.6661** |
| RandomForest | 0.6486 | 0.5934 | 0.6241 | 0.6084 | 0.7180 | 0.6032 |
| HistGradientBoosting | 0.6425 | 0.5826 | 0.6448 | 0.6121 | 0.6954 | 0.5760 |
| Baseline_Dummy | 0.5626 | 0.0 | 0.0 | 0.0 | 0.5000 | 0.4374 |

*(المصدر: `02_Nonreturn_Classification\outputs\model_comparison.csv`.)*

- **مقاييس الجودة:** LogReg الأول في كل المقاييس؛ 5-fold CV على التدريب: ROC-AUC **0.7432** (مقابل RF 0.7158 وHistGB 0.7085) — **غير محفوظة في outputs** (§1.5).
- **النتيجة:** Confusion matrix `[[255, 118], [87, 203]]`؛ أهم الميزات (permutation importance): `ActiveMonths_DecAug` **0.090361**، `RecencyDaysAtCutoff` **0.017375**، `MedianBasketSKUs_DecAug` **0.013475**، `CategoryBreadth_DecAug` **0.007060**، `FrequencyInvoices_DecAug` **0.006486** (`02_...\outputs\feature_importance.csv`).
- **القيود:** مجموعة/فترة واحدة؛ عدم العودة **proxy لفترة واحدة** لا churn دائم؛ القياس النهائي على نفس test split (قد يكون متفائلاً قليلاً)؛ hyperparameters افتراضية؛ لا تحقق خارجي؛ ارتباط لا سببية.

### 3.3 Association — FP-Growth

- **سبب الاختيار:** بيانات فواتير × أصناف متفرّقة عالية الأبعاد (**18,957** فاتورة، **3,796** StockCode، كثافة ≈**0.685%**)؛ FP-Growth يبني FP-tree دون توليد مرشّحات صريحة (`03_Association_Rules\association_final_deliverables\association_final_technical_report.txt:15`).
- **البيانات المدخلة:** مصفوفة فاتورة–صنف (كل InvoiceNo = معاملة؛ كل StockCode = عنصر)؛ الدعم الرئيسي **1.0%** (فحوص 0.5% و1.5%)؛ أقصى طول 2 (ثنائي) و3 (ثلاثي).
- **البدائل التي قُورنت:** Apriori (بحث ذهني) — **لا يوجد benchmark زمني فعلي** بين FP-Growth وApriori (`...txt:17`).
- **مقاييس الجودة:** Support / Confidence / Lift؛ عتبات المشروع: Strict (Confidence ≥0.50 وLift >1.00)، Strong (Confidence ≥0.70 وLift >5.00)؛ الثبات = الظهور والنجاح في **4 مجموعات حساسية**.
- **النتيجة (دعم 1.0%):**

| المقاس | العدد المستقر |
|---|---|
| قواعد ثنائية Strict | 242 |
| قواعد ثنائية Strong | 56 |
| قواعد ثلاثية Strict | 532 |
| قواعد ثلاثية Strong | 156 |
| قواعد Strong 2→1 | 148 (منها 100 بزيادة ثقة ≥10 نقاط) |
| قواعد Strong 1→2 | 8 |

  - أمثلة رأسية: Red Spotty Cups+Plates (ثقة **81.84%**، 347 فاتورة، lift **29.72**)؛ Wooden Star+Heart (**76.53%**، 362، **28.90**)؛ Regency ثلاثي (**90.56%**، 518، **17.48**).
- **القيود:** الثبات اختُبِر على 4 بدائل لنفس البيانات لا على بيانات مستقلة؛ ≈ثلثي القواعد القوية تربط **تنويعات لنفس خط المنتج** (set completion لا cross-sell)؛ لا سببية ولا إثبات فاعلية ترويجية.

---

## 4. أفضل 3–5 رسوم للعرض
1. `charts\stage5_rfm_cluster_shares.png` — حصص الشرائح.
2. `charts\stage5_rfm_net_monetary_contribution.png` — تركيز القيمة (28.74% → 79.34%).
3. `charts\stage5_classification_model_comparison.png` — مقارنة الموديلات.
4. `charts\stage5_classification_confusion_matrix.png` — مصفوفة الالتباس.
5. `charts\stage5_association_support_confidence_lift.png` و`stage5_association_pairwise_vs_three_item.png` — قواعد الارتباط.

*(نسخ PNG في `Presentation_Inputs\charts`؛ الأصل في مجلدات `Stage5_Data_Mining\`.)*

---

## 5. القيود وما لا يجوز استنتاجه

- **لا سببية:** القواعد والشرائح وصفية؛ الاستهداف قرار Stage 7.
- **لا churn دائم:** عدم العودة مؤشر فترة واحدة.
- **لا تعميم ثبات:** اختبار القواعد على 4 بدائل لنفس البيانات.
- **مقياس اختيار لا اختبار:** silhouette RFM (0.4146) مقياس اختيار.
- **تصنيف الفئات غير متّسق:** تصنيف Stage 2 الكلمي لا يُستخدم لادّعاء أثر بين الفئات.
- **غير موجود:** CV المحفوظة للتصنيف (ذُكرت 0.7432 نصياً فقط)؛ benchmark FP-Growth vs Apriori.

---

## 6. خمس أسئلة متوقعة من لجنة المناقشة

1. **لماذا K=3؟** الأفضل بين K=2..10 على validation silhouette وDB وCH (`Stage5_Unified_Report.md` §2.4).
2. **لماذا LogReg على RF/HistGB؟** الأول في كل المقاييس (ROC-AUC 0.7564) وقابل للتفسير، وCV يؤكّده (0.7432) (`model_comparison.csv`).
3. **لماذا FP-Growth لا Apriori؟** مناسبية البنية المتفرّقة؛ ولا benchmark زمني فعلي (مُصرَّح به).
4. **هل القواعد تكشف cross-sell؟** غالباً لا؛ ≈ثلثاها استكمال لنفس خط المنتج (`association_final_technical_report.txt:51`).
5. **هل 79.34% هدف أداء؟** لا؛ نسبة تركيب وصفية داخل 4,293 عميلاً فقط (§2.3).
