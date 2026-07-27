import pandas as pd
from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


class SaveCSVInput(BaseModel):
    """Input model for SaveCSV node"""

    data: pd.DataFrame = Field(..., description="DataFrame to save")
    file_path: str = Field(..., description="Path where to save the CSV file")
    encoding: str = Field(default="utf-8", description="File encoding")
    sep: str = Field(default=",", description="Delimiter to use")
    index: bool = Field(default=False, description="Whether to write row names (index)")

    model_config = {"arbitrary_types_allowed": True}


class SaveCSVOutput(BaseModel):
    """Output model for SaveCSV node"""

    success: bool = Field(..., description="Whether the save operation was successful")
    file_path: str = Field(..., description="Path where the file was saved")

    model_config = {"arbitrary_types_allowed": True}


@work_node(name="save_csv", group="01-基础工具", type="data_output", box_color="green")
class SaveCSVNode(BaseWorkNode):
    """Node for saving pandas DataFrame to CSV files"""

    @classmethod
    def input_model(cls) -> type[BaseModel]:
        return SaveCSVInput

    @classmethod
    def output_model(cls) -> type[BaseModel]:
        return SaveCSVOutput

    def run(self, input: SaveCSVInput) -> SaveCSVOutput:
        input.data.to_csv(input.file_path, encoding=input.encoding, sep=input.sep, index=input.index)
        return SaveCSVOutput(success=True, file_path=input.file_path)
