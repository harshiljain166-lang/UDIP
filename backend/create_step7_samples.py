import json
from pathlib import Path
from openpyxl import Workbook
from pypdf import PdfWriter

folder = Path("test_samples")
folder.mkdir(exist_ok=True)

# JSON sample
records = [
    {"customer_id": "C001", "name": "Amit", "age": 21, "city": "Bhopal", "amount": 1500},
    {"customer_id": "C002", "name": "Riya", "age": 22, "city": "Indore", "amount": 2500},
    {"customer_id": "C003", "name": "Neha", "age": 23, "city": "Sagar", "amount": 1800},
    {"customer_id": "C004", "name": "Rahul", "age": 21, "city": "Bhopal", "amount": 1500},
    {"customer_id": "C005", "name": "Priya", "age": 24, "city": "Delhi", "amount": 3200},
]

(folder / "step7_sample.json").write_text(
    json.dumps(records, indent=4),
    encoding="utf-8"
)

# TXT sample
(folder / "step7_sample.txt").write_text(
    "UDIP Integration Test\n"
    "Universal Data Intelligence Platform\n"
    "Testing text interpretation.\n"
    "Customer records: 5\n"
    "Cities: Bhopal, Indore, Sagar, Delhi\n",
    encoding="utf-8"
)

# Excel sample
workbook = Workbook()
sheet = workbook.active
sheet.title = "Customers"

sheet.append(["customer_id", "name", "age", "city", "amount"])
for record in records:
    sheet.append([
        record["customer_id"],
        record["name"],
        record["age"],
        record["city"],
        record["amount"]
    ])

workbook.create_sheet("Summary")
workbook["Summary"].append(["Metric", "Value"])
workbook["Summary"].append(["Total Customers", 5])
workbook["Summary"].append(["Total Amount", 10500])

workbook.save(folder / "step7_sample.xlsx")

# PDF sample: one-page PDF for upload and extraction integration testing
writer = PdfWriter()
writer.add_blank_page(width=612, height=792)
with open(folder / "step7_sample.pdf", "wb") as pdf_file:
    writer.write(pdf_file)

print("Created all four integration test files:")
for path in sorted(folder.glob("step7_sample.*")):
    print(f"{path.name}: {path.stat().st_size} bytes")
