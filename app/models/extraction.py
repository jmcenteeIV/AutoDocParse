from pydantic import BaseModel, Field


class NormalizedBBox(BaseModel):
    left: float = Field(..., ge=0, le=1)
    top: float = Field(..., ge=0, le=1)
    right: float = Field(..., ge=0, le=1)
    bottom: float = Field(..., ge=0, le=1)


class ExtractedField(BaseModel):
    name: str
    value: str
    page: int
    bbox: NormalizedBBox
    confidence: float = Field(..., ge=0, le=1)
    line_item_id: int = -1


class Extraction(BaseModel):
    fields: list[ExtractedField]
    overall_confidence: float
    page_count: int


class ExtractTimings(BaseModel):
    input_processing_ms: float
    ocr_ms: float = 0.0
    local_model_ms: float
    fallback_model_ms: float
    model_call_ms: float
    total_ms: float


class ExtractResult(BaseModel):
    doc_type: str = "generic"
    model_used: str
    extraction: Extraction
    ocr: None = None
    lora_used: None = None
    debug_info: dict
    timings: ExtractTimings
