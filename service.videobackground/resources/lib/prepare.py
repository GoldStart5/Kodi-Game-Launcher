# -*- coding: utf-8 -*-
"""Prepare the background video once with ffmpeg, doing as little work as possible.

    1. Look at the video (ffprobe, or ffmpeg's own output if ffprobe is missing).
    2. Already light (H.264, 8-bit 4:2:0, at most 1920x1080 and 30 fps)?
           -> copy the video stream and drop the audio (seconds, no re-encode)
       Otherwise
           -> re-encode it: GPU encoder if one works, else libx264 on 2 threads
    3. Shorter than the target length?
           -> repeat it into one long file with a stream copy (seconds), so Kodi's
              repeat restart (a short flicker) happens rarely

ffmpeg runs at below-normal priority with no window, and can be cancelled at any
time (the service cancels it when a game or a movie starts). The result is kept in
the addon's data folder; the original file is never changed.

Free of Kodi imports so it can be tested outside Kodi.
"""
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import threading
import time

VERSION = 2                  # bump to rebuild every prepared file
# The prepared file stays an MP4 inside but is named .avi, so a playercorefactory.xml
# rule that sends .mp4/.mkv to an external player does not catch it: Kodi's own player
# reads the real format from the file content.
FINAL_EXT = '.avi'
MAX_W, MAX_H = 1920, 1080
MAX_FPS = 30.5
OUT_FPS = 30
LIGHT_CODECS = ('h264',)
LIGHT_PIX = ('yuv420p', 'yuvj420p')
MAX_LOOPS = 1000
GPU_ORDER = ('nvenc', 'qsv', 'amf')

_BELOW_NORMAL = 0x00004000
_NO_WINDOW = 0x08000000


# ----------------------------------------------------------------------
# small helpers
def _popen_kwargs():
    if os.name == 'nt':
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {'startupinfo': si, 'creationflags': _BELOW_NORMAL | _NO_WINDOW}
    return {'preexec_fn': lambda: os.nice(10)}


def ffprobe_for(ffmpeg):
    """ffprobe next to ffmpeg, or None."""
    folder = os.path.dirname(ffmpeg)
    for name in ('ffprobe.exe', 'ffprobe'):
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            return p
    return None


def _fps(text):
    try:
        if '/' in text:
            a, b = text.split('/', 1)
            return float(a) / float(b) if float(b) else 0.0
        return float(text)
    except (TypeError, ValueError):
        return 0.0


def parse_ffprobe(text):
    """ffprobe JSON -> info dict, or None."""
    try:
        data = json.loads(text)
        s = data['streams'][0]
    except (ValueError, KeyError, IndexError, TypeError):
        return None
    fps = _fps(s.get('avg_frame_rate', '')) or _fps(s.get('r_frame_rate', ''))
    try:
        duration = float(data.get('format', {}).get('duration') or s.get('duration') or 0)
    except (TypeError, ValueError):
        duration = 0.0
    return {
        'codec': (s.get('codec_name') or '').lower(),
        'pix_fmt': (s.get('pix_fmt') or '').lower(),
        'width': int(s.get('width') or 0),
        'height': int(s.get('height') or 0),
        'fps': fps,
        'duration': duration,
    }


_DUR = re.compile(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)')
_VID = re.compile(r'Stream #\d+:\d+.*?: Video: (\w+)[^\n]*')
_SIZE = re.compile(r'\b(\d{2,5})x(\d{2,5})\b')
_PIX = re.compile(r'Video: \w+[^,]*,\s*([a-z0-9]+)')
_RATE = re.compile(r'([\d.]+) fps')


