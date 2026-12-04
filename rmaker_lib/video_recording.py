# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

"""Record a variable-rate WebRTC stream to a constant-frame-rate file.

The incoming stream is variable frame rate (frames arrive unevenly), while an
mp4 file written by cv2.VideoWriter is constant frame rate (one fps in the header;
playback length = frame_count / fps). Naively writing frames with a hardcoded fps
makes the saved clip's duration mismatch the real capture duration.

:class:`BucketedVideoRecorder` fixes this by resampling per wall-clock second:

* The clock is anchored at the FIRST frame.
* Frames are grouped into 1-second buckets by their arrival time.
* Each full second is written as exactly ``OUTPUT_FPS`` frames, with the bucket's
  frames spread evenly across the slots (each held until the next one). A busy
  second with more than ``OUTPUT_FPS`` frames is subsampled evenly.
* An empty second (a stall) repeats the last written frame — a truthful 1-second
  freeze rather than a fast-forward.

Because every second contributes exactly ``OUTPUT_FPS`` frames, the saved file's
playback duration equals the capture duration, and any event stays within ~1s of
when it really happened (bounded timing error), with no post-hoc rewrite needed.
"""

from rmaker_lib.logger import log

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

# Constant frame rate of the saved file. Kept as a module-level global so it can
# be tuned in one place without touching the recording logic.
OUTPUT_FPS = 30


class BucketedVideoRecorder:
    """Resample a variable-rate frame stream into a constant-``OUTPUT_FPS`` file.

    Usage::

        rec = BucketedVideoRecorder(save_path)
        rec.add_frame(bgr_img, arrival_timestamp)   # for every decoded frame
        rec.close()                                 # flushes and releases

    All frames must be BGR ndarrays of the same resolution (the size is taken from
    the first frame). No-ops safely if OpenCV is unavailable.
    """

    def __init__(self, save_path, fps=None):
        self.save_path = save_path
        self.fps = fps or OUTPUT_FPS
        self._writer = None
        self._size = None          # (width, height), from the first frame
        self._t0 = None            # wall-clock timestamp of the first frame
        self._last_time = None     # wall-clock timestamp of the most recent frame
        self._cur_index = 0        # index of the second currently being filled
        self._bucket = []          # frames accumulated for the current second
        self._last_frame = None    # most recently written frame (for hold-last)
        self.frames_written = 0

    def add_frame(self, img, now):
        """Ingest one decoded BGR frame captured at wall-clock time ``now``."""
        if not CV2_AVAILABLE:
            return
        if self._t0 is None:
            self._t0 = now
            self._size = (img.shape[1], img.shape[0])
        self._last_time = now

        idx = int(now - self._t0)
        if idx > self._cur_index:
            # Crossed into a later second: flush the second we were filling...
            self._flush_second(self._bucket, self.fps)
            self._bucket = []
            # ...then emit any wholly-empty seconds in between as hold-last freezes.
            for _ in range(self._cur_index + 1, idx):
                self._flush_second([], self.fps)
            self._cur_index = idx

        self._bucket.append(img)

    def close(self):
        """Flush the final (possibly partial) second and release the writer."""
        if self._t0 is not None and self._bucket:
            # Write the trailing bucket proportionally to how much of its second
            # actually elapsed, so total duration stays exact on a mid-second stop.
            frac = (self._last_time - (self._t0 + self._cur_index)) if self._last_time else 1.0
            frac = max(0.0, min(1.0, frac))
            slots = max(1, round(frac * self.fps))
            self._flush_second(self._bucket, slots)
            self._bucket = []
        if self._writer is not None:
            self._writer.release()
            self._writer = None

    # -- internals -----------------------------------------------------------

    def _ensure_writer(self):
        if self._writer is None and self._size and CV2_AVAILABLE:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            self._writer = cv2.VideoWriter(self.save_path, fourcc, self.fps, self._size)
            log.info(f"Video writer initialized: {self.save_path} "
                     f"({self._size[0]}x{self._size[1]} @ {self.fps} FPS, bucketed)")

    def _write(self, frame):
        self._ensure_writer()
        if self._writer is not None:
            self._writer.write(frame)
            self._last_frame = frame
            self.frames_written += 1

    def _flush_second(self, frames, slots):
        """Write ``slots`` frames for one output second.

        ``frames`` are spread evenly across the slots (each held until the next).
        An empty ``frames`` repeats the last written frame (hold-last); if nothing
        has been written yet, the second is skipped.
        """
        if not frames:
            if self._last_frame is not None:
                for _ in range(slots):
                    self._write(self._last_frame)
            return
        n = len(frames)
        for i in range(slots):
            src = min(n - 1, (i * n) // slots)
            self._write(frames[src])
