from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    ai_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    ai_api_key: str = ""
    ai_model: str = "qwen-vl-max"
    ai_timeout: int = 120

    data_dir: Path = BASE_DIR / "data"
    browser_profile_dir: Path = BASE_DIR / "data" / "browser_profiles"
    rpa_confirm_before_submit: bool = True
    rpa_action_delay_ms: int = 800

    @property
    def mock_ai(self) -> bool:
        return not self.ai_api_key

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "lister.db"

    @property
    def screenshot_dir(self) -> Path:
        return self.data_dir / "screenshots"


settings = Settings()
for p in (settings.data_dir, settings.upload_dir, settings.screenshot_dir, settings.browser_profile_dir):
    Path(p).mkdir(parents=True, exist_ok=True)
