import logging
from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000


class VaultConfig(BaseModel):
    path: Path
    attachment_path: Path | None = None
    enable_wikilinks: bool = True
    enable_frontmatter: bool = True


class SearchConfig(BaseModel):
    enabled: bool = True
    max_results: int = 100


class ObsidianSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OBSIDIAN_",
        env_nested_delimiter="__",
        env_file=".env",
        extra="ignore",
    )

    logging: LoggingConfig = LoggingConfig()
    server: ServerConfig = ServerConfig()
    vault: VaultConfig
    search: SearchConfig = SearchConfig()


settings = ObsidianSettings()


def configure_logging() -> logging.Logger:
    """Configure the root logging handler and return the package logger.

    Applies the log level and format from `settings.logging` to the root
    handler via `logging.basicConfig`, then retrieves (or creates) the
    `obsidian_mcp` named logger and emits an initialization message.

    Returns:
        logging.Logger: The `obsidian_mcp` logger instance, ready for use
            throughout the package.
    """
    logging.basicConfig(
        level=settings.logging.level,
        format=settings.logging.format,
    )

    logger = logging.getLogger("obsidian_mcp")
    logger.info("Logger initialized")
    return logger


logger = configure_logging()
