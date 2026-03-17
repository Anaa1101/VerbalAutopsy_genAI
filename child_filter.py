# First install in your terminal: pip install numbers-parser pandas

import pandas as pd
from numbers_parser import Document

# Load the .numbers file directly
doc = Document("open_narrative_1.numbers")
table = doc.sheets[0].tables[0]

# Convert to DataFrame
headers = [table.cell(0, c).value for c in range(table.num_cols)]
data = []
for r in range(1, table.num_rows):
    row = [table.cell(r, c).value for c in range(table.num_cols)]
    data.append(row)

narratives = pd.DataFrame(data, columns=headers)

print(f"Total narratives: {len(narratives)}")
print(f"Modules: {narratives['module'].value_counts().to_dict()}")

# Filter for Child only — keep ALL 9 fields
child_narratives = narratives[narratives['module'] == 'Child'].copy()
child_narratives = child_narratives.reset_index(drop=True)

print(f"\nChild cases: {len(child_narratives)}")
print(f"Columns: {list(child_narratives.columns)}")

# Save
child_narratives.to_csv("child_narratives_only.csv", index=False)
print(f"\nSaved: child_narratives_only.csv")