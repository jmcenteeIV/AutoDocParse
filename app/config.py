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


settings = Settings()
