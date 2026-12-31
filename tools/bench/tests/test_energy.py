import pytest

import energy


def steady(*ranges, watts=60.0):
    return [[float(t), watts] for first, last in ranges for t in range(first, last + 1, 5)]


@pytest.mark.parametrize("rows, start, end, want", [
    (steady((0, 100)), 10, 70, 1.0),
    (steady((0, 100)), 11, 12.8, 0.03),                       # shorter than the time between two rows
    (steady((0, 100), (118, 203)), 0, 200, 60 * 200 / 3600),  # a hole of 18 s: 91%, scaled to all the time
    (steady((0, 100), (122, 207)), 0, 200, None),             # a hole of 22 s: 89%
    (steady((0, 100)), 90, 108, 0.3),                         # the last row holds for 10 s
    (steady((0, 100)), 100, 112, None),
    (steady((0, 100)), 10, None, 1.5),                        # it did not end
    (steady((0, 100)), 100, None, 0.0),
    (steady((0, 100), watts=None), 10, 70, None),
    ([], 10, 70, None), ([], 10, None, None)])
def test_the_energy_of_an_interval(rows, start, end, want):
    assert energy.energy(rows, start, end) == (want if want is None else pytest.approx(want))


@pytest.mark.parametrize("whole, chip, want", [(61.5, 48.0, 61.5), (48.0, 48.0, None), (0, 0, None), (None, 48.0, None), (61.5, None, None), ("61", 48.0, None)])
def test_a_row_that_does_not_measure_the_mac(whole, chip, want):
    assert energy.row_of({"t": 1.0, "sys_power_w": whole, "chip_power_w": chip}) == [1.0, want]


def test_the_rows_of_a_file(tmp_path):
    good, file = '{"t": %s, "sys_power_w": 60, "chip_power_w": 40}\n', tmp_path / "s.jsonl"
    file.write_text(good % 5 + "not json\n[1]\n" + '{"x": 1}\n' + good % 10 + good % 7 + good % 15 + '{"t": 20, "sys')
    assert energy.read_rows(file) == [[5, 60], [7, 60], [15, 60]]  # the row of 10 has the clock from before it went back
    assert energy.read_rows(tmp_path / "gone.jsonl") == []


def test_a_clock_that_goes_back(tmp_path):
    row, file = '{"t": %s, "sys_power_w": %s, "chip_power_w": 20}\n', tmp_path / "s.jsonl"
    file.write_text("".join(row % (t, 30) for t in range(0, 1001, 5)) + "".join(row % (t, 150) for t in range(401, 700, 5)))
    assert energy.energy(energy.read_rows(file), 500, 600) == pytest.approx(150 * 100 / 3600)  # not the 30 W of the older rows
    file.write_text(row % (0, 60) + row % (9e9, 60) + "".join(row % (t, 60) for t in range(5, 101, 5)))
    assert energy.energy(energy.read_rows(file), 10, 70) == pytest.approx(1.0)  # one row from the future does not hide the next ones


def test_records_that_ran_at_the_same_time_have_no_energy():
    at = lambda start, end: {"wall_start": start, "wall_end": end}
    records = [at(0, 60), at(60, 80), at(75, 90), {"note": 1}, at(90, 100)]  # the first two only touch
    assert energy.of_records(records, steady((-5, 100))) == [pytest.approx(1.0), None, None, None, pytest.approx(60 * 10 / 3600)]


def test_a_long_record_covers_every_record_inside_it():
    at = lambda start, end: {"wall_start": start, "wall_end": end}
    records = [at(0, 100), at(10, 20), at(30, 40), at(100, 100), at("0", 50), at(50, None), "text"]
    assert energy.of_records(records, steady((-5, 105))) == [None] * 7
