#!/usr/bin/env python3
"""Add the iOS 16 device-tree properties to an iPhone 6s (N71AP/N71mAP) iOS 15 tree.

  mkadt-6s-ios16.py IN OUT [--dump]

IN is the 6s DeviceTree from the iOS 15.8.8 IPSW (IM4P or raw ADT); OUT is a
raw ADT to package (rdtr) for a tethered iBoot. Side project, see
docs/IPHONE6S_IOS16_FEASIBILITY.md.

The property set is what Apple added between iPadOS 15.7 and 16.7.16 on the
iPad 5 (same A9), cross-checked against the iPhone 8 iOS 16.7.16 tree
(phone-side shape). The iPad-only /product/multiuser-sessions is left out, and
so is /country-of-origin: it is a syscfg placeholder that a 15.x iBoot does
not know how to fill.
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adt  # noqa: E402

EMPTY = b''
STR = lambda s: s.encode() + b'\0'
U32 = lambda v: struct.pack('<I', v)


def find(node, name):
    for c in node.children:
        if c.name == name:
            return c
    raise KeyError(name)


def setprop(node, name, value):
    for i, (n, flags, _) in enumerate(node.props):
        if n == name:
            node.props[i] = (n, flags, value)
            return 'changed'
    node.props.append((name, 0, value))
    return 'added'


def patch(root):
    log = []
    def put(node, path, name, value):
        log.append(f'{setprop(node, name, value):7s} {path} :: {name}')

    target = root.prop('target-type').split(b'\0')[0].decode()     # 'N71' or 'N71m'
    put(root, '/', 'target-sub-type', STR(target + 'AP'))

    chosen = find(root, 'chosen')
    put(chosen, '/chosen', 'boot-type', b'local'.ljust(12, b'\0'))     # 12-byte buffer, as Apple ships it
    put(chosen, '/chosen', 'unique-device-id', bytes(16))              # filled by a 16.x iBoot; 15.x leaves zeros

    product = find(root, 'product')
    put(product, '/product', 'has-applelpm', U32(0))
    put(product, '/product', 'has-boot-chime', U32(0))

    arm_io = find(root, 'arm-io')
    usb_dev = find(find(arm_io, 'usb-complex'), 'usb-device')
    put(usb_dev, '/arm-io/usb-complex/usb-device', 'ncm-interrupt-ep-disabled', U32(1))

    apcie = find(arm_io, 'apcie')
    for bridge in apcie.children:
        if not bridge.name.startswith('pci-bridge'):
            continue
        path = f'/arm-io/apcie/{bridge.name}'
        put(bridge, path, 'compatible', STR('apcie-bridge'))
        for dev in bridge.children:
            if dev.name in ('wlan', 'baseband-pcie'):          # iPhone 8 marks both bridges built-in
                put(bridge, path, 'built-in', EMPTY)
            if dev.name == 'wlan':
                put(dev, path + '/wlan', 'built-in', EMPTY)
                put(dev, path + '/wlan', 'crash-terminate-self-only', EMPTY)
    return log


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    buf = adt.load(sys.argv[1])
    root, end = adt.parse(buf)
    assert root.prop('compatible').startswith(b'N71'), root.prop('compatible')
    log = patch(root)
    out = adt.serialize(root)
    open(sys.argv[2], 'wb').write(out)
    print('\n'.join(log))
    print(f'{sys.argv[2]}: {len(out)} bytes (input {end})', file=sys.stderr)
    if '--dump' in sys.argv:
        adt.dump(root)


if __name__ == '__main__':
    main()