def parse_ffmpeg_banner(text):
    """Fallback without ffprobe: read the `ffmpeg -i file` output. -> info dict or None."""
    v = _VID.search(text or '')
    if not v:
        return None
    line = v.group(0)
    info = {'codec': v.group(1).lower(), 'pix_fmt': '', 'width': 0, 'height': 0,
            'fps': 0.0, 'duration': 0.0}
    m = _PIX.search(line)
    if m:
        info['pix_fmt'] = m.group(1).lower()
    m = _SIZE.search(line)
    if m:
        info['width'], info['height'] = int(m.group(1)), int(m.group(2))
    m = _RATE.search(line)
    if m:
        info['fps'] = float(m.group(1))
    m = _DUR.search(text)
    if m:
        info['duration'] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return info


def is_light(info):
    return bool(info and info['codec'] in LIGHT_CODECS and info['pix_fmt'] in LIGHT_PIX
                and 0 < info['width'] <= MAX_W and 0 < info['height'] <= MAX_H
                and 0 < info['fps'] <= MAX_FPS)


def target_size(info):
    """Even (w, h) that fits in 1920x1080, or None to keep / unknown."""
    if not info or not info['width'] or not info['height']:
        return None
    w, h = info['width'], info['height']
    if w <= MAX_W and h <= MAX_H:
        return None
    s = min(float(MAX_W) / w, float(MAX_H) / h)
    return max(2, int(w * s) // 2 * 2), max(2, int(h * s) // 2 * 2)


def loops_needed(duration, target_sec):
    """Extra copies (ffmpeg -stream_loop N) so the file reaches target_sec."""
    if duration <= 0 or duration >= target_sec:
        return 0
    return min(MAX_LOOPS, int(math.ceil(target_sec / duration)) - 1)


def encoder_args(enc):
    """(codec args, pixel format for the scale chain)."""
    if enc == 'nvenc':
        return ['-c:v', 'h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '23',
                '-b:v', '0', '-profile:v', 'high'], 'yuv420p'
    if enc == 'qsv':
        return ['-c:v', 'h264_qsv', '-global_quality', '23'], 'nv12'
    if enc == 'amf':
        return ['-c:v', 'h264_amf', '-quality', 'balanced', '-rc', 'cqp',
                '-qp_i', '22', '-qp_p', '24'], 'nv12'
    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
            '-profile:v', 'high', '-threads', '2'], 'yuv420p'


def video_filter(info, pix):
    parts = []
    size = target_size(info)
    if size:
        parts.append('scale=%d:%d:flags=lanczos' % size)
    elif not info or not info['width']:
        parts.append("scale='min(%d,iw)':'min(%d,ih)':force_original_aspect_ratio=decrease"
                     ":force_divisible_by=2:flags=lanczos" % (MAX_W, MAX_H))
    if info and info['fps'] > MAX_FPS:
        parts.append('fps=%d' % OUT_FPS)
    parts.append('format=%s' % pix)
    return ','.join(parts)


_BASE = ['-hide_banner', '-nostdin', '-y']
_GOP = ['-g', '60', '-keyint_min', '60', '-sc_threshold', '0']


def copy_cmd(ffmpeg, src, out):
    return [ffmpeg] + _BASE + ['-i', src, '-map', '0:v:0', '-an', '-sn', '-dn',
                               '-c:v', 'copy', '-movflags', '+faststart', out]


def encode_cmd(ffmpeg, src, out, info, enc):
    args, pix = encoder_args(enc)
    return ([ffmpeg] + _BASE + ['-i', src, '-map', '0:v:0', '-an', '-sn', '-dn',
                                '-vf', video_filter(info, pix)]
            + args + _GOP + ['-movflags', '+faststart', out])


def loop_cmd(ffmpeg, src, out, loops):
    return [ffmpeg] + _BASE + ['-stream_loop', str(loops), '-i', src,
                               '-c', 'copy', '-movflags', '+faststart', out]


def test_cmd(ffmpeg, enc):
    args, pix = encoder_args(enc)
    return ([ffmpeg, '-hide_banner', '-nostdin', '-v', 'error', '-f', 'lavfi',
             '-i', 'color=c=black:s=320x180:r=30:d=1', '-vf', 'format=%s' % pix]
            + args + ['-f', 'null', '-'])


