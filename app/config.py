from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "AutoDocParse"
    log_level: str = "info"

    max_sync_size_mb: int = 10
    max_sync_pages: int = 5

    checkbox_min_px: int = 10
    checkbox_max_px: int = 60
    checkbox_aspect_tolerance: float = 0.25
    circle_min_radius: int = 6
    circle_max_radius: int = 25

    fill_ratio_threshold: float = 0.18
    text_iou_suppression: float = 0.3

    dpi: int = 300
    tesseract_lang: str = "eng"

    # /extract (VLM field extraction)
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5vl:3b"
    ollama_timeout_s: float = 120.0
    bedrock_model: str = "anthropic.claude-sonnet-4-6"
    bedrock_region: str | None = None  # env: BEDROCK_REGION; fallback enabled iff set
    extract_confidence_threshold: float = 0.6
    extract_max_pages: int = 5
    extract_dpi: int = 200
    vlm_image_max_long_edge: int = 1568


settings = Settings()
