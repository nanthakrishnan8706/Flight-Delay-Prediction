import pandas as pd

# Your existing dataset
INPUT_FILE = "flight_model_train.csv"

# Columns required by our Flask model
columns = [
    "YEAR",
    "MONTH",
    "DAY",
    "DAY_OF_WEEK",
    "AIRLINE",
    "FLIGHT_NUMBER",
    "ORIGIN_AIRPORT",
    "DESTINATION_AIRPORT",
    "SCHEDULED_DEPARTURE",
    "SCHEDULED_TIME",
    "DISTANCE",
    "SCHEDULED_ARRIVAL"
]

print("Loading dataset...")

df = pd.read_csv(
    INPUT_FILE,
    usecols=columns,
    low_memory=False
)

print("Original rows:", len(df))

# Create a small dataset for website testing
test_df = df.sample(
    n=100,
    random_state=42
)

# Save it
test_df.to_csv(
    "flight_test.csv",
    index=False
)

print("\n✓ flight_test.csv created successfully")
print("Rows:", len(test_df))
print("\nColumns:")
print(test_df.columns.tolist())

print("\nFirst 5 flights:")
print(test_df.head())