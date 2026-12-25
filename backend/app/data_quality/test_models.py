from app.data_quality.models import (
    QualityIssue,
    ColumnQualityProfile,
    QualityMetrics,
    DataQualityReport,
)


def run_tests():
    issue = QualityIssue(
        code="MISSING_VALUES",
        title="Missing values detected",
        description="The age column contains missing values.",
        severity="warning",
        affected_columns=["age"],
        affected_rows=5,
        sample_values=[None],
        recommendation="Investigate and handle missing age values.",
    )

    assert issue.code == "MISSING_VALUES"
    assert issue.severity == "warning"
    assert issue.affected_rows == 5
    print("PASS: Quality issue model")

    profile = ColumnQualityProfile(
        column_name="age",
        detected_data_type="integer",
        total_rows=100,
        non_null_count=95,
        missing_count=5,
        missing_percentage=5.0,
        unique_count=40,
        uniqueness_percentage=40.0,
        mean=28.5,
        median=27.0,
        standard_deviation=6.2,
        null_values_detected=True,
    )

    assert profile.total_rows == 100
    assert profile.missing_count == 5
    print("PASS: Column quality profile model")

    metrics = QualityMetrics(
        total_rows=100,
        total_columns=5,
        total_cells=500,
        missing_cells=10,
        duplicate_rows=2,
        completeness_percentage=98.0,
        uniqueness_percentage=95.0,
        validity_percentage=97.0,
        overall_score=96.5,
    )

    assert metrics.total_cells == 500
    assert metrics.overall_score == 96.5
    print("PASS: Quality metrics model")

    report = DataQualityReport(
        source_file_id=3,
        representation_id="test-representation-id",
        filename="customers.csv",
        source_format="csv",
        status="completed_with_warnings",
        metrics=metrics,
        column_profiles=[profile],
        issues=[issue],
        recommendations=[
            "Investigate missing values.",
            "Review duplicate records.",
        ],
        analysis_metadata={
            "engine": "UDIP Data Quality Engine",
            "engine_version": "1.0",
        },
    )

    assert report.source_file_id == 3
    assert report.status == "completed_with_warnings"
    assert len(report.column_profiles) == 1
    assert len(report.issues) == 1
    print("PASS: Complete data quality report model")

    report_two = DataQualityReport(
        source_file_id=5,
        filename="customers.xlsx",
        source_format="excel",
    )

    assert report.report_id != report_two.report_id
    print("PASS: Unique report ID generation")

    serialized = report.model_dump(mode="json")

    assert serialized["filename"] == "customers.csv"
    assert serialized["metrics"]["overall_score"] == 96.5
    assert serialized["column_profiles"][0]["column_name"] == "age"
    print("PASS: JSON serialization")

    try:
        QualityMetrics(overall_score=120)
        raise AssertionError("Invalid score was accepted.")
    except ValueError:
        print("PASS: Invalid quality score validation")

    try:
        QualityIssue(
            code="TEST",
            title="Test",
            description="Test issue",
            severity="unknown",
            recommendation="Test recommendation",
        )
        raise AssertionError("Invalid severity was accepted.")
    except ValueError:
        print("PASS: Invalid severity validation")

    print("\nALL UDIP DATA QUALITY MODEL TESTS PASSED")


if __name__ == "__main__":
    run_tests()
