import re

import pytest

from app.charts import WIDTH, bar_chart
from app.theme import COLORS, SERIES_COLORS, SINGLE_SERIES_COLOR


def bars(svg: str) -> list[tuple[float, str]]:
    """Return (width, fill) of each data bar; the axis and legend swatches have other heights."""
    found = re.findall(r'width="([\d.]+)" height="18" rx="3" fill="(#\w+)"', svg)
    return [(float(width), fill) for width, fill in found]


def test_single_series_uses_one_colour_and_no_legend():
    svg = bar_chart(["a", "b"], {"Score": [10, 5]})

    (first, first_fill), (second, second_fill) = bars(svg)
    assert first_fill == second_fill == SINGLE_SERIES_COLOR
    assert first == pytest.approx(second * 2, abs=0.2)
    assert "Score" not in svg


def test_several_series_use_the_fixed_colour_order_and_a_legend():
    names = ["one", "two", "three", "four", "five"]
    svg = bar_chart(["a"], {name: [1] for name in names})

    assert [fill for _, fill in bars(svg)] == list(SERIES_COLORS)
    for name in names:
        assert f">{name}</text>" in svg


def test_all_fills_are_literal_token_colours():
    svg = bar_chart(["a", "b"], {"x": [1, 2], "y": [3, 4]})

    fills = set(re.findall(r'fill="([^"]+)"', svg))
    assert fills <= {*COLORS.values(), *SERIES_COLORS}


def test_labels_are_escaped():
    svg = bar_chart(["<script>&"], {"x": [1], "<b>": [1]})

    assert "&lt;script&gt;&amp;" in svg
    assert "&lt;b&gt;" in svg
    assert "<script>" not in svg


def test_long_labels_are_wrapped_then_cut():
    svg = bar_chart(["word " * 30], {"x": [1]})

    lines = re.findall(r">(word[^<]*)</text>", svg)
    assert len(lines) == 2
    assert lines[1].endswith("…")


@pytest.mark.parametrize(
    ("value", "text"), [(0, "0"), (100, "100"), (1234567, "1,234,567"), (1234.5, "1,234.5"), (0.126, "0.13")]
)
def test_value_format(value, text):
    assert f">{text}</text>" in bar_chart(["a"], {"x": [value]})


def test_all_zero_values_draw_empty_bars():
    assert [width for width, _ in bars(bar_chart(["a", "b"], {"x": [0, 0]}))] == [0, 0]


def test_longest_bar_leaves_room_for_its_value():
    (width, _), = bars(bar_chart(["a"], {"x": [999]}))
    assert 150 + width <= WIDTH - 80


@pytest.mark.parametrize(
    ("categories", "series"),
    [
        ([], {"x": []}),
        (["a"], {}),
        (["a", "b"], {"x": [1]}),
        (["a"], {"x": [-1]}),
        (["a"], {"x": [float("nan")]}),
        (["a"], {str(number): [1] for number in range(6)}),
    ],
)
def test_invalid_data_is_rejected(categories, series):
    with pytest.raises(ValueError):
        bar_chart(categories, series)
