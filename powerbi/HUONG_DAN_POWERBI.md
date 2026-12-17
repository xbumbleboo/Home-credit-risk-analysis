# Hướng dẫn tự dựng dashboard Power BI (bản tiếng Việt)

Mục tiêu: m tự dựng 3 trang trong Power BI Desktop, mỗi trang trả lời 1 câu hỏi kinh doanh, và hiểu đủ để giải thích từng visual, từng measure khi phỏng vấn.

| Trang | Câu hỏi kinh doanh | File dữ liệu |
|---|---|---|
| 1. Ai rủi ro nhất? | Nhóm khách nào có tỷ lệ vỡ nợ cao hơn trung bình 8,07%? | `segment_default_rates.csv` |
| 2. Điểm số có phân loại được không? | Scorecard có xếp đúng khách xấu xuống dưới không? | `scored_test_set.csv` |
| 3. Nên siết ở đâu? | Cắt bao nhiêu % điểm thấp nhất thì đáng, đổi lại mất bao nhiêu khách tốt? | `scored_test_set.csv`, `cutoff_scenarios.csv` |
| Phụ lục (tuỳ chọn). Vintage | Khoản vay cũ xấu đi nhanh cỡ nào theo tháng? | `vintage_curves.csv` |

Thời gian dự kiến: khoảng 3–4 giờ, chia 3 buổi, mỗi buổi 1 trang.

---

## Bước 0. Nạp dữ liệu (15 phút)

1. Mở Power BI Desktop → **Get data → Text/CSV**, nạp lần lượt 5 file trong thư mục `powerbi/`.
2. **Bẫy dấu thập phân (quan trọng với máy Windows để tiếng Việt):** CSV dùng dấu chấm (`8.07`). Nếu Windows đặt vùng Việt Nam, Power BI có thể đọc `8.07` thành `807` hoặc báo lỗi. Cách xử lý: **File → Options and settings → Options → Current file → Regional settings → Locale for import = English (United States)**, rồi **Refresh**. Kiểm tra: cột `default_rate` dòng đầu phải là `12.29`, không phải `1229`.
3. Trong **Transform data (Power Query)**, kiểm tra kiểu dữ liệu:
   - `segment_default_rates`: `n` là Whole number; `default_rate`, `lift`, `pct_portfolio` là Decimal.
   - `scored_test_set`: `TARGET` là Whole number (0/1), `score` Decimal, `amt_credit` Decimal.
4. Không cần tạo quan hệ (relationship) giữa các bảng: mỗi trang dùng một bảng riêng. Khi phỏng vấn, nói được lý do: các bảng khác grain (một bảng là 1 dòng/khách, một bảng là 1 dòng/phân khúc), nối vào nhau sẽ ra số sai.

> **Tự hỏi:** "Grain" của từng bảng là gì? (1 dòng = cái gì?)

---

## Trang 1. Ai rủi ro nhất? (khoảng 1 giờ)

### Measure (Modeling → New measure, đặt trong bảng `segment_default_rates`)

```DAX
Portfolio applicants =
    CALCULATE ( SUM ( segment_default_rates[n] ),
                REMOVEFILTERS ( segment_default_rates ),
                segment_default_rates[dimension] = "Contract type" )

Portfolio default rate =
    VAR tbl = FILTER ( ALL ( segment_default_rates ), segment_default_rates[dimension] = "Contract type" )
    RETURN DIVIDE ( SUMX ( tbl, segment_default_rates[n] * segment_default_rates[default_rate] / 100 ),
                    SUMX ( tbl, segment_default_rates[n] ) )

Default rate (weighted) =
    DIVIDE ( SUMX ( segment_default_rates, segment_default_rates[n] * segment_default_rates[default_rate] / 100 ),
             SUM ( segment_default_rates[n] ) )

Share of defaults =
    VAR seg_defaults = SUMX ( segment_default_rates, segment_default_rates[n] * segment_default_rates[default_rate] / 100 )
    RETURN DIVIDE ( seg_defaults, [Portfolio applicants] * [Portfolio default rate] )
```

