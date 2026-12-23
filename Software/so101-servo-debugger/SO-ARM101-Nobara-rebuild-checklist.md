# SO-ARM101 rebuild checklist: Nobara Linux + Waveshare Bus Servo Adapter (A)

![DANGER: do not plug in a 12 V adapter. Both arms use 5 V only.](no-12v-warning.png)

Corrected 2026-12-23.

Written 2026-11-11 against LeRobot 0.7.1 (main). Companion to
`SO-ARM101-research-notes.md`, which has the background and sources.

Your known setup: Waveshare Bus Servo Adapter (A) on both arms, Nobara
(Fedora-based), previous LeRobot install from mid-2025 or later (the
`lerobot-calibrate` era). The new motors are all 7.4 V models: 7 x C001,
2 x C044, 3 x C046.

Why mid-2025 LeRobot plus Fedora is a plausible explanation for "small jerky
movements" on its own:

- Builds before v0.6.0 (Jul 2026) had a Feetech position-overflow bug.
- Builds before v0.6.1 (Aug 2026) had no retry on transient Feetech read
  errors, so teleop stalled or crashed whenever several joints moved at once.
- Fedora ships ModemManager, which sends AT commands to every new
  `/dev/ttyACM*` for a few seconds, putting garbage on the servo bus.

---

## Step 0. Check the supply BEFORE applying power

**Both arms use 5 V, 4 A or more each. Never plug in 12 V.**

1. Read the label on each adapter. Put any 12 V adapter away: the plug may fit.
2. The Waveshare board does not regulate: the DC jack feeds the servos directly.
   The "9 to 12.6 V" printed on it is for other servos. Ignore it.
3. Take motors out of their boxes one at a time and label them:

| Motor | Where it goes |
|---|---|
| C001 (1/345) | All six follower joints, and leader joint 2 |
| C044 (1/191) | Leader joints 1 and 3 |
| C046 (1/147) | Leader joints 4, 5 and 6 |

Once a motor is powered, option 4 of the debugger in this folder shows its
voltage without turning torque on. Connecting with LeRobot does turn it on.

---

## Step 1. Nobara (Fedora) system prep

Run with the arms unplugged.

```bash
# 1a. Serial group. Log out and back in afterwards (reboot is simplest).
sudo usermod -aG dialout "$USER"

# 1b. brltty: check whether it is installed and whether its rule grabs WCH (1a86) chips.
rpm -q brltty
grep -l 1a86 /usr/lib/udev/rules.d/*brltty* 2>/dev/null
```

If brltty is installed and the grep prints a file, pick one:

```bash
# Option 1 (simplest, you have no braille display):
sudo dnf remove brltty
```

```bash
# Option 2 (keep brltty, just stop it from touching serial devices):
sudo systemctl mask --now brltty-udev.service
```

```bash
# 1c. ModemManager: stop it probing the servo boards.
sudo systemctl disable --now ModemManager
```

If you need ModemManager for a cellular modem, use a udev ignore rule
instead (Step 3 has the rule file).

```bash
# 1d. Tools. uv installs Python 3.12; LeRobot's commands crash on 3.14.
sudo dnf install -y git uv
```

---

## Step 2. Fresh LeRobot environment

Do not reuse the old environment.

```bash
uv venv --python 3.12 ~/lerobot-env && source ~/lerobot-env/bin/activate
```

Teleoperation does not need a GPU, so this installs the CPU build of torch:

```bash
uv pip install --torch-backend cpu 'lerobot[core_scripts,feetech]'
```

```bash
python -c "import lerobot, rustypot; print(lerobot.__version__)"
```

Expect 0.7.x. If you later train on an NVIDIA GPU, reinstall torch with the
CUDA build then (driver 580 or newer for CUDA 13).

---

## Step 3. Board and ports

Set both jumpers on each Waveshare board to **B** (USB). On A the PC cannot
reach the bus at all.

Plug in ONE board by USB only, no DC power yet:

```bash
lsusb | grep -i 1a86
dmesg | tail -n 20
ls -l /dev/ttyACM* /dev/serial/by-id/ /dev/serial/by-path/
```

Expected: the board is a WCH CH343 ("USB Single Serial"), the kernel's
built-in `cdc_acm` driver binds it, and it appears as `/dev/ttyACM0`.

Things that mean Step 1 is not finished:

- `lsusb` shows it but no `/dev/ttyACM*`: brltty grabbed it, or you did not
  log out after the group change. `dmesg` will show
  "claimed by ... while 'brltty' sets config".
- `/dev/ttyACM0` exists but opening it says "Device or resource busy" for
  the first 10 to 30 s after plug-in: ModemManager is still running.
- Device shows as `/dev/ttyCH343USB0`: a vendor driver from a previous
  attempt is installed. Remove it (`sudo rmmod ch343` and delete the
  module) so `cdc_acm` is used; LeRobot's port finder only lists ACM/USB names.

**Stable names.** `/dev/ttyACM0` and `1` swap between plug-ins. Prefer
`/dev/serial/by-id/...`. CH343 boards may have no unique serial, in which
case both arms get the same by-id name. Then use `/dev/serial/by-path/...`,
which encodes the physical USB socket, and always plug each arm into the
same socket.

