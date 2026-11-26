"""Offline audit of RF alert and LLM routing thresholds; no model or API calls.

Run from the repository root: python scripts/reasoning/audit_routing.py
The routing threshold is selected only from RF validation predictions.
"""

from __future__ import annotations

import bisect
import csv
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "evaluation/RandomForest"
REPORTS = ROOT / "reports/reasoning"
OUT = REPORTS / "routing_audit"
LOCK = json.loads((ROOT / "threshold-audit/baseline.lock.json").read_text(encoding="utf-8"))
PLAN = json.loads((ROOT / "threshold-audit/study_plan.json").read_text(encoding="utf-8"))
TAU = float(LOCK["routing"]["tau_alert"])
GAMMA = float(LOCK["routing"]["gamma_min"])
CALL_BUDGET = float(PLAN["budget"]["max_fraction_of_baseline_alerts"])
if not 0 < CALL_BUDGET <= 1:
    raise ValueError("study_plan budget must be in (0, 1]")
CLASS_ORDER = ("Normal", "DoS", "Mirai", "Scan", "MITM ARP Spoofing")
TAU_GRID = (0.50, 0.70, 0.80, 0.90, 0.95, 0.99, 1.00)
THETA_GRID = (0.70, 0.80, 0.90, 0.95, 0.98, 0.99)
GAMMA_GRID = (0.50, 0.55, 0.60, 0.70, 0.80, 0.90)


def read_predictions(split: str) -> dict[int, dict]:
    path = EVAL / split / "predictions.csv"
    rows = {}
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            row_id = int(row["row_id"])
            if row_id in rows:
                raise ValueError(f"duplicate row_id in {path}: {row_id}")
            probabilities = [float(value) for key, value in row.items()
                             if key.startswith("probability_")]
            if len(probabilities) != len(CLASS_ORDER):
                raise ValueError(f"missing RF class probabilities in {path}")
            rows[row_id] = {
                "row_id": row_id,
                "actual": row["actual_class"],
                "predicted": row["predicted_class"],
                "attack_score": float(row["attack_score"]),
                "max_prob": max(probabilities),
            }
    return rows


def read_llm(path: Path, predictions: dict[int, dict]) -> dict[int, dict]:
    rows = {}
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            row_id = int(row["row_id"])
            if row_id in rows:
                raise ValueError(f"duplicate row_id in {path}: {row_id}")
            prediction = predictions.get(row_id)
            if prediction is None:
                raise ValueError(f"unknown row_id in {path}: {row_id}")
            if row["true_class"] != prediction["actual"] or row["rf_pred"] != prediction["predicted"]:
                raise ValueError(f"RF label mismatch in {path} at row_id={row_id}")
            if abs(float(row["anomaly_score"]) - prediction["attack_score"]) > 0.00011:
                raise ValueError(f"RF score mismatch in {path} at row_id={row_id}")
            if (row["triggered"] == "True") != (prediction["attack_score"] >= TAU):
                raise ValueError(f"alert mismatch in {path} at row_id={row_id}")
            rows[row_id] = row
    if rows.keys() != predictions.keys():
        raise ValueError(f"{path} does not cover every test row")
    return rows


def alert_stats(rows: list[dict], tau: float) -> dict:
    alerts = [row for row in rows if row["attack_score"] >= tau]
    errors = [row for row in alerts if row["actual"] != row["predicted"]]
    return {
        "tau": tau,
        "calls": len(alerts),
        "call_pct_of_flows": 100 * len(alerts) / len(rows),
        "rf_errors_in_alerts": len(errors),
        "normal_alerts": sum(row["actual"] == "Normal" for row in alerts),
        "attacks_not_alerted": sum(row["actual"] != "Normal" and row["attack_score"] < tau
                                   for row in rows),
    }