Giải thích ngắn:
- **Vì sao lọc `dimension = "Contract type"`?** Bảng này "xếp chồng" 16 cách chia khách. Mỗi khách xuất hiện 16 lần (1 lần/cách chia). Muốn đếm tổng khách thì chỉ được lấy 1 cách chia bất kỳ; chọn Contract type vì không có giá trị thiếu. Kết quả phải ra **307.511** khách và **8,07%**.
- **Vì sao có `REMOVEFILTERS` / `ALL`?** Khi measure nằm trong biểu đồ, mỗi thanh đang bị lọc theo 1 phân khúc (vd "1. <25"). Muốn lấy mẫu số là *toàn danh mục* thì phải gỡ bộ lọc đó trước, nếu không measure ra trống.
- **Vì sao không dùng Average của `default_rate`?** Trung bình cộng các tỷ lệ coi nhóm 5 người ngang nhóm 80.000 người. Phải lấy **trung bình có trọng số theo n** (tổng số người vỡ nợ / tổng số người). Đây là câu phỏng vấn hay gặp.
- **Share of defaults** trả lời "nhóm này chiếm bao nhiêu % tổng ca vỡ nợ". Nhóm có tỷ lệ cao nhưng nhỏ thì siết cũng ít tác dụng; nhóm vừa cao vừa lớn mới đáng ưu tiên.

Định dạng: 2 measure tỷ lệ và Share of defaults chọn **Format = Percentage, 1 chữ số thập phân**.

### Visual

1. **3 thẻ KPI (Card):** Portfolio applicants, Portfolio default rate. Thẻ thứ 3 là Text box ghi "Trung bình danh mục: 8,07% khách gặp khó khăn trả nợ".
2. **Slicer** cột `dimension`, bật **Single select** (Format → Slicer settings). Lý do: chọn nhiều cách chia cùng lúc sẽ đếm trùng khách.
3. **Clustered bar chart:** Y-axis = `segment`, X-axis = `Default rate (weighted)`.
   - Sắp xếp theo `segment` tăng dần (tên phân khúc đã có số thứ tự 1., 2., ... để giữ đúng thứ tự).
   - **Analytics pane → Constant line** = 0.0807, tên "Trung bình 8,07%".
   - **Màu có điều kiện:** Format → Bars → Colors → fx → Rules theo `lift` (Sum): ≥ 1.25 màu cam, còn lại xám. Ý nghĩa: chỉ tô nổi nhóm rủi ro hơn trung bình từ 25% trở lên.
4. **Filter cho visual: `n` ≥ 1000.** Lý do: nhóm "Maternity leave" chỉ có 5 người, tỷ lệ 40% là nhiễu, không phải tín hiệu. Đây là điểm cộng khi phỏng vấn: m biết loại nhóm quá nhỏ.
5. **Table:** segment, n, pct_portfolio, Default rate (weighted), lift, Share of defaults.
6. **Scatter chart "Rủi ro × quy mô"** (đặt bên phải, chiếm khoảng 1/3 trang): X = `pct_portfolio` (Sum), Y = `Default rate (weighted)`, Values/Details = `segment`, Legend = `dimension`. Thêm filter `n` ≥ 1000. Analytics pane: constant line Y = 0.0807 (trung bình) và X = 10 (nhóm chiếm 10% danh mục). Góc trên phải là nhóm **vừa rủi ro cao vừa đủ lớn**, siết ở đó mới có tác dụng lên toàn danh mục. Lưu ý: muốn scatter luôn hiện mọi cách chia, vào **Format → Edit interactions**, chọn slicer `dimension` và tắt tương tác với scatter (biểu tượng ⊘), để slicer chỉ lọc bar chart và table. Tô nổi phân khúc đang chọn là phần nâng cao, mockup làm được nhưng Power BI cần thêm measure màu, không bắt buộc.
7. **Tiêu đề trang** viết thành kết luận, không chỉ tên chủ đề. Ví dụ: "Điểm tín dụng ngoài thấp, từng bị từ chối nhiều lần và vay vượt giá hàng là 3 tín hiệu rủi ro rõ nhất".

