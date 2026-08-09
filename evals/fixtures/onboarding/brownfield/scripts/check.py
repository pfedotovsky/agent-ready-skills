from pathlib import Path

assert (Path(__file__).parents[1] / "fixtures" / "golden.txt").read_text().strip() == "golden"
print("check passed")
