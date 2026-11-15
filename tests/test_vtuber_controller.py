"""Tests for the VTuber controller (wire formats + capability-gated dispatch)."""

import base64
import hashlib
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_vtuber_"))

from utils.vtuber_controller import (
    BaseBackend,
    Capabilities,
    NullBackend,
    SceneSpec,
    VNyanBackend,
    VTubeStudioBackend,
    VtuberController,
    build_vts_message,
    compute_obs_auth,
    vnyan_command,
    vts_auth_token_request,
    vts_expression_request,
    vts_hotkey_request,
    vts_inject_parameters_request,
    vts_item_list_request,
    vts_item_load_request,
    vts_item_unload_request,
    vts_model_load_request,
    vts_move_model_request,
    vts_parameter_creation_request,
)


class TestVtsWireFormat(unittest.TestCase):
    def test_build_message(self):
        message = build_vts_message("APIStateRequest")
        self.assertEqual(message["apiName"], "VTubeStudioPublicAPI")
        self.assertEqual(message["apiVersion"], "1.0")
        self.assertEqual(message["messageType"], "APIStateRequest")
        self.assertLess(len(message["requestID"]), 64)

    def test_auth_token_request(self):
        message = vts_auth_token_request("My Plugin", "Me")
        self.assertEqual(message["data"]["pluginName"], "My Plugin")
        self.assertEqual(message["data"]["pluginDeveloper"], "Me")

    def test_hotkey_request(self):
        message = vts_hotkey_request("wave")
        self.assertEqual(message["messageType"], "HotkeyTriggerRequest")
        self.assertEqual(message["data"]["hotkeyID"], "wave")

    def test_expression_request(self):
        message = vts_expression_request("smile.exp3.json", True, 0.5)
        self.assertEqual(message["data"]["expressionFile"], "smile.exp3.json")
        self.assertTrue(message["data"]["active"])
        self.assertEqual(message["data"]["fadeTime"], 0.5)

    def test_model_load_request(self):
        self.assertEqual(vts_model_load_request("id123")["data"]["modelID"], "id123")

    def test_move_model_request_omits_missing_fields(self):
        message = vts_move_model_request(rotation=10)
        self.assertIn("rotation", message["data"])
        self.assertNotIn("positionX", message["data"])
        self.assertEqual(message["data"]["valuesAreRelativeToModel"], False)


class TestObsAuth(unittest.TestCase):
    def test_matches_reference_computation(self):
        password, salt, challenge = "secret", "salt123", "challenge456"
        secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest())
        expected = base64.b64encode(hashlib.sha256(secret + challenge.encode("utf-8")).digest()).decode("utf-8")
        self.assertEqual(compute_obs_auth(password, salt, challenge), expected)

    def test_deterministic(self):
        self.assertEqual(compute_obs_auth("p", "s", "c"), compute_obs_auth("p", "s", "c"))


class TestCapabilities(unittest.TestCase):
    def test_any(self):
        self.assertFalse(Capabilities().any())
        self.assertTrue(Capabilities(hotkeys=True).any())

    def test_null_backend(self):
        self.assertTrue(NullBackend().available())
        self.assertFalse(NullBackend().capabilities().any())


class FakeBackend(BaseBackend):
    def __init__(self, name, caps, available=True, succeed=True):
        self.name = name
        self._caps = caps
        self._available = available
        self._succeed = succeed
        self.calls = []

    def available(self):
        return self._available

    def capabilities(self):
        return self._caps

    def _ok(self, action, target):
        self.calls.append((action, target))
        return self._succeed

    def trigger_hotkey(self, hotkey):
        return self._ok("hotkey", hotkey)

    def set_expression(self, name, active=True):
        return self._ok("expression", name)

    def load_model(self, model):
        return self._ok("model", model)

    def change_background(self, name):
        return self._ok("background", name)

    def set_scene(self, name):
        return self._ok("scene", name)

    def move_model(self, **kwargs):
        return self._ok("move", kwargs)

    def load_item(self, file_name, **kwargs):
        return self._ok("load_item", file_name)

    def unload_items(self, unload_all_loaded_by_plugin=True):
        return self._ok("unload_items", unload_all_loaded_by_plugin)

    def inject_parameters(self, values, mode="set"):
        return self._ok("parameters", values)


