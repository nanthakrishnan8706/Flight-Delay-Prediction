import pandas as pd
import os

for file in os.listdir("analytics"):
    if file.endswith(".csv"):
        df = pd.read_csv(
            os.path.join("analytics", file)
        )

        print("\n" + "=" * 60)
        print(file)
        print("Columns:", df.columns.tolist())
        print(df.head(2))