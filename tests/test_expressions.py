import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from silica_assistant.overlay.waifu_state import WaifuState
from silica_assistant.overlay.waifu_state_manager import WaifuStateManager
from silica_assistant.overlay.waifu_expression_controller import (
    WaifuExpressionController, STATE_IMAGE_MAP, STATE_BUBBLE_TEXT
)


class TestWaifuState:
    def test_relax_exists(self):
        assert WaifuState.RELAX.value == "relax"

    def test_talk_exists(self):
        assert WaifuState.TALK.value == "talk"

    def test_listen_exists(self):
        assert WaifuState.LISTEN.value == "listen"

    def test_happy_exists(self):
        assert WaifuState.HAPPY.value == "happy"

    def test_angry_exists(self):
        assert WaifuState.ANGRY.value == "angry"

    def test_blush_exists(self):
        assert WaifuState.BLUSH.value == "blush"

    def test_sad_exists(self):
        assert WaifuState.SAD.value == "sad"

    def test_surprise_exists(self):
        assert WaifuState.SURPRISE.value == "surprise"

    def test_smile_exists(self):
        assert WaifuState.SMILE.value == "smile"

    def test_game_not_exists(self):
        with pytest.raises(ValueError):
            WaifuState("game")

    def test_all_states_unique(self):
        values = [s.value for s in WaifuState]
        assert len(values) == len(set(values))


class TestWaifuStateManager:
    def test_initial_relax(self):
        mgr = WaifuStateManager()
        assert mgr.current_state == WaifuState.RELAX

    def test_set_happy(self):
        mgr = WaifuStateManager()
        mgr.set_happy()
        assert mgr.current_state == WaifuState.HAPPY

    def test_set_angry(self):
        mgr = WaifuStateManager()
        mgr.set_angry()
        assert mgr.current_state == WaifuState.ANGRY

    def test_set_blush(self):
        mgr = WaifuStateManager()
        mgr.set_blush()
        assert mgr.current_state == WaifuState.BLUSH

    def test_set_sad(self):
        mgr = WaifuStateManager()
        mgr.set_sad()
        assert mgr.current_state == WaifuState.SAD

    def test_set_surprise(self):
        mgr = WaifuStateManager()
        mgr.set_surprise()
        assert mgr.current_state == WaifuState.SURPRISE

    def test_set_smile(self):
        mgr = WaifuStateManager()
        mgr.set_smile()
        assert mgr.current_state == WaifuState.SMILE

    def test_set_relax(self):
        mgr = WaifuStateManager()
        mgr.set_happy()
        mgr.set_relax()
        assert mgr.current_state == WaifuState.RELAX

    def test_set_talk(self):
        mgr = WaifuStateManager()
        mgr.set_talk()
        assert mgr.current_state == WaifuState.TALK

    def test_set_listen(self):
        mgr = WaifuStateManager()
        mgr.set_listen()
        assert mgr.current_state == WaifuState.LISTEN

    def test_notify_listener(self):
        mgr = WaifuStateManager()
        received = []
        def listener(old, new):
            received.append((old, new))
        mgr.add_listener(listener)
        mgr.set_happy()
        assert len(received) == 1
        assert received[0][0] == WaifuState.RELAX
        assert received[0][1] == WaifuState.HAPPY

    def test_no_notify_same_state(self):
        mgr = WaifuStateManager()
        received = []
        mgr.add_listener(lambda o, n: received.append((o, n)))
        mgr.set_relax()
        assert len(received) == 0

    def test_reset(self):
        mgr = WaifuStateManager()
        mgr.set_happy()
        mgr.reset()
        assert mgr.current_state == WaifuState.RELAX


class TestWaifuExpressionController:
    def test_available_states(self):
        ctrl = WaifuExpressionController()
        states = ctrl.get_available_states()
        expected = {"relax", "talk", "listen", "happy", "angry", "blush", "sad", "surprise", "smile"}
        assert set(states) == expected

    def test_all_image_paths_exist(self):
        for key, path in STATE_IMAGE_MAP.items():
            assert os.path.exists(path), f"Missing image for '{key}': {path}"

    def test_all_bubble_texts_exist(self):
        for key in STATE_IMAGE_MAP:
            assert key in STATE_BUBBLE_TEXT, f"Missing bubble text for '{key}'"

    def test_bubble_texts_not_empty(self):
        for key, text in STATE_BUBBLE_TEXT.items():
            assert text and len(text) > 3, f"Empty/short bubble text for '{key}'"

    def test_state_count(self):
        assert len(STATE_IMAGE_MAP) == 9
        assert len(STATE_BUBBLE_TEXT) == 9
