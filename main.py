import logging

from orchestrator import AutomationOrchestrator, load_config


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("powerbi_automation.log"),
        logging.StreamHandler(),
    ],
)


def main() -> None:
    """Main entry point."""
    config = load_config()
    orchestrator = AutomationOrchestrator(config)
    success = orchestrator.run()
    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()