def cache_key(src, target_minutes, encoder):
    try:
        st = os.stat(src)
        stamp = (st.st_size, int(st.st_mtime))
    except OSError:
        stamp = (0, 0)
    raw = json.dumps([VERSION, os.path.normcase(os.path.abspath(src)), stamp,
                      target_minutes, encoder])
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]


# ----------------------------------------------------------------------
class Cancelled(Exception):
    pass


class Preparer(object):
    """Runs the preparation in a helper thread. The service polls it."""

    def __init__(self, cache_dir, log, debug):
        self.cache_dir = cache_dir
        self.log, self.debug = log, debug
        self._thread = None
        self._cancel = threading.Event()
        self._proc = None
        self._lock = threading.Lock()
        self._gpu = {}            # ffmpeg path -> encoder that passed the test (or 'cpu')
        self.failed = set()       # keys that failed: not retried until settings change
        self.current_key = None
        self.on_encode_start = None   # callback(text) when a slow re-encode begins

    # -- paths ------------------------------------------------------------
    def final_path(self, key):
        return os.path.join(self.cache_dir, key + FINAL_EXT)

    def cached(self, key):
        p = self.final_path(key)
        return p if os.path.isfile(p) and os.path.getsize(p) > 0 else None

    def cleanup(self, keep):
        """Remove prepared files other than `keep` (files in use are skipped)."""
        for p in glob.glob(os.path.join(self.cache_dir, '*.mp4')) + \
                glob.glob(os.path.join(self.cache_dir, '*' + FINAL_EXT)) + \
                glob.glob(os.path.join(self.cache_dir, '*.log')):
            if os.path.normcase(p) == os.path.normcase(keep or ''):
                continue
            try:
                os.remove(p)
            except OSError:
                pass

    # -- control ----------------------------------------------------------
    @property
    def busy(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, ffmpeg, src, key, target_minutes, encoder):
        if self.busy:
            return
        self._cancel.clear()
        self.current_key = key
        self._thread = threading.Thread(
            target=self._run, args=(ffmpeg, src, key, target_minutes, encoder),
            name='videobackground-prepare')
        self._thread.daemon = True
        self._thread.start()

    def cancel(self):
        if not self.busy:
            return
        self._cancel.set()
        with self._lock:
            proc = self._proc
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass

    def wait(self, timeout=None):
        if self._thread is not None:
            self._thread.join(timeout)

    # -- running ffmpeg ---------------------------------------------------
    def _exec(self, cmd, logfile=None, timeout=None):
        """Run a command, cancellable. Returns (returncode, tail of stderr)."""
        if self._cancel.is_set():
            raise Cancelled()
        self.debug('Running: %s' % subprocess.list2cmdline(cmd))
        err = open(logfile, 'wb') if logfile else subprocess.PIPE
        try:
            with self._lock:
                self._proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                              stderr=err, **_popen_kwargs())
            start = time.monotonic()
            if logfile is None:
                try:
                    _o, data = self._proc.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
                    _o, data = self._proc.communicate()
                    return -1, 'timeout'
                if self._cancel.is_set():
                    raise Cancelled()
                return self._proc.returncode, (data or b'').decode('utf-8', 'replace')
            while self._proc.poll() is None:
                if self._cancel.wait(0.25):
                    self._proc.kill()
                    self._proc.wait()
                    raise Cancelled()
                if timeout and time.monotonic() - start > timeout:
                    self._proc.kill()
                    self._proc.wait()
                    return -1, 'timeout'
            rc = self._proc.returncode
        finally:
            with self._lock:
                self._proc = None
            if logfile:
                err.close()
        tail = ''
        try:
            with open(logfile, 'rb') as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 1500))
                tail = f.read().decode('utf-8', 'replace')
        except OSError:
            pass
        return rc, tail

    def probe(self, ffmpeg, path):
        fp = ffprobe_for(ffmpeg)
        if fp:
            info = self._probe_stdout(fp, path)
            if info:
                return info
        rc, out = self._exec([ffmpeg, '-hide_banner', '-nostdin', '-i', path], timeout=60)
        return parse_ffmpeg_banner(out)

    def _probe_stdout(self, fp, path):
        if self._cancel.is_set():
            raise Cancelled()
        try:
            out = subprocess.run(
                [fp, '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                 'stream=codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,duration'
                 ':format=duration', '-of', 'json', path],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=60, **_popen_kwargs()).stdout
        except Exception as exc:
            self.debug('ffprobe failed: %s' % exc)
            return None
        return parse_ffprobe(out.decode('utf-8', 'replace'))

    def pick_encoder(self, ffmpeg, choice):
        if choice in ('cpu', 'nvenc', 'qsv', 'amf'):
            order = [choice] if choice == 'cpu' else [choice, 'cpu']
        else:
            if ffmpeg in self._gpu:
                return self._gpu[ffmpeg]
            order = list(GPU_ORDER) + ['cpu']
        for enc in order:
            rc, err = self._exec(test_cmd(ffmpeg, enc), timeout=30)
            if rc == 0:
                self.log('Encoder: %s' % enc)
                if choice == 'auto':
                    self._gpu[ffmpeg] = enc
                return enc
            self.debug('Encoder %s not usable: %s' % (enc, err.strip()[-300:]))
        return 'cpu'

    def _run(self, ffmpeg, src, key, target_minutes, encoder):
        final = self.final_path(key)
        base = os.path.join(self.cache_dir, key + '.base.mp4')
        part = os.path.join(self.cache_dir, key + '.part.mp4')
        logfile = os.path.join(self.cache_dir, key + '.log')
        t0 = time.monotonic()
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
            info = self.probe(ffmpeg, src)
            self.log('Source: %s -> %s' % (src, info))

            if is_light(info):
                self.log('Video is already light: copying it without re-encoding')
                rc, tail = self._exec(copy_cmd(ffmpeg, src, base), logfile)
            else:
                enc = self.pick_encoder(ffmpeg, encoder)
                if self.on_encode_start:
                    self.on_encode_start(enc)
                self.log('Re-encoding with %s' % enc)
                rc, tail = self._exec(encode_cmd(ffmpeg, src, base, info, enc), logfile)
                if rc != 0 and enc != 'cpu':
                    self.log('%s failed, trying the CPU encoder' % enc)
                    self._gpu[ffmpeg] = 'cpu'
                    rc, tail = self._exec(encode_cmd(ffmpeg, src, base, info, 'cpu'), logfile)
            if rc != 0:
                raise RuntimeError('ffmpeg failed (%s): %s' % (rc, tail.strip()[-500:]))

            out_info = self.probe(ffmpeg, base)
            duration = out_info['duration'] if out_info else 0.0
            loops = loops_needed(duration, target_minutes * 60)
            if loops:
                self.log('%.1f s long: repeating it %d times' % (duration, loops + 1))
                rc, tail = self._exec(loop_cmd(ffmpeg, base, part, loops), logfile)
                if rc != 0:
                    raise RuntimeError('ffmpeg loop failed (%s): %s' % (rc, tail.strip()[-500:]))
                os.replace(part, final)
                os.remove(base)
            else:
                os.replace(base, final)
            self.log('Prepared %s in %.1f s' % (final, time.monotonic() - t0))
        except Cancelled:
            self.log('Preparing cancelled (will try again later)')
        except Exception as exc:
            self.log('Preparing failed: %s' % exc)
            self.failed.add(key)
        finally:
            for p in (base, part, logfile):
                try:
                    if os.path.exists(p):
                        os.remove(p)
                except OSError:
                    pass