### Tự kiểm tra
- Chọn `External score 2` → nhóm `1. <0.2` phải ra **18,8%**, lift 2,33.
- Chọn `Previous refusals` → nhóm `4+` ra **13,3%**.
- **Tự hỏi:** Vì sao Payment-to-income gần như không phân biệt rủi ro? (Gợi ý: dữ liệu chỉ có khách đã được duyệt.) Vì sao không được nói "tuổi trẻ gây ra vỡ nợ"?

---

## Trang 2. Điểm số có phân loại được không? (khoảng 45 phút)

### Chuẩn bị: cột thứ tự cho `score_band`
Data view → bảng `scored_test_set` → **New column**:
```DAX
band_order =
    SWITCH ( scored_test_set[score_band],
        "<520", 1, "520-539", 2, "540-559", 3, "560-579", 4, "580-599", 5, "600+", 6 )
```
Chọn cột `score_band` → **Column tools → Sort by column → band_order**. Nếu không làm, Power BI xếp theo chữ cái và `<520` sẽ nằm cuối.

> Phân biệt: `band_order` là **calculated column** (tính 1 lần cho từng dòng, lưu trong bảng). Các chỉ số bên dưới là **measure** (tính lại theo bộ lọc mỗi lần xem). Câu này rất hay bị hỏi.

### Measure (trong bảng `scored_test_set`)
```DAX
Applicants = COUNTROWS ( scored_test_set )
Defaults = SUM ( scored_test_set[TARGET] )
Default rate = DIVIDE ( [Defaults], [Applicants] )
Predicted PD = AVERAGE ( scored_test_set[pd_hat] )
```
- `TARGET` là 0/1 nên SUM chính là số ca vỡ nợ.
- `DIVIDE` thay cho `/` để không lỗi khi mẫu số bằng 0 (ví dụ slicer lọc ra rỗng).
- `Predicted PD` là xác suất vỡ nợ mô hình dự đoán. So với `Default rate` thực tế để xem mô hình có **hiệu chỉnh (calibration)** tốt không.

### Visual
1. **Column chart:** X = `score_band`, Y = `Default rate`. Kỳ vọng: giảm đều từ trái sang phải (31,3% → 1,6%). Đường đi xuống đều = scorecard xếp hạng đúng.
2. **Line and clustered column chart:** X = `score_band`, cột = `Applicants`, đường = `Default rate`. Cho thấy phần lớn khách nằm giữa, hai đầu ít.
3. **Clustered column:** X = `score_band`, 2 giá trị `Default rate` và `Predicted PD`. Hai cột gần nhau = mô hình đáng tin để ra quyết định.
4. **Slicers:** `contract_type`, `region_rating`, `income_type`, `education`.
5. Text box ghi: "Tập kiểm tra 92.254 khách mô hình chưa từng thấy. AUC 0,75, KS 0,37."

### Tự kiểm tra
- Không lọc gì: Applicants = **92.254**, Default rate = **8,07%**, band `<520` = **31,3%**.
- **Tự hỏi:** Vì sao dashboard dùng tập test, không dùng tập train? AUC 0,75 nghĩa là gì bằng lời thường? (Lấy ngẫu nhiên 1 khách xấu và 1 khách tốt, 75% trường hợp khách tốt có điểm cao hơn.)

---

## Trang 3. Nên siết ở đâu? (khoảng 1,5 giờ, trang quan trọng nhất)

### Tạo 2 tham số what-if
**Modeling → New parameter → Numeric range:**
- `Cutoff`: min 480, max 620, increment 1, default 531. Bật "Add slicer to this page".
- `LGD`: min 0.2, max 0.8, increment 0.05, default 0.45.

