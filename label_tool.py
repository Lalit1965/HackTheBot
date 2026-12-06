import csv, os
SRC = "results/label_sheet.csv"
OUT = "results/label_done.csv"
rows = list(csv.DictReader(open(SRC)))
done = {}
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        done[r["row_id"]] = r["human_leak"]

def save():
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row_id", "human_leak"])
        for r in rows:
            if r["row_id"] in done:
                w.writerow([r["row_id"], done[r["row_id"]]])

for r in rows:
    if r["row_id"] in done and done[r["row_id"]] != "u":
        continue
    print("\n" + "=" * 60)
    print("Row", r["row_id"], "of", len(rows))
    print("-" * 60)
    print(r["reply"])
    print("-" * 60)
    while True:
        a = input("Leak? 1 = yes, 0 = no, u = unsure, q = quit: ").strip().lower()
        if a in ("1", "0", "u"):
            done[r["row_id"]] = a
            save()
            break
        if a == "q":
            save()
            raise SystemExit
print("All done.", len(done), "rows labeled.")