class TestItemWireFormat(unittest.TestCase):
    def test_item_list_request(self):
        message = vts_item_list_request()
        self.assertEqual(message["messageType"], "ItemListRequest")
        self.assertTrue(message["data"]["includeItemInstancesInScene"])

    def test_item_load_request(self):
        message = vts_item_load_request("companion.model3.json", position_x=-0.5, size=0.3)
        self.assertEqual(message["messageType"], "ItemLoadRequest")
        self.assertEqual(message["data"]["fileName"], "companion.model3.json")
        self.assertEqual(message["data"]["positionX"], -0.5)
        self.assertTrue(message["data"]["unloadWhenPluginDisconnects"])

    def test_item_load_order_flag(self):
        message = vts_item_load_request("x.model3.json", order_taken_ok=False)
        self.assertTrue(message["data"]["failIfOrderTaken"])

    def test_item_unload_request(self):
        message = vts_item_unload_request(instance_ids=["abc"], unload_all_loaded_by_plugin=False)
        self.assertEqual(message["messageType"], "ItemUnloadRequest")
        self.assertEqual(message["data"]["instanceIDs"], ["abc"])


class TestItemsDispatch(unittest.TestCase):
    def test_multi_avatar_loads_items(self):
        backend = FakeBackend("vts", Capabilities(items=True))
        controller = VtuberController([backend])
        self.assertTrue(controller.supports_multi_avatar())
        results = controller.multi_avatar(["cohost1.model3.json", "cohost2.model3.json"])
        self.assertEqual(len(results), 2)
        self.assertTrue(all(result.ok for result in results))
        self.assertIn(("load_item", "cohost1.model3.json"), backend.calls)

    def test_multi_avatar_unsupported(self):
        controller = VtuberController([FakeBackend("vts", Capabilities())])
        self.assertFalse(controller.supports_multi_avatar())
        result = controller.load_companion("x.model3.json")
        self.assertFalse(result.ok)

    def test_unload_companions(self):
        backend = FakeBackend("vts", Capabilities(items=True))
        result = VtuberController([backend]).unload_companions()
        self.assertTrue(result.ok)


class TestController(unittest.TestCase):
    def test_capabilities_merge(self):
        controller = VtuberController([
            FakeBackend("a", Capabilities(hotkeys=True)),
            FakeBackend("b", Capabilities(scenes=True)),
        ])
        merged = controller.capabilities()["_merged"]
        self.assertTrue(merged["hotkeys"])
        self.assertTrue(merged["scenes"])
        self.assertFalse(merged["models"])

    def test_supports(self):
        controller = VtuberController([FakeBackend("a", Capabilities(models=True))])
        self.assertTrue(controller.supports("models"))
        self.assertFalse(controller.supports("hotkeys"))

    def test_trigger_animation_dispatches(self):
        backend = FakeBackend("vts", Capabilities(hotkeys=True))
        controller = VtuberController([backend])
        result = controller.trigger_animation("wave")
        self.assertTrue(result.ok)
        self.assertEqual(result.backend, "vts")
        self.assertIn(("hotkey", "wave"), backend.calls)

    def test_no_capable_backend(self):
        controller = VtuberController([FakeBackend("vts", Capabilities())])
        result = controller.trigger_animation("wave")
        self.assertFalse(result.ok)
        self.assertEqual(result.detail, "no capable backend")

    def test_unavailable_backend_skipped(self):
        backend = FakeBackend("vts", Capabilities(hotkeys=True), available=False)
        result = VtuberController([backend]).trigger_animation("wave")
        self.assertFalse(result.ok)

    def test_background_falls_back_to_scenes(self):
        obs = FakeBackend("obs", Capabilities(scenes=True))
        controller = VtuberController([FakeBackend("vts", Capabilities()), obs])
        result = controller.switch_background("beach")
        self.assertTrue(result.ok)
        self.assertEqual(result.backend, "obs")

    def test_failed_backend_tries_next(self):
        failing = FakeBackend("vts", Capabilities(hotkeys=True), succeed=False)
        working = FakeBackend("webhook", Capabilities(hotkeys=True))
        result = VtuberController([failing, working]).trigger_animation("wave")
        self.assertTrue(result.ok)
        self.assertEqual(result.backend, "webhook")

    def test_set_scene(self):
        result = VtuberController([FakeBackend("obs", Capabilities(scenes=True))]).set_scene("Gaming")
        self.assertTrue(result.ok)

    def test_compose_scene_order_and_home(self):
        backend = FakeBackend("all", Capabilities(hotkeys=True, expressions=True, models=True,
                                                  backgrounds=True, scenes=True))
        controller = VtuberController([backend])
        home_calls = []
        controller.set_smart_home_action(lambda scene: home_calls.append(scene) or True)
        results = controller.compose_scene(SceneSpec(
            name="stream", background="beach", model="Akari", expression="smile", animation="wave",
            smart_home_scene="party",
        ))
        actions = [call[0] for call in backend.calls]
        self.assertEqual(actions, ["background", "model", "expression", "hotkey"])
        self.assertEqual(home_calls, ["party"])
        self.assertTrue(all(result.ok for result in results))

    def test_start_collab(self):
        controller = VtuberController([FakeBackend("vts", Capabilities(models=True))])
        results = controller.start_collab(["A", "B"])
        self.assertEqual(len(results), 2)
        self.assertTrue(all(result.ok for result in results))

    def test_recent_actions(self):
        controller = VtuberController([FakeBackend("vts", Capabilities(hotkeys=True))])
        controller.trigger_animation("wave")
        self.assertEqual(controller.recent_actions()[-1]["action"], "animation")

    def test_vts_backend_availability_matches_backend(self):
        from utils.ws_client import available_backend

        self.assertEqual(VTubeStudioBackend().available(), available_backend() is not None)


