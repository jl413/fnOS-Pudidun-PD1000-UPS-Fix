#!/usr/bin/env python3
# 修复 fnOS 写入的 Pudidun PD1000 UPS 配置：
#  - 补齐 krauler / langid_fix / 电池参数等必需项
#  - 删除 serial 行（设备 iSerial=0 时会因此匹配失败，见 docs/案例-序列号不匹配导致驱动无法识别.md）
from pathlib import Path
import subprocess
import sys

UPS_CONF = Path('/etc/nut/ups.conf')
DEVICE_CONF = Path('/etc/nut/device.conf')

required_ups = {
    'driver': 'driver                          = "nutdrv_qx"',
    'port': 'port                            = "auto"',
    'vendorid': 'vendorid                        = "0001"',
    'productid': 'productid                       = "0000"',
    'bus': 'bus                             = "001"',
    'subdriver': 'subdriver                       = "krauler"',
    'langid_fix': 'langid_fix                      = "0x0409"',
    'offdelay': 'offdelay                        = "120"',
    'ondelay': 'ondelay                         = "60"',
    'desc': 'desc                            = "Pudidun PD1000 UPS"',
    'override.ups.model': 'override.ups.model              = "Pudidun PD1000"',
    'override.device.model': 'override.device.model           = "Pudidun PD1000"',
    'override.device.mfr': 'override.device.mfr             = "Pudidun"',
    'override.ups.mfr': 'override.ups.mfr                = "Pudidun"',
    'override.ups.realpower.nominal': 'override.ups.realpower.nominal  = "600"',
    'default.battery.voltage.high': 'default.battery.voltage.high    = "13.0"',
    'default.battery.voltage.low': 'default.battery.voltage.low     = "10.4"',
    'default.battery.voltage.nominal': 'default.battery.voltage.nominal = "12.0"',
    'runtimecal': 'runtimecal                      = "300,100,1800,10"',
    'idleload': 'idleload                        = "10"',
    'chargetime': 'chargetime                      = "43200"',
    'override.battery.runtime': 'override.battery.runtime        = "1800"',
}

required_device = {
    'enable': 'enable                            = true',
    'last-device.name': 'last-device.name                  = 1100231',
    'last-device.driver': 'last-device.driver                = nutdrv_qx',
    'last-device.port': 'last-device.port                  = auto',
    'last-device.vendorid': 'last-device.vendorid              = 0001',
    'last-device.productid': 'last-device.productid             = 0000',
    'last-device.product': 'last-device.product               = Pudidun PD1000',
    'last-device.serial': 'last-device.serial                = Pudidun-PD1000',
    'last-device.vendor': 'last-device.vendor                = Pudidun',
    'last-device.bus': 'last-device.bus                   = 001',
    'x.additional.devicetype': 'x.additional.devicetype           = USB',
}

def repair_section_file(path: Path) -> bool:
    text = path.read_text() if path.exists() else ''
    lines = text.splitlines()
    out = []
    in_target = False
    seen = set()
    found_target = False
    changed = False

    def flush_missing():
        nonlocal changed
        for key, line in required_ups.items():
            if key not in seen:
                out.append(line)
                changed = True

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            if in_target:
                flush_missing()
            in_target = stripped == '[1100231]'
            if in_target:
                found_target = True
                seen = set()
            out.append(line)
            continue
        if in_target and '=' in stripped:
            key = stripped.split('=', 1)[0].strip()
            if key == 'serial':
                changed = True
                continue
            if key in required_ups:
                out.append(required_ups[key])
                seen.add(key)
                if line != required_ups[key]:
                    changed = True
                continue
        out.append(line)

    if in_target:
        flush_missing()

    if not found_target:
        if out and out[-1].strip():
            out.append('')
        out.append('[1100231]')
        out.extend(required_ups.values())
        changed = True

    new_text = '\n'.join(out) + '\n'
    if new_text != text:
        path.write_text(new_text)
        changed = True
    return changed

def repair_key_value_file(path: Path) -> bool:
    text = path.read_text() if path.exists() else ''
    lines = text.splitlines()
    seen = set()
    out = []
    changed = False

    for line in lines:
        stripped = line.strip()
        if '=' in stripped and not stripped.startswith('#'):
            key = stripped.split('=', 1)[0].strip()
            if key in required_device:
                out.append(required_device[key])
                seen.add(key)
                if line != required_device[key]:
                    changed = True
                continue
        out.append(line)

    for key, line in required_device.items():
        if key not in seen:
            out.append(line)
            changed = True

    new_text = '\n'.join(out) + '\n'
    if new_text != text:
        path.write_text(new_text)
        changed = True
    return changed

changed = False
changed = repair_section_file(UPS_CONF) or changed
changed = repair_key_value_file(DEVICE_CONF) or changed

try:
    Path('/sys/bus/usb/drivers/usbhid/unbind').write_text('1-3:1.0')
except Exception:
    pass

if changed or '--restart' in sys.argv:
    subprocess.run(['systemctl', 'daemon-reload'], check=False)
    subprocess.run(['systemctl', 'restart', 'nut-driver@1100231.service'], check=False)
    subprocess.run(['sleep', '8'], check=False)
    subprocess.run(['systemctl', 'restart', 'nut-server.service', 'nut-monitor.service'], check=False)
    subprocess.run(['sleep', '3'], check=False)
    subprocess.run(['/usr/trim/bin/upssched_cmd.sh', 'commok'], check=False)
    subprocess.run(['/usr/trim/bin/upssched_cmd.sh', 'online'], check=False)
