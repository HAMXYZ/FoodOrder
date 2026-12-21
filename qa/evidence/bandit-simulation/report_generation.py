"""Render measured CSVs into reports; never changes a policy or measurement."""
import csv
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'BE/experiments'))
import bandit_simulation as sim
import run_bandit_simulation as runner


def read(name):
    with (HERE/name).open(newline='') as stream:
        return list(csv.DictReader(stream))


def pick(rows,**keys):
    matched=[row for row in rows if all(str(row[key])==str(value) for key,value in keys.items())]
    if len(matched)!=1:raise ValueError((keys,len(matched)))
    return matched[0]


def interval(row,decimals=3,scale=1.):
    mean,low,high=(scale*float(row[key]) for key in ['mean','ci95_low','ci95_high'])
    return f'{mean:.{decimals}f} [{low:.{decimals}f}, {high:.{decimals}f}]'


def main():
    runner.check(HERE)
    run=json.loads((HERE/'run.json').read_text())
    for name,expected in run['artifact_sha256'].items():
        assert sim.fingerprint(HERE/name)==expected,name
    summary=read('checkpoint-summary.csv')
    labels={'shared_stationary':'Sở thích chung, ổn định',
        'feature_stationary':'Theo thuộc tính, ổn định',
        'latent_stationary':'Sở thích ẩn, ổn định',
        'feature_drift':'Theo thuộc tính, đổi sở thích',
        'latent_drift':'Sở thích ẩn, đổi sở thích'}
    names={'LinUCB_v1':'V1 pooled57','LinUCB_v2':'V2 hiện tại91',
        'Reduced18':'Reduced18 (alpha=0)','Hybrid18':'Hybrid18 (alpha=0)',
        'Random':'Random','Popularity':'Popularity','Greedy':'Greedy91'}
    # Complete table: every requested policy, scenario and horizon, all CIs.
    complete=['# SYNTHETIC ONLY — đầy đủ các mốc thực nghiệm',
        '\nSố liệu mô phỏng, không phải kết quả người dùng thật. Mỗi ô: mean [95% CI], 30 seed. '
        'Student-t df29; CI pointwise. Processing là tổng choose+observe, không phải HTTP latency. '
        'Horizon là tổng lượt toàn hệ thống. Không tìm kiếm tham số mới.\n']
    for scenario in sim.SCENARIOS:
        complete.append(f'## {labels[scenario]}\n')
        for horizon in sim.HORIZONS:
            complete.extend([f'### {horizon} lượt\n',
                '| Policy | Cumulative reward | Average reward | Cumulative pseudo-regret | Cumulative processing, ms |',
                '|---|---:|---:|---:|---:|'])
            for policy in sim.POLICIES:
                cells=[interval(pick(summary,scenario=scenario,policy=policy,interaction=horizon,metric=metric),
                                3 if metric=='average_reward' else 2)
                    for metric in ['cumulative_reward','average_reward','cumulative_pseudo_regret','cumulative_processing_ms']]
                complete.append('| '+names[policy]+' | '+' | '.join(cells)+' |')
            complete.append('')
    (HERE/'RESULTS.md').write_text('\n'.join(complete)+'\n')
    section=['## 14. Mô phỏng contextual bandit dài hạn — dữ liệu tổng hợp',
        '''
### 14.1. Phạm vi và cách đọc kết quả

**Giữ nguyên LinUCB online V2 và toàn bộ bản vá hiện tại. Không tìm kiếm tham số mới.**
Đây là **mô phỏng synthetic**, không phải tương tác khách hàng FoodOrder, không phải online A/B test.
Chỉ dùng 25 dòng metadata món CSV và cấu hình đã niêm phong ở mục 13; không đọc rating thật để sinh sở thích.
Không thay model bundle, nguồn phục vụ, database, migration, UI hoặc dependency production.

Đã chạy **5 kịch bản × 30 seed × 7 policy × 1.000 lượt = 1.050.000 tương tác chọn món**,
1.050 episode policy. [Run log](qa/evidence/bandit-simulation/run.txt) và
[run.json](qa/evidence/bandit-simulation/run.json) xác nhận hoàn tất trong khoảng 69,25 giây với bốn worker.
71 file hiện có được kiểm tra hash không đổi. Test/bằng chứng QA cũ giữ nguyên.

**1.000 là lượt tương tác toàn hệ thống**, không phải mỗi user. Bốn user đầu có khoảng 156 lượt/người,
bốn user mới khoảng 94. Không diễn giải kết quả thành model đã được kiểm nghiệm 1.000 lần trên từng cá nhân.

### 14.2. Môi trường, seed và cấu hình khóa trước khi chạy

[Protocol](qa/evidence/bandit-simulation/protocol.json) khóa mã, catalog, cấu hình, 30 seed `0..29`,
mốc `50/100/200/500/1000`, cách đo và điều kiện trước khi thực nghiệm chính bắt đầu.
Không bỏ seed xấu, không đổi alpha/lambda/decay sau kết quả.

- Bốn nhóm sở thích thành hai cặp đối nghịch. Bốn user đầu phủ đủ nhóm;
  bốn user mới được đưa vào lịch từ lượt 251, cũng phủ đủ nhóm.
- Lịch user cân bằng theo chu kỳ ngẫu nhiên. Trong hai kịch bản drift, user cũ chuyển sang nhóm đối nghịch
  từ lượt 501; user mới giữ nguyên làm đối chứng. Thuật toán không biết nhóm hoặc thời điểm đổi.
- Năm kịch bản: `shared_stationary`, `feature_stationary`, `latent_stationary`,
  `feature_drift`, `latent_drift`. Kịch bản shared nhấn mạnh chất lượng chung của món;
  feature dùng danh mục/nguyên liệu/giá; latent dùng sở thích group–item không được lộ cho thuật toán.
  Hệ số chất lượng và sở thích lấy độc lập với thuật toán. Không đặt generator bằng `x @ theta`
  của một model đang so sánh. Công thức/hệ số đầy đủ trong
  [thiết kế thực nghiệm](BE/experiments/BANDIT_SIMULATION.md).
- `p=.08+.84*sigmoid(utility)`, `rating=1+Binomial(4,p)`, map reward theo
  `[-.5,-.25,0,.5,1]`. Đây là giả định mô phỏng, không phải phân bố rating đã ước lượng từ khách hàng.
- Mỗi scenario/seed tạo một lịch user và bảng feedback tiềm năng cho mọi món/lượt,
  dùng chung cho cả bảy policy. Mỗi policy chỉ được nhận **feedback món đã chọn**,
  không được đọc kỳ vọng reward hoặc phản thực. Tất cả bắt đầu chưa có tương tác;
  Popularity học riêng từ feedback policy đó thật sự thu được.
- Top1, cho phép lặp lại món, cập nhật phản hồi ngay. Không mô phỏng worker delay, giỏ hàng hoặc slate top5.

| Policy | Đặc trưng | Alpha | Lambda | Decay / window | Ghi chú |
|---|---:|---:|---:|---|---|
| V1 | 57 | .25 | 1 | 1 / không giới hạn | A/b pooled |
| V2 | 91 | .25 | 1 | .9 /64 | Theo user, aggregate cho user chưa có feedback |
| Reduced18 | 18 | **0** | .1 | .9 /64 | Cấu hình chọn trước; hành vi Greedy |
| Hybrid18 | 18 | **0** | .1 | 1 /64 | Blend Popularity beta=.1; hành vi Greedy |
| Greedy | 91 | 0 | 1 | .9 /64 | Matched V2, chỉ đổi alpha |
| Random | — | — | — | — | Đồng đều trên 25 món |
| Popularity | — | — | — | Cộng dồn | Mean rating Bayesian, smoothing 5 |

Hybrid là ranking blend đã có, không tuyên bố triển khai formal shared/disjoint Hybrid LinUCB.
V1/V2/Greedy/Reduced giữ additive Popularity prior .1; Hybrid dùng blend cũ.
Không dùng kết quả alpha=0 để tuyên bố lợi ích exploration của Reduced/Hybrid.

### 14.3. Chỉ số và độ bất định

Reward tích lũy/trung bình dùng **reward đã lấy mẫu của action được chọn**.
Regret được báo cáo là **cumulative pseudo-regret**:
`sum(max_a E[r_t(a)] - E[r_t(action_chosen)])`. Kỳ vọng tính giải tích từ Binomial,
oracle biết user và sở thích hiện tại, gồm đổi sở thích. Không dùng reward lấy mẫu may mắn làm oracle.
Khác dữ liệu thật ở mục 13, môi trường tổng hợp này biết phản thực nên xác định được pseudo-regret.

Mọi CI là **Student-t 95%, df29, pointwise trên 30 seed độc lập**;
người dùng được gộp trong seed trước khi tính CI. Không coi một triệu lượt là một triệu mẫu độc lập.
CI paired giữ cùng seed; không tuyên bố thắng đồng thời sau nhiều so sánh.
CI t thô không bị clip theo miền giá trị; fraction đôi khi có cận ngoài [0,1].
Nếu mọi seed cùng giá trị, CI suy biến không chứng minh không có rủi ro ngoài mô phỏng.

### 14.4. Reward trung bình tại 1.000 lượt

Mỗi ô là **mean [95% CI]**. Reward có miền [-.5,1], không phải xác suất click.
Tại 1.000 lượt, cumulative reward và hai cận CI bằng các giá trị chưa làm tròn trong bảng nhân 1.000.
Số tích lũy đầy đủ cho từng policy/mốc nằm trong
[RESULTS.md](qa/evidence/bandit-simulation/RESULTS.md) và
[checkpoint-summary.csv](qa/evidence/bandit-simulation/checkpoint-summary.csv).
''']
    section.extend(['| Policy | Shared ổn định | Feature ổn định | Latent ổn định | Feature drift | Latent drift |',
                    '|---|---:|---:|---:|---:|---:|'])
    for policy in sim.POLICIES:
        section.append('| '+names[policy]+' | '+' | '.join(interval(pick(summary,scenario=scenario,
            policy=policy,interaction=1000,metric='average_reward')) for scenario in sim.SCENARIOS)+' |')
    section.extend(['''
V2 có điểm ước lượng reward cao nhất ở 4/5 kịch bản; V1 tốt hơn trong shared:
delta V2−V1=-.0578, paired CI[-.0865,-.0291]. Dữ liệu giả lập có tín hiệu chung phù hợp pooling,
nên không suy ra mô hình riêng luôn tốt hơn. Matched Greedy91 có reward thấp hơn V2 trong các generator này,
nhưng các CI mô tả chỉ có giá trị trong điều kiện mô phỏng đã nêu.

Không quy chênh lệch V2–Reduced18 chỉ cho số chiều: chúng còn khác alpha/lambda.
Alpha=0 trong hai cấu hình 18 chiều được giữ nguyên từ vòng trước, không tăng alpha sau khi thấy chúng kém hơn.

### 14.5. Cumulative pseudo-regret tại 1.000 lượt

Thấp hơn là tốt hơn; **mean [95% CI]**, cùng oracle động cho mọi policy trong một seed/scenario.
''','| Policy | Shared ổn định | Feature ổn định | Latent ổn định | Feature drift | Latent drift |',
                    '|---|---:|---:|---:|---:|---:|'])
    for policy in sim.POLICIES:
        section.append('| '+names[policy]+' | '+' | '.join(interval(pick(summary,scenario=scenario,
            policy=policy,interaction=1000,metric='cumulative_pseudo_regret'),1) for scenario in sim.SCENARIOS)+' |')
    section.extend(['''
### 14.6. Đủ năm mốc đánh giá

Tất cả bảy policy có đủ năm mốc trong [bảng đầy đủ](qa/evidence/bandit-simulation/RESULTS.md)
và [CSV checkpoint theo seed](qa/evidence/bandit-simulation/seed-checkpoints.csv).
Bảng sau giữ riêng V2 để theo dõi tiến trình; không chọn một seed đại diện hoặc chỉ chọn mốc đẹp.
''','| Kịch bản | Lượt | Cumulative reward [CI] | Average reward [CI] | Cumulative pseudo-regret [CI] |',
                    '|---|---:|---:|---:|---:|'])
    for scenario in sim.SCENARIOS:
        for horizon in sim.HORIZONS:
            cells=[interval(pick(summary,scenario=scenario,policy='LinUCB_v2',interaction=horizon,metric=metric),
                            3 if metric=='average_reward' else 2)
                   for metric in ['cumulative_reward','average_reward','cumulative_pseudo_regret']]
            section.append('| '+labels[scenario]+f' | {horizon} | '+' | '.join(cells)+' |')
    section.extend(['''
### 14.7. Khả năng thích nghi và cold start

Gap chuẩn hóa = `(oracle_mean - chosen_mean)/(oracle_mean - worst_mean)`.
Sau đổi sở thích, theo dõi **lượt cục bộ của từng user cũ**, không lấy lượt toàn hệ thống thay thế.
Recovery được định nghĩa trước: ba rolling-window 10 liên tiếp có gap<=.2;
right-censor ở 50 lượt sau đổi. Thời gian restricted giữ cả user chưa phục hồi ở 50,
không bỏ họ để làm thời gian trông nhanh hơn. Cả 1.680 dòng user/policy/seed drift đều có đủ 50 cơ hội.
Recovery không có nghĩa hành vi không thể xấu trở lại sau đó.

| Kịch bản | Policy | Phục hồi trước hoặc ở 50 lượt, % [CI] | Restricted mean time, lượt [CI] |
|---|---|---:|---:|'''])
    adapt=read('adaptation-summary.csv')
    for scenario in ['feature_drift','latent_drift']:
        for policy in sim.POLICIES:
            section.append('| '+labels[scenario]+' | '+names[policy]+' | '+
                interval(pick(adapt,scenario=scenario,policy=policy,metric='recovered'),1,100)+' | '+
                interval(pick(adapt,scenario=scenario,policy=policy,metric='restricted_interactions'),2)+' |')
    section.extend(['''
V2 bị giảm chất lượng ngay sau đảo sở thích nhưng gap giảm lại theo phản hồi mới.
Các nguyên nhân khả dĩ trong thiết kế này gồm exploration, model riêng và forgetting;
chỉ đối chứng matched Greedy giữ đủ các yếu tố ngoài alpha. Chưa tách riêng mọi yếu tố gây cải thiện.

Cold start user mới của V2, gap càng thấp càng tốt, mean [CI]:

| Kịch bản | 20 lượt đầu | Lượt cục bộ51–70 |
|---|---:|---:|'''])
    windows=read('window-summary.csv')
    for scenario in sim.SCENARIOS:
        section.append('| '+labels[scenario]+' | '+' | '.join(interval(pick(windows,scenario=scenario,
            policy='LinUCB_v2',cohort='new_user',window=window,metric='normalized_gap'))
            for window in ['first20','local51_70'])+' |')
    section.extend(['''
Đây là tài khoản tổng hợp mới đến sau khi hệ thống có dữ liệu, có aggregate fallback;
không phải xác nhận khả năng cold start trên khách hàng thật.
[CSV mọi policy/window](qa/evidence/bandit-simulation/window-summary.csv),
[user-level recovery/censoring](qa/evidence/bandit-simulation/user-adaptation.csv).

### 14.8. Chi phí xử lý

Choose+observe gồm tạo feature, ridge fit, score, chọn action và ghi feedback vào bộ nhớ;
không gồm DB/network/HTTP, worker publish, serialization hoặc evaluation oracle.
Đây là wall time khi chạy bốn worker đồng thời, có thể có CPU contention.
Bảng minh họa cùng kịch bản feature_drift, mean [95% CI] của microsecond/lượt:

| Policy | Processing, µs/lượt |
|---|---:|'''])
    timing=read('timing-summary.csv')
    for policy in sim.POLICIES:
        section.append('| '+names[policy]+' | '+interval(pick(timing,scenario='feature_drift',
            policy=policy,metric='processing_mean_us'),2)+' |')
    section.extend(['''
[Toàn bộ timing mean/p50/p95 theo seed](qa/evidence/bandit-simulation/timing.csv),
[mean và CI cả 5 kịch bản](qa/evidence/bandit-simulation/timing-summary.csv).
Không dùng timing này làm chứng nhận SLA website hoặc so trực tiếp với kernel-only ở mục 13.
Greedy dùng cùng kernel, vẫn tính uncertainty dù alpha=0; timing không đại diện một implementation Greedy đã tối ưu.
Các điểm rolling-10 đầu tiên dùng số quan sát hiện có nếu chưa đủ 10.

### 14.9. Kiểm tra baseline và giới hạn diễn giải

Popularity ở đây là **pure Greedy, zero-history, on-policy**.
Đối chứng này hợp lệ về thông tin được cấp nhưng dễ lock vào món được đánh giá tốt ban đầu;
không tương đương Popularity có một kho rating rộng từ hệ thống thật hoặc train CSV mục 13.
Để chẩn đoán, replay **hậu kiểm** đúng 150 chuỗi Popularity, không đổi tham số/khởi tạo;
mọi hash action–feedback khớp bản chạy gốc. Không thay kết quả chính bằng replay.

| Kịch bản | Số món khác nhau đã thử/25, mean [CI] | Tỷ lệ chọn món chiếm ưu thế, mean |
|---|---:|---:|'''])
    coverage=read('popularity-coverage-summary.csv')
    for scenario in sim.SCENARIOS:
        dominant=pick(coverage,scenario=scenario,interaction=1000,metric='dominant_item_fraction')
        section.append('| '+labels[scenario]+' | '+interval(pick(coverage,scenario=scenario,
            interaction=1000,metric='distinct_items'),2)+f" | {100*float(dominant['mean']):.2f}% |")
    section.extend(['''
Không dùng việc Random/Popularity kém trong cold-start simulation này để kết luận V2 đã thắng
hai baseline trên dữ liệu người dùng thật. Một shared warm start cân bằng là một study khác;
không tự thêm sau khi thấy kết quả rồi gọi nó là preregistered.

Ngoài ra, số user chỉ 8, số món 25, nhóm sở thích nhân tạo, phản hồi ngay, không có exposure bias
từ logging policy thật hoặc hành vi không phản hồi. Mỗi user có nhiều cơ hội tương tác hơn CSV thưa ở mục 13,
nhưng V2 vẫn chỉ replay tối đa 64 với decay=.9. Kết quả không bác bỏ nguy cơ overfitting đã nêu ở mục 13.
Các generator/sức nhiễu không phải ước lượng đã xác nhận của hệ thống production.

### 14.10. Kiểm thử, file và quyết định

**16/16 test thực nghiệm PASS**: 9 test mới (gồm parity feature được tham số hóa) và 7 test quality cũ.
[Log chạy](qa/evidence/bandit-simulation/tests.txt). Tests kiểm tra kỳ vọng reward giải tích,
user arrival/drift, reproducibility, v1/v2/reduced feature parity, cửa sổ 64/cold aggregate so với production A/b,
chosen-feedback-only, pseudo-regret, censoring, CI theo seed và protocol tamper guard.
Python compile cho các file mới hoàn tất với exit code 0. Không báo đã chạy lại 135 backend/8 E2E;
kết quả các vòng trước được tái sử dụng vì mã phục vụ không đổi.

Chỉ thêm:

- [bandit_simulation.py](BE/experiments/bandit_simulation.py): môi trường, adapter feature/model online, metric.
- [run_bandit_simulation.py](BE/experiments/run_bandit_simulation.py): protocol, 30 seed, CI và artifact.
- [plot_bandit_simulation.py](BE/experiments/plot_bandit_simulation.py): 6 figure PNG/SVG.
- [audit_bandit_simulation.py](BE/experiments/audit_bandit_simulation.py): kiểm tra hash và diagnostic Popularity.
- [BANDIT_SIMULATION.md](BE/experiments/BANDIT_SIMULATION.md): phương pháp, giới hạn, tái hiện.
- [test_bandit_simulation.py](BE/tests/test_bandit_simulation.py): 9 test mới.
- `qa/evidence/bandit-simulation/`: protocol/log/CSV/biểu đồ/audit và mã tạo bảng báo cáo.

Chỉ cập nhật `QA_REPORT.md`; snapshot báo cáo trước vòng này giữ ở
`qa/evidence/linucb-quality/QA_REPORT.md`. Không sửa file source hiện có khác.
[Integrity audit](qa/evidence/bandit-simulation/integrity-audit.json) xác minh CSV đã khóa,
1.050 episode, 150 reward-table dùng chung, 150 replay và 71 file bảo vệ không đổi.

**Quyết định:** giữ nguyên V2 và cấu hình serving. Mô phỏng chứng minh hành vi học/thích nghi có thể xảy ra
trong các giả định đã công khai; không chứng minh hiệu quả production hoặc thay thế kết luận holdout ở mục 13.
Không đổi model production, không push, deploy hoặc migration database.

Biểu đồ đã lưu (mỗi hình có PNG và SVG, CI pointwise 95%):

- [Cumulative reward](qa/evidence/bandit-simulation/figures/cumulative-reward.svg).
- [Average reward / learning curves](qa/evidence/bandit-simulation/figures/average-reward.svg).
- [Cumulative pseudo-regret](qa/evidence/bandit-simulation/figures/cumulative-regret.svg).
- [Thích nghi sau đổi sở thích](qa/evidence/bandit-simulation/figures/adaptation.svg).
- [Cold start user mới](qa/evidence/bandit-simulation/figures/cold-start.svg).
- [Thời gian xử lý](qa/evidence/bandit-simulation/figures/processing-time.svg).

[Paired differences đủ seed/mốc](qa/evidence/bandit-simulation/paired-differences.csv),
[seed curves](qa/evidence/bandit-simulation/seed-curves.csv),
[environment hashes/exposure](qa/evidence/bandit-simulation/environment-audit.json),
[figure hashes](qa/evidence/bandit-simulation/figure-manifest.json).
'''])
    text='\n'.join(section)
    path=ROOT/'QA_REPORT.md'; previous=path.read_text()
    if '\n## 14.' in previous:
        raise RuntimeError('Section14 already exists; do not overwrite subsequent user edits')
    snapshot=ROOT/'qa/evidence/linucb-quality/QA_REPORT.md'
    if not snapshot.exists():snapshot.write_text(previous)
    announcement=('**Mô phỏng dài hạn:** xem mục 14. Đã chạy 5 kịch bản × 30 seed × 1.000 lượt với 7 policy; '
        'kết quả tổng hợp được ghi riêng, không thay kết luận dữ liệu thật ở mục 13. Giữ nguyên V2.\n\n')
    first,remaining=previous.split('\n',1)
    path.write_text(first+'\n\n'+announcement+remaining.lstrip()+'\n\n'+text.rstrip()+'\n')
    print('Rendered all175 policy/scenario/checkpoint rows with95% CI; appended QA section14')


if __name__=='__main__':main()
