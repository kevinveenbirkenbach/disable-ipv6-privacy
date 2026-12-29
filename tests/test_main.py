import subprocess
import unittest
from unittest import mock

import main

NAME = "a'; touch x; '"
PROFILES = [
    {"NAME": NAME, "UUID": "11111111-1111-4111-8111-111111111111", "TYPE": "802-11-wireless"},
    {"NAME": "office", "UUID": "22222222-2222-4222-8222-222222222222", "TYPE": "802-3-ethernet"},
    {"NAME": "lab", "UUID": "33333333-3333-4333-8333-333333333333", "TYPE": "802-3-ethernet"},
]


class Recorder:
    """
    refused: UUIDs of the profiles that cannot be changed.
    missing: Programs that are not installed.
    """

    def __init__(self, refused=(), missing=()):
        self.refused = refused
        self.missing = missing
        self.calls = []

    def answer(self, command):
        words = command.split() if isinstance(command, str) else command
        if "show" not in words:
            return "", int(any(uuid in words for uuid in self.refused))
        fields = words[words.index("-f") + 1].split(",")
        return "".join(":".join(profile[field] for field in fields) + "\n" for profile in PROFILES), 0

    def run(self, command, **options):
        self.calls.append((command, options))
        if command[0] in self.missing:
            raise FileNotFoundError(command[0])
        text, code = self.answer(command)
        if code and options.get("check"):
            raise subprocess.CalledProcessError(code, command)
        return subprocess.CompletedProcess(command, code, stdout=text, stderr="")

    def check_output(self, command, **options):
        return self.run(command, **options).stdout

    def call(self, command, **options):
        return self.run(command, **options).returncode


class DisablePrivacyTest(unittest.TestCase):
    def start(self, *arguments, refused=(), missing=()):
        recorder = Recorder(refused, missing)
        with (
            mock.patch.object(subprocess, "run", recorder.run),
            mock.patch.object(subprocess, "check_output", recorder.check_output),
            mock.patch.object(subprocess, "call", recorder.call),
            mock.patch("sys.argv", ["main.py", *arguments]),
        ):
            try:
                main.main()
                code = 0
            except SystemExit as stop:
                code = stop.code
        changes = [command for command, _ in recorder.calls if "modify" in command]
        return code, changes, recorder.calls

    def test_a_profile_is_changed_by_its_identifier_without_a_shell(self):
        for mode in ("--all", "--wired-only"):
            with self.subTest(mode=mode):
                _, _, calls = self.start(mode)
                for command, options in calls:
                    self.assertFalse(options.get("shell"))
                    self.assertIsInstance(command, list)
                    self.assertNotIn(NAME, " ".join(command))

    def test_all_changes_every_profile(self):
        code, changes, _ = self.start("--all")
        self.assertEqual(code, 0)
        self.assertEqual(
            changes,
            [
                ["sudo", "nmcli", "connection", "modify", "uuid", profile["UUID"], "ipv6.ip6-privacy", "0"]
                for profile in PROFILES
            ],
        )

    def test_wired_only_leaves_the_wireless_profile_alone(self):
        code, changes, _ = self.start("--wired-only")
        self.assertEqual(code, 0)
        self.assertEqual([change[5] for change in changes], [PROFILES[1]["UUID"], PROFILES[2]["UUID"]])

    def test_a_refused_profile_does_not_stop_the_others_and_ends_with_1(self):
        code, changes, _ = self.start("--all", refused=(PROFILES[0]["UUID"],))
        self.assertEqual(code, 1)
        self.assertEqual(len(changes), 3)

    def test_a_missing_sudo_ends_with_1_after_the_first_try(self):
        code, changes, _ = self.start("--all", missing=("sudo",))
        self.assertEqual(code, 1)
        self.assertEqual(len(changes), 1)


if __name__ == "__main__":
    unittest.main()