Mỗi tham số sinh ra 1 bảng nhỏ và 1 measure `Cutoff Value` / `LGD Value`. **LGD (Loss Given Default)** = % khoản vay mất khi khách vỡ nợ. 45% là giá trị chuẩn Basel cho vay tín chấp, không phải số thật của Home Credit. Để slider giúp m nói được: "nếu LGD thực tế khác, đây là kết quả".

### Measure (trong bảng `scored_test_set`)
```DAX
Approved =
    VAR c = [Cutoff Value]
    RETURN CALCULATE ( [Applicants], scored_test_set[score] >= c )

Approval rate = DIVIDE ( [Approved], [Applicants] )

Bad rate approved =
    VAR c = [Cutoff Value]
    RETURN DIVIDE ( CALCULATE ( [Defaults], scored_test_set[score] >= c ), [Approved] )

Defaults avoided % =
    VAR c = [Cutoff Value]
    RETURN DIVIDE ( CALCULATE ( [Defaults], scored_test_set[score] < c ), [Defaults] )

Goods rejected per default avoided =
    VAR c = [Cutoff Value]
    VAR rejected = CALCULATE ( [Applicants], scored_test_set[score] < c )
    VAR bad_rejected = CALCULATE ( [Defaults], scored_test_set[score] < c )
    RETURN DIVIDE ( rejected - bad_rejected, bad_rejected )

Loss avoided =
    VAR c = [Cutoff Value]
    RETURN [LGD Value] * CALCULATE (
        SUMX ( scored_test_set, scored_test_set[TARGET] * scored_test_set[amt_credit] ),
        scored_test_set[score] < c )

Loss avoided % =
    VAR c = [Cutoff Value]
    RETURN DIVIDE (
        CALCULATE ( SUMX ( scored_test_set, scored_test_set[TARGET] * scored_test_set[amt_credit] ), scored_test_set[score] < c ),
        SUMX ( scored_test_set, scored_test_set[TARGET] * scored_test_set[amt_credit] ) )
```
Giải thích ngắn:
- **`VAR c = [Cutoff Value]`** lấy giá trị slider ra trước, rồi dùng làm điều kiện lọc. Viết vậy dễ đọc và tránh lỗi ngữ cảnh.
- **`CALCULATE(..., score >= c)`** = "tính lại measure, nhưng chỉ trên khách có điểm từ c trở lên". Các slicer khác (loại hợp đồng, vùng...) vẫn giữ nguyên.
- **Goods rejected per default avoided** là "giá phải trả": muốn chặn 1 ca vỡ nợ thì từ chối nhầm bao nhiêu khách tốt. Số này tăng dần khi siết mạnh hơn, đó là lý do không siết vô hạn.
- `Loss avoided %` không phụ thuộc LGD (LGD bị triệt tiêu khi chia), còn `Loss avoided` (số tiền) thì có.

Định dạng % cho các measure tỷ lệ; `Loss avoided` để số tiền dạng triệu (Display units = Millions).

### Visual
1. **Slicer Cutoff** (có sẵn) + **slicer LGD**.
2. **5 thẻ KPI:** Approval rate, Bad rate approved, Defaults avoided %, Goods rejected per default avoided, Loss avoided.
3. **Line chart đánh đổi** từ `cutoff_scenarios.csv`: X = `reject_lowest_%`, Y = `defaults_avoided_%`. Thêm `reject_lowest_%` làm đường thứ 2 = **"từ chối ngẫu nhiên"**. Khoảng cách giữa 2 đường là giá trị scorecard mang lại: cắt 10% ngẫu nhiên chỉ chặn được 10% ca xấu, cắt 10% theo điểm chặn được 31%.
4. **Table** toàn bộ `cutoff_scenarios.csv`, tô đậm dòng 10% (phương án B).
6. **Chân dung nhóm bị từ chối** (dưới bảng phương án): clustered bar so sánh nhóm bị từ chối với nhóm được duyệt ở cutoff đang chọn.
```DAX
Median age rejected =
    VAR c = [Cutoff Value]
    RETURN CALCULATE ( MEDIAN ( scored_test_set[age_years] ), scored_test_set[score] < c )
Median age approved =
    VAR c = [Cutoff Value]
    RETURN CALCULATE ( MEDIAN ( scored_test_set[age_years] ), scored_test_set[score] >= c )
% refused 2+ rejected =
    VAR c = [Cutoff Value]
    RETURN DIVIDE ( CALCULATE ( [Applicants], scored_test_set[score] < c, scored_test_set[prev_n_refused] >= 2 ),
                    CALCULATE ( [Applicants], scored_test_set[score] < c ) )
```
   Làm tương tự cho thâm niên (`employed_years`, MEDIAN) và % trễ ≥10% kỳ trả nợ cũ (`inst_late_rate` >= 0.1). Ở cutoff 531 phải ra: tuổi 34 vs 44, thâm niên 2,7 vs 4,8 năm, từng bị từ chối ≥2 lần 35% vs 16%, trễ ≥10% kỳ 46% vs 24%. Đây là đặc điểm mô tả, không phải nguyên nhân.
