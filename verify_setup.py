"""Helper script to verify the installation and basic setup."""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent
sys.path.insert(0, str(repo_root / "src"))

def check_installation():
    """Verify basic installation and configuration."""
    print("=" * 60)
    print("Ayar Labs News Monitor - Installation Check")
    print("=" * 60)

    checks_passed = 0
    checks_failed = 0

    # Check 1: Python version
    print("\n✓ Python version check...")
    if sys.version_info >= (3, 11):
        print(f"  ✓ Python {sys.version_info.major}.{sys.version_info.minor} OK")
        checks_passed += 1
    else:
        print(f"  ✗ Python 3.11+ required, found {sys.version_info.major}.{sys.version_info.minor}")
        checks_failed += 1

    # Check 2: Dependencies
    print("\n✓ Checking core dependencies...")
    required_modules = [
        "feedparser",
        "trafilatura",
        "openai",
        "google.oauth2",
        "googleapiclient",
        "yaml",
        "requests",
        "click",
    ]

    for module_name in required_modules:
        try:
            __import__(module_name)
            print(f"  ✓ {module_name}")
            checks_passed += 1
        except ImportError:
            print(f"  ✗ {module_name} - not installed")
            checks_failed += 1

    # Check 3: Configuration file
    print("\n✓ Configuration file check...")
    config_file = repo_root / "config" / "config.yaml"
    if config_file.exists():
        print(f"  ✓ config/config.yaml found")
        checks_passed += 1
    else:
        print(f"  ✗ config/config.yaml not found")
        checks_failed += 1

    # Check 4: Data directory
    print("\n✓ Data directory check...")
    data_dir = repo_root / "data"
    if data_dir.exists():
        print(f"  ✓ data/ directory exists")
        checks_passed += 1
    else:
        print(f"  ✗ data/ directory not found")
        checks_failed += 1

    # Check 5: Environment variables
    print("\n✓ Environment variables check...")
    import os
    required_secrets = {
        "OPENAI_API_KEY": "Optional for dry-run, required for full run",
        "GOOGLE_SERVICE_ACCOUNT_JSON": "Optional for dry-run, required for Google Docs update",
    }

    for secret, description in required_secrets.items():
        if os.getenv(secret):
            print(f"  ✓ {secret} is set")
            checks_passed += 1
        else:
            print(f"  ⚠ {secret} not set ({description})")

    # Summary
    print("\n" + "=" * 60)
    if checks_failed == 0:
        print(f"✓ All checks passed! ({checks_passed} checks)")
        print("\nYou can now run:")
        print("  python -m news_monitor run --dry-run")
        print("\nOr for GitHub Actions, ensure secrets are configured.")
        return 0
    else:
        print(f"✗ {checks_failed} checks failed, {checks_passed} passed")
        print("\nPlease install missing dependencies:")
        print("  pip install -r requirements.txt")
        return 1

if __name__ == "__main__":
    sys.exit(check_installation())
