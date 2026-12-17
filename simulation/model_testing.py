from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split


def main():
    # Find the saved pipeline and dataset beside this script.
    simulation_directory = Path(__file__).resolve().parent
    model_path = simulation_directory / "random_forest_model.joblib"
    csv_path = simulation_directory / "synthetic_metrics.csv"

    # Load the dataset and select the inputs and expected fault labels.
    dataset = pd.read_csv(csv_path)
    feature_columns = [
        "cpu_usage_percent",
        "memory_percent",
        "response_time_ms",
    ]
    X = dataset[feature_columns]
    y = dataset["fault_type"]

    # Recreate the same reproducible, stratified test split used previously.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Load the fitted pipeline; do not fit or train it again.
    trained_pipeline = joblib.load(model_path)

    # Use the saved pipeline to predict fault types for the test features.
    y_predicted = trained_pipeline.predict(X_test)

    results = pd.DataFrame(
        {
            "actual_fault_type": y_test,
            "predicted_fault_type": y_predicted,
        },
        index=y_test.index,
    )
    accuracy = accuracy_score(y_test, y_predicted)
    correct_predictions = int((y_test.to_numpy() == y_predicted).sum())
    total_test_records = len(y_test)
    incorrect_predictions = total_test_records - correct_predictions

    print("Actual and predicted fault types:")
    print(results.to_string())

    print("\nAccuracy: {:.4f}".format(accuracy))
    print("Total test records: {}".format(total_test_records))
    print("Correct predictions: {}".format(correct_predictions))
    print("Incorrect predictions: {}".format(incorrect_predictions))


if __name__ == "__main__":
    main()
