
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


def main():
    # Load the synthetic dataset.
    script_directory = Path(__file__).resolve().parent
    csv_path = script_directory / "synthetic_metrics.csv"
    dataset = pd.read_csv(csv_path)

    # Convert reachability from Boolean values to numeric values.
    dataset["is_reachable"] = (
        dataset["is_reachable"].astype(int)
    )

    # Use four features for fault detection.
    feature_columns = [
        "cpu_usage_percent",
        "memory_percent",
        "response_time_ms",
        "is_reachable",
    ]

    X = dataset[feature_columns]
    y = dataset["fault_type"]

    # Split the dataset while preserving class proportions.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Build the preprocessing and classification pipeline.
    model_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=100,
                    random_state=42,
                ),
            ),
        ]
    )

    model_pipeline.fit(X_train, y_train)

    print("Model training completed.")

    # Evaluate the model.
    y_predicted = model_pipeline.predict(X_test)

    accuracy = accuracy_score(y_test, y_predicted)
    precision = precision_score(
        y_test,
        y_predicted,
        average="weighted",
        zero_division=0,
    )
    recall = recall_score(
        y_test,
        y_predicted,
        average="weighted",
        zero_division=0,
    )
    f1 = f1_score(
        y_test,
        y_predicted,
        average="weighted",
        zero_division=0,
    )

    print("\nAccuracy: {:.4f}".format(accuracy))
    print("Weighted precision: {:.4f}".format(precision))
    print("Weighted recall: {:.4f}".format(recall))
    print("Weighted F1-score: {:.4f}".format(f1))

    class_labels = sorted(y.unique())

    print("\nClassification report:")
    print(
        classification_report(
            y_test,
            y_predicted,
            labels=class_labels,
            target_names=class_labels,
            zero_division=0,
        )
    )

    matrix = confusion_matrix(
        y_test,
        y_predicted,
        labels=class_labels,
    )

    confusion_table = pd.DataFrame(
        matrix,
        index=pd.Index(class_labels, name="Actual"),
        columns=pd.Index(class_labels, name="Predicted"),
    )

    print("Confusion matrix:")
    print(confusion_table)


if __name__ == "__main__":
    main()
