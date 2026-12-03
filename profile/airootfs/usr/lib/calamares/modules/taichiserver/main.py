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

    target_env_call(["systemctl", "set-default", "multi-user.target"])
    target_env_call(["systemctl", "disable", "sddm.service"])
    target_env_call(["systemctl", "enable", "sshd.service"])
    target_env_call(["systemctl", "enable", "tlp.service"])
    return None
