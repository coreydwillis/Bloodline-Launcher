from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from launcher import adapter, fix_manager, sui_config


class FixManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game, self.source, self.data = root / "game", root / "source", root / "data"
        self.game.mkdir()
        self.source.mkdir()
        executable = b"test marker"
        (self.game / "Bloodline.exe").write_bytes(executable)
        edition = patch.object(fix_manager, "POLISH_EXE_SHA256", fix_manager.digest(executable))
        edition.start()
        self.addCleanup(edition.stop)
        self.dll = b"synthetic proxy"
        pin = patch.object(fix_manager, "SUI_DLL_SHA256", fix_manager.digest(self.dll))
        pin.start()
        self.addCleanup(pin.stop)
        self.ini = b"[MAIN]\n" + b"".join(
            name.encode() + b" = " + str(default).encode() + b"\n"
            for name, _, default in sui_config.SETTINGS.values()
        )
        (self.source / "dinput8.dll").write_bytes(self.dll)
        (self.source / "dinput8.ini").write_bytes(self.ini)

    def install_fixture(self):
        with patch.object(fix_manager, "SUI_DLL_SHA256", fix_manager.digest(self.dll)), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            fix_manager.install(self.game, self.source, self.data)

    def test_install_edit_remove(self):
        self.install_fixture()
        sui_config.update(self.game, self.data, "sui.gamma", 1.5)
        edited = (self.game / "dinput8.ini").read_bytes()
        fix_manager.uninstall(self.game, self.data)
        self.assertFalse((self.game / "dinput8.dll").exists())
        self.assertFalse((self.game / "dinput8.ini").exists())
        backups = list((self.data / "sui-config-backups").glob("*.ini"))
        self.assertIn(edited, [p.read_bytes() for p in backups])

    def test_reject_unknown_source_and_conflicts(self):
        with self.assertRaises(ValueError):
            fix_manager.install(self.game, self.source, self.data)
        target = self.game / "dinput8.dll"
        target.write_bytes(b"existing mod")
        with self.assertRaises(ValueError):
            self.install_fixture()
        self.assertEqual(target.read_bytes(), b"existing mod")

    def test_reject_unverified_game_build(self):
        (self.game / "Bloodline.exe").write_bytes(b"another edition")
        with self.assertRaisesRegex(ValueError, "build-specific"):
            self.install_fixture()
        self.assertFalse((self.game / "dinput8.dll").exists())

    def test_fix_status(self):
        self.assertEqual(fix_manager.status(self.game), "missing")
        self.install_fixture()
        self.assertEqual(fix_manager.status(self.game), "pinned")
        (self.game / "dinput8.dll").write_bytes(b"other proxy")
        self.assertEqual(fix_manager.status(self.game), "unverified")

    def portable_fixture(self):
        (self.source / "portable-build.json").write_text(json.dumps({
            "sourceCommit": fix_manager.PORTABLE_SOURCE,
            "patchSha256": fix_manager.PORTABLE_PATCH,
            "dllSha256": fix_manager.digest(self.dll),
        }), encoding="utf-8")
        with patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            fix_manager.install(self.game, self.source, self.data, portable=True)

    def test_portable_install_and_remove(self):
        self.portable_fixture()
        self.assertEqual(fix_manager.status(self.game, self.data), "portable")
        self.assertEqual((self.game / "Bloodline.ini").read_bytes(),
                         fix_manager.portable_path_config(self.game.resolve()))
        fix_manager.uninstall(self.game, self.data)
        self.assertFalse((self.game / "Bloodline.ini").exists())
        self.assertFalse((self.game / "dinput8.dll").exists())

    def test_previous_portable_patch_record_remains_removable(self):
        self.portable_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["patchSha256"] = "6f0142a9f3b3929812f0f4346fe7120d0e1e77caf22b95cdf9b3fc9a4a86b774"
        fix_manager.write_record(record, metadata)
        self.assertEqual(fix_manager.status(self.game, self.data), "portable")
        fix_manager.uninstall(self.game, self.data)

    def test_managed_legacy_portable_proxy_upgrades_and_preserves_configuration(self):
        self.portable_fixture()
        ini_path = self.game / "dinput8.ini"
        ini_path.write_bytes(ini_path.read_bytes() + b"\n; keep user edits\n")
        path_ini = self.game / "Bloodline.ini"
        path_bytes = path_ini.read_bytes()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["patchSha256"] = "6f0142a9f3b3929812f0f4346fe7120d0e1e77caf22b95cdf9b3fc9a4a86b774"
        fix_manager.write_record(record, metadata)
        updated_dll = b"synthetic corrected proxy"
        (self.source / "dinput8.dll").write_bytes(updated_dll)
        (self.source / "portable-build.json").write_text(json.dumps({
            "sourceCommit": fix_manager.PORTABLE_SOURCE,
            "patchSha256": fix_manager.PORTABLE_PATCH,
            "dllSha256": fix_manager.digest(updated_dll),
        }), encoding="utf-8")
        with patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            self.assertTrue(fix_manager.upgrade_portable(self.game, self.source, self.data))
        self.assertEqual((self.game / "dinput8.dll").read_bytes(), updated_dll)
        self.assertEqual(ini_path.read_bytes(), b"[MAIN]\n" + b"".join(
            name.encode() + b" = " + str(default).encode() + b"\n"
            for name, _, default in sui_config.SETTINGS.values()) + b"\n; keep user edits\n")
        self.assertEqual(path_ini.read_bytes(), path_bytes)
        self.assertEqual(fix_manager.status(self.game, self.data), "portable")
        self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["patchSha256"], fix_manager.PORTABLE_PATCH)

    def test_launch_plan_upgrades_legacy_portable_proxy_before_launch(self):
        self.portable_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["patchSha256"] = "6f0142a9f3b3929812f0f4346fe7120d0e1e77caf22b95cdf9b3fc9a4a86b774"
        fix_manager.write_record(record, metadata)
        updated_dll = b"synthetic corrected proxy"
        (self.source / "dinput8.dll").write_bytes(updated_dll)
        (self.source / "portable-build.json").write_text(json.dumps({
            "sourceCommit": fix_manager.PORTABLE_SOURCE,
            "patchSha256": fix_manager.PORTABLE_PATCH,
            "dllSha256": fix_manager.digest(updated_dll),
        }), encoding="utf-8")
        with patch.object(adapter, "bundled_portable_source", return_value=str(self.source)), \
             patch.object(adapter.game_process, "is_running", return_value=False), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            result = adapter.handle("build_launch_plan", {
                "protocolVersion": 1, "hook": "build_launch_plan", "platform": "windows",
                "gameDir": str(self.game), "dataDir": str(self.data)})
        self.assertTrue(result["ok"])
        self.assertEqual((self.game / "dinput8.dll").read_bytes(), updated_dll)

    def test_launch_plan_adopts_exact_bundled_portable_files_with_fresh_data(self):
        self.portable_fixture()
        config = self.game / "dinput8.ini"
        config.write_bytes(config.read_bytes().replace(
            b"FixCameraRotationSpeed = 1", b"FixCameraRotationSpeed = 0"))
        self.assertFalse(sui_config.load(self.game)[2]["sui.fix_mouse"])
        fix_manager.record_path(self.game, self.data).unlink()
        (self.data / "managed-fixes").rmdir()
        with patch.object(adapter, "bundled_portable_source", return_value=str(self.source)), \
             patch.object(adapter.game_process, "is_running", return_value=False), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)), \
             patch.object(fix_manager, "SUI_DLL_SHA256", "0" * 64):
            result = adapter.handle("build_launch_plan", {
                "protocolVersion": 1, "hook": "build_launch_plan", "platform": "windows",
                "gameDir": str(self.game), "dataDir": str(self.data)})
            self.assertEqual(fix_manager.status(self.game, self.data), "portable")
            self.assertFalse(sui_config.load(self.game)[2]["sui.fix_mouse"])
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["preflightWarnings"], [])

    def test_adoption_preserves_record_created_by_another_process(self):
        self.portable_fixture()
        record = fix_manager.record_path(self.game, self.data)
        record.unlink()
        def concurrent_create(path, data):
            path.write_bytes(b"another process owns this record")
            raise FileExistsError()
        with patch.object(fix_manager, "create_file", side_effect=concurrent_create), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            self.assertFalse(fix_manager.adopt_exact_portable(self.game, self.source, self.data))
        self.assertEqual(record.read_bytes(), b"another process owns this record")

    def test_launch_plan_does_not_adopt_modified_unverified_proxy(self):
        self.portable_fixture()
        fix_manager.record_path(self.game, self.data).unlink()
        proxy = self.game / "dinput8.dll"
        proxy.write_bytes(b"changed or unknown proxy")
        with patch.object(adapter, "bundled_portable_source", return_value=str(self.source)), \
             patch.object(adapter.game_process, "is_running", return_value=False), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            result = adapter.handle("build_launch_plan", {
                "protocolVersion": 1, "hook": "build_launch_plan", "platform": "windows",
                "gameDir": str(self.game), "dataDir": str(self.data)})
        self.assertTrue(result["ok"])
        self.assertTrue(any("could not be verified" in item
                            for item in result["result"]["preflightWarnings"]))
        self.assertFalse(fix_manager.record_path(self.game, self.data).exists())
        self.assertEqual(proxy.read_bytes(), b"changed or unknown proxy")

    def test_apply_all_mode_and_individual_fixes_stay_in_sync(self):
        self.portable_fixture()
        request = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        def change(key, value):
            return adapter.handle("on_setting_changed", dict(request, hook="on_setting_changed",
                payload={"settingKey": key, "value": value}))
        with patch.object(adapter, "bundled_portable_source", return_value=str(self.source)), \
             patch.object(adapter.game_process, "is_running", return_value=False):
            self.assertTrue(adapter.apply_all_fixes(request))
            self.assertFalse(change("sui.cache", False)["ok"])
            self.assertTrue(change("sui.apply_all", False)["ok"])
            self.assertTrue(change("sui.cache", False)["ok"])
            self.assertFalse(adapter.apply_all_fixes(request))
            self.assertFalse(sui_config.load(self.game)[2]["sui.cache"])
            self.assertTrue(change("sui.apply_all", True)["ok"])
            values = sui_config.load(self.game)[2]
            self.assertTrue(all(values[key] for key in adapter.OPTIONAL_COMPATIBILITY_FIXES))
            self.assertTrue(values["sui.fix_paths"])
            self.assertTrue(adapter.apply_all_fixes(request))
            sui_config.update(self.game, self.data, "sui.cache", False)
            plan = adapter.handle("build_launch_plan", dict(request, hook="build_launch_plan", platform="windows"))
            self.assertTrue(plan["ok"])
            self.assertTrue(sui_config.load(self.game)[2]["sui.cache"])

    def test_disabled_layer_shows_fixes_off_and_restores_manual_selection(self):
        self.portable_fixture()
        request = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        def change(key, value):
            return adapter.handle("on_setting_changed", dict(request, hook="on_setting_changed",
                payload={"settingKey": key, "value": value}))
        def read():
            return adapter.handle("read_settings", dict(request, hook="read_settings",
                payload={"settingKeys": ["sui.enabled", "sui.apply_all", "sui.cache", "sui.fix_mouse"]}))["result"]["settings"]
        with patch.object(adapter, "bundled_portable_source", return_value=str(self.source)), \
             patch.object(adapter.game_process, "is_running", return_value=False), \
             patch.object(fix_manager, "SUI_INI_SHA256", fix_manager.digest(self.ini)):
            self.assertTrue(change("sui.apply_all", False)["ok"])
            self.assertTrue(change("sui.cache", False)["ok"])
            self.assertTrue(change("sui.enabled", False)["ok"])
            self.assertFalse(read()["sui.fix_mouse"])
            self.assertFalse(read()["sui.cache"])
            self.assertTrue(change("sui.enabled", True)["ok"])
            self.assertTrue(read()["sui.fix_mouse"])
            self.assertFalse(read()["sui.cache"])
            self.assertFalse(read()["sui.apply_all"])

    def test_portable_hook_options_persist_and_apply_all_restores_them(self):
        self.portable_fixture()
        base = {"protocolVersion": 1, "gameDir": str(self.game), "dataDir": str(self.data)}
        def change(key, value):
            return adapter.handle("on_setting_changed", dict(base, hook="on_setting_changed",
                payload={"settingKey": key, "value": value}))
        with patch.object(adapter.game_process, "is_running", return_value=False):
            self.assertTrue(change("sui.apply_all", False)["ok"])
            for key in sui_config.PORTABLE_OPTIONS:
                self.assertTrue(change(key, False)["ok"])
            values = sui_config.load(self.game)[2]
            self.assertTrue(all(not values[key] for key in sui_config.PORTABLE_OPTIONS))
            self.assertTrue(change("sui.apply_all", True)["ok"])
            values = sui_config.load(self.game)[2]
            self.assertTrue(all(values[key] for key in sui_config.PORTABLE_OPTIONS))

    def test_existing_individual_settings_default_to_manual_mode(self):
        self.portable_fixture()
        sui_config.update(self.game, self.data, "sui.fix_mouse", False)
        request = {"gameDir": str(self.game), "dataDir": str(self.data)}
        self.assertFalse(adapter.apply_all_fixes(request))
        self.assertFalse(sui_config.load(self.game)[2]["sui.fix_mouse"])

    def test_portable_changed_path_config_is_preserved(self):
        self.portable_fixture()
        path = self.game / "Bloodline.ini"
        path.write_bytes(b"user changes")
        self.assertEqual(fix_manager.status(self.game, self.data), "unverified")
        with self.assertRaisesRegex(ValueError, "changed"):
            fix_manager.uninstall(self.game, self.data)
        self.assertEqual(path.read_bytes(), b"user changes")
        self.assertTrue((self.game / "dinput8.dll").exists())

    def test_portable_rejects_unverified_manifest(self):
        (self.source / "portable-build.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "manifest"):
            fix_manager.install(self.game, self.source, self.data, portable=True)
        self.assertFalse((self.game / "dinput8.dll").exists())

    def test_portable_preserves_existing_path_config(self):
        path = self.game / "Bloodline.ini"
        path.write_bytes(b"existing")
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.portable_fixture()
        self.assertEqual(path.read_bytes(), b"existing")

    def test_portable_folder_creation_is_optional_with_path_routing_preserved(self):
        self.portable_fixture()
        request = {"protocolVersion": 1, "hook": "on_setting_changed",
                   "gameDir": str(self.game), "dataDir": str(self.data),
                   "payload": {"settingKey": "sui.fix_paths", "value": False}}
        adapter.save_apply_all_fixes(request, False)
        result = adapter.handle("on_setting_changed", request)
        self.assertTrue(result["ok"])
        self.assertFalse(sui_config.load(self.game)[2]["sui.fix_paths"])
        self.assertTrue((self.game / "Bloodline.ini").is_file())
        request.update(hook="build_launch_plan", platform="windows")
        result = adapter.handle("build_launch_plan", request)
        self.assertFalse(result["result"]["preflightWarnings"])

    def test_crlf_checkout_is_accepted(self):
        (self.source / "dinput8.ini").write_bytes(self.ini.replace(b"\n", b"\r\n"))
        self.install_fixture()
        self.assertIn(b"\r\n", (self.game / "dinput8.ini").read_bytes())

    def test_changed_proxy_is_never_removed(self):
        self.install_fixture()
        target = self.game / "dinput8.dll"
        target.write_bytes(b"changed mod")
        with self.assertRaises(ValueError):
            fix_manager.uninstall(self.game, self.data)
        self.assertEqual(target.read_bytes(), b"changed mod")
        self.assertTrue((self.game / "dinput8.ini").exists())

    def test_interrupted_install_can_be_recovered(self):
        self.install_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["state"] = "installing"
        fix_manager.write_record(record, metadata)
        (self.game / "dinput8.ini").unlink()
        fix_manager.recover(self.game, self.data)
        self.assertFalse((self.game / "dinput8.dll").exists())
        self.assertFalse(record.exists())

    def test_recovery_preserves_changed_files(self):
        self.install_fixture()
        record = fix_manager.record_path(self.game, self.data)
        metadata = json.loads(record.read_text(encoding="utf-8"))
        metadata["state"] = "installing"
        fix_manager.write_record(record, metadata)
        (self.game / "dinput8.ini").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            fix_manager.recover(self.game, self.data)
        self.assertTrue((self.game / "dinput8.dll").exists())
        self.assertEqual((self.game / "dinput8.ini").read_bytes(), b"unexpected")


if __name__ == "__main__":
    unittest.main()
