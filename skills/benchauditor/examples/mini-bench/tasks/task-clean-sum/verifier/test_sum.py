"""Example verifier for task-clean-sum."""
import pathlib


def test_exact_sum():
    nums = [int(x) for x in pathlib.Path("input.txt").read_text().split()]
    got = int(pathlib.Path("output.txt").read_text().strip())
    assert got == sum(nums), f"Expected {sum(nums)}, got {got}"