def routing_stats(rows: list[dict], theta: float) -> dict:
    alerts = [row for row in rows if row["attack_score"] >= TAU]
    chosen = [row for row in alerts if row["max_prob"] < theta]
    alert_errors = sum(row["actual"] != row["predicted"] for row in alerts)
    chosen_errors = sum(row["actual"] != row["predicted"] for row in chosen)
    return {
        "theta": theta,
        "calls": len(chosen),
        "pct_of_original_calls": 100 * len(chosen) / len(alerts),
        "rf_errors_routed": chosen_errors,
        "rf_errors_in_original_alerts": alert_errors,
        "error_capture_pct": 100 * chosen_errors / alert_errors if alert_errors else None,
        "rf_errors_skipped": alert_errors - chosen_errors,
        "normal_alerts_routed": sum(row["actual"] == "Normal" for row in chosen),
        "calls_by_true_class": dict(Counter(row["actual"] for row in chosen)),
        "errors_by_true_class": dict(Counter(row["actual"] for row in chosen
                                             if row["actual"] != row["predicted"])),
    }


def choose_theta(validation: list[dict], budget_fraction: float) -> tuple[float, int]:
    scores = sorted(row["max_prob"] for row in validation if row["attack_score"] >= TAU)
    max_calls = math.floor(budget_fraction * len(scores))
    candidates = [value for value in sorted(set(scores))
                  if bisect.bisect_left(scores, value) <= max_calls]
    if not candidates:
        raise ValueError("no RF confidence threshold fits the call budget")
    return candidates[-1], max_calls


def load_frozen_selection(validation: list[dict]) -> tuple[float, int]:
    """Require the validation-only decision before opening the test split."""
    selection = json.loads((ROOT / "threshold-audit/selected_threshold.json").read_text(
        encoding="utf-8"
    ))
    for relative_path, expected_hash in selection["source_sha256"].items():
        actual_hash = hashlib.sha256((ROOT / relative_path).read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError(f"selection source changed: {relative_path}")
    theta, max_calls = choose_theta(validation, CALL_BUDGET)
    baseline_alerts = sum(row["attack_score"] >= TAU for row in validation)
    if (selection["selection_split"] != "validation"
            or selection["tau_alert"] != TAU
            or selection["budget_fraction_of_baseline_alerts"] != CALL_BUDGET
            or selection["baseline_alerts"] != baseline_alerts
            or selection["max_validation_calls"] != max_calls
            or selection["selected_theta"] != theta
            or selection["validation_result"] != routing_stats(validation, theta)):
        raise ValueError("frozen threshold selection disagrees with validation")
    return theta, max_calls


def llm_stats(chosen: list[dict], llm_rows: dict[int, dict]) -> dict:
    responses = [llm_rows[row["row_id"]] for row in chosen]
    if any(row["triggered"] != "True" for row in responses):
        raise ValueError("selected row was not in the original LLM run")
    latencies = sorted(float(row["latency_s"]) for row in responses if row["latency_s"])
    accepted = [row for row in responses if row["accepted"] == "True"]
    for row in responses:
        expected = bool(row["confidence"] and float(row["confidence"]) >= GAMMA)
        if (row["accepted"] == "True") != expected:
            raise ValueError(f"stored accepted disagrees with gamma={GAMMA} at row_id={row['row_id']}")
    low_confidence = [row for row in responses if row["confidence"] and
                      float(row["confidence"]) < GAMMA]
    return {
        "calls": len(responses),
        "recorded_errors": sum(bool(row["error"]) for row in responses),
        "accepted": len(accepted),
        "accepted_pct": 100 * len(accepted) / len(responses) if responses else None,
        "below_gamma": len(low_confidence),
        "accepted_severity_normal_on_actual_attack": sum(
            row["severity"] == "Normal" and row["true_class"] != "Normal" for row in accepted
        ),
        "mean_latency_s": statistics.fmean(latencies) if latencies else None,
        "median_latency_s": statistics.median(latencies) if latencies else None,
        "p90_latency_s": latencies[math.ceil(0.9 * len(latencies)) - 1] if latencies else None,
        "latency_le_1_5_s": sum(value <= 1.5 for value in latencies),
    }


def gamma_stats(chosen: list[dict], llm_rows: dict[int, dict]) -> list[dict]:
    responses = [llm_rows[row["row_id"]] for row in chosen]
    dos = [row for row in responses if row["true_class"] == "DoS"]
    return [{
        "gamma": gamma,
        "accepted_all": sum(bool(row["confidence"] and float(row["confidence"]) >= gamma)
                            for row in responses),
        "accepted_dos": sum(bool(row["confidence"] and float(row["confidence"]) >= gamma)
                            for row in dos),
        "dos_alerts": len(dos),
    } for gamma in GAMMA_GRID]


def strict_label_stats(chosen: list[dict], llm_rows: dict[int, dict]) -> dict:
    """Literal class-name agreement only; prose labels require human review."""
    errors = [row for row in chosen if row["actual"] != row["predicted"]]
    counts = Counter()
    examples = []
    for prediction in errors:
        response = llm_rows[prediction["row_id"]]
        label = (response["llm_label"] or "").strip().casefold()
        if label == prediction["actual"].casefold():
            outcome = "exact_true_label"
        elif label == prediction["predicted"].casefold():
            outcome = "exact_rf_label"
        else:
            outcome = "other_or_prose"
            if len(examples) < 5:
                examples.append({"row_id": prediction["row_id"],
                                 "true": prediction["actual"],
                                 "rf": prediction["predicted"],
                                 "llm_label": response["llm_label"]})
        counts[outcome] += 1
        if response["accepted"] == "True":
            counts[f"accepted_{outcome}"] += 1
    return {"rf_errors": len(errors), "counts": dict(counts),
            "other_label_examples": examples}


def percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}%"


