import io
import pandas as pd
import pytest
from fastapi import HTTPException
from backend.server import _PipelineRegistry
from src.preprocess import load_and_validate_data, DEFAULT_DATA_PATH
from src.scoring import run_full_pipeline

@pytest.mark.parametrize("column,value", [
    ("Attrition", None), ("YearsAtCompany", -1), ("EmployeeID", 2)
])
def test_invalid_records(column, value):
    data = pd.read_csv(DEFAULT_DATA_PATH).head(10)
    data["EmployeeID"] = range(1,11)
    data.loc[0,column] = value
    with pytest.raises(ValueError, match=column if column != "YearsAtCompany" else "nonnegative"):
        load_and_validate_data(io.BytesIO(data.to_csv(index=False).encode()))

def test_unknown_dataset_never_returns_default():
    with pytest.raises(HTTPException) as err:
        _PipelineRegistry().load("Unknown upload")
    assert err.value.status_code == 404

def test_upload_cannot_shadow_local():
    with pytest.raises(ValueError, match="already in use"):
        _PipelineRegistry().register_upload(DEFAULT_DATA_PATH.name, b"test")

@pytest.mark.parametrize("mode", ["no outcomes", "no ratings", "missing career"])
def test_missing_evidence(mode):
    data = pd.read_csv(DEFAULT_DATA_PATH).head(60)
    if mode == "no outcomes":
        data["Attrition"] = 0
    elif mode == "no ratings":
        data = data.drop(columns=["JobSatisfaction","JobInvolvement","WorkLifeBalance"])
    else:
        data = data.drop(columns=["TrainingTimesLastYear"])
    df,_ = run_full_pipeline(io.BytesIO(data.to_csv(index=False).encode()))
    assert not df.RetentionEligible.any()
    assert df.loc[df.Attrition.eq(0),"RetentionStatus"].eq("Insufficient evidence").all()
