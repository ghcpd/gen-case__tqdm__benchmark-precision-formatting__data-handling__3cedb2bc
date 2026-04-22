"""Test that format_sizeof mid-range precision is consistent."""
from tqdm.std import tqdm


def test_format_sizeof_midrange_precision():
    """Verify that format_sizeof formats numbers in the 10-100 range
    with one decimal place (e.g., '12.3k', not '12.35k')."""
    # Numbers in the 10-100 range after scaling should show 1 decimal
    assert tqdm.format_sizeof(12345) == '12.3k'
    assert tqdm.format_sizeof(99000) == '99.0k'
    assert tqdm.format_sizeof(56789) == '56.8k'

    # The total_fmt in format_meter with unit_scale should use 1 decimal
    bar = tqdm.format_meter(1, 99, 1, unit_scale=True)
    assert '99.0 ' in bar, f"Expected '99.0 ' in bar output: {bar}"

    # Ensure consistency for other mid-range values
    assert tqdm.format_sizeof(50) == '50.0'
    assert tqdm.format_sizeof(15) == '15.0'
