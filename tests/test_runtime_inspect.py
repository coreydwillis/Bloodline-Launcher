import json
from pathlib import Path
import struct
import tempfile
import unittest

from launcher import adapter, runtime_inspect


def sample_pe():
    data = bytearray(0x400)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", data, 0x84, 0x14c, 1)
    struct.pack_into("<H", data, 0x94, 224)
    optional = 0x98
    struct.pack_into("<H", data, optional, 0x10b)
    struct.pack_into("<II", data, optional + 104, 0x1000, 40)
    struct.pack_into("<IIII", data, optional + 224 + 8, 0x200, 0x1000, 0x200, 0x200)
    struct.pack_into("<IIIII", data, 0x200, 1, 0, 0, 0x1050, 1)
    data[0x250:0x25d] = b"KERNEL32.dll\0"
    return data


class RuntimeInspectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game = self.root / "game"
        self.game.mkdir()
        self.exe = self.game / "Bloodline.exe"
        self.exe.write_bytes(sample_pe())

    def test_imports_and_report(self):
        self.assertEqual(runtime_inspect.imports(self.exe), (0x14c, ["KERNEL32.dll"]))
        result = adapter.handle("run_action", {
            "protocolVersion": 1, "hook": "run_action", "gameDir": str(self.game),
            "dataDir": str(self.root / "data"), "payload": {"actionId": "diagnose_game"}})
        self.assertTrue(result["ok"])
        report = next((self.root / "data/diagnostics").glob("*.json")).read_text(encoding="utf-8")
        self.assertNotIn(str(self.root), report)
        parsed = json.loads(report)
        self.assertEqual(parsed["files"]["Bloodline.exe"]["machine"], "0x14c")
        self.assertFalse(parsed["files"]["dinput8.dll"]["present"])

    def test_truncated_and_invalid_imports(self):
        for data in (b"MZ", sample_pe()[:0x220]):
            self.exe.write_bytes(data)
            with self.assertRaises(ValueError):
                runtime_inspect.imports(self.exe)
        data = sample_pe()
        struct.pack_into("<I", data, 0x20c, 0xffffffff)
        self.exe.write_bytes(data)
        with self.assertRaises(ValueError):
            runtime_inspect.imports(self.exe)
        self.assertEqual(runtime_inspect.inspect(self.game)["files"]["Bloodline.exe"]["inspection"], "unavailable")

    def test_x86_runtime_check_uses_game_and_wow64_folders(self):
        data = sample_pe()
        data[0x250:0x280] = b"VCRUNTIME140.dll\0".ljust(0x30, b"\0")
        (self.game / "dinput8.dll").write_bytes(data)
        windows = self.root / "windows"
        system = windows / "SysWOW64"
        system.mkdir(parents=True)
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), ["VCRUNTIME140.dll"])
        (system / "VCRUNTIME140.dll").write_bytes(b"fixture")
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), [])
        (system / "VCRUNTIME140.dll").unlink()
        (self.game / "VCRUNTIME140.dll").write_bytes(b"fixture")
        self.assertEqual(runtime_inspect.missing_x86_vc_runtime(self.game, windows), [])


    def test_path_and_sui_config_are_redacted(self):
        # Missing files
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"], {"present": False})
        self.assertEqual(rep["suiConfig"], {"present": False, "dllPresent": False})

        # Matching Bloodline.ini
        (self.game / "Bloodline.ini").write_bytes(
            f"[PATHS]\r\nWORK_DIR={self.game}\r\nRUN_DIR={self.game}\r\n".encode("ascii"))
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"], {
            "present": True, "valid": True,
            "WORK_DIR": "matches_game_dir", "RUN_DIR": "matches_game_dir",
        })
        self.assertNotIn(str(self.root), json.dumps(rep))

        # Mismatched WORK_DIR must still redact raw paths
        (self.game / "Bloodline.ini").write_bytes(
            f"[PATHS]\r\nWORK_DIR={self.root / 'other'}\r\nRUN_DIR={self.game}\r\n".encode("ascii"))
        rep = runtime_inspect.inspect(self.game)
        self.assertEqual(rep["pathConfig"]["WORK_DIR"], "mismatch")
        self.assertEqual(rep["pathConfig"]["RUN_DIR"], "matches_game_dir")
        self.assertNotIn(str(self.root), json.dumps(rep))

        # Missing RUN_DIR marks pathConfig invalid while preserving per-key status
        (self.game / "Bloodline.ini").write_bytes(
            f"[PATHS]\r\nWORK_DIR={self.game}\r\n".encode("ascii"))
        rep = runtime_inspect.inspect(self.game)
        self.assertFalse(rep["pathConfig"]["valid"])
        self.assertEqual(rep["pathConfig"]["RUN_DIR"], "missing")

        # Valid dinput8.ini still parses when dinput8.dll is absent
        (self.game / "dinput8.ini").write_bytes(
            ("[MAIN]\r\n"
             "Width=1920\r\nHeight=1080\r\n"
             "SuppressChangeDisplaySettings=1\r\nTryFixGarbageFolderCreation=1\r\n"
             "FixCameraRotationSpeed=0\r\nAllowAltTab=1\r\nCacheResourceLoading=1\r\n"
             "Gamma=1\r\nMouseSensitivity=1\r\n").encode("ascii"))
        rep = runtime_inspect.inspect(self.game)
        self.assertTrue(rep["suiConfig"]["present"])
        self.assertTrue(rep["suiConfig"]["valid"])
        self.assertFalse(rep["suiConfig"]["dllPresent"])
        self.assertEqual(rep["suiConfig"]["settings"]["sui.width"], 1920)

    def test_windows_crash_event_is_redacted_and_matches_game(self):
        xml = '''<Events xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><Event><System><EventRecordID>231553</EventRecordID><TimeCreated SystemTime="2027-01-02T01:02:03.000Z" /></System>
          <EventData><Data Name="AppName">Bloodline.exe</Data><Data Name="AppVersion">1.0.0.0</Data>
          <Data Name="ModuleName">dinput8.dll</Data><Data Name="ExceptionCode">0xc0000005</Data>
          <Data Name="FaultingOffset">0x00001234</Data><Data Name="ProcessId">0x8e68</Data>
          <Data Name="ProcessCreationTime">0x1dd9a81dbf238b1</Data>
          <Data Name="IntegratorReportId">3fbaa7e1-dcac-4404-a53b-9d166b4281ef</Data>
          <Data Name="AppTimeStamp">42e53653</Data><Data Name="ModuleTimeStamp">42e53653</Data>
          <Data Name="Path">C:\\Users\\Secret\\Bloodline.exe</Data></EventData></Event>
          <Event><EventData><Data Name="AppName">Other.exe</Data></EventData></Event></Events>'''
        result = runtime_inspect.parse_windows_crash_events(xml, self.game)
        self.assertEqual(result["exceptionCode"], "0xc0000005")
        self.assertEqual(result["faultingOffset"], "0x00001234")
        self.assertEqual(result["eventRecordId"], 231553)
        self.assertEqual(result["processId"], "0x8e68")
        self.assertEqual(result["processCreationTime"], "0x1dd9a81dbf238b1")
        self.assertEqual(result["integratorReportId"], "3fbaa7e1-dcac-4404-a53b-9d166b4281ef")
        self.assertEqual(result["appTimeStamp"], "42e53653")
        self.assertEqual(result["moduleTimeStamp"], "42e53653")
        self.assertNotIn(str(self.root), json.dumps(result))
        self.assertNotIn("Secret", json.dumps(result))

    def test_windows_crash_parser_accepts_wevtutil_concatenated_events_and_matches_path(self):
        other = '''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><EventData>
          <Data Name="AppName">Bloodline.exe</Data><Data Name="AppPath">C:\\Other\\Bloodline.exe</Data>
          <Data Name="ModuleName">other.dll</Data></EventData></Event>'''
        expected = str((self.game / "Bloodline.exe").resolve())
        matching = f'''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><EventRecordID>42</EventRecordID>
          <TimeCreated SystemTime="2027-01-02T01:02:03.000Z" /></System><EventData>
          <Data Name="AppName">Bloodline.exe</Data><Data Name="AppPath">{expected}</Data>
          <Data Name="ModuleName">dinput8.dll</Data><Data Name="ExceptionCode">0xc0000005</Data>
          <Data Name="FaultingOffset">0x00001234</Data></EventData></Event>'''
        result = runtime_inspect.parse_windows_crash_events(other + matching, self.game)
        self.assertTrue(result["available"])
        self.assertEqual(result["moduleName"], "dinput8.dll")
        self.assertEqual(result["exceptionCode"], "0xc0000005")

    def test_windows_crash_parser_correlates_path_free_wer_details_by_report_id(self):
        application_error = f'''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System>
          <EventID>1000</EventID><EventRecordID>231553</EventRecordID>
          <TimeCreated SystemTime="2027-01-02T01:02:03.000Z" /></System><EventData>
          <Data Name="AppName">Bloodline.exe</Data><Data Name="AppPath">{self.game / 'Bloodline.exe'}</Data>
          <Data Name="ModuleName">Bloodline.exe</Data><Data Name="ExceptionCode">c000041d</Data>
          <Data Name="FaultingOffset">00012174</Data>
          <Data Name="IntegratorReportId">3fbaa7e1-dcac-4404-a53b-9d166b4281ef</Data></EventData></Event>'''
        wer = '''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System>
          <Provider Name="Windows Error Reporting"/><EventID>1001</EventID><EventRecordID>231554</EventRecordID>
          <TimeCreated SystemTime="2027-01-02T01:02:04.000Z" /></System><EventData>
          <Data Name="EventName">APPCRASH</Data><Data Name="Bucket">-1036079447</Data>
          <Data Name="HashedBucket">119083a679b54a78cbb438ed6dc72743</Data>
          <Data Name="BucketType">1</Data><Data Name="ReportStatus">268435456</Data>
          <Data Name="ReportId">3fbaa7e1-dcac-4404-a53b-9d166b4281ef</Data>
          <Data Name="StorePath">C:\\Users\\Secret\\WER\\ReportArchive</Data>
          <Data Name="AttachedFiles">C:\\Users\\Secret\\WER\\crash.dmp</Data></EventData></Event>'''
        result = runtime_inspect.parse_windows_crash_events(application_error + wer, self.game)
        self.assertEqual(result["werEventRecordId"], 231554)
        self.assertEqual(result["werEventName"], "APPCRASH")
        self.assertEqual(result["werBucket"], "-1036079447")
        self.assertEqual(result["werHashedBucket"], "119083a679b54a78cbb438ed6dc72743")
        self.assertEqual(result["werBucketType"], "1")
        self.assertEqual(result["werReportStatus"], "268435456")
        self.assertNotIn("Secret", json.dumps(result))

    def test_windows_crash_parser_prefers_correlated_event_over_newer_unmatched_event(self):
        ns = "http://schemas.microsoft.com/win/2004/08/events/event"
        newer = f'''<Event xmlns="{ns}"><System><EventID>1000</EventID>
          <EventRecordID>20</EventRecordID><TimeCreated SystemTime="2027-01-02T02:00:00Z" />
          </System><EventData><Data Name="AppName">Bloodline.exe</Data>
          <Data Name="AppPath">{self.game / 'Bloodline.exe'}</Data>
          <Data Name="ModuleName">KERNELBASE.dll</Data>
          <Data Name="IntegratorReportId">pending-report</Data></EventData></Event>'''
        older = f'''<Event xmlns="{ns}"><System><EventID>1000</EventID>
          <EventRecordID>10</EventRecordID><TimeCreated SystemTime="2027-01-02T01:00:00Z" />
          </System><EventData><Data Name="AppName">Bloodline.exe</Data>
          <Data Name="AppPath">{self.game / 'Bloodline.exe'}</Data>
          <Data Name="ModuleName">Bloodline.exe</Data>
          <Data Name="IntegratorReportId">completed-report</Data></EventData></Event>'''
        wer = f'''<Event xmlns="{ns}"><System><Provider Name="Windows Error Reporting" />
          <EventID>1001</EventID><EventRecordID>11</EventRecordID></System><EventData>
          <Data Name="EventName">APPCRASH</Data>
          <Data Name="ReportId">completed-report</Data></EventData></Event>'''
        result = runtime_inspect.parse_windows_crash_events(newer + older + wer, self.game)
        self.assertEqual(result["eventRecordId"], 10)
        self.assertEqual(result["moduleName"], "Bloodline.exe")
        self.assertEqual(result["werEventName"], "APPCRASH")


if __name__ == "__main__":
    unittest.main()
