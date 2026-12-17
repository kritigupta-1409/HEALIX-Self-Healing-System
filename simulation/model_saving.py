
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


def main():
    # Locate the dataset and model output.
    simulation_directory = Path(__file__).resolve().parent
    csv_path = simulation_directory / "synthetic_metrics.csv"
    model_path = simulation_directory / "random_forest_model.joblib"

    dataset = pd.read_csv(csv_path)

    # Convert Boolean reachability into numeric values.
    dataset["is_reachable"] = (
        dataset["is_reachable"].astype(int)
    )

    # Use the same four features as model_training.py.
    feature_columns = [
        "cpu_usage_percent",
        "memory_percent",
        "response_time_ms",
        "is_reachable",
    ]

    X = dataset[feature_columns]
    y = dataset["fault_type"]

    # Create reproducible training and testing sets.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Build the complete ML pipeline.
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

    # Train using the training data.
    model_pipeline.fit(X_train, y_train)

    # Save the trained pipeline.
    joblib.dump(model_pipeline, model_path)

    print("Trained pipeline saved to: {}".format(model_path))

    if model_path.is_file():
        print("Model file exists: {}".format(model_path))
    else:
        print("Model file was not found after saving: {}".format(model_path))


if __name__ == "__main__":
    main()
