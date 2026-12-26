# rpi-hevc-dec: one damaged frame breaks decoding until the next IDR

[← Back to README](../README.md) · Background: [page 6](06-tvheadend.md#fix-the-decoder-driver-rpi-hevc-dec)

A summary for sending the fix upstream: the issue, the root cause, the patch, where the source lives, and how Raspberry Pi takes patches.

## Summary

| | |
|---|---|
| **Driver** | `rpi-hevc-dec`, the Raspberry Pi 4 HEVC decoder (V4L2 stateless) |
| **File** | `drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c` |
| **Symptom** | After one damaged frame, every later frame fails until an IDR frame. Streams with CRA keyframes but no IDRs never recover |
| **Cause** | The error path clears the failed frame's reference slot; later frames that refer to it fail and clear theirs, and so on |
| **Fix** | Keep the failed frame's buffer in its slot as a reference; last-resort fallback in `find_slot()`. 14 lines added, 3 removed |
| **Result** | 1,111 failed frames → 1; picture correct 0.76 s after the loss |
| **Branch** | `hevc_d-keep-failed-refs` in `~/src/rpi-linux`, on `rpi-6.18.y` at [`ba32401`](https://github.com/raspberrypi/linux/commit/ba32401d1a428be5a16e4900d03ec8334f8e5a42) |

## Issue description

Live DVB-T2 TV on a Pi 4 through Kodi 21 (FFmpeg `drm` hwaccel). After a lost transport stream packet, the picture freezes or loops over old frames while the sound plays on. On most channels it clears within 0.04–12 s. On TVP2 (Polish DVB-T2, 482 MHz) it never clears until the channel is changed.

**Environment:**
- Raspberry Pi 4, 4 GB. Pi OS Trixie, kernel `6.18.65+rpt-rpi-v8` (Debian `1:6.18.65-1+rpt1`, Linux commit `5eafcb4f0fe5`).
- FFmpeg `7.1.6-0+deb13u1+rpt1` (`libavcodec61`), `-hwaccel drm`, which uses the V4L2 request API.
- Stream: 1080p50 HEVC Main, DVB-T2.

**The streams differ in their keyframes:**

| Channel | CRA keyframes | IDR keyframes | After a lost packet, hardware decoding |
|---|---|---|---|
| TVN | every 0.48 s | every 0.04–12 s | wrong until the next IDR |
| TVP2 | every 0.96 s (174 in 181 s) | none | wrong until the decoder is reopened |

Software decoding (`ffmpeg` without `-hwaccel`) recovers at the next CRA on both. Both kinds of keyframe are valid HEVC.

**To reproduce:**

```bash
# a 181 s TVP2 recording with one lost TS packet at 37.8 s (59 MB, in ~/dvb)
ffmpeg -hwaccel drm -i tvp2-one-gap-37.8s.ts -t 60 -an -f framemd5 hw.md5 2>&1 | grep -c 'Decode fail'
ffmpeg              -i tvp2-one-gap-37.8s.ts -t 60 -an -f framemd5 sw.md5
# compare hw.md5 and sw.md5 frame by frame (HEVC decoding is bit-exact)
```

## Root cause analysis

**Where the failure comes from.** FFmpeg marks a frame as failed (`frame_post_process: Decode fail`) only when the kernel returns its capture buffer with `V4L2_BUF_FLAG_ERROR`. FFmpeg's HEVC decoder has no recovery options, and the generic flags change nothing: `-flags2 +showall`, `-flags +output_corrupt`, `-err_detect ignore_err`. The driver has no error-handling parameter either: its only module parameters are `debug` and `video_nr`. So the kernel side was traced:

| Evidence, first 40 s of the sample | Count |
|---|---|
| Capture buffers returned with `V4L2_BUF_FLAG_ERROR` (tracepoint `v4l2:v4l2_dqbuf`) | 112 |
| Errors the driver logs at `debug=2` | 1: `phase1_cb: Post wait: 0xffffffff`, at the lost packet |
| FFmpeg `Could not find ref with POC` at the gap | 0: no reference is missing; FFmpeg still has them all |

One logged error, then 111 silent ones. The code shows why (line numbers at [`ba32401`](https://github.com/raspberrypi/linux/blob/ba32401d1a428be5a16e4900d03ec8334f8e5a42/drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c)):

1. **The damaged frame fails in phase 1**, which reads the compressed data. `phase1_done()` then routes it to [`phase2_err_claimed()`](https://github.com/raspberrypi/linux/blob/ba32401d1a428be5a16e4900d03ec8334f8e5a42/drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c#L1999-L2011). That function **clears the frame's slot**: `refybase`, `refcbase` and `colbase` become 0.
2. **The next frame refers to the failed one.** [`find_slot()`](https://github.com/raspberrypi/linux/blob/ba32401d1a428be5a16e4900d03ec8334f8e5a42/drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c#L2017-L2040) falls back to the valid slot with the nearest POC, but it searches only `de->ref_slots[]`, this frame's own reference list. Once every slot in it is cleared, it returns `NULL`. [`phase2_claimed()`](https://github.com/raspberrypi/linux/blob/ba32401d1a428be5a16e4900d03ec8334f8e5a42/drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c#L2042-L2100) then fails without a message (`if (!ref) goto fail`, and `if (!colbase && de->dpbno_col != ~0U) goto fail`). That clears this frame's slot too.
3. **A CRA doesn't stop it.** At a CRA that doesn't start a new sequence, FFmpeg keeps the earlier pictures marked as references, for the RASL pictures that follow. `fill_dpb_entries()` in FFmpeg's `v4l2_req_hevc_vx.c` sends every frame marked as a reference. So the CRA's list holds only failed slots. `find_slot()` finds nothing valid, and even the intra-only keyframe fails.
4. **An IDR does.** FFmpeg empties its DPB at an IDR (also after an *end of sequence* NAL, and when the decoder is reopened at a channel change). The DPB list is then empty, [setup](https://github.com/raspberrypi/linux/blob/ba32401d1a428be5a16e4900d03ec8334f8e5a42/drivers/media/platform/raspberrypi/hevc_dec/hevc_d_h265.c#L1871-L1913) fills all 16 reference slots with the frame's own slot, and decoding recovers.

The existing design already has the right idea in setup: *"Ensure everything contains something valid so no checking is required in P2"*. The error path then breaks that rule for later frames.

**Cross-check:** inserting an HEVC *end of sequence* NAL into the recording before the next CRA makes FFmpeg empty its DPB. The stock driver then recovers at that CRA, as point 4 predicts.

## The patch

Branch `hevc_d-keep-failed-refs`, commit `efe4bcd`, exported as [`scripts/upstream/0001-media-hevc_d-Keep-a-failed-frame-usable-as-a-referen.patch`](../scripts/upstream/0001-media-hevc_d-Keep-a-failed-frame-usable-as-a-referen.patch):

```diff
@@ -1593,6 +1593,8 @@ static int hevc_d_h265_setup(struct hevc_d_ctx *ctx, struct hevc_d_run *run)
 	 * Set frame_slot and currpoc early as they are used in the error path
 	 */
 	de->mvbase = 0;
+	de->frame_luma_addr = 0;
+	de->frame_chroma_addr = 0;
 	de->cmd_len = 0;
 	de->dpbno_col = ~0U;
 	de->frame_slot = run->dst->vb2_buf.index;
@@ -2002,9 +2004,15 @@ static void phase2_err_claimed(struct hevc_d_dev *const dev, void *v)
 	struct hevc_d_ctx *const ctx = de->ctx;
 	struct hevc_d_slot *const slot = ctx->slots + de->frame_slot;
 
-	slot->refybase = 0;
-	slot->refcbase = 0;
-	slot->colbase = 0;
+	/*
+	 * Keep the slot usable as a reference. The buffer holds stale
+	 * picture data, which is a better reference than none: zeroing the
+	 * slot made every later frame that refers to it fail as well, and
+	 * the decode never recovered until an IDR emptied the DPB.
+	 */
+	slot->refybase = de->frame_luma_addr ? VC_ADDR(de->frame_luma_addr) : 0;
+	slot->refcbase = de->frame_chroma_addr ? VC_ADDR(de->frame_chroma_addr) : 0;
+	slot->colbase = de->mvbase;
 	slot->poc = de->rpi_currpoc;
 
 	phase2_done(dev, de, VB2_BUF_STATE_ERROR);
@@ -2036,6 +2044,9 @@ static const struct hevc_d_slot *find_slot(struct hevc_d_dec_env *const de,
 			pocdiff = d;
 		}
 	}
+	/* Last resort: the frame being decoded (its slot is set by now) */
+	if (!slot)
+		slot = ctx->slots + de->frame_slot;
 	return slot;
 }
```

- **Keep the slot.** A failed frame's buffer holds stale picture data, usually an older frame that used the same buffer. As a reference that gives a short smear, which software decoders also produce, instead of a never-ending failure. The motion-vector store is kept the same way.
- **Clear the addresses early.** Decode environments come from a pool, so after an early setup failure `frame_luma_addr` could still hold an earlier frame's address. With them cleared, such a slot stays empty, as before.
- **Last resort in `find_slot()`:** the frame's own slot, which `phase2_claimed()` has set by then. Setup already uses it for missing DPB entries.

The installed 6.18.65 driver has the same bug and an older setup function. The version of the patch for it is [`scripts/rpi-hevc-dec-keep-failed-refs.patch`](../scripts/rpi-hevc-dec-keep-failed-refs.patch), which clears the addresses at "Frame start" instead.

## Tests (26 December 2026, Pi 4)

Hardware decoding of the sample with `ffmpeg -hwaccel drm`, compared frame by frame with software decoding:

| Driver | Clip | Failed frames | Repeated frames | Wrong picture after the loss |
|---|---|---|---|---|
| Stock 6.18.65 | first 60 s | 1,111 | 1,101 | 22 s, to the end of the clip |
| Patched 6.18.65 | first 60 s | 1 | 0 | 0.76 s (37.82–38.58 s) |
| Patched 6.18.65 | whole 181 s | 2 | 0 | 0.76 s; stock: 142.8 s, to the end |
| Patched `rpi-6.18.y` at `ba32401`, built out of tree | first 60 s | 1 | 0 | 0.76 s |

- **Before the loss and after recovery,** the output is bit-identical to software decoding. The 0.18 s mismatch at the very start is the normal open-GOP start-up, the same with the stock driver.
- **Checks:** `checkpatch.pl --strict` has 0 errors, 0 warnings and 0 checks. The build at `W=1` adds no warnings.
- **Not tested yet:** hours of live viewing in Kodi; 10-bit streams; tiled or multi-slice streams.

## Original source

| What | Where |
|---|---|
| Kernel tree (downstream, Raspberry Pi) | <https://github.com/raspberrypi/linux>, default branch `rpi-6.18.y` |
| The driver | [`drivers/media/platform/raspberrypi/hevc_dec`](https://github.com/raspberrypi/linux/tree/rpi-6.18.y/drivers/media/platform/raspberrypi/hevc_dec) |
| The installed kernel's source | commit [`5eafcb4f0fe5`](https://github.com/raspberrypi/linux/tree/5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb/drivers/media/platform/raspberrypi/hevc_dec), named in `/usr/share/doc/linux-image-$(uname -r)/changelog.Debian.gz` |
| Maintainers (`MAINTAINERS`, "RASPBERRY PI HEVC DECODER") | John Cox, Dom Cobley, Dave Stevenson, Raspberry Pi Internal Kernel List; list `linux-media@vger.kernel.org` |
| Mainline Linux | the driver isn't there; mainline has only `pisp_be` and `rp1-cfe` in `drivers/media/platform/raspberrypi` |
| FFmpeg with the Pi's V4L2 request hwaccel | <http://archive.raspberrypi.com/debian/pool/main/f/ffmpeg/>: `ffmpeg_7.1.6.orig.tar.xz` plus `debian/patches/ffmpeg-7.1.6-rpi_31.patch` (`libavcodec/v4l2_req_hevc_vx.c`) |

The local clone is sparse and shallow (14 MB), so it holds only the driver, `MAINTAINERS`, `checkpatch.pl` and `Documentation/process`:

```bash
git clone --filter=blob:none --no-checkout --depth=50 -b rpi-6.18.y https://github.com/raspberrypi/linux.git ~/src/rpi-linux
cd ~/src/rpi-linux
git sparse-checkout set --no-cone /drivers/media/platform/raspberrypi/hevc_dec/ /MAINTAINERS /scripts/checkpatch.pl
git checkout rpi-6.18.y
```

## How to send it upstream

The driver exists only in Raspberry Pi's tree, so it goes to them as a **GitHub pull request**, not by email. Their [kernel documentation](https://www.raspberrypi.com/documentation/computers/linux_kernel.html) says Raspberry Pi-specific fixes go to their tree by pull request: they review, suggest changes, and merge. Only generic Linux changes go to mainline first, by email to the mailing lists. Recent commits to this driver follow the usual kernel rules: a `media/hevc_d:` subject prefix and a `Signed-off-by:` line.

1. **Add your identity.** The commit has author `michau <>` and no `Signed-off-by`, because only you can sign the [Developer's Certificate of Origin](https://docs.kernel.org/process/submitting-patches.html#sign-your-work-the-developer-s-certificate-of-origin). Use the name and email you want public:

   ```bash
   cd ~/src/rpi-linux
   git config user.name "Your Name"
   git config user.email "you@example.com"
   git commit --amend --reset-author -s --no-edit
   ```

   The message ends with `Co-Authored-By: Claude …`, the credit for the AI help. Keep it, change it, or remove it as you like (`git commit --amend`).

2. **Fork and push.** Fork <https://github.com/raspberrypi/linux> on GitHub (the fork only stores your changes, so it's small), then:

   ```bash
   git remote add fork git@github.com:<your-user>/linux.git
   git push fork hevc_d-keep-failed-refs
   ```

   The clone is shallow. If GitHub refuses the push, run `git fetch --unshallow origin rpi-6.18.y` first (a few hundred MB).

3. **Open the pull request** against `raspberrypi/linux` `rpi-6.18.y`. For the description, take the commit message plus the tables above; mention the 59 MB sample and offer to share it. Their GitHub workflows then run checkpatch and a kernel build on it.

4. **Review.** The maintainers may ask for changes. Change the commit with `git commit --amend` and push again with `git push --force-with-lease fork hevc_d-keep-failed-refs`; the pull request updates by itself. Once merged, it comes with a later Pi OS kernel. Then run `scripts/rpi-hevc-dec-fix.sh uninstall`.

**Alternatives:**
- **Open an issue first** at <https://github.com/raspberrypi/linux/issues> with the issue and root cause sections. That's useful if you'd rather have the maintainers write their own fix.
- **If the driver reaches mainline later,** fixes go by email to the addresses `scripts/get_maintainer.pl` prints for the file (the maintainers plus `linux-media@vger.kernel.org`), with `git send-email`, as plain-text patches following [Submitting patches](https://docs.kernel.org/process/submitting-patches.html).

## This Pi

- **The patched driver is installed:** `/lib/modules/6.18.65+rpt-rpi-v8/updates/rpi-hevc-dec.ko`, srcversion `7A90F06F1D716A69C09471A`. `modprobe` loads it at boot; neither initramfs includes the driver.
- **The stock driver is unchanged** in `kernel/drivers/media/platform/raspberrypi/hevc_dec/` (srcversion `F15C734B2F9386C6EAE6C8D`). A copy is in `~/dvb/backup/rpi-hevc-dec-6.18.65+rpt-rpi-v8-stock.ko.xz`. `scripts/rpi-hevc-dec-fix.sh uninstall` goes back to it.
- **After a kernel upgrade,** the new kernel loads its own stock driver until you run `scripts/rpi-hevc-dec-fix.sh install` again.
