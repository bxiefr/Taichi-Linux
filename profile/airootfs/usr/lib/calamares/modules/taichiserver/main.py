import os
import libcalamares
from libcalamares.utils import target_env_call, debug


def _chosen():
    gs = libcalamares.globalstorage
    items = []
    for key in gs.keys():
        if key.startswith("packagechooser"):
            val = gs.value(key)
            if not val:
                continue
            if isinstance(val, (list, tuple)):
                items.extend(str(v) for v in val)
            else:
                items.extend(s.strip() for s in str(val).split(","))
    return items


def _write(root, path, text):
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(text)


def _add_cmdline(root, param):
    """GRUB_CMDLINE_LINUX_DEFAULT satirina bir cekirdek parametresi ekler."""
    path = os.path.join(root, "etc/default/grub")
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        debug("taichiserver: /etc/default/grub okunamadi, " + param + " eklenmedi")
        return
    out, done = [], False
    for line in lines:
        if line.startswith("GRUB_CMDLINE_LINUX_DEFAULT=") and not done:
            done = True
            if param not in line:
                s = line.rstrip()
                if s and s[-1] in "\"'":
                    line = s[:-1] + " " + param + s[-1]
        out.append(line)
    if not done:
        out.append('GRUB_CMDLINE_LINUX_DEFAULT="' + param + '"')
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


NFTABLES_CONF = """#!/usr/bin/nft -f
# Taichi Linux sunucu modu: gelen baglantilarda yalnizca SSH (22) acik.
# Yeni port acmak icin asagidaki 'tcp dport 22 accept' satirini ornegin
# 'tcp dport { 22, 80, 443 } accept' yapip: sudo systemctl reload nftables
flush ruleset

table inet filter {
  chain input {
    type filter hook input priority filter; policy drop;
    ct state established,related accept
    ct state invalid drop
    iif lo accept
    ip protocol icmp accept
    ip6 nexthdr icmpv6 accept
    udp sport 67 udp dport 68 accept
    udp sport 547 udp dport 546 accept
    tcp dport 22 accept
  }
}
"""


def run():
    chosen = _chosen()
    debug("taichiserver: chosen = " + repr(chosen))
    if "server" not in chosen:
        return None

    root = libcalamares.globalstorage.value("rootMountPoint")

    _write(root, "/etc/systemd/logind.conf.d/10-taichi-server.conf",
           "[Login]\n"
           "HandleLidSwitch=ignore\n"
           "HandleLidSwitchExternalPower=ignore\n"
           "HandleLidSwitchDocked=ignore\n")

    _write(root, "/etc/systemd/zram-generator.conf",
           "[zram0]\n"
           "zram-size = ram / 2\n"
           "compression-algorithm = zstd\n")

    # Guvenlik duvari: yalnizca SSH
    _write(root, "/etc/nftables.conf", NFTABLES_CONF)

    # Konsol 60 sn sonra bos ekrana gecsin (bootloader modulunden once calisir)
    _add_cmdline(root, "consoleblank=60")

    target_env_call(["systemctl", "set-default", "multi-user.target"])
    target_env_call(["systemctl", "disable", "sddm.service"])
    target_env_call(["systemctl", "enable", "sshd.service"])
    target_env_call(["systemctl", "enable", "tlp.service"])
    target_env_call(["systemctl", "enable", "nftables.service"])
    return None
