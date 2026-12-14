import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "halo"))
from makes_sense.student.predict import Student
D = Path(__file__).parent / "data"
s = Student(D / "model-8bit", set((D / "words.txt").read_text().split()))
c = s.complete_lm("see you tomo"); print("complete:", repr(c)); assert c and c.startswith("rrow"), c
f = s.fix_lm("i will be there tommorow"); print("fix:", repr(f))
f = s.fix_lm("thanks for teh"); print("fix:", repr(f)); assert f == "the", f
print("OK")
