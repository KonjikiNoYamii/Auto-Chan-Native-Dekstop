#!/usr/bin/env python3
"""
Silica Assistant Desktop - Main Entry Point

A desktop port of the Silica Assistant Android app.
Provides a CLI-based interface for testing the command pipeline.
Supports: WAKE WORD, COMMAND NORMALIZATION, ACTION MAPPING & EXECUTION.
"""

#!/usr/bin/env python3
"""
Silica Assistant Desktop - Main Entry Point

Desktop port of Silica Assistant Android app with PySide6 GUI.
Run: python -m silica_assistant
"""

import sys
import logging
import os

# Ensure we're in the right directory
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("silica")


def main():
    # Use PySide6 GUI by default
    use_gui = "--cli" not in sys.argv

    if use_gui:
        try:
            from PySide6.QtWidgets import QApplication
            from silica_assistant.ui.main_window import MainWindow

            app = QApplication(sys.argv)
            app.setApplicationName("Silica Assistant")
            app.setOrganizationName("Silica")

            window = MainWindow()
            window.show()

            sys.exit(app.exec())
        except ImportError as e:
            logger.warning(f"PySide6 not available ({e}), falling back to CLI mode")
            _run_cli()
        except Exception as e:
            logger.exception(f"GUI error: {e}")
            _run_cli()
    else:
        _run_cli()


def _run_cli():
    """Fallback CLI mode."""
    from silica_assistant.core.overlay.overlay_event_bus import OverlayEventBus
    from silica_assistant.core.llm.mood_manager import MoodManager
    from silica_assistant.overlay.game_mode_manager import GameModeManager
    from silica_assistant.overlay.waifu_state_manager import WaifuStateManager
    from silica_assistant.overlay.waifu_expression_controller import WaifuExpressionController
    from silica_assistant.core.command_manager import CommandManager
    from silica_assistant.core.config.assistant_config import AssistantConfig
    from silica_assistant.core.command_history_manager import CommandHistoryManager

    event_bus = OverlayEventBus()
    mood_manager = MoodManager()
    game_mode_manager = GameModeManager()
    waifu_state = WaifuStateManager()
    waifu_expressions = WaifuExpressionController()
    command_history = CommandHistoryManager()
    config = AssistantConfig.to_dict()

    command_manager = CommandManager(
        event_bus=event_bus,
        mood_manager=mood_manager,
        config=config,
        game_mode_manager=game_mode_manager,
    )

    print("=" * 60)
    print("  Silica Assistant Desktop - CLI Mode (^-^)")
    print("  Run without --cli for GUI mode")
    print("=" * 60)

    running = True
    while running:
        try:
            user_input = input("You> ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "keluar"):
                print("  Yami: Sampai jumpa...")
                running = False
                break
            command_manager.execute(user_input)
        except KeyboardInterrupt:
            running = False
            break
        except Exception as e:
            logger.exception(f"Error: {e}")
            print(f"  Error: {e}")


if __name__ == "__main__":
    main()
