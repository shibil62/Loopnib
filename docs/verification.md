# Loopnib 1.0.0 verification

The automated tests use Qt offscreen on Linux. Run the suite from the source checkout using the commands in [the build guide](guide.md).

* Stereo PCM export is checked against keyed volume values, including an initially silent clip, Bézier easing, a Hold boundary, a seek into the clip and a split followed by audio extraction. Nonlinear audio curves use 128 linear intervals per segment, with gain evaluated at each audio sample.
* Mask tests compare center and edge pixels for Exclude and Include, including a custom color after saving and reopening. UI checks exercise the mode selector, curve editor, audio detachment and local handbook.
* The x64 EXE and MSI are unsigned previews. Package inspection cannot verify Windows installation, SmartScreen behavior, real audio device latency, driver support or GPU performance. These require native Windows testing. Keep project backups. Older builds may reject a Shape Mask or ignore volume automation.

A combined MP4 test checks a mono AAC input, automated music gain, save and reopen, a masked rectangle and encoded pixel levels. Automated sound is converted to stereo before per-sample gain to handle mono inputs consistently. Normal non-keyed clip extraction retains the source channel layout when the output format permits.

The update tests simulate a newer GitHub release, open the Qt notification, click View release and check its URL. They also exercise the daily limit and the manual override. Public availability depends on publishing a stable release in the configured repository.
