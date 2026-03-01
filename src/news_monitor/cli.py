"""Command-line interface for news monitor."""

import click
import logging
import sys
from .config import load_config
from .pipeline import NewsMonitorPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


@click.group()
def cli():
    """Ayar Labs & CPO News Monitor."""
    pass


@cli.command()
@click.option("--config", default=None, help="Path to config.yaml")
@click.option("--dry-run", is_flag=True, help="Don't commit changes")
@click.option("--max-items", type=int, default=None, help="Max articles per source")
@click.option("--verbose", is_flag=True, help="Enable verbose logging")
def run(config, dry_run, max_items, verbose):
    """Run the news monitor pipeline."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        cfg = load_config(config)
        pipeline = NewsMonitorPipeline(cfg, dry_run=dry_run)
        success = pipeline.run(max_items=max_items)

        if not success:
            sys.exit(1)

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=verbose)
        sys.exit(1)


if __name__ == "__main__":
    cli()
