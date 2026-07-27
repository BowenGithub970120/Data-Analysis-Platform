from typing import Any

from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


@ui(
    element1={"input_type": "None"},
    element2={"input_type": "None"},
    element3={"input_type": "None"},
    element4={"input_type": "None"},
    element5={"input_type": "None"},
    element6={"input_type": "None"},
    element7={"input_type": "None"},
    element8={"input_type": "None"},
    element9={"input_type": "None"},
    element10={"input_type": "None"},
)
class MergeToListInputModel(BaseModel):
    element1: Any = None
    element2: Any = Field(default=None)
    element3: Any = Field(default=None)
    element4: Any = Field(default=None)
    element5: Any = Field(default=None)
    element6: Any = Field(default=None)
    element7: Any = Field(default=None)
    element8: Any = Field(default=None)
    element9: Any = Field(default=None)
    element10: Any = Field(default=None)


class MergeToListOutputModel(BaseModel):
    result: list


@work_node(name="多元素合并列表", group="01-基础工具", type="general", box_color="green")
class MergeToList(BaseWorkNode):
    """将多个元素合并成一个 python list 类型"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MergeToListInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MergeToListOutputModel

    def run(self, input: MergeToListInputModel) -> BaseModel:
        result = []
        for i in range(1, 11):
            element = getattr(input, f"element{i}")
            if element is not None:
                result.append(element)
        return MergeToListOutputModel(result=result)
