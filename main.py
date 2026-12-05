
"""
PyCMinor-QBE Compiler IDE
-------------------------
Main application entry point.

Run:
    python main.py
"""

import sys
import traceback


def main():
    """Launch the PyCMinor-QBE IDE."""

    try:
        from gui.app import main as launch_ide

    except ImportError as error:
        print("ERROR: Unable to import the IDE.")
        print(f"Details: {error}")
        print("\nCheck the following:")
        print("1. gui/app.py exists.")
        print("2. gui/__init__.py exists.")
        print("3. gui/app.py defines a main() function.")
        sys.exit(1)

    try:
        launch_ide()

    except KeyboardInterrupt:
        print("\nPyCMinor-QBE closed by user.")
        sys.exit(0)

    except Exception:
        print("\nERROR: Failed to launch PyCMinor-QBE.")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
