from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


def main():
    # Load the synthetic dataset located beside this script.
    script_directory = Path(__file__).resolve().parent
    csv_path = script_directory / "synthetic_metrics.csv"
    dataset = pd.read_csv(csv_path)

    # Select the same metric features and target used for model training.
    feature_columns = [
        "cpu_usage_percent",
        "memory_percent",
        "response_time_ms",
    ]
    X = dataset[feature_columns]
    y = dataset["fault_type"]

    # Use a reproducible, stratified 80:20 train-test split.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Impute missing metrics and train the same random forest configuration.
    model_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(n_estimators=100, random_state=42),
            ),
        ]
    )
    model_pipeline.fit(X_train, y_train)
    y_predicted = model_pipeline.predict(X_test)
    print("Model training and test prediction completed.")

    # Show each input feature's importance, ordered from largest to smallest.
    classifier = model_pipeline.named_steps["classifier"]
    feature_importances = pd.DataFrame(
        {
            "feature": feature_columns,
            "importance": classifier.feature_importances_,
        }
    ).sort_values("importance", ascending=False)
    print("\nFeature importance (highest to lowest):")
    print(feature_importances.to_string(index=False))

    # Keep only test rows where the predicted category differs from the actual.
    incorrect_records = X_test.copy()
    incorrect_records["actual_fault_type"] = y_test
    incorrect_records["predicted_fault_type"] = y_predicted
    incorrect_records = incorrect_records.loc[
        incorrect_records["actual_fault_type"]
        != incorrect_records["predicted_fault_type"]
    ]

    print("\nIncorrectly classified test records:")
    if incorrect_records.empty:
        print("No incorrect predictions.")
    else:
        display_columns = [
            "actual_fault_type",
            "predicted_fault_type",
            "cpu_usage_percent",
            "memory_percent",
            "response_time_ms",
        ]
        print(incorrect_records[display_columns].to_string())

    print("\nTotal incorrect predictions: {}".format(len(incorrect_records)))


if __name__ == "__main__":
    main()