def main() -> None:
    validation = list(read_predictions("validation").values())
    theta, max_validation_calls = load_frozen_selection(validation)
    test_by_id = read_predictions("test")
    test = list(test_by_id.values())
    llms = {
        "DeepInfra": read_llm(REPORTS / "batch_full_deepinfra/results.csv", test_by_id),
        "MiniMax": read_llm(REPORTS / "batch_full_minimax/results.csv", test_by_id),
    }
    budget_scenarios = []
    for budget in (0.05, 0.10, 0.20):
        candidate, limit = choose_theta(validation, budget)
        budget_scenarios.append({"budget_fraction": budget, "max_validation_calls": limit,
                                 "theta": candidate,
                                 "validation": routing_stats(validation, candidate),
                                 "test": routing_stats(test, candidate)})
    selected_test = [row for row in test if row["attack_score"] >= TAU and row["max_prob"] < theta]
    audit = {
        "settings": {"tau_alert": TAU, "gamma_min": GAMMA,
                     "validation_call_budget_fraction": CALL_BUDGET,
                     "study_plan_status": PLAN["status"],
                     "chosen_theta_max_rf_probability_strict_less_than": theta,
                     "validation_max_calls": max_validation_calls},
        "budget_scenarios": budget_scenarios,
        "validation": {
            "rows": len(validation),
            "rf_errors_total": sum(row["actual"] != row["predicted"] for row in validation),
            "tau_sweep": [alert_stats(validation, tau) for tau in TAU_GRID],
            "theta_sweep": [routing_stats(validation, value) for value in THETA_GRID],
            "chosen": routing_stats(validation, theta),
        },
        "test": {
            "rows": len(test),
            "rf_errors_total": sum(row["actual"] != row["predicted"] for row in test),
            "tau_sweep": [alert_stats(test, tau) for tau in TAU_GRID],
            "theta_sweep": [routing_stats(test, value) for value in THETA_GRID],
            "chosen": routing_stats(test, theta),
        "llm_all_original_alerts": {name: llm_stats(
                [row for row in test if row["attack_score"] >= TAU], records)
                for name, records in llms.items()},
            "strict_label_on_all_alert_rf_errors": {
                name: strict_label_stats(
                    [row for row in test if row["attack_score"] >= TAU], records)
                for name, records in llms.items()},
            "llm_chosen_alerts": {name: llm_stats(selected_test, records)
                                  for name, records in llms.items()},
            "gamma_sweep_original_alerts": {name: gamma_stats(
                [row for row in test if row["attack_score"] >= TAU], records)
                for name, records in llms.items()},
            "strict_label_on_routed_rf_errors": {
                name: strict_label_stats(selected_test, records)
                for name, records in llms.items()},
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")

    val = audit["validation"]
    tst = audit["test"]
    test_alerts = [row for row in test if row["attack_score"] >= TAU]
    saturated = sum(row["max_prob"] == 1.0 for row in test_alerts)
    lines = [
        "# Offline audit: ngưỡng gọi LLM trên RF",
        "",
        "Tái tạo: `python scripts/reasoning/audit_routing.py`. Không gọi API, không train lại RF.",
        "Nguồn: `evaluation/RandomForest/{validation,test}/predictions.csv` và hai",
        "`reports/reasoning/batch_full_*/results.csv`. Join bằng `row_id`; script kiểm tra",
        "đủ bản ghi, nhãn RF, anomaly score và trạng thái alert khớp nhau.",
        "",
        "## 1. Cổng hiện tại: anomaly score ≥ 0,70",
        "",
        f"- Validation: {val['rows']:,} flow; {val['rf_errors_total']:,} lỗi RF tổng cộng; "
        f"{val['tau_sweep'][1]['calls']:,} alert.",
        f"- Test: {tst['rows']:,} flow; {tst['rf_errors_total']:,} lỗi RF tổng cộng; "
        f"{tst['tau_sweep'][1]['calls']:,} alert ({percent(tst['tau_sweep'][1]['call_pct_of_flows'])}).",
        f"- Trên test có {tst['tau_sweep'][1]['rf_errors_in_alerts']} lỗi RF trong alert, "
        f"{tst['tau_sweep'][1]['normal_alerts']} flow Normal bị alert và "
        f"{tst['tau_sweep'][1]['attacks_not_alerted']} flow tấn công không được gửi LLM.",
        f"- Có {saturated:,}/{len(test_alerts):,} alert test "
        f"({percent(100 * saturated / len(test_alerts))}) với max xác suất RF bằng "
        "đúng 1,0; ngưỡng đơn thuần không thể chia nhỏ nhóm này.",
        "",
        "| tau_alert | Alert validation | Lỗi RF trong alert (val) | Alert test | "
        "Normal bị alert (test) | Tấn công không alert (test) |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for v, t in zip(val["tau_sweep"], tst["tau_sweep"]):
        lines.append(f"| {v['tau']:.2f} | {v['calls']:,} | {v['rf_errors_in_alerts']:,} | "
                     f"{t['calls']:,} | {t['normal_alerts']:,} | {t['attacks_not_alerted']:,} |")
    lines += [
        "",
        "`tau_alert` quyết định một flow có thành alert không. Giảm nó dưới 0,70 cần",
        "gọi LLM mới cho các flow được thêm vào; hai full run không có phản hồi cho chúng.",
        "Vì vậy phần mở rộng bên dưới giữ tau = 0,70.",
        "",
        "## 2. Cổng mới: chỉ gọi LLM khi max P_RF(lớp) < θ",
        "",
        "Heatmap trên validation: `python scripts/reasoning/plot_routing_heatmap.py`",
        "sinh [`rq4-validation-threshold-heatmap.png`](../../../figures/rq4-validation-threshold-heatmap.png) và bảng ô",
        "[`heatmap_validation_grid.csv`](heatmap_validation_grid.csv). Heatmap bên trái",
        "là % lời gọi so với 42.344 alert cũ; bên phải là % của **toàn bộ 719 lỗi RF**",
        "trên validation được chuyển tới LLM (không phải lỗi được LLM sửa).",
        "**Mốc gốc không nằm trong heatmap:** chỉ tau=0,70, không có cổng θ: 42.344",
        "lời gọi (100%) và 691/719 lỗi RF (96,11%) được gửi. Ngay cả θ=1,00",
        "trong heatmap vẫn loại các flow RF có max probability đúng 1,00 vì",
        "điều kiện là `max_probability < θ`.",
        "",
        "θ được chọn **chỉ trên validation**: lấy ngưỡng lớn nhất vẫn không vượt",
        f"{CALL_BUDGET:.0%} số alert cũ (tối đa {max_validation_calls:,} lời gọi). "
        f"Ngưỡng cho **kịch bản ngân sách {CALL_BUDGET:.0%}** là **θ = {theta:.6g}**; "
        "đây là ngân sách minh họa, không có ngưỡng tối ưu nếu chưa xác định",
        "mức chi phí và lỗi bị bỏ qua có thể chấp nhận.",
        "",
        "| θ | Gọi val | % alert val | Lỗi RF được gửi val | Gọi test | "
        "% alert test | Lỗi RF được gửi test |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for v, t in zip(val["theta_sweep"], tst["theta_sweep"]):
        lines.append(f"| {v['theta']:.2f} | {v['calls']:,} | "
                     f"{percent(v['pct_of_original_calls'])} | "
                     f"{v['rf_errors_routed']:,}/{v['rf_errors_in_original_alerts']:,} | "
                     f"{t['calls']:,} | {percent(t['pct_of_original_calls'])} | "
                     f"{t['rf_errors_routed']:,}/{t['rf_errors_in_original_alerts']:,} |")
    lines += [
        "",
        "| Ngân sách trên validation | θ chọn từ validation | Gọi val | Giữ lỗi RF val | "
        "Gọi test | Giữ lỗi RF test |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in budget_scenarios:
        v, t = scenario["validation"], scenario["test"]
        lines.append(f"| {scenario['budget_fraction']:.0%} | {scenario['theta']:.6g} | "
                     f"{v['calls']:,} | {v['rf_errors_routed']:,}/"
                     f"{v['rf_errors_in_original_alerts']:,} | {t['calls']:,} | "
                     f"{t['rf_errors_routed']:,}/{t['rf_errors_in_original_alerts']:,} |")
    vc = val["chosen"]
    tc = tst["chosen"]
    random_expected = tc["rf_errors_in_original_alerts"] * tc["pct_of_original_calls"] / 100
    lines += [
        "",
        f"**θ đã chọn:** validation {vc['calls']:,} lời gọi ({percent(vc['pct_of_original_calls'])}), "
        f"giữ {vc['rf_errors_routed']:,}/{vc['rf_errors_in_original_alerts']:,} lỗi RF "
        f"({percent(vc['error_capture_pct'])}); test {tc['calls']:,} lời gọi "
        f"({percent(tc['pct_of_original_calls'])}), giữ "
        f"{tc['rf_errors_routed']:,}/{tc['rf_errors_in_original_alerts']:,} lỗi "
        f"({percent(tc['error_capture_pct'])}).",
        f"Nếu chọn ngẫu nhiên {tc['calls']:,} alert từ {tst['tau_sweep'][1]['calls']:,} "
        f"alert cũ, kỳ vọng chứa khoảng {random_expected:.1f} lỗi RF. "
        "[Đối chứng ngẫu nhiên cùng ngân sách](routing_controls.md) đã chạy "
        "2.000 lượt và liệt kê cả các lỗi RF bị bỏ qua.",
        "",
        "| Lớp thật trên test | Alert cũ | Alert mới | % giữ lại | Lỗi RF trong "
        "alert cũ | Lỗi RF được gửi |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label in CLASS_ORDER:
        old = [row for row in test if row["actual"] == label and row["attack_score"] >= TAU]
        old_errors = sum(row["actual"] != row["predicted"] for row in old)
        new_count = tc["calls_by_true_class"].get(label, 0)
        lines.append(f"| {label} | {len(old):,} | {new_count:,} | "
                     f"{percent(100 * new_count / len(old))} | {old_errors:,} | "
                     f"{tc['errors_by_true_class'].get(label, 0):,} |")
    lines += ["", "## 3. Đầu ra LLM đã lưu trên nhóm alert mới", "",
              "| Endpoint | Accepted / gọi | Severity Normal dù thật là tấn công | "
              "Trung vị độ trễ | P90 độ trễ | ≤1,5 giây |",
              "|---|---:|---:|---:|---:|---:|"]
    for name, stats in tst["llm_chosen_alerts"].items():
        lines.append(f"| {name} | {stats['accepted']:,}/{stats['calls']:,} "
                     f"({percent(stats['accepted_pct'])}) | "
                     f"{stats['accepted_severity_normal_on_actual_attack']:,} | "
                     f"{stats['median_latency_s']:.2f}s | {stats['p90_latency_s']:.2f}s | "
                     f"{stats['latency_le_1_5_s']:,}/{stats['calls']:,} |")
    lines += [
        "",
        "### Nhãn LLM trên các lỗi RF được gửi (khớp **nguyên văn** tên lớp)",
        "",
        "| Endpoint | Lỗi RF gửi | LLM ghi đúng tên lớp thật | LLM lặp tên lớp RF | "
        "Nhãn khác / câu văn |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, label_audit in tst["strict_label_on_routed_rf_errors"].items():
        counts = label_audit["counts"]
        lines.append(f"| {name} | {label_audit['rf_errors']:,} | "
                     f"{counts.get('exact_true_label', 0):,} | "
                     f"{counts.get('exact_rf_label', 0):,} | "
                     f"{counts.get('other_or_prose', 0):,} |")
    lines += [
        "",
        "Trên **toàn bộ 640 lỗi RF được alert cũ gửi**, số nhãn LLM khớp nguyên",
        "văn tên lớp thật cũng là: " + ", ".join(
            f"{name} {stats['counts'].get('exact_true_label', 0)}/{stats['rf_errors']}"
            for name, stats in tst["strict_label_on_all_alert_rf_errors"].items()
        ) + ". Đây không loại trừ các nhãn diễn đạt bằng câu văn có nghĩa tương đương.",
    ]
    lines += [
        "",
        "`accepted` ở bảng trên bị ảnh hưởng bởi chọn mẫu: θ mới giữ lại phần lớn",
        "flow RF thiếu tự tin; tỷ lệ accepted thay đổi không chứng minh LLM tốt hơn.",
        "",
        "### Độ nhạy của gamma_min trên **toàn bộ alert cũ**",
        "",
        "| gamma_min | DeepInfra accepted | DeepInfra DoS accepted | "
        "MiniMax accepted | MiniMax DoS accepted |",
        "|---:|---:|---:|---:|---:|",
    ]
    deep = tst["gamma_sweep_original_alerts"]["DeepInfra"]
    mini = tst["gamma_sweep_original_alerts"]["MiniMax"]
    for d, m in zip(deep, mini):
        lines.append(f"| {d['gamma']:.2f} | {d['accepted_all']:,} | "
                     f"{d['accepted_dos']:,}/{d['dos_alerts']:,} | "
                     f"{m['accepted_all']:,} | {m['accepted_dos']:,}/{m['dos_alerts']:,} |")
    lines += [
        "",
        "## Diễn giải và giới hạn",
        "",
        "- Đây là **replay phản thực**: các phản hồi LLM đã được tạo bởi full run cũ,",
        "  nên không phát sinh API mới. Số lời gọi giảm là kết quả của quy tắc routing;",
        "  chi phí tiền thực tế cần token usage/đơn giá từng endpoint, hiện không có.",
        "- 'Lỗi RF được gửi' là cơ hội để LLM xem lại, **không phải lỗi được sửa**.",
        "  `accepted` chỉ dựa trên confidence LLM ≥0,60, không phải độ chính xác.",
        "  Bảng khớp nguyên văn chỉ là phép kiểm tra nhãn có cấu trúc; nhãn dạng",
        "  câu văn và chất lượng giải thích cần được chấm thủ công theo rubric.",
        "- Những alert bị bỏ qua sẽ không còn giải thích LLM; nếu vẫn cần hành động,",
        "  phải dùng nhãn RF và context/mitigation cục bộ, và báo cáo rõ nguồn giải thích.",
        "- Prompt hiện tại đưa vào LLM nhãn/context do RF dự đoán và telemetry",
        "  CPU, memory, latency, energy, anomaly; không đưa 79 feature của flow",
        "  hoặc xác suất top-2. Vì vậy không có cơ sở khẳng định LLM tự sửa nhãn RF.",
        "- Ngưỡng 0,95 đã được xem trên test trong giai đoạn thăm dò trước audit này;",
        "  dù θ trong báo cáo được chọn bằng validation, test **không còn là held-out", 
        "  hoàn toàn cho giả thuyết routing**. Đánh giá này là hồi cứu/thăm dò.",
        "- Test split nhiều tấn công; % gọi API ở đây không phải tải kỳ vọng trên",
        "  một mạng IoT thực. Thay đổi routing không làm lời gọi LLM còn lại nhanh hơn.",
        "- RF probability chưa được calibration; θ là ngưỡng xếp hạng độ tự tin",
        "  trong split này, không phải mức xác suất đúng đã được kiểm chứng.",
        "- Không chọn gamma_min bằng cách tối đa hóa accepted: confidence do LLM tự",
        "  báo và artifact chỉ lưu trường đã parse, không lưu raw reasoning đầy đủ.",
        "",
    ]
    (OUT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT / 'summary.md'} and {OUT / 'metrics.json'}")
    print(f"Selected theta={theta:.6g}; validation calls={vc['calls']}, "
          f"test calls={tc['calls']}, test RF errors routed={tc['rf_errors_routed']}/"
          f"{tc['rf_errors_in_original_alerts']}")


if __name__ == "__main__":
    main()