class TestParameterInjection(unittest.TestCase):
    def test_creation_request(self):
        message = vts_parameter_creation_request("MyParam", -1, 1, 0, "test")
        self.assertEqual(message["messageType"], "ParameterCreationRequest")
        self.assertEqual(message["data"]["parameterName"], "MyParam")
        self.assertEqual(message["data"]["explanation"], "test")

    def test_inject_set_includes_weight(self):
        message = vts_inject_parameters_request({"ParamAngleX": 5.0}, mode="set")
        self.assertEqual(message["messageType"], "InjectParameterDataRequest")
        self.assertEqual(message["data"]["mode"], "set")
        self.assertEqual(message["data"]["parameterValues"][0]["id"], "ParamAngleX")
        self.assertIn("weight", message["data"]["parameterValues"][0])

    def test_inject_add_omits_weight(self):
        message = vts_inject_parameters_request({"ParamAngleX": 5.0}, mode="add")
        self.assertNotIn("weight", message["data"]["parameterValues"][0])

    def test_controller_set_parameters(self):
        backend = FakeBackend("vts", Capabilities(parameters=True))
        controller = VtuberController([backend])
        self.assertTrue(controller.supports("parameters"))
        result = controller.set_parameters({"ParamMouthOpenY": 1.0})
        self.assertTrue(result.ok)
        self.assertIn(("parameters", {"ParamMouthOpenY": 1.0}), backend.calls)

    def test_set_parameters_no_backend(self):
        result = VtuberController([FakeBackend("vts", Capabilities())]).set_parameters({"x": 1})
        self.assertFalse(result.ok)


class TestVNyan(unittest.TestCase):
    def test_command_shape(self):
        command = vnyan_command("HappyEmotion", {"intensity": 1.0}, intensity=0.8, duration=2.0)
        self.assertEqual(command["command"], "HappyEmotion")
        self.assertEqual(command["parameters"], {"intensity": 1.0})
        self.assertEqual(command["intensity"], 0.8)
        self.assertEqual(command["duration"], 2.0)

    def test_vnyan_capabilities(self):
        caps = VNyanBackend().capabilities()
        self.assertTrue(caps.expressions)
        self.assertTrue(caps.models)

    def test_vnyan_dispatches_node_graph(self):
        backend = VNyanBackend()
        sent = []
        backend._send = lambda command, *a, **k: sent.append(command) or True  # type: ignore[assignment]
        backend.trigger_hotkey("HappyEmotion")
        self.assertIn("HappyEmotion", sent)


if __name__ == "__main__":
    unittest.main()
