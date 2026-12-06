#!/bin/bash
# 廉价 UPS（如 Pudidun PD1000）的 USB 口偶尔会自己掉线：内核记录 USB disconnect 后不再枚举。
# 本脚本检查 lsusb，设备不在就复位一次 xHCI 控制器，让它重新枚举。
# 配合 ups-usb-watchdog.service / .timer 每 30 分钟运行一次；UPS 在线时什么都不做。
#
# 安装：
#   sudo install -m 755 ups-usb-watchdog.sh /usr/local/sbin/
#   sudo install -m 644 ups-usb-watchdog.service /etc/systemd/system/
#   sudo install -m 644 ups-usb-watchdog.timer   /etc/systemd/system/
#   sudo systemctl daemon-reload && sudo systemctl enable --now ups-usb-watchdog.timer
# 查看：
#   journalctl -t ups-usb-watchdog

PCI_USB="0000:00:14.0"   # 用 lspci | grep -i usb 确认自己的 xHCI 控制器地址

if lsusb | grep -q '0001:0000'; then
  exit 0
fi

logger -t ups-usb-watchdog "UPS absent, resetting xhci controller"
echo -n "$PCI_USB" > /sys/bus/pci/drivers/xhci_hcd/unbind 2>/dev/null
sleep 3
echo -n "$PCI_USB" > /sys/bus/pci/drivers/xhci_hcd/bind 2>/dev/null
sleep 8

if lsusb | grep -q '0001:0000'; then
  logger -t ups-usb-watchdog "UPS re-enumerated"
else
  logger -t ups-usb-watchdog "UPS still absent after port reset"
fi
