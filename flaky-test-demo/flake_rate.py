import csv, sys
from collections import Counter

total, failed = Counter(), Counter()
for row in csv.DictReader(open(sys.argv[1])):
    total[row["test"]] += 1
    failed[row["test"]] += row["result"] == "FAIL"

for test, n in total.items():
    print(f"{test:38} {failed[test]:2} of {n:2} attempts failed  {failed[test] / n:4.0%}")