Optional udev rule file `/etc/udev/rules.d/99-so101.rules` (replace the
serial or add a by-path match after checking `udevadm info -a -n /dev/ttyACM0`):

```
# Keep ModemManager away from the servo boards (alternative to disabling the service)
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ENV{ID_MM_DEVICE_IGNORE}="1", MODE="0666"
```

Then `sudo udevadm control --reload && sudo udevadm trigger` and replug.

Now plug in the second board and run:

```bash
lerobot-find-port
```

Record the follower and leader paths. Use them in every command below.

---

## Step 4. Motor IDs, one motor at a time

Every STS3215 ships as ID 1, and LeRobot refuses to connect until all six IDs
are set.

Connect the correct supply from Step 0 and USB to the follower board. Connect
ONLY the gripper motor to the board, nothing daisy-chained behind it.

```bash
lerobot-setup-motors --robot.type=so101_follower --robot.port=/dev/serial/by-id/FOLLOWER
```

Follow the prompts: gripper (6), wrist_roll (5), wrist_flex (4), elbow_flex
(3), shoulder_lift (2), shoulder_pan (1). Each motor must be alone on the
board when you press Enter.

Repeat for the leader:

```bash
lerobot-setup-motors --teleop.type=so101_leader --teleop.port=/dev/serial/by-id/LEADER
```

LeRobot 0.7+ does not warn about a wrong supply, so check the label first (Step 0).
If a motor is not found at all: check the 3-pin cable seating, and that the
supply LED on the board is on.

Then daisy-chain all six and run option 4 of the debugger to
confirm all six answer with sane voltage and temperature.

---

## Step 5. Calibrate from scratch

If LeRobot offers an old calibration, type `c` and press Enter. There is no need
to delete files.

Follower, then leader. Before pressing Enter, put every joint in the MIDDLE
of its range (the mid pose in the LeRobot video, elbow roughly 90 degrees,
wrist roll centered). Then sweep each joint slowly to both hard limits,
except wrist roll.

```bash
lerobot-calibrate --robot.type=so101_follower --robot.port=/dev/serial/by-id/FOLLOWER --robot.id=follower1
```

```bash
lerobot-calibrate --teleop.type=so101_leader --teleop.port=/dev/serial/by-id/LEADER --teleop.id=leader1
```

Known trap: wrist_roll far from center at the moment you press Enter can
crash with "Magnitude exceeds 2047" on older versions. 0.7.x clamps it, but
still center the wrist roll first.

---

## Step 6. First teleoperation test

No cameras. Put the leader in the same pose as the follower before starting,
otherwise the follower lunges. Start at 30 fps.

```bash
lerobot-teleoperate \
  --robot.type=so101_follower --robot.port=/dev/serial/by-id/FOLLOWER --robot.id=follower1 \
  --teleop.type=so101_leader  --teleop.port=/dev/serial/by-id/LEADER  --teleop.id=leader1 \
  --fps=30
```

Defaults in 0.7.1 that matter: `max_relative_target` is off (None), PID is
P=16 I=0 D=32, `num_read_retries` is 2, torque is released on exit. Lower
the follower to rest BEFORE pressing Ctrl-C or it drops.

Move one joint at a time first, then several. Watch the motor LEDs: a
blink on every move is a brownout (supply too weak).

---

## Step 7. If it still jerks: symptom to cause

| Symptom | Likely cause | Check |
|---|---|---|
| Follower twitches then stops, repeats | Supply current too low, or USB-only power | Motor LEDs flash on movement; `Present_Voltage` sags below 4.8 V (7.4 V motors) while moving |
| Only one joint moves, others dead | Bad 3-pin cable, or IDs not set | Redo Step 4; swap cables |
| Works idle, breaks when several joints move | Bus errors | Run with `--fps=30`; raise `--robot.num_read_retries=5`; reseat cables; shorter USB lead |
| Follower lags far behind leader | A clamp was set | Make sure you are not passing `--robot.max_relative_target`; if you want one, use 20 or more |
| Joints buzz or oscillate | PID changed | Leave `--robot.position_p_coefficient` at 16 |
| One joint grinds, moves one way only | Mechanical binding or a dying servo | Torque off, move by hand through the full range; swap in another servo |
| "Input voltage error" (LeRobot before 0.7) | Wrong supply voltage | Step 0 |
| Port missing or busy right after plug-in | brltty / ModemManager / dialout | Step 1 |
| Follower stops at random after a few seconds | Old LeRobot without retries | Confirm `lerobot.__version__` is 0.7.x in the active venv |
| Motion stepwise with cameras on, smooth without | Camera read blocking the loop | Test without cameras; use lower camera resolution/fps |

Useful live diagnostics while teleop runs in another terminal:

```bash
dmesg -w                     # USB resets, driver reclaims
journalctl -f -u ModemManager # must be silent (service disabled)
```

---

## Step 8. What to save this time

Put these in this folder so the next attempt starts warm:

- `~/.cache/huggingface/lerobot/calibration/` (both JSON files)
- Output of `lsusb`, `ls -l /dev/serial/by-id/`, `pip freeze`
- Motor sticker photo and supply label photo
- The exact teleop command that worked
