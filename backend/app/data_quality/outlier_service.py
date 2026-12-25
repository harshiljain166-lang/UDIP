from app.data_quality.outlier_detection import (
    detect_outliers,
    detect_dataframe_outliers,
)


def analyze_column_outliers(
    series,
    method="iqr",
    threshold=1.5,
    z_threshold=3.0,
    sample_limit=10,
):
    return detect_outliers(
        series=series,
        method=method,
        threshold=threshold,
        z_threshold=z_threshold,
        sample_limit=sample_limit,
    )


def analyze_dataframe_outliers(
    dataframe,
    method="iqr",
    threshold=1.5,
    z_threshold=3.0,
    columns=None,
    sample_limit=10,
):
    return detect_dataframe_outliers(
        dataframe=dataframe,
        method=method,
        threshold=threshold,
        z_threshold=z_threshold,
        columns=columns,
        sample_limit=sample_limit,
    )
