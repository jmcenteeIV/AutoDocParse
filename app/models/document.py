from typing import Union, Literal
from pydantic import BaseModel, Field


class BBox(BaseModel):
    x: int
    y: int
    w: int
    h: int


class TextBlock(BaseModel):
    type: Literal["text"] = Field(default="text")
    bbox: list[int] = Field(..., description="[x, y, w, h]")
    content: str
    confidence: float = Field(..., ge=0, le=100)
    language: str = "eng"
    lines: list["TextLine"] | None = None


class TextLine(BaseModel):
    bbox: list[int] = Field(..., description="[x, y, w, h]")
    content: str
    confidence: float = Field(..., ge=0, le=100)


class CheckboxBlock(BaseModel):
    type: Literal["checkbox"] = Field(default="checkbox")
    bbox: list[int] = Field(..., description="[x, y, w, h]")
    checked: bool
    fill_ratio: float = Field(..., ge=0, le=1, description="Proportion of dark pixels inside box")
    confidence: float = Field(..., ge=0, le=1, description="Detector confidence")


class CircleBlock(BaseModel):
    type: Literal["circle"] = Field(default="circle")
    bbox: list[int] = Field(..., description="[x, y, w, h] - bounding square of circle")
    center: list[int] = Field(..., description="[cx, cy]")
    radius: int
    checked: bool
    fill_ratio: float = Field(..., ge=0, le=1, description="Proportion of dark pixels inside circle")
    confidence: float = Field(..., ge=0, le=1, description="Detector confidence")


Block = Union[TextBlock, CheckboxBlock, CircleBlock]


class Page(BaseModel):
    page_number: int
    width: int
    height: int
    blocks: list[Block] = Field(default_factory=list)


class Source(BaseModel):
    filename: str
    mime_type: str
    page_count: int


class Meta(BaseModel):
    processing_ms: int
    tesseract_version: str
    pipeline_version: str = "1.0.0"


class Document(BaseModel):
    source: Source
    pages: list[Page]
    meta: Meta