7. Text box kết luận + giới hạn: "Phương án B (từ chối 10% điểm thấp nhất, cutoff 531): tỷ lệ vỡ nợ của khoản được duyệt giảm từ 8,1% xuống 6,1%, tránh 31% ca vỡ nợ. Ước tính trên khách đã được duyệt, cần thử nghiệm trên một phần nhỏ hồ sơ mới trước khi áp dụng."

### Tự kiểm tra (không lọc gì)
| Cutoff | Approval rate | Bad rate approved | Defaults avoided % | Goods rejected / default avoided | Loss avoided % |
|---|---|---|---|---|---|
| 521 | 95,1% | 6,9% | 18,5% | 2,26 | 15,5% |
| **531** | **90,5%** | **6,1%** | **31,5%** | **2,75** | **27,1%** |
| 544 | 80,7% | 5,0% | 50,0% | 3,79 | 43,8% |

Cutoff 531, LGD 0,45 → Loss avoided ≈ **503 triệu** (đơn vị tiền gốc của dataset). Nếu số của m khớp bảng này thì measure đúng.

> **Quyết định của m:** chọn A, B hay C và lý do. Dashboard cho thấy đánh đổi, còn chọn bao nhiêu là khẩu vị rủi ro của ngân hàng. Đây là câu trả lời phỏng vấn tốt hơn là "model bảo thế".

---

## Phụ lục (tuỳ chọn). Vintage
- **Line chart:** X = `mob` (tháng kể từ giải ngân), Y = `cum_bad_rate_pct`, Legend = `cohort_years_before`.
- Text box giới hạn: "Dataset không có ngày tháng thật, nên cohort tính theo số năm trước hồ sơ hiện tại của từng khách, không phải tháng lịch."

---

## Hoàn thiện và đưa lên GitHub
1. Theme gọn: tối đa 2 màu chính (xám cho bình thường, cam cho rủi ro). Mỗi trang có tiêu đề là câu kết luận.
2. Lưu file `powerbi/home_credit_risk.pbix` (vài MB, commit được).
3. Chụp ảnh từng trang (Export → PDF, hoặc chụp màn hình) lưu `figures/dashboard_p1.png`, `p2`, `p3`, rồi gắn ảnh vào README. Người lọc CV thường không mở .pbix, họ chỉ xem ảnh.

## 5 câu tự ôn sau khi dựng xong
1. Measure khác calculated column ở đâu? Trong dashboard này m dùng mỗi loại ở chỗ nào?
2. Vì sao tỷ lệ vỡ nợ toàn danh mục phải tính có trọng số?
3. `CALCULATE` làm gì trong measure `Approved`?
4. Vì sao bỏ nhóm dưới 1.000 khách khỏi biểu đồ trang 1?
5. Hai giới hạn lớn nhất khi dùng dashboard này để đặt cutoff thật là gì? (Chỉ có khách đã được duyệt; không có ngày nên không kiểm tra theo thời gian.)
