import sys
import traceback


def main():
    try:
        from gui.app import main as launch_ide
    except ImportError as error:
        print("ERROR: Unable to import the IDE.")
        print(f"Details: {error}")
        sys.exit(1)

    try:
        launch_ide()
    except KeyboardInterrupt:
        print("\nApplication closed.")
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()