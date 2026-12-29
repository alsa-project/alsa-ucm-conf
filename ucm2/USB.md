# USB Audio UCM notes

## USB descriptor matching

Some USB audio interfaces share the same USB vendor/product id
(`USBvvvv:pppp`), yet behave differently depending on the firmware revision
loaded on the device. When the USB id alone is not enough to tell two variants
apart, a UCM profile has to match on a finer detail — the `bcdDevice` firmware
revision, or some other byte in the USB descriptors that differs between the
variants.

The workflow for authoring such a match is: gather the descriptors, decode them
with a Linux tool, and locate the field that distinguishes the firmwares.

### Gather the information

The kernel exposes the raw USB descriptors and the firmware revision through
sysfs. Collect them for the card in question (adjust `card0` and the vendor id
`vvvv`):

```sh
# Raw USB descriptor blob (binary); gzip it for sharing in a bug report / PR
cat /sys/class/sound/card0/device/../descriptors | gzip > /tmp/descriptors.gz

# Firmware revision used to distinguish variants
lsusb -v -d vvvv: | grep bcdDevice
```

The `bcdDevice` value is also reachable from a UCM configuration without an
external tool:

```
Define.bcdDevice "${sys-card:device/../bcdDevice}"
```

### Decode the descriptors with a Linux tool

The raw blob is a packed `USB_*_DESCRIPTOR` sequence. Decode it into a readable
form before comparing variants:

* `lsusb -v -d vvvv:` — decodes the live device's descriptors in place.
* `usbhid-dump` / `usbmon` — capture the raw bytes when the device is not
  currently the live one.
* An offline byte-level parser such as
  <https://eleccelerator.com/usbdescreqparser/> — paste the hex from the
  `descriptors` blob to get a byte-annotated decode. This is especially useful
  for *diffing* two firmware dumps, where the only interesting change may be a
  single field, e.g.:

  ```
  -0x5F, 0x09,  // bcdDevice 18.65
  +0xA0, 0x09,  // bcdDevice 19.00
  ```

  Comparing two decodes exposes exactly which bytes move between firmware
  versions (`bcdDevice`, `wTotalLength`, `wMaxPacketSize`, …), which tells you
  which field to match on.

### Find the distinguishing field for a UCM match

Once the differing byte is identified, use it in a condition so the correct
variant is selected:

* **`bcdDevice` (firmware revision).** The most common discriminator. Read it
  from sysfs and match with a regex:

  ```
  Define.bcdDevice "${sys-card:device/../bcdDevice}"

  If.variant {
      Condition {
          Type RegexMatch
          String "${var:bcdDevice}"
          Regex "09.."
      }
      True.Define { ... }
  }
  ```

* **USB vendor/product id.** When the variants do differ in product id, match on
  `${CardComponents}` (the `USBvvvv:pppp` string):

  ```
  If.variant {
      Condition { Type RegexMatch String "${CardComponents}" Regex "USBvvvv:pppp" }
      True.Define { ... }
  }
  ```

* **Other descriptor bytes.** When the variants differ only in some other
  descriptor field, read that byte straight from the sysfs `descriptors` file
  with a `type=hex` substitution (alsa-lib 1.2.14+, Syntax 8). The `pos`
  parameter is the byte offset found with the decoder above; the substitution
  returns the byte as a hex string, which you compare against the expected
  value:

  ```
  If.variant {
      Condition {
          Type String
          # read one byte at offset 0x9c from the raw descriptors
          String1 "${sys-card:[type=hex,pos=0x9c]device/../descriptors}"
          String2 "19"	# expected byte, 0x19
      }
      True.Define { ... }
  }
  ```

  Use `Type RegexMatch` instead of `Type String` if a range of byte values
  should match.

Order the `If` branches from most specific to least specific and keep a sane
default `Define` block for firmwares that do not match any branch.
