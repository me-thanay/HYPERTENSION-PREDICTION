"""
Activity 1.2: Data Preparation
Hypertension Prediction – load, explore, clean, and save patient_data.csv.
Run with Anaconda: python data_preparation.py
"""

import os
import pandas as pd
import numpy as np

# Paths (run from project root)
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(PROJECT_ROOT, "datasets", "patient_data.csv")
OUTPUT_PATH = os.path.join(PROJECT_ROOT, "datasets", "patient_data_cleaned.csv")

def main():
    # ---------- 1. Data loading and initial exploration ----------
    print("Data Loading and Initial Exploration:")
    print("-" * 50)
    data = pd.read_csv(DATA_PATH)
    print(f"Shape: {data.shape[0]} rows, {data.shape[1]} columns\n")
    print("First 5 rows:")
    print(data.head())
    print()

    # ---------- 2. Handling missing values ----------
    print("Data Cleaning Steps:")
    print("1. Handling Missing Values:")
    missing = data.isnull().sum()
    print(missing)
    if missing.sum() == 0:
        print("The dataset showed no missing values after inspection.\n")
    else:
        print(f"Total missing: {missing.sum()}\n")

    # ---------- 3. Data type corrections ----------
    print("2. Data Type Corrections: Renamed column 'C' to 'Gender' for clarity")
    if "C" in data.columns:
        data.rename(columns={"C": "Gender"}, inplace=True)
    print()

    # ---------- 4. Inconsistency corrections ----------
    print("3. Inconsistency Corrections: Fixed spelling and standardized categorical values")

    # Strip whitespace from all string columns
    for col in data.select_dtypes(include=["object"]).columns:
        data[col] = data[col].str.strip()

    # Severity: fix "Sever" -> "Severe"
    if "Severity" in data.columns:
        data["Severity"] = data["Severity"].replace("Sever", "Severe")

    # Systolic: standardize "121- 130" -> "121-130", "100+" -> "100 - 110"
    if "Systolic" in data.columns:
        data["Systolic"] = data["Systolic"].replace("121- 130", "121-130")
        data["Systolic"] = data["Systolic"].replace("100+", "100 - 110")

    # Stages: fix trailing period and "HYPERTENSIVE CRISI" -> "HYPERTENSIVE CRISIS"
    if "Stages" in data.columns:
        data["Stages"] = data["Stages"].replace("HYPERTENSION (Stage-2).", "HYPERTENSION (Stage-2)")
        data["Stages"] = data["Stages"].replace("HYPERTENSIVE CRISI", "HYPERTENSIVE CRISIS")

    # Diastolic: replace "130+" with "100+" (standardize high range)
    if "Diastolic" in data.columns:
        before_130 = (data["Diastolic"] == "130+").sum()
        before_100 = (data["Diastolic"] == "100+").sum()
        print(f"  Diastolic '130+' count: {before_130}, '100+' count: {before_100}")
        data["Diastolic"] = data["Diastolic"].replace("130+", "100+")
    print()

    # ---------- 5. Duplicate removal ----------
    print("4. Duplicate Removal:")
    n_duplicates = data.duplicated().sum()
    print(f"  Duplicate records: {n_duplicates}")
    original_count = len(data)
    data.drop_duplicates(inplace=True)
    print(f"  Removed {n_duplicates} duplicate records from the original {original_count} records.")
    print(f"  Clean dataset has {len(data)} records.\n")

    # ---------- Save cleaned data ----------
    data.to_csv(OUTPUT_PATH, index=False)
    print(f"Cleaned data saved to: {OUTPUT_PATH}")
    print("\nCleaned data head:")
    print(data.head())

if __name__ == "__main__":
    main()
