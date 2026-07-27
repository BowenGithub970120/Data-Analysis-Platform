import pandas as pd
from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


class ReadCSVInput(BaseModel):
    """Input model for ReadCSV node"""

    file_path: str = Field(..., description="Path to the CSV file")
    encoding: str = Field(default="utf-8", description="File encoding")
    sep: str = Field(default=",", description="Delimiter to use")
    header: int | None = Field(default=0, description="Row number to use as column names")

    model_config = {"arbitrary_types_allowed": True}


class ReadCSVOutput(BaseModel):
    """Output model for ReadCSV node"""

    data: pd.DataFrame = Field(..., description="DataFrame containing the CSV data")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="read_csv", group="01-基础工具", type="data_input", box_color="green")
class ReadCSVNode(BaseWorkNode):
    """Node for reading CSV files into pandas DataFrame"""

    @classmethod
    def input_model(cls) -> type[BaseModel]:
        return ReadCSVInput

    @classmethod
    def output_model(cls) -> type[BaseModel]:
        return ReadCSVOutput

    def run(self, input: ReadCSVInput) -> ReadCSVOutput:
        df = pd.read_csv(input.file_path, encoding=input.encoding, sep=input.sep, header=input.header)
        return ReadCSVOutput(data=df)
