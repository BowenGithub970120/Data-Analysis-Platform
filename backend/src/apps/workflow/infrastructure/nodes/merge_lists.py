from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


@ui(
    list1={"input_type": "None"},
    list2={"input_type": "None"},
    list3={"input_type": "None"},
    list4={"input_type": "None"},
    list5={"input_type": "None"},
)
class MergeListsInputModel(BaseModel):
    list1: list = Field(default_factory=list)
    list2: list = Field(default_factory=list)
    list3: list = Field(default_factory=list)
    list4: list = Field(default_factory=list)
    list5: list = Field(default_factory=list)


class MergeListsOutputModel(BaseModel):
    result: list


@work_node(name="多列表合并", group="01-基础工具", type="general", box_color="green")
class MergeLists(BaseWorkNode):
    """将多个 list 合并成一个 python list 类型"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MergeListsInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MergeListsOutputModel

    def run(self, input: MergeListsInputModel) -> BaseModel:
        result = [
            *input.list1,
            *input.list2,
            *input.list3,
            *input.list4,
            *input.list5,
        ]
        return MergeListsOutputModel(result=result)
