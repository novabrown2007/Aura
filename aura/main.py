
"""
Aura - Local AI Assistant

Main application entry point.
"""

from aura.core.configuration import AuraConfig
from aura.services.logging_service import LoggingService


def main() -> None:
    """Initialize and start Aura."""

    config = AuraConfig.load()

    logging_service = LoggingService(config)
    logger = logging_service.initialize()

    logger.info("Starting %s...", config.app_name)
    logger.info("Environment: %s", config.environment)
    logger.info("Data directory: %s", config.data_dir)
    logger.info("Ollama endpoint: %s", config.ollama_base_url)

    print()
    print("=" * 50)
    print("                    A U R A")
    print("             Local AI Assistant")
    print("=" * 50)
    print()
    print(f"  Version: 0.1.0")
    print(f"  Environment: {config.environment}")
    print(f"  Log level: {config.log_level}")
    print()
    print("  Application infrastructure initialized.")
    print("  AI inference is not connected yet.")
    print()
    print("=" * 50)
    print()

    logger.info("Aura initialization completed.")


if __name__ == "__main__":
    main()
