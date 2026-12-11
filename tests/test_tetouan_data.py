"""kiểm toán và làm sạch phải xử lý đúng các lỗi được cài sẵn."""
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from load_forecaster import tetouan_data
from load_forecaster.tetouan_data import (
    COLUMNS, MEMBER, TIME_FORMAT, audit_table, clean_observations, hourly_labels, read_raw_csv, trace_back,
)


def fake_zip(frame: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(MEMBER, frame.to_csv(index=False))
    return buffer.getvalue()


def fake_raw(periods=36):
    stamps = pd.date_range("2017-01-01", periods=periods, freq="10min")
    frame = pd.DataFrame({"DateTime": stamps.strftime(TIME_FORMAT)})
    rng = np.random.default_rng(0)
    ranges = {"zone1_load": (20000, 40000), "zone2_load": (15000, 30000), "zone3_load": (10000, 25000),
              "temperature": (5, 35), "humidity": (20, 90), "wind_speed": (0.05, 5),
              "general_diffuse": (0, 900), "diffuse": (0, 600)}
    for raw_name, name in COLUMNS.items():
        frame[raw_name] = rng.uniform(*ranges[name], periods)
    return frame


def test_source_line_points_back_to_csv_line():
    raw = read_raw_csv(fake_zip(fake_raw()))
    # Dòng 1 là tiêu đề nên bản ghi đầu tiên nằm ở dòng 2 của tệp CSV.
    assert raw.source_line.iloc[0] == 2
    assert raw.source_line.iloc[-1] == len(raw) + 1


def test_missing_column_is_rejected():
    frame = fake_raw().drop(columns="Zone 3  Power Consumption")
    with pytest.raises(ValueError, match="Zone 3"):
        read_raw_csv(fake_zip(frame))


def test_clean_data_has_no_findings():
    report = audit_table(read_raw_csv(fake_zip(fake_raw())))
    assert report["missing_10min_timestamps"] == 0
    assert report["duplicate_timestamps"] == 0
    assert report["hourly_grid_size"] == 6
    assert report["value_stats"]["zone1_load"]["negative"] == 0


def test_audit_detects_planted_problems():
    frame = fake_raw()
    frame = frame.drop(index=5)                                  # thiếu một mốc 10 phút
    frame = pd.concat([frame, frame.iloc[[10]]])                 # trùng một mốc
    frame.loc[frame.index[20], "Zone 1 Power Consumption"] = -5  # tải âm
    frame.loc[frame.index[21], "Humidity"] = 140                 # độ ẩm ngoài 0-100
    frame["Temperature"] = frame["Temperature"].astype(object)
    frame.loc[frame.index[22], "Temperature"] = "abc"            # không phải số
    report = audit_table(read_raw_csv(fake_zip(frame)))
    assert report["missing_10min_timestamps"] == 1
    assert report["duplicate_timestamps"] == 2  # cả hai bản ghi của mốc trùng
    assert report["value_stats"]["zone1_load"]["negative"] == 1
    assert report["value_stats"]["humidity"]["outside_plausible_range"] == 1
    assert report["value_stats"]["temperature"]["missing_or_non_numeric"] == 1


def broken_raw():
    """24 mốc (4 giờ) với một lỗi cho mỗi quy tắc R1-R6."""
    frame = fake_raw(periods=24).set_index("DateTime")
    at = lambda hm: f"01/01/2017 {hm}"
    frame.loc[at("00:00"), "Zone 1 Power Consumption"] = 30000.0
    frame.loc[at("00:30"), "Zone 3  Power Consumption"] = -1.0      # R5: tải âm
    frame.loc[at("00:40"), "Humidity"] = 140.0                      # R5: độ ẩm ngoài 0-100
    frame.loc[at("03:00"), "Zone 1 Power Consumption"] = np.nan     # R4: ô trống
    conflict = frame.loc[[at("02:00")]].copy()
    conflict["Zone 2  Power Consumption"] = 999.0                   # R3: trùng 02:00, giá trị khác nhau
    same = frame.loc[[at("02:10")]].copy()                          # R3: trùng 02:10, giá trị y hệt
    bad = frame.loc[[at("00:10")]].rename(index=lambda _: "13/45/2017 99:99")  # R1: thời gian hỏng
    odd = frame.loc[[at("00:10")]].rename(index=lambda _: "01/01/2017 00:05")  # R2: lệch lưới
    frame = frame.drop(index=at("01:00"))                           # R6: thiếu mốc 01:00 (giờ tròn)
    return pd.concat([frame, conflict, same, bad, odd]).reset_index()


def test_cleaning_rules_are_applied_and_logged():
    obs, issue, log = clean_observations(read_raw_csv(fake_zip(broken_raw())))
    assert log["R1_unparseable_time_rows_dropped"] == 1
    assert log["R2_off_grid_rows_dropped"] == 1
    assert log["R3_duplicate_rows_removed"] == 2
    assert log["R3_conflicting_duplicate_timestamps"] == 1
    assert log["R4_empty_or_non_numeric_cells"] == 1
    assert log["R5_implausible_cells"]["zone3_load"] == 1
    assert log["R5_implausible_cells"]["humidity"] == 1
    assert log["R6_missing_slots_added_as_nan"] == 1
    assert len(obs) == 24 and obs.index.is_monotonic_increasing
    assert obs.loc["2017-01-01 02:00", "zone2_load"] != obs.loc["2017-01-01 02:00", "zone2_load"]  # NaN
    assert issue.at[pd.Timestamp("2017-01-01 02:00"), "zone1_load"] == "R3_conflicting_duplicate"
    assert obs.loc["2017-01-01 02:10"].notna().all()                # trùng y hệt -> giữ một bản
    assert pd.isna(obs.at[pd.Timestamp("2017-01-01 01:00"), "source_line"])


def test_hourly_labels_are_exact_hour_and_never_interpolated():
    obs, issue, _ = clean_observations(read_raw_csv(fake_zip(broken_raw())))
    hours, missing = hourly_labels(obs, issue)
    assert list(hours.target_time.dt.minute.unique()) == [0]
    assert hours.zone1_load.iloc[0] == 30000.0                      # giá trị tại 00:00, không phải trung bình
    assert not hours.set_index("target_time").at[pd.Timestamp("2017-01-01 01:00"), "zone1_label_ok"]
    reasons = set(zip(missing.target_time.astype(str), missing.zone, missing.reason))
    assert ("2017-01-01 01:00:00", "zone1_load", "R6_missing_slot") in reasons
    assert ("2017-01-01 02:00:00", "zone2_load", "R3_conflicting_duplicate") in reasons
    assert ("2017-01-01 03:00:00", "zone1_load", "R4_empty_or_non_numeric") in reasons


def test_event_flags_keep_values_and_only_mark_listed_zones(monkeypatch):
    event = {"event_id": "demo", "start": "2017-01-01 01:00", "end": "2017-01-01 02:00",
             "zones": ["zone1_load"], "reason": "test"}
    monkeypatch.setattr(tetouan_data, "KNOWN_EVENTS", [event])
    raw = fake_raw(periods=24)
    obs, issue, log = clean_observations(read_raw_csv(fake_zip(raw)))
    hours, _ = hourly_labels(obs, issue)
    assert log["R7_event_flagged_rows"] == 6                        # 01:00 ... 01:50
    assert obs.zone1_load.notna().all()                             # chỉ đánh dấu, không xóa
    assert hours.zone1_event.sum() == 1 and hours.zone2_event.sum() == 0


def test_trace_back_returns_original_csv_line():
    raw_frame = fake_raw(periods=12)
    payload = fake_zip(raw_frame)
    obs, _, _ = clean_observations(read_raw_csv(payload))
    found = trace_back(payload, obs, "2017-01-01 01:00", "zone2_load")
    assert found["source_line"] == 8                                # mốc thứ 7 -> dòng 8 (dòng 1 là tiêu đề)
    assert found["raw_csv_line"].startswith("01/01/2017 01:00")
    assert found["match"]
