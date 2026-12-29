#!/usr/bin/env python3
import argparse
import subprocess
import sys


def connection_uuids(wired_only: bool) -> list[str]:
    out = subprocess.run(
        ["nmcli", "-t", "-f", "UUID,TYPE", "connection", "show"],
        check=True, capture_output=True, text=True,
    ).stdout
    pairs = [line.split(":", 1) for line in out.splitlines()]
    return [uuid for uuid, kind in pairs if not wired_only or kind == "802-3-ethernet"]


def disable_privacy(uuid: str) -> bool:
    return subprocess.run(
        ["sudo", "nmcli", "connection", "modify", "uuid", uuid, "ipv6.ip6-privacy", "0"],
        check=False,
    ).returncode == 0


def disable_privacy_for(wired_only: bool) -> int:
    """
    wired_only: Change only the wired (802-3-ethernet) profiles, not all of them.
    """
    try:
        uuids = connection_uuids(wired_only)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Error listing the connections: {error}")
        return 1
    print(f"Disabling IPv6 privacy for {'wired (802-3-ethernet)' if wired_only else 'ALL'} connections:")
    failed = 0
    for uuid in uuids:
        print(f" → {uuid}", flush=True)
        try:
            changed = disable_privacy(uuid)
        except OSError as error:
            print(f"Error changing the connections: {error}")
            return 1
        if not changed:
            failed += 1
    if failed:
        print(f"{failed} of {len(uuids)} connections could not be changed.")
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Disable IPv6 privacy extensions (temporary IPv6 addresses) for NetworkManager profiles.\n\n"
            "This tool is useful when Linux clients experience unstable IPv6 behaviour, such as:\n"
            " - intermittent 'Destination unreachable' errors\n"
            " - mixed /64 and /128 IPv6 addresses\n"
            " - unstable connectivity in VPN/Wi-Fi environments\n"
            " - routing problems caused by temporary IPv6 privacy addresses\n\n"
            "When to use it:\n"
            " - after switching between iptables and nftables\n"
            " - when IPv6 becomes unstable in complex networking setups\n"
            " - if your system uses multiple networks, VPNs, or roaming Wi-Fi\n"
            " - when NetworkManager creates unwanted temporary IPv6 addresses\n\n"
            "The script can disable privacy extensions for ALL connections or ONLY for wired profiles."
        ),
        formatter_class=argparse.RawTextHelpFormatter
    )

    parser.add_argument(
        "--wired-only",
        action="store_true",
        help="Disable IPv6 privacy extensions only for wired (802-3-ethernet) connections."
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Disable IPv6 privacy extensions for ALL NetworkManager connections."
    )

    args = parser.parse_args()

    if args.wired_only or args.all:
        sys.exit(disable_privacy_for(args.wired_only))
    else:
        print("No mode selected. Use --wired-only or --all.")
        sys.exit(1)


if __name__ == "__main__":
    main()